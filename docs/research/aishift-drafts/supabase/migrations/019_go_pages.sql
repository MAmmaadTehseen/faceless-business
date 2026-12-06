-- DRAFT (not applied). AI Shift Daily: hub landing pages /go/<slug> and the one-DM-per-comment ledger.
-- Apply on main after review, then run scripts/check_rls.py (AGENTS.md "RLS regression check").

create table if not exists public.go_pages (
 slug text primary key check (slug ~ '^[a-z0-9]+(-[a-z0-9]+){1,7}$' and length(slug) <= 50),
 channel text not null,
 keyword text not null check (keyword ~ '^[A-Z]{3,10}$'),
 title text not null,
 summary jsonb not null default '[]'::jsonb,          -- 3 short plain sentences (the checked facts)
 how_to_try text, who text,
 official_links jsonb not null default '[]'::jsonb,   -- [{label, url}] company pages only (no affiliate links)
 sources jsonb not null default '[]'::jsonb,          -- [{url, quote, publisher}] the verbatim quotes the facts rest on
 source_date date, as_of date not null,
 not_affiliated text not null,
 content_id text,                                      -- content.id of the Short
 youtube_id text, ig_media_id text, fb_video_id text, -- filled by the publisher after upload
 correction text,                                      -- shown at the top when set; never delete a wrong page, correct it
 published boolean not null default false,            -- true once the Short is live (the DM never links to a dark page)
 created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create index if not exists go_pages_channel_idx on public.go_pages(channel, created_at desc);
create index if not exists go_pages_ig_idx on public.go_pages(ig_media_id);
create index if not exists go_pages_fb_idx on public.go_pages(fb_video_id);

-- One private reply per comment, ever (Meta allows exactly one; the primary key makes a retry impossible).
create table if not exists public.private_replies (
 platform text not null check (platform in ('instagram','facebook')),
 comment_id text not null,
 slug text not null references public.go_pages(slug),
 status text not null check (status in ('sending','sent','failed','skipped')),
 error text,
 created_at timestamptz not null default now(), sent_at timestamptz,
 primary key (platform, comment_id)
);
create index if not exists private_replies_created_idx on public.private_replies(created_at);

alter table public.go_pages enable row level security;
alter table public.private_replies enable row level security;
revoke all on public.go_pages, public.private_replies from anon, authenticated;
grant select, insert, update on public.go_pages, public.private_replies to service_role;
