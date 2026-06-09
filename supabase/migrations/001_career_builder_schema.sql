create table if not exists public.profiles (
  user_id uuid primary key references auth.users(id) on delete cascade,
  profile_json jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);

create table if not exists public.discovery_runs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  status text not null check (status in ('in_progress', 'ready_to_complete', 'completed')),
  current_step integer not null default 0,
  profile_json jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.answers (
  id uuid primary key default gen_random_uuid(),
  run_id uuid not null references public.discovery_runs(id) on delete cascade,
  question_id text not null,
  value_json jsonb not null,
  effect_json jsonb not null,
  created_at timestamptz not null default now()
);

create table if not exists public.career_results (
  id uuid primary key default gen_random_uuid(),
  run_id uuid not null references public.discovery_runs(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  result_json jsonb not null,
  score_snapshot_json jsonb not null,
  created_at timestamptz not null default now()
);

create table if not exists public.career_roles (
  id text primary key,
  title text not null,
  family text not null,
  summary text not null,
  skills jsonb not null default '[]'::jsonb,
  market_json jsonb not null default '{}'::jsonb
);

create table if not exists public.job_positions (
  id uuid primary key default gen_random_uuid(),
  role_id text not null references public.career_roles(id) on delete cascade,
  title text not null,
  level text not null,
  skills jsonb not null default '[]'::jsonb,
  portfolio_evidence jsonb not null default '[]'::jsonb
);

create table if not exists public.market_snapshots (
  id uuid primary key default gen_random_uuid(),
  role_id text not null references public.career_roles(id) on delete cascade,
  region text not null,
  demand_label text not null,
  confidence text not null,
  source_name text not null,
  source_url text not null,
  source_updated text,
  created_at timestamptz not null default now()
);

alter table public.profiles enable row level security;
alter table public.discovery_runs enable row level security;
alter table public.answers enable row level security;
alter table public.career_results enable row level security;

create policy "Users read own profile" on public.profiles for select using (auth.uid() = user_id);
create policy "Users update own profile" on public.profiles for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "Users read own runs" on public.discovery_runs for select using (auth.uid() = user_id);
create policy "Users manage own runs" on public.discovery_runs for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "Users read answers for own runs" on public.answers for select using (
  exists (select 1 from public.discovery_runs r where r.id = run_id and r.user_id = auth.uid())
);
create policy "Users manage answers for own runs" on public.answers for all using (
  exists (select 1 from public.discovery_runs r where r.id = run_id and r.user_id = auth.uid())
) with check (
  exists (select 1 from public.discovery_runs r where r.id = run_id and r.user_id = auth.uid())
);
create policy "Users read own results" on public.career_results for select using (auth.uid() = user_id);
create policy "Users manage own results" on public.career_results for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
