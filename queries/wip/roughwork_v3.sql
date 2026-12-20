--select * from df_player_points limit 5
with
    get_team as (
        select
            *
        from
            df_picks
        where 1=1
            and team = 'corm'
            and event = 29
    )
    ,get_player as (
        select
            *
        from
            df_players_curr_gw
        where 1=1
            and id = 366 -- bruno
    )
--select * from df_current where 1=1 and event = 29 and team = 'corm' limit 5

select * from df_fixtures limit 5
