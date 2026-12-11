-- Run this script once in Supabase Dashboard -> SQL Editor
-- Creates tables for multi-turn chat sessions, messages, and execution run logs.

create extension if not exists pgcrypto;

create table if not exists public.chat_sessions (
    id uuid primary key default gen_random_uuid(),
    title text not null default 'New Chat',
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.chat_messages (
    id uuid primary key default gen_random_uuid(),
    session_id uuid not null references public.chat_sessions(id) on delete cascade,
    role text not null check (role in ('user', 'assistant')),
    content text not null,
    created_at timestamptz not null default now()
);

create index if not exists idx_chat_messages_session_created
    on public.chat_messages (session_id, created_at);

create table if not exists public.chat_runs (
    id uuid primary key default gen_random_uuid(),
    session_id uuid references public.chat_sessions(id) on delete set null,
    question text not null,
    answer text,
    status text not null check (status in ('success', 'error')),
    latency_seconds double precision,
    error text,
    created_at timestamptz not null default now()
);

create index if not exists idx_chat_runs_created
    on public.chat_runs (created_at desc);

-- Keep tables private from public anon browser calls; FastAPI uses SUPABASE_SERVICE_ROLE_KEY.
alter table public.chat_sessions enable row level security;
alter table public.chat_messages enable row level security;
alter table public.chat_runs enable row level security;
