with
    player_gw_points_a as (--summarise gw performance, need to aggregate incase more than one game
        select
            a.element
            ,a.round
            ,count(*)                          as count_gw_games
            ,sum(total_points)                 as sum_total_points
            ,sum(minutes)                      as sum_minutes
            ,sum(goals_scored)                 as sum_goals_scored
            ,sum(assists)                      as sum_assists
            ,sum(clean_sheets)                 as sum_clean_sheets
            ,sum(goals_conceded)               as sum_goals_conceded
            ,sum(own_goals)                    as sum_own_goals
            ,sum(penalties_saved)              as sum_penalties_saved
            ,sum(penalties_missed)             as sum_penalties_missed
            ,sum(yellow_cards)                 as sum_yellow_cards
            ,sum(red_cards)                    as sum_red_cards
            ,sum(saves)                        as sum_saves
            ,sum(bonus)                        as sum_bonus
            ,sum(bps)                          as sum_bps
            ,sum(influence)                    as sum_influence
            ,sum(creativity)                   as sum_creativity
            ,sum(threat)                       as sum_threat
            ,sum(ict_index)                    as sum_ict_index
            ,sum(starts)                       as sum_starts
            ,sum(expected_goals)               as sum_expected_goals
            ,sum(expected_assists)             as sum_expected_assists
            ,sum(expected_goal_involvements)   as sum_expected_goal_involvements
            ,sum(expected_goals_conceded)      as sum_expected_goals_conceded
            ,max(value)                        as sum_value
            ,max(transfers_balance)            as sum_transfers_balance
            ,max(selected)                     as sum_selected
            ,max(transfers_in)                 as sum_transfers_in
            ,max(transfers_out)                as sum_transfers_out
            ,max(defensive_contribution)       as sum_defcon_total
        from
            df_player_points as a
        group by
            1,2
    )
    ,player_gw_points as (--join onto main dataset
        select
            a.*
            ,b.count_gw_games
            ,b.sum_total_points
            ,b.sum_minutes
            ,b.sum_goals_scored
            ,b.sum_assists
            ,b.sum_clean_sheets
            ,b.sum_goals_conceded
            ,b.sum_own_goals
            ,b.sum_penalties_saved
            ,b.sum_penalties_missed
            ,b.sum_yellow_cards
            ,b.sum_red_cards
            ,b.sum_saves
            ,b.sum_bonus
            ,b.sum_bps
            ,b.sum_influence
            ,b.sum_creativity
            ,b.sum_threat
            ,b.sum_ict_index
            ,b.sum_starts
            ,b.sum_expected_goals
            ,b.sum_expected_assists
            ,b.sum_expected_goal_involvements
            ,b.sum_expected_goals_conceded
            ,b.sum_value
            ,b.sum_transfers_balance
            ,b.sum_selected
            ,b.sum_transfers_in
            ,b.sum_transfers_out
            ,b.sum_defcon_total
        from
            df_picks as a
                left join player_gw_points_a as b
                    on a.element = b.element
                    and a.event = b.round
    )

    ,get_player_details_a as (--get player details (name, current gw points, etc)
        select
            a.id
            ,a.first_name
            ,a.second_name
            ,a.player_team
            ,a.team_code
            ,a.web_name
            ,a.event_points
            ,a.selected_by_percent
            ,a.element_type
        from
            df_players_curr_gw as a
        where 1=1
            and a.id in (select element from df_picks)
    )
    ,get_player_details as (--join onto main dataset
        select
            a.*
            ,b.id as pl_player_id
            ,b.first_name
            ,b.second_name
            ,b.player_team
            ,b.team_code
            ,b.web_name
            ,b.event_points
            ,b.selected_by_percent
            ,b.element_type
            ,case
                when b.element_type in (2) and sum_defcon_total >= 10 then 1
                when b.element_type in (3,4) and sum_defcon_total >= 12 then 1
                else 0
            end as sum_defcon_achieved
        from
            player_gw_points as a
                left join get_player_details_a as b
                    on a.element = b.id
    )

    ,get_event_transfers as (--get transfer count & cost
        select
            a.*
            ,coalesce(b.event_transfers,0) as event_transfers
            ,coalesce(-b.event_transfers_cost,0) as event_transfers_cost
        from
            get_player_details as a
                left join df_current as b
                    on a.event = b.event
                    and a.team = b.team
                    and a.position = 1
    )

    ,get_chips as (--get chips used
        select
            a.*
            ,case when b.name = 'wildcard' then 1 else 0 end as is_chip_wildcard
            ,case when b.name = '3xc' then 1 else 0 end as is_chip_triple_captain
            ,case when b.name = 'freehit' then 1 else 0 end as is_chip_freehit
            ,case when b.name = 'bboost' then 1 else 0 end as is_chip_benchboost
        from
            get_event_transfers as a
                left join df_chips as b
                    on a.event = b.event
                    and a.team = b.team
    )

    ,get_if_captain_benched_a as (--get if captain was benched in gw
        select
            event
            ,team
            ,case when is_captain = 1 and position in (12,13,14,15) then 1 else 0 end as is_bench_captain
        from
            get_chips
        where 1=1
            and is_bench_captain = 1
    )
    ,get_if_captain_benched as (
        select
            a.*
            ,coalesce(b.is_bench_captain,0) as is_bench_captain
        from
            get_chips as a
                left join get_if_captain_benched_a as b
                    on a.event = b.event
                    and a.team = b.team
    )

    ,get_months as (
        select
            a.*
            ,b.name as month_
        from
            get_if_captain_benched as a
                left join df_months as b
                    on a.event >= b.start_event
                    and a.event <= b.stop_event
                    and b.name in (
                        'August'
                        ,'September'
                        ,'October'
                        ,'November'
                        ,'December'
                        ,'January'
                        ,'February'
                        ,'March'
                        ,'April'
                        ,'May'
                    )
    )

    ,get_fixtures_finish_a as (
        select distinct
            event
            ,team_h as team_
            ,case when finished = 1 or finished_provisional = 1 then 1 else 0 end as finished
        from
            df_fixtures

        union all

        select distinct
            event
            ,team_a as team_
            ,case when finished = 1 or finished_provisional = 1 then 1 else 0 end as finished
        from
            df_fixtures
    )
    ,get_fixtures_finish_b as (
        select
            event
            ,team_
            ,min(finished) as finished_
        from
            get_fixtures_finish_a
        group by
            1,2
    )
    ,get_fixtures_finish as (
        select
            a.*
            ,coalesce(b.finished_,1) as finished_
        from
            get_months as a
                left join get_fixtures_finish_b as b on 1=1
                    and a.event = b.event
                    and a.player_team = b.team_
    )

    ,get_custom_fields_a as (
        select
            a.*
            ,case when a.position in (12,13,14,15) then 1 else 0 end as is_bench
            ,case
                when 1=1
                    and is_bench_captain = 1
                    and is_vice_captain = 1
                    and is_chip_triple_captain = 1
                then sum_total_points * 3

                when 1=1
                    and is_bench_captain = 1
                    and is_vice_captain = 1
                then sum_total_points * 2

                when 1=1
                    and is_captain = 1
                    and is_chip_triple_captain = 1
                then sum_total_points * 3
                when 1=1
                    and is_captain = 1
                then sum_total_points * 2
                when 1=1
                    and a.position in (12,13,14,15)
                    and is_chip_benchboost = 0
                then 0
                else sum_total_points
            end as total_points_active
            ,case
                when month_ = 'August'        then '01. August'
                when month_ = 'September'     then '02. September'
                when month_ = 'October'       then '03. October'
                when month_ = 'November'      then '04. November'
                when month_ = 'December'      then '05. December'
                when month_ = 'January'       then '06. January'
                when month_ = 'February'      then '07. February'
                when month_ = 'March'         then '08. March'
                when month_ = 'April'         then '09. April'
                when month_ = 'May'           then '10. May'
                else '99. other'
            end as month_order
            ,case
                when element_type = 1 then '01. goalkeeper'
                when element_type = 2 then '02. defender'
                when element_type = 3 then '03. midfielder'
                when element_type = 4 then '04. striker'
                when element_type = 5 then '05. manager'
                else '99. other'
            end as fpl_player_position_name
        from
            get_fixtures_finish as a
    )
    ,get_custom_fields_b as (
        select
            a.*
            ,total_points_active + event_transfers_cost as total_points_net_transfer
        from
            get_custom_fields_a as a
    )

    ,get_if_auto_sub_in as (
        select
            a.*
            ,case when b.team is null then 0 else 1 end as is_auto_sub_in
        from
            get_custom_fields_b as a
                left join df_picks_autosubs as b
                    on a.team = b.team
                    and a.event = b.event
                    and a.pl_player_id = b.element_in
    )

    ,get_output as (
        select
            month_order as month_ --gw_month
            ,event   --as gw_
            ,team    --as fpl_team
            ,team_id as fpl_team_id

            ,is_chip_wildcard
            ,is_chip_triple_captain
            ,is_chip_freehit
            ,is_chip_benchboost
            ,is_bench_captain
            ,is_bench

            ,event_transfers        as event_transfers_count
            ,event_transfers_cost

            ,pl_player_id
            ,position        --as fpl_player_order
            ,element_type    --as fpl_player_position_id
            ,fpl_player_position_name
            ,team_code       --as pl_player_team_id
            ,web_name        --as pl_player_name
            ,finished_
            ,event_points    --as pl_player_points
            ,selected_by_percent

            ,total_points_active
            ,total_points_net_transfer

            ,sum_total_points
            ,sum_goals_scored
            ,sum_assists
            ,sum_clean_sheets
            ,sum_goals_conceded
            ,sum_own_goals
            ,sum_penalties_saved
            ,sum_penalties_missed
            ,sum_yellow_cards
            ,sum_red_cards
            ,sum_saves
            ,sum_bonus
            ,sum_expected_goals
            ,sum_expected_assists
            ,is_auto_sub_in
            ,sum_defcon_achieved
            ,sum_defcon_total
        from
            get_if_auto_sub_in as a
    )
    ,check_counts as (
        select cast('01. df_picks' as varchar(50)), count(*) as count_ from df_picks
        union all select cast('02. df_player_points' as varchar(50)), count(*) as count_ from df_player_points
        union all select cast('03. player_gw_points_a' as varchar(50)), count(*) as count_ from player_gw_points_a
        union all select cast('04. player_gw_points' as varchar(50)), count(*) as count_ from player_gw_points
        union all select cast('05. get_player_details_a' as varchar(50)), count(*) as count_ from get_player_details_a
        union all select cast('06. get_player_details' as varchar(50)), count(*) as count_ from get_player_details
        union all select cast('07. get_event_transfers' as varchar(50)), count(*) as count_ from get_event_transfers
        union all select cast('08. get_chips' as varchar(50)), count(*) as count_ from get_chips
        union all select cast('09. get_if_captain_benched_a' as varchar(50)), count(*) as count_ from get_if_captain_benched_a
        union all select cast('10. get_if_captain_benched' as varchar(50)), count(*) as count_ from get_if_captain_benched
        union all select cast('11. get_months' as varchar(50)), count(*) as count_ from get_months
        union all select cast('12. get_fixtures_finish_a' as varchar(50)), count(*) as count_ from get_fixtures_finish_a
        union all select cast('13. get_fixtures_finish_b' as varchar(50)), count(*) as count_ from get_fixtures_finish_b
        union all select cast('14. get_fixtures_finish' as varchar(50)), count(*) as count_ from get_fixtures_finish
        union all select cast('97. get_custom_fields_a' as varchar(50)), count(*) as count_ from get_custom_fields_a
        union all select cast('98. get_custom_fields_b' as varchar(50)), count(*) as count_ from get_custom_fields_b
        union all select cast('99. get_output' as varchar(50)), count(*) as count_ from get_output
    )
--select * from check_counts order by 1
select * from get_output
