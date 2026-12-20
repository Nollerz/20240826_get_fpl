import logging
from typing import Dict, List, Tuple

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)


class FPLClient:
    def __init__(
        self,
        base_url: str,
        timeout: int = 10,
        max_retries: int = 3,
        backoff_factor: float = 1.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = self._build_session(max_retries, backoff_factor)

    @staticmethod
    def _build_session(max_retries: int, backoff_factor: float) -> requests.Session:
        session = requests.Session()
        retry = Retry(
            total=max_retries,
            backoff_factor=backoff_factor,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    def _get_json(self, endpoint: str):
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        response = self.session.get(url, timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    def get_fixtures(self) -> pd.DataFrame:
        data = self._get_json("fixtures/")
        df = pd.json_normalize(data)
        cols = [
            "code",
            "event",
            "finished",
            "finished_provisional",
            "id",
            "kickoff_time",
            "minutes",
            "provisional_start_time",
            "started",
            "team_a",
            "team_a_score",
            "team_h",
            "team_h_score",
            "team_h_difficulty",
            "team_a_difficulty",
            "pulse_id",
        ]
        return df[cols].rename(columns={"code": "fixture_cd", "id": "fixture_id"})

    def get_reference_data(
        self,
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        data = self._get_json("bootstrap-static/")

        df_gameweek = pd.DataFrame(data["events"])[
            [
                "id",
                "name",
                "deadline_time",
                "average_entry_score",
                "highest_score",
                "most_selected",
                "most_transferred_in",
                "top_element",
                "most_captained",
                "most_vice_captained",
                "finished",
                "data_checked",
            ]
        ]

        df_players_curr_gw = pd.DataFrame(data["elements"])[
            [
                "id",
                "first_name",
                "second_name",
                "team",
                "team_code",
                "web_name",
                "event_points",
                "selected_by_percent",
                "element_type",
            ]
        ].rename(columns={"team": "player_team"})

        df_teams = pd.DataFrame(data["teams"])[
            ["id", "name", "short_name", "pulse_id", "code"]
        ]

        df_months = pd.DataFrame(data["phases"])

        return df_gameweek, df_players_curr_gw, df_teams, df_months

    def get_team_data(self, teams: Dict[str, str]) -> Dict[str, pd.DataFrame]:
        past_list, current_list, chips_list = [], [], []
        picks_list, autosubs_list, transfers_list = [], [], []

        for team_name, team_id in teams.items():
            logger.info("Fetching data for team: %s (%s)", team_name, team_id)

            history = self._get_json(f"entry/{team_id}/history/")
            for key, target in [
                ("past", past_list),
                ("current", current_list),
                ("chips", chips_list),
            ]:
                df = pd.DataFrame(history.get(key, []))
                if not df.empty:
                    df["team"] = team_name
                    df["team_id"] = team_id
                    target.append(df)

            current_events = [row["event"] for row in history.get("current", [])]
            max_event = max(current_events) if current_events else 0

            for event in range(1, max_event + 1):
                gw_data = self._get_json(f"entry/{team_id}/event/{event}/picks/")

                df_p = pd.DataFrame(gw_data.get("picks", []))
                if not df_p.empty:
                    df_p["team"] = team_name
                    df_p["team_id"] = team_id
                    df_p["event"] = event
                    picks_list.append(df_p)

                df_sub = pd.DataFrame(gw_data.get("automatic_subs", []))
                if not df_sub.empty:
                    df_sub["team"] = team_name
                    df_sub["team_id"] = team_id
                    df_sub["event"] = event
                    autosubs_list.append(df_sub)

            transfers = self._get_json(f"entry/{team_id}/transfers/")
            df_tr = pd.DataFrame(transfers)
            if not df_tr.empty:
                df_tr["team"] = team_name
                df_tr["team_id"] = team_id
                transfers_list.append(df_tr)

        def _safe_concat(dfs: List[pd.DataFrame], fallback_cols: List[str]) -> pd.DataFrame:
            return pd.concat(dfs, ignore_index=True) if dfs else pd.DataFrame(columns=fallback_cols)

        return {
            "df_past": _safe_concat(past_list, ["season_name", "total_points", "rank", "team", "team_id"]),
            "df_current": _safe_concat(current_list, ["event", "event_transfers", "event_transfers_cost", "team", "team_id"]),
            "df_chips": _safe_concat(chips_list, ["name", "time", "event", "team", "team_id"]),
            "df_picks": _safe_concat(picks_list, ["element", "position", "is_captain", "is_vice_captain", "team", "team_id", "event"]),
            "df_picks_autosubs": _safe_concat(autosubs_list, ["element_in", "element_out", "team", "team_id", "event"]),
            "df_transfers": _safe_concat(transfers_list, ["element_in", "element_out", "event", "time", "team", "team_id"]),
        }

    def get_player_points(self, player_ids: List[int]) -> pd.DataFrame:
        logger.info("Fetching element summaries for %d unique players", len(player_ids))
        frames = []
        for player_id in player_ids:
            data = self._get_json(f"element-summary/{player_id}/")
            df = pd.DataFrame(data.get("history", []))
            if not df.empty:
                frames.append(df)
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
