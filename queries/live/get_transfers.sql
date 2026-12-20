with
    tb1 as (
        select
            *
            --,element_in as element
            --,'transfer in' as type_
        from
            df_transfers 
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
            and (
                a.id in (select element_in from tb1)
                or 
                a.id in (select element_out from tb1)
            )
    )
    ,get_player_details as (--join onto main dataset
        select
            a.*
            ,b.web_name              as in_web_name
            ,c.web_name              as out_web_name
        from
            tb1 as a
                left join get_player_details_a as b
                    on a.element_in = b.id
                left join get_player_details_a as c
                    on a.element_out = c.id
    )

    ,player_gw_points_a as (--summarise gw performance, need to aggregate incase more than one game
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
        from
            df_player_points as a
        where 1=1
            and (
                a.element in (select element_in from tb1)
                or 
                a.element in (select element_out from tb1)
            )
        group by
            1,2
    )
    ,player_gw_points as (--join onto main dataset
        select
            a.*
            ,b.sum_total_points as in_points
            ,c.sum_total_points as out_points
        from
            get_player_details as a
                left join player_gw_points_a as b
                    on a.element_in = b.element
                    and a.event = b.round
                left join player_gw_points_a as c
                    on a.element_out = c.element
                    and a.event = c.round
    )


select *
,strftime('%Y-%m-%d %H:%M', time) as time_
 from player_gw_points


--player_gw_points

--where 1=1
    --and event = 6 
    --and event_transfer = 1
    --and team = 'corm' 
