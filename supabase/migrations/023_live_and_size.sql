-- 023: live dashboard updates (Supabase Realtime) and a database-size check.
-- Safe to run more than once. Run as postgres in the SQL editor, then scripts/check_rls.py.

-- 1. Stream row changes of these tables over Realtime. Only the dashboard server listens,
--    with the service key; RLS still blocks anon/authenticated reads, so nothing leaks.
do $$
declare t text;
begin
  if not exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
    create publication supabase_realtime;
  end if;
  foreach t in array array['publications', 'content', 'runs'] loop
    if not exists (
      select 1 from pg_publication_tables
      where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = t
    ) then
      execute format('alter publication supabase_realtime add table public.%I', t);
    end if;
  end loop;
end $$;

-- 2. Database size in bytes, for the health check (free plan limit is 500 MB).
create or replace function public.db_size_bytes()
returns bigint
language sql
stable
security definer
set search_path = pg_catalog
as $$ select pg_database_size(current_database()) $$;

revoke all on function public.db_size_bytes() from public, anon, authenticated;
grant execute on function public.db_size_bytes() to service_role;
