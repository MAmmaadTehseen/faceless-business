-- Run after setup.sql, 019, 020 (renamed to ops_desk_stats_020) and 022 twice.
\timing on
-- The worst join plan Postgres can pick must still be fast: production picked it on 2026-12-15.
set statement_timeout = '3s'; set enable_hashjoin = off; set enable_mergejoin = off; set enable_material = off;
select count(*) from views_gained((now() at time zone 'utc')::date, (now() at time zone 'utc')::date);
select length(ops_desk_stats(181)::text) as worst_plan;
reset enable_hashjoin; reset enable_mergejoin; reset enable_material;
set statement_timeout = 0;
do $$
declare
  v_old jsonb := ops_desk_stats_020(181);
  v_days int; v_closed int := (select count(*) from views_daily); v_n int;
begin
  assert (select sum(x::bigint) from jsonb_array_elements_text(v_old #> '{views,youtube}') x) > 0, 'seed has no views';
  assert v_closed > 100, 'the migration did not fill views_daily';
  assert ops_desk_stats(181) = v_old, 'filled table: answer differs from 020';
  assert refresh_views_daily() = 0, 'nothing left to add';

  delete from views_daily where day >= current_date - 6;      -- the refresh was off for days
  assert ops_desk_stats(181) = v_old, 'stale table: answer differs from 020';
  assert refresh_views_daily(2) = 2, 'p_max_days is the limit';
  assert ops_desk_stats(181) = v_old, 'partly refreshed table: answer differs from 020';
  perform refresh_views_daily();
  assert (select count(*) from views_daily) = v_closed, 'refresh did not close every finished day';
  assert ops_desk_stats(181) = v_old, 'refreshed table: answer differs from 020';

  foreach v_n in array array[1, 7, 28, 91] loop               -- short ranges are the tail of the long one
    assert ops_desk_stats(v_n) #> '{views,youtube}' =
      (select jsonb_agg(e order by o) from jsonb_array_elements(v_old #> '{views,youtube}') with ordinality t(e, o)
       where o > 362 - 2 * v_n), 'range of ' || v_n || ' days differs';
  end loop;

  truncate views_daily;                                       -- never filled at all
  assert ops_desk_stats(181) = v_old, 'empty table: answer differs from 020';
  perform refresh_views_daily(100000);
  assert ops_desk_stats(181) = v_old;
end $$;

-- Only the one function is open to the public key.
do $$ begin
  assert has_function_privilege('anon', 'ops_desk_stats(int)', 'execute');
  assert not has_function_privilege('anon', 'refresh_views_daily(int)', 'execute');
  assert not has_function_privilege('anon', 'views_gained(date,date)', 'execute');
  assert not has_table_privilege('anon', 'views_daily', 'select');
  assert not has_table_privilege('authenticated', 'views_daily', 'select');
  assert (select relrowsecurity from pg_class where relname = 'views_daily');
end $$;
set role service_role; select refresh_views_daily(); reset role;

\echo 'before (020):'
select length(ops_desk_stats_020(181)::text); select length(ops_desk_stats_020(181)::text);
\echo 'after (022), as anon with its 3 s limit:'
set role anon; set statement_timeout = '3s';
select length(ops_desk_stats(181)::text); select length(ops_desk_stats(181)::text);
