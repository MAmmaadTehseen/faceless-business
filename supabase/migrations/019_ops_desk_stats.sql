-- Ops Desk stats (2026-12-08). Additive: one read-only function and its grants.
--
-- Ops Desk (a desktop widget) shows daily views per platform and the YouTube subscriber
-- count. It calls ops_desk_stats() with the anon key. The function returns aggregate
-- numbers only: daily view growth per platform, the time of the last sync, and the summed
-- YouTube subscriber totals. No rows, titles, comments, costs or other settings leave the
-- database through it.
--
-- Migration 011 removed anon's usage of the public schema. This grants it back so anon can
-- reach this one function. Every table, view, sequence and other function stays revoked
-- from anon (011, and its default privileges for new objects), so nothing else opens up.
--
-- Apply in the Supabase SQL editor as postgres. Safe to re-run.
begin;

create or replace function public.ops_desk_stats(p_days int default 91)
returns jsonb
language sql
stable
security definer
set search_path = pg_catalog, public
as $$
  with win as (
    select n, today, today - (2 * n - 1) as start_day
    from (select least(greatest(coalesce(p_days, 91), 1), 181) as n,
                 (now() at time zone 'utc')::date as today) p
  ),
  pubs as (
    select id, platform from publications
    where platform in ('youtube', 'instagram', 'facebook')
  ),
  -- Last cumulative count before the window, per publication.
  base as (
    select m.publication_id, max(m.views) as views
    from metrics m join pubs p on p.id = m.publication_id cross join win
    where m.captured_at < (win.start_day::timestamp at time zone 'utc')
    group by m.publication_id
  ),
  -- Highest cumulative count seen on each UTC day, per publication.
  daily as (
    select m.publication_id, (m.captured_at at time zone 'utc')::date as day, max(m.views) as views
    from metrics m join pubs p on p.id = m.publication_id cross join win
    where m.captured_at >= (win.start_day::timestamp at time zone 'utc')
    group by m.publication_id, (m.captured_at at time zone 'utc')::date
  ),
  -- Views gained that day: growth over the previous snapshot day (or over the count before the
  -- window; a publication first seen inside the window starts from zero). Never negative.
  growth as (
    select d.publication_id, d.day,
           greatest(d.views - coalesce(lag(d.views) over (partition by d.publication_id order by d.day),
                                       b.views, 0), 0) as gained
    from daily d left join base b on b.publication_id = d.publication_id
  ),
  per_day as (
    select p.platform, g.day, sum(g.gained)::bigint as views
    from growth g join pubs p on p.id = g.publication_id
    group by p.platform, g.day
  ),
  grid as (
    select pl.platform, gs::date as day
    from (values ('youtube'), ('instagram'), ('facebook')) as pl(platform)
    cross join win
    cross join generate_series(win.start_day::timestamp, win.today::timestamp, interval '1 day') as gs
  ),
  series as (
    select gr.platform, jsonb_agg(coalesce(pd.views, 0) order by gr.day) as views
    from grid gr left join per_day pd on pd.platform = gr.platform and pd.day = gr.day
    group by gr.platform
  ),
  -- monetization_stats = {"channels": {"<key>": {"youtube": {"subscribers", "subscribers_net_28d", "at"}}}}
  yt as (
    select sum((c.value -> 'youtube' ->> 'subscribers')::bigint) as subscribers,
           sum((c.value -> 'youtube' ->> 'subscribers_net_28d')::bigint) as net_28d,
           max(c.value -> 'youtube' ->> 'at') as at
    from settings s
    cross join jsonb_each(coalesce(s.value -> 'channels', '{}'::jsonb)) as c
    where s.key = 'monetization_stats' and jsonb_typeof(s.value -> 'channels') = 'object'
  )
  select jsonb_build_object(
    'days', win.n,
    'start', win.start_day,
    'today', win.today,
    'views', coalesce((select jsonb_object_agg(platform, views) from series), '{}'::jsonb),
    'last_sync', (select max(captured_at) from metrics),
    'youtube', (select jsonb_build_object('subscribers', subscribers, 'net_28d', net_28d, 'at', at) from yt)
  )
  from win;
$$;

revoke all on function public.ops_desk_stats(int) from public, anon, authenticated;
grant execute on function public.ops_desk_stats(int) to anon, service_role;
grant usage on schema public to anon;

commit;

-- Tell the REST API about the new function.
notify pgrst, 'reload schema';
