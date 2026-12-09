-- Ops Desk stats, faster (2026-12-08). Replaces ops_desk_stats from 019; same answer.
--
-- Called with the anon key, the function runs under anon's 3 s statement timeout, and the
-- 019 version scanned all of metrics three times: the count before the window, the window
-- itself (its bounds came through a join, so no index was used) and max(captured_at).
-- This version computes the bounds first so every query has constants to use an index with:
--   * the count before the window is one index probe per publication
--     (metrics_pub_captured_idx from 017);
--   * the window and the last sync time come from a new index on captured_at that also
--     carries publication_id and views, so Postgres reads only the index.
--
-- Apply in the Supabase SQL editor as postgres. Safe to re-run. Building the index takes a
-- short write lock on metrics; the sync job only writes every 6 hours.

create index if not exists metrics_captured_cover_idx
  on metrics (captured_at) include (publication_id, views);

create or replace function public.ops_desk_stats(p_days int default 91)
returns jsonb
language plpgsql
stable
security definer
set search_path = pg_catalog, public
as $$
declare
  v_n int := least(greatest(coalesce(p_days, 91), 1), 181);
  v_today date := (now() at time zone 'utc')::date;
  v_start date := v_today - (2 * v_n - 1);
  v_from timestamptz := v_start::timestamp at time zone 'utc';
  v_out jsonb;
begin
  with pubs as (
    select id, platform from publications
    where platform in ('youtube', 'instagram', 'facebook')
  ),
  -- Last cumulative count before the window, per publication.
  base as (
    select p.id as publication_id, b.views
    from pubs p
    cross join lateral (
      select m.views from metrics m
      where m.publication_id = p.id and m.captured_at < v_from
      order by m.captured_at desc
      limit 1
    ) b
  ),
  -- Highest cumulative count seen on each UTC day, per publication.
  daily as (
    select m.publication_id, (m.captured_at at time zone 'utc')::date as day, max(m.views) as views
    from metrics m
    where m.captured_at >= v_from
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
    cross join generate_series(v_start::timestamp, v_today::timestamp, interval '1 day') as gs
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
    'days', v_n,
    'start', v_start,
    'today', v_today,
    'views', coalesce((select jsonb_object_agg(platform, views) from series), '{}'::jsonb),
    'last_sync', (select max(captured_at) from metrics),
    'youtube', (select jsonb_build_object('subscribers', subscribers, 'net_28d', net_28d, 'at', at) from yt)
  ) into v_out;
  return v_out;
end;
$$;

-- create or replace keeps 019's grants; repeated here so this file stands alone.
revoke all on function public.ops_desk_stats(int) from public, anon, authenticated;
grant execute on function public.ops_desk_stats(int) to anon, service_role;

notify pgrst, 'reload schema';
