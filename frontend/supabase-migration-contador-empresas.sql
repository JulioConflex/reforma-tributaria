-- ============================================================================
--  MIGRAÇÃO: empresas e plano de contas do módulo Contador
--  Execute UMA VEZ no Supabase: painel → SQL Editor → New query → cole tudo → Run.
--  Depende das tabelas profiles e profile_permissions (supabase-setup.sql).
--  Pode ser executado de novo sem efeito colateral (tudo é "if not exists" ou
--  "create or replace").
-- ============================================================================

-- 1) Quem pode usar os dados do módulo: master, ou o perfil que tem o módulo
--    "contador" liberado em Administração → Permissões (a mesma regra que
--    mostra a aba Contador no site).
create or replace function public.pode_contador()
returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select exists (
    select 1
    from public.profiles p
    where p.id = auth.uid()
      and (
        p.papel = 'master'
        or exists (
          select 1
          from public.profile_permissions pp
          where pp.papel = p.papel
            and pp.modulo = 'contador'
            and pp.permitido
        )
      )
  );
$$;

revoke all on function public.pode_contador() from public;
grant execute on function public.pode_contador() to authenticated;

-- 2) Empresas atendidas. O codigo_matriz_filial é o número da empresa (matriz
--    ou filial) no sistema Domínio e sai, igual, na última coluna do arquivo
--    de lançamentos ("Código Matriz/Filial"). O cnpj é guardado sem pontuação;
--    aceita o CNPJ alfanumérico (letras e números nas 12 primeiras posições e
--    dois dígitos verificadores numéricos), que existe desde julho de 2026.
create table if not exists public.contador_empresas (
  id                    uuid primary key default gen_random_uuid(),
  nome                  text not null check (char_length(btrim(nome)) between 1 and 200),
  cnpj                  text check (cnpj is null or cnpj ~ '^[0-9A-Z]{12}[0-9]{2}$'),
  codigo_matriz_filial  text check (codigo_matriz_filial is null or codigo_matriz_filial ~ '^[0-9]{1,10}$'),
  criado_em             timestamptz not null default now(),
  criado_por            uuid references auth.users default auth.uid(),
  atualizado_em         timestamptz not null default now(),
  atualizado_por        uuid references auth.users default auth.uid()
);

-- Um CNPJ não pode ser cadastrado duas vezes (empresas sem CNPJ ficam de fora).
create unique index if not exists contador_empresas_cnpj_uk
  on public.contador_empresas (cnpj)
  where cnpj is not null;

-- 3) Plano de contas de cada empresa: uma linha por conta padrão do módulo.
--    reduzido = código reduzido da conta na Domínio (é o que vai no arquivo);
--    codigo   = classificação completa no plano da empresa (opcional);
--    nome     = nome da conta no plano da empresa (opcional).
create table if not exists public.contador_plano_contas (
  empresa_id      uuid not null references public.contador_empresas (id) on delete cascade,
  conta_chave     text not null check (conta_chave ~ '^[a-z0-9_]{1,60}$'),
  reduzido        text not null default '' check (reduzido ~ '^[0-9]{0,10}$'),
  codigo          text not null default '' check (char_length(codigo) <= 60),
  nome            text not null default '' check (char_length(nome) <= 200),
  atualizado_em   timestamptz not null default now(),
  atualizado_por  uuid references auth.users default auth.uid(),
  primary key (empresa_id, conta_chave)
);

-- 4) Carimba quem alterou e quando (inclusive nas atualizações por "upsert").
create or replace function public.contador_marca_alteracao()
returns trigger
language plpgsql
as $$
begin
  new.atualizado_em := now();
  new.atualizado_por := auth.uid();
  return new;
end;
$$;

drop trigger if exists contador_empresas_alteracao on public.contador_empresas;
create trigger contador_empresas_alteracao
  before insert or update on public.contador_empresas
  for each row execute function public.contador_marca_alteracao();

drop trigger if exists contador_plano_alteracao on public.contador_plano_contas;
create trigger contador_plano_alteracao
  before insert or update on public.contador_plano_contas
  for each row execute function public.contador_marca_alteracao();

-- 5) Segurança por linha: só quem passa em pode_contador() lê e grava.
alter table public.contador_empresas    enable row level security;
alter table public.contador_plano_contas enable row level security;

drop policy if exists "contador_empresas_acesso" on public.contador_empresas;
create policy "contador_empresas_acesso" on public.contador_empresas
  for all to authenticated
  using (public.pode_contador())
  with check (public.pode_contador());

drop policy if exists "contador_plano_acesso" on public.contador_plano_contas;
create policy "contador_plano_acesso" on public.contador_plano_contas
  for all to authenticated
  using (public.pode_contador())
  with check (public.pode_contador());

grant select, insert, update, delete on public.contador_empresas     to authenticated;
grant select, insert, update, delete on public.contador_plano_contas to authenticated;

-- 6) Avisa a API do Supabase que há tabelas novas.
notify pgrst, 'reload schema';
