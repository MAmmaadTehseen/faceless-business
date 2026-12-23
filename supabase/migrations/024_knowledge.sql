-- 024: knowledge search for Jarvis and Claude clients (RAG over the project's own notes).
-- knowledge_chunks holds pieces of AGENTS.md, docs/*.md, persona and channel notes, the weekly strategist
-- reports, retention lessons and one line per daily Short. Each piece has a 384-number embedding from the free
-- local model bge-small-en-v1.5 (written by mcp/src/index-knowledge.ts in knowledge.yml) and a full-text index.
-- search_knowledge() mixes both rankings (reciprocal rank fusion), so exact names and loose questions both work.
-- Service role only: no anon/authenticated access. Safe to re-run.
create schema if not exists extensions;
create extension if not exists vector with schema extensions;

create table if not exists public.knowledge_chunks (
  id text primary key,                       -- <source>#<content hash>, so an unchanged piece keeps its row
  source text not null,                      -- AGENTS.md, docs/growth-log.md, setting:strategy_pets, post:<content id>
  kind text not null check (kind in ('doc', 'strategy', 'lesson', 'post')),
  heading text not null default '',
  body text not null,
  embedding extensions.vector(384) not null,
  fts tsvector generated always as (to_tsvector('english', heading || ' ' || body)) stored,
  updated_at timestamptz not null default now()
);
create index if not exists knowledge_chunks_fts on public.knowledge_chunks using gin (fts);
create index if not exists knowledge_chunks_source on public.knowledge_chunks (source);

alter table public.knowledge_chunks enable row level security;
revoke all on public.knowledge_chunks from public, anon, authenticated;
grant select, insert, update, delete on public.knowledge_chunks to service_role;

-- A few thousand rows: an exact scan is a few milliseconds, so no approximate vector index.
create or replace function public.search_knowledge(
  q_embedding extensions.vector(384), q_text text, match_count int default 8, kinds text[] default null)
returns table (id text, source text, kind text, heading text, body text, score double precision)
language sql stable
set search_path = public, extensions, pg_catalog
as $$
  with pool as (
    select k.* from public.knowledge_chunks k where kinds is null or k.kind = any (kinds)
  ), v as (
    select p.id, row_number() over (order by p.embedding <=> q_embedding) as r from pool p
    order by p.embedding <=> q_embedding limit 40
  ), q as (
    -- any word may match (OR); ts_rank_cd ranks pieces that match more words higher
    select replace(plainto_tsquery('english', coalesce(q_text, ''))::text, '&', '|')::tsquery as tq
  ), t as (
    select p.id, row_number() over (order by ts_rank_cd(p.fts, q.tq) desc) as r
    from pool p, q where p.fts @@ q.tq
    order by ts_rank_cd(p.fts, q.tq) desc limit 40
  ), f as (
    select u.id, sum(1.0 / (60 + u.r)) as s from (select * from v union all select * from t) u group by u.id
  )
  select k.id, k.source, k.kind, k.heading, k.body, f.s::double precision
  from f join public.knowledge_chunks k on k.id = f.id
  order by f.s desc, k.id
  limit least(greatest(coalesce(match_count, 8), 1), 20)
$$;
revoke all on function public.search_knowledge(extensions.vector, text, int, text[]) from public, anon, authenticated;
grant execute on function public.search_knowledge(extensions.vector, text, int, text[]) to service_role;
