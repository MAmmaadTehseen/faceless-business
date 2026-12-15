-- Daily view totals for Ops Desk (2026-12-15). Replaces ops_desk_stats from 020; same answer.
--
-- Views are now read every 5 minutes, so metrics grows faster, and ops_desk_stats read all of it on
-- every call under anon's 3 s limit. Now:
--   * views_daily keeps one row per platform and finished UTC day (three rows a day);
--   * ops_desk_stats reads finished days from it and counts only the days after them live;
--   * the 6-hourly sync calls refresh_views_daily(), which adds the days that have finished.
-- If that refresh stops, nothing is wrong or missing: the function counts more days live and only
-- gets slower, as it was before.
--
-- A finished day never changes: snapshots are only ever added, with the current time. If old metrics
-- rows are ever edited or deleted by hand, rebuild from that day:
--   delete from views_daily where day >= '2026-12-01'; select refresh_views_daily(100000);
--
-- Needs 017, 019 and 020. Apply in the Supabase SQL editor as postgres. Safe to re-run. Then run
-- scripts/check_rls.py.
begin;

create table if not exists public.views_daily (
  day date not null,                          -- finished UTC day
  platform text not null,                     -- youtube | instagram | facebook
  views bigint not null,                      -- views gained that day
  primary key (day, platform)
);
alter table public.views_daily enable row level security;
revoke all on public.views_daily from public, anon, authenticated;
grant select, insert, delete on public.views_daily to service_role;

-- Views gained per platform and UTC day, counted from the snapshots. Every platform gets a row for
-- every day. A post's gain is its highest count that day minus its highest count on the last earlier
-- day that has a snapshot; a post with no earlier snapshot starts from zero. Never negative.
create or replace function public.views_gained(p_from date, p_to date)
returns table (day date, platform text, views bigint)
language plpgsql
stable
set search_path = pg_catalog, public
as $$
#variable_conflict use_column
declare
  v_from timestamptz := p_from::timestamp at time zone 'utc';
  v_to timestamptz := (p_to + 1)::timestamp at time zone 'utc';
begin
  return query
  -- MATERIALIZED on purpose: each step is worked out once. Without it Postgres may work out `base` again
  -- for every post, which made counting only today hit the time limit on 2026-12-15.
  with daily as materialized (
    select m.publication_id, p.platform, (m.captured_at at time zone 'utc')::date as day, max(m.views) as views
    from metrics m join publications p on p.id = m.publication_id
    where m.captured_at >= v_from and m.captured_at < v_to
      and p.platform in ('youtube', 'instagram', 'facebook')
    group by m.publication_id, p.platform, (m.captured_at at time zone 'utc')::date
  ),
  base as materialized (
    select i.publication_id, b.views
    from (select distinct publication_id from daily) i
    cross join lateral (
      select m.captured_at from metrics m
      where m.publication_id = i.publication_id and m.captured_at < v_from
      order by m.captured_at desc
      limit 1
    ) l
    cross join lateral (
      select max(m.views) as views from metrics m
      where m.publication_id = i.publication_id and m.captured_at < v_from
        and m.captured_at >= date_trunc('day', l.captured_at at time zone 'utc') at time zone 'utc'
    ) b
  ),
  growth as materialized (
    select d.platform, d.day,
           greatest(d.views - coalesce(lag(d.views) over (partition by d.publication_id order by d.day),
                                       b.views, 0), 0) as gained
    from daily d left join base b on b.publication_id = d.publication_id
  )
  select gs::date, pl.platform, coalesce(sum(g.gained), 0)::bigint
  from (values ('youtube'), ('instagram'), ('facebook')) as pl(platform)
  cross join generate_series(p_from::timestamp, p_to::timestamp, interval '1 day') as gs
  left join growth g on g.platform = pl.platform and g.day = gs::date
  group by gs::date, pl.platform;
end;
$$;
revoke all on function public.views_gained(date, date) from public, anon, authenticated;
grant execute on function public.views_gained(date, date) to service_role;

-- Adds finished days to views_daily, oldest first, and returns how many. A day counts as finished ten
-- minutes after midnight UTC, so a write in flight at midnight is not missed.
create or replace function public.refresh_views_daily(p_max_days int default 14)
returns int
language plpgsql
volatile
set search_path = pg_catalog, public
as $$
declare
  v_from date := (select max(day) + 1 from views_daily);
  v_to date := ((now() - interval '10 minutes') at time zone 'utc')::date - 1;
begin
  if v_from is null then
    v_from := (select (min(captured_at) at time zone 'utc')::date from metrics);
  end if;
  v_to := least(v_to, v_from + greatest(p_max_days, 1) - 1);
  if v_from is null or v_to < v_from then
    return 0;
  end if;
  insert into views_daily (day, platform, views)
  select g.day, g.platform, g.views from views_gained(v_from, v_to) g
  on conflict (day, platform) do nothing;
  return v_to - v_from + 1;
end;
$$;
revoke all on function public.refresh_views_daily(int) from public, anon, authenticated;
grant execute on function public.refresh_views_daily(int) to service_role;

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
  -- First day that is not in views_daily yet: from here on the snapshots are counted live.
  v_live date := greatest(v_start, coalesce((select max(day) + 1 from views_daily), v_start));
  v_out jsonb;
begin
  with per_day as materialized (
    select d.day, d.platform, d.views from views_daily d where d.day >= v_start and d.day < v_live
    union all
    select g.day, g.platform, g.views from views_gained(v_live, v_today) g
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
revoke all on function public.ops_desk_stats(int) from public, anon, authenticated;
grant execute on function public.ops_desk_stats(int) to anon, service_role;

-- Every day so far.
select public.refresh_views_daily(100000) as days_added;

-- Safety check on the real data: too slow for the 3 s limit means an error here, and nothing above is kept.
do $$
declare v_start timestamptz := clock_timestamp(); v_took interval;
begin
  perform public.ops_desk_stats(181);
  v_took := clock_timestamp() - v_start;
  if v_took > interval '2 seconds' then
    raise exception 'ops_desk_stats took %, too slow. Nothing was changed.', v_took;
  end if;
end $$;

commit;

notify pgrst, 'reload schema';
