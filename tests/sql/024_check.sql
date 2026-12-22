-- Migration 024 on a throwaway pgvector Postgres: the hybrid search finds a piece by meaning alone, by keyword
-- alone, filters by kind, caps the count, and anon has no access.
\set ON_ERROR_STOP on
create or replace function pg_temp.v(x float4) returns extensions.vector language sql as
  $$ select ('[' || x || ',' || array_to_string(array_fill(0::float4, array[383]), ',') || ']')::extensions.vector $$;
create or replace function pg_temp.w(x float4) returns extensions.vector language sql as
  $$ select ('[0,' || x || ',' || array_to_string(array_fill(0::float4, array[382]), ',') || ']')::extensions.vector $$;
insert into knowledge_chunks (id, source, kind, heading, body, embedding) values
  ('a#1', 'AGENTS.md', 'doc', 'AGENTS.md > Hard rules', 'Titles: the banned title regex blocks income claims.', pg_temp.v(1)),
  ('b#1', 'docs/growth-log.md', 'doc', 'growth log', 'Bengali Shorts drew few views so German replaced them.', pg_temp.w(1)),
  ('p#1', 'post:pets-lab-1', 'post', 'Post history', 'Cat steals pizza.', pg_temp.w(1));
do $$
declare r record;
begin
  -- meaning only (no keyword overlap): nearest vector first
  select * into r from search_knowledge(pg_temp.w(1), 'zzzz', 1, array['doc']);
  if r.id <> 'b#1' then raise exception 'vector ranking: got %', r.id; end if;
  -- keyword only beats a closer vector when both lists agree
  select * into r from search_knowledge(pg_temp.v(1), 'banned title', 1);
  if r.id <> 'a#1' then raise exception 'hybrid ranking: got %', r.id; end if;
  if (select count(*) from search_knowledge(pg_temp.v(1), 'x', 99)) <> 3 then raise exception 'count cap/all rows'; end if;
  if (select count(*) from search_knowledge(pg_temp.v(1), 'x', 8, array['post'])) <> 1 then raise exception 'kind filter'; end if;
  if has_table_privilege('anon', 'knowledge_chunks', 'select') then raise exception 'anon can read'; end if;
  if has_function_privilege('anon', 'search_knowledge(extensions.vector, text, int, text[])', 'execute') then raise exception 'anon can search'; end if;
  raise notice '024 checks passed';
end $$;
