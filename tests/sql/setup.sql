-- Minimal copy of the tables ops_desk_stats reads, with made-up snapshots shaped like production.
-- :stale_days = how many finished days the planner statistics have not seen, besides today.
do $$ begin
  create role anon nologin; create role authenticated nologin; create role service_role nologin bypassrls;
exception when duplicate_object then null; end $$;
create table publications (id bigserial primary key, platform text not null);
create table metrics (id bigserial primary key, publication_id bigint references publications(id),
  captured_at timestamptz default now(), views bigint default 0);
create table settings (key text primary key, value jsonb);
grant usage on schema public to service_role;
grant select on publications, metrics, settings to service_role;
revoke all on schema public from public;
create index metrics_pub_captured_idx on metrics(publication_id, captured_at desc, id desc);
insert into settings values ('monetization_stats',
  '{"channels": {"a": {"youtube": {"subscribers": 10, "subscribers_net_28d": 2, "at": "2026-12-15"}}}}');
select setseed(0.42);
insert into publications (platform)
  select (array['youtube','youtube','youtube','instagram','facebook','tiktok'])[1 + i % 6] from generate_series(1, 1900) i;
-- A count every 6 hours from each post's first day for 50 days, with skipped reads and dips.
insert into metrics (publication_id, captured_at, views)
  select p.id, t, greatest(0, 40 * extract(epoch from t - s.first) / 86400 + (random() * 60 - 30))::bigint
  from publications p
  cross join lateral (select now() - make_interval(hours => (p.id * 37 % 1200)::int) as first) s
  cross join lateral generate_series(s.first, now(), interval '6 hours') t
  where random() < 0.8 and p.id % 50 <> 0;
-- Posts that went quiet for days, then came back.
delete from metrics where publication_id % 11 = 0 and captured_at between now() - interval '12 days' and now() - interval '5 days';
-- Recent posts read every 5 minutes for the last 3 days.
insert into metrics (publication_id, captured_at, views)
  select p.id, t, (500 + extract(epoch from t - (now() - interval '3 days')) / 60)::bigint
  from publications p cross join generate_series(now() - interval '3 days', now(), interval '5 minutes') t
  where p.id % 50 = 0;
-- Production's planner statistics lag behind by days: that made counting only today time out on 2026-12-15.
create temp table today_rows as select * from metrics where captured_at >= (date_trunc('day', now() at time zone 'utc') - make_interval(days => :stale_days)) at time zone 'utc';
delete from metrics where id in (select id from today_rows);
alter table metrics set (autovacuum_enabled = false);
vacuum analyze;
insert into metrics select * from today_rows;
-- Enough posts with a count today, whatever time the test runs.
insert into metrics (publication_id, captured_at, views)
  select p.id, greatest(now() - interval '1 minute' * g, date_trunc('day', now() at time zone 'utc') at time zone 'utc'), 3000 + p.id
  from publications p cross join generate_series(1, 3) g where p.id % 2 = 0;
select count(*) as metrics_rows from metrics;
