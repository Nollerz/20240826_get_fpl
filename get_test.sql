-- select
--     a.*
--     ,b.*
-- from
--     df_current as a
--         left join df_captains as b
--             on a.element = b.captain_id
--             and a.event = b.round


    with
        tb1 as (
            select
                a.captain_id
                ,a.round
                ,sum(total_points) as round_points
            from
                df_captains as a
            group by
                1,2
        )
    select
        a.team
        ,a.event
        ,a.element
        ,a.event
        ,b.captain_id
        ,b.round_points
    from
        df_current as a
            left join tb1 as b
                on a.element = b.captain_id
                and a.event = b.round
    where 1=1
        and team = 'der'
    order by
        1,2