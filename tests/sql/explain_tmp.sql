load 'auto_explain'; set auto_explain.log_min_duration=0; set auto_explain.log_analyze=on; set auto_explain.log_nested_statements=on; set auto_explain.log_timing=off; set client_min_messages=log;
\timing on
set statement_timeout='20s';
\echo PLAN_TODAY
select count(*) from views_gained((now() at time zone 'utc')::date, (now() at time zone 'utc')::date);
\echo PLAN_TWO
select count(*) from views_gained((now() at time zone 'utc')::date-1, (now() at time zone 'utc')::date);
