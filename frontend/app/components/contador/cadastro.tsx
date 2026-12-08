"use client";

/*
 * Empresas do módulo Contador e o plano de contas de cada uma, guardados no Supabase
 * (tabelas contador_empresas e contador_plano_contas, criadas por
 * supabase-migration-contador-empresas.sql). O acesso é protegido por RLS: só quem tem o
 * módulo Contador liberado lê e grava.
 *
 * O provider mantém a empresa ativa (lembrada neste navegador), o plano dessa empresa e grava
 * as alterações do plano em segundo plano, em lotes (debounce).
 *
 * Atenção ao nome do arquivo: no Windows "cadastro.tsx" e "Cadastro.tsx" seriam o mesmo arquivo.
 * A tela de empresas é Empresas.tsx, por isso este módulo não se chama empresas.tsx.
 */

import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { createClient } from "@/lib/supabase/client";
import { limparCnpj, somenteDigitos } from "./formatos";

/* ── Tipos ──────────────────────────────────────────────────────── */
export interface ContaMapeada {
  reduzido: string;   // código reduzido na Domínio (vai no arquivo)
  codigo: string;     // classificação completa no plano da empresa (opcional)
  nome: string;       // nome da conta no plano da empresa (opcional)
}
export type MapaContas = Record<string, ContaMapeada>;

export interface Empresa {
  id: string;
  nome: string;
  cnpj: string;                 // sem pontuação, ou vazio
  codigo_matriz_filial: string; // só dígitos, ou vazio
}
export type DadosEmpresa = Omit<Empresa, "id">;

export type TipoErro = "sem_tabelas" | "permissao" | "duplicado" | "outro";
export class ErroRepo extends Error {
  tipo: TipoErro;
  constructor(tipo: TipoErro, mensagem: string) {
    super(mensagem);
    this.name = "ErroRepo";
    this.tipo = tipo;
  }
}

/* Acesso aos dados. O padrão é o Supabase; a interface permite trocar por outro (testes). */
export interface RepoEmpresas {
  listar(): Promise<Empresa[]>;
  criar(d: DadosEmpresa): Promise<Empresa>;
  atualizar(id: string, d: DadosEmpresa): Promise<Empresa>;
  excluir(id: string): Promise<void>;
  carregarPlano(empresaId: string): Promise<MapaContas>;
  /* null apaga a conta do plano da empresa. */
  gravarPlano(empresaId: string, alteracoes: Record<string, ContaMapeada | null>): Promise<void>;
}

/* ── Supabase ───────────────────────────────────────────────────── */
interface ErroPg { code?: string; message?: string }

function traduzir(e: ErroPg): ErroRepo {
  const code = e.code ?? "";
  const msg = e.message ?? "";
  if (code === "PGRST205" || code === "42P01" || /could not find the table|schema cache|relation .* does not exist/i.test(msg)) {
    return new ErroRepo("sem_tabelas", "As tabelas do cadastro de empresas ainda não existem no banco de dados.");
  }
  if (code === "42501" || /row-level security|permission denied/i.test(msg)) {
    return new ErroRepo("permissao", "O seu perfil não tem permissão para usar o cadastro de empresas do módulo Contador.");
  }
  if (code === "23505") return new ErroRepo("duplicado", "Já existe uma empresa cadastrada com este CNPJ.");
  return new ErroRepo("outro", msg || "Não foi possível acessar o banco de dados.");
}

const COLUNAS = "id,nome,cnpj,codigo_matriz_filial";
interface LinhaEmpresa { id: string; nome: string; cnpj: string | null; codigo_matriz_filial: string | null }
const deLinha = (r: LinhaEmpresa): Empresa => ({
  id: r.id, nome: r.nome, cnpj: r.cnpj ?? "", codigo_matriz_filial: r.codigo_matriz_filial ?? "",
});
const paraLinha = (d: DadosEmpresa) => ({
  nome: d.nome.trim(),
  cnpj: limparCnpj(d.cnpj) || null,
  codigo_matriz_filial: somenteDigitos(d.codigo_matriz_filial) || null,
});

export const repoSupabase: RepoEmpresas = {
  async listar() {
    const { data, error } = await createClient().from("contador_empresas").select(COLUNAS).order("nome");
    if (error) throw traduzir(error);
    return ((data ?? []) as LinhaEmpresa[]).map(deLinha);
  },
  async criar(d) {
    const { data, error } = await createClient().from("contador_empresas").insert(paraLinha(d)).select(COLUNAS).single();
    if (error) throw traduzir(error);
    return deLinha(data as LinhaEmpresa);
  },
  async atualizar(id, d) {
    const { data, error } = await createClient().from("contador_empresas").update(paraLinha(d)).eq("id", id).select(COLUNAS).single();
    if (error) throw traduzir(error);
    return deLinha(data as LinhaEmpresa);
  },
  async excluir(id) {
    const { error } = await createClient().from("contador_empresas").delete().eq("id", id);
    if (error) throw traduzir(error);
  },
  async carregarPlano(empresaId) {
    const { data, error } = await createClient()
      .from("contador_plano_contas").select("conta_chave,reduzido,codigo,nome").eq("empresa_id", empresaId);
    if (error) throw traduzir(error);
    const mapa: MapaContas = {};
    for (const r of (data ?? []) as { conta_chave: string; reduzido: string; codigo: string; nome: string }[]) {
      mapa[r.conta_chave] = { reduzido: r.reduzido ?? "", codigo: r.codigo ?? "", nome: r.nome ?? "" };
    }
    return mapa;
  },
  async gravarPlano(empresaId, alteracoes) {
    const sb = createClient();
    const upserts: { empresa_id: string; conta_chave: string; reduzido: string; codigo: string; nome: string }[] = [];
    const apagar: string[] = [];
    for (const [chave, v] of Object.entries(alteracoes)) {
      if (v === null) apagar.push(chave);
      else upserts.push({ empresa_id: empresaId, conta_chave: chave, reduzido: somenteDigitos(v.reduzido), codigo: v.codigo, nome: v.nome });
    }
    if (upserts.length) {
      const { error } = await sb.from("contador_plano_contas").upsert(upserts, { onConflict: "empresa_id,conta_chave" });
      if (error) throw traduzir(error);
    }
    if (apagar.length) {
      const { error } = await sb.from("contador_plano_contas").delete().eq("empresa_id", empresaId).in("conta_chave", apagar);
      if (error) throw traduzir(error);
    }
  },
};

/* ── Contexto ───────────────────────────────────────────────────── */
export type EstadoEmpresas = "carregando" | "ok" | "erro" | "sem_tabelas";
export type EstadoGravacao = "ocioso" | "salvando" | "salvo" | "erro";
export type DestinoNavegacao = "empresas" | "plano";

export interface EmpresasCtx {
  estado: EstadoEmpresas;
  erro: string | null;
  empresas: Empresa[];
  empresa: Empresa | null;              // a empresa ativa
  selecionar: (id: string | null) => void;
  navegar: (destino: DestinoNavegacao) => void;   // abre a seção do módulo (quem monta o provider decide como)
  criar: (d: DadosEmpresa) => Promise<Empresa>;
  atualizar: (id: string, d: DadosEmpresa) => Promise<void>;
  excluir: (id: string) => Promise<void>;
  tentarDeNovo: () => void;
  /* Plano de contas da empresa ativa */
  mapa: MapaContas;
  planoCarregando: boolean;
  planoErro: string | null;
  definir: (chave: string, campo: keyof ContaMapeada, valor: string) => void;
  substituir: (novo: MapaContas) => void;
  limpar: () => void;
  gravacao: EstadoGravacao;
  erroGravacao: string | null;
  salvarAgora: () => void;
}

const SEM_MAPA: MapaContas = {};
const SEM_PROVIDER: EmpresasCtx = {
  estado: "ok", erro: null, empresas: [], empresa: null,
  selecionar: () => {}, navegar: () => {}, criar: async () => { throw new Error("Sem provider de empresas."); },
  atualizar: async () => {}, excluir: async () => {}, tentarDeNovo: () => {},
  mapa: SEM_MAPA, planoCarregando: false, planoErro: null,
  definir: () => {}, substituir: () => {}, limpar: () => {},
  gravacao: "ocioso", erroGravacao: null, salvarAgora: () => {},
};
const Ctx = createContext<EmpresasCtx>(SEM_PROVIDER);

export const useEmpresas = () => useContext(Ctx);
/* Nome antigo, usado pelas tabelas de lançamentos e pela tela do plano. */
export const usePlano = useEmpresas;

const CHAVE_ATIVA = "contador_empresa_ativa_v1";
const VAZIA: ContaMapeada = { reduzido: "", codigo: "", nome: "" };
const contaVazia = (c: ContaMapeada) => !c.reduzido && !c.codigo && !c.nome;
const porNome = (a: Empresa, b: Empresa) => a.nome.localeCompare(b.nome, "pt-BR", { sensitivity: "base" });
const textoErro = (e: unknown, padrao: string) => (e instanceof Error && e.message ? e.message : padrao);

export function EmpresasProvider({
  children, repo = repoSupabase, aoNavegar,
}: { children: ReactNode; repo?: RepoEmpresas; aoNavegar?: (destino: DestinoNavegacao) => void }) {
  const [estado, setEstado] = useState<EstadoEmpresas>("carregando");
  const [erro, setErro] = useState<string | null>(null);
  const [empresas, setEmpresas] = useState<Empresa[]>([]);
  const [ativaId, setAtivaId] = useState<string | null>(null);
  const [planos, setPlanos] = useState<Record<string, MapaContas>>({});
  const [planoErro, setPlanoErro] = useState<string | null>(null);
  const [gravacao, setGravacao] = useState<EstadoGravacao>("ocioso");
  const [erroGravacao, setErroGravacao] = useState<string | null>(null);
  const [tentativa, setTentativa] = useState(0);

  const planosRef = useRef(planos);
  const carregados = useRef<Set<string>>(new Set());
  const pendentes = useRef<Record<string, Set<string>>>({});
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const fila = useRef<Promise<void>>(Promise.resolve());

  useEffect(() => { planosRef.current = planos; }, [planos]);

  /* 1) Lista as empresas e retoma a última escolhida neste navegador. */
  useEffect(() => {
    let vivo = true;
    repo.listar()
      .then((lista) => {
        if (!vivo) return;
        let salva: string | null = null;
        try { salva = localStorage.getItem(CHAVE_ATIVA); } catch { /* sem armazenamento */ }
        setEmpresas([...lista].sort(porNome));
        setAtivaId(salva && lista.some((e) => e.id === salva) ? salva : lista.length === 1 ? lista[0].id : null);
        setEstado("ok");
      })
      .catch((e: unknown) => {
        if (!vivo) return;
        setEstado(e instanceof ErroRepo && e.tipo === "sem_tabelas" ? "sem_tabelas" : "erro");
        setErro(textoErro(e, "Não foi possível carregar as empresas."));
      });
    return () => { vivo = false; };
  }, [repo, tentativa]);

  /* 2) Carrega o plano da empresa ativa, uma vez por empresa. */
  useEffect(() => {
    if (!ativaId || carregados.current.has(ativaId)) return;
    const id = ativaId;
    carregados.current.add(id);
    repo.carregarPlano(id)
      .then((m) => {
        setPlanos((p) => ({ ...p, [id]: m }));
        setPlanoErro(null);
      })
      .catch((e: unknown) => {
        carregados.current.delete(id);
        setPlanoErro(textoErro(e, "Não foi possível carregar o plano de contas da empresa."));
      });
  }, [ativaId, repo, tentativa]);

  /* 3) Grava as alterações do plano, em lotes e em fila (uma gravação de cada vez). */
  const gravarPendentes = useCallback(() => {
    fila.current = fila.current.then(async () => {
      const lote = pendentes.current;
      pendentes.current = {};
      const ids = Object.keys(lote);
      if (!ids.length) return;
      setGravacao("salvando");
      try {
        for (const id of ids) {
          const plano = planosRef.current[id] ?? {};
          const alteracoes: Record<string, ContaMapeada | null> = {};
          lote[id].forEach((chave) => { alteracoes[chave] = plano[chave] ?? null; });
          await repo.gravarPlano(id, alteracoes);
        }
        setErroGravacao(null);
        setGravacao("salvo");
        setTimeout(() => setGravacao((g) => (g === "salvo" ? "ocioso" : g)), 2500);
      } catch (e) {
        for (const id of ids) {
          const volta = pendentes.current[id] ?? (pendentes.current[id] = new Set());
          lote[id].forEach((k) => volta.add(k));
        }
        setErroGravacao(textoErro(e, "Não foi possível salvar o plano de contas."));
        setGravacao("erro");
      }
    });
  }, [repo]);

  const agendar = useCallback(() => {
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      timer.current = null;
      gravarPendentes();
    }, 700);
  }, [gravarPendentes]);

  /* Ao sair da tela, grava o que ainda estiver na fila. */
  useEffect(() => () => {
    if (timer.current) { clearTimeout(timer.current); timer.current = null; }
    gravarPendentes();
  }, [gravarPendentes]);

  const marcar = useCallback((id: string, chaves: Iterable<string>) => {
    const conj = pendentes.current[id] ?? (pendentes.current[id] = new Set());
    for (const k of chaves) conj.add(k);
    agendar();
  }, [agendar]);

  const selecionar = useCallback((id: string | null) => {
    setAtivaId(id);
    setPlanoErro(null);
    try {
      if (id) localStorage.setItem(CHAVE_ATIVA, id);
      else localStorage.removeItem(CHAVE_ATIVA);
    } catch { /* sem armazenamento */ }
  }, []);

  const definir = useCallback((chave: string, campo: keyof ContaMapeada, valor: string) => {
    if (!ativaId) return;
    const id = ativaId;
    setPlanos((p) => {
      const atual = p[id] ?? {};
      const conta = { ...(atual[chave] ?? VAZIA), [campo]: valor };
      const novo = { ...atual };
      if (contaVazia(conta)) delete novo[chave];
      else novo[chave] = conta;
      return { ...p, [id]: novo };
    });
    marcar(id, [chave]);
  }, [ativaId, marcar]);

  const substituir = useCallback((novo: MapaContas) => {
    if (!ativaId) return;
    const id = ativaId;
    const limpo: MapaContas = {};
    for (const [k, v] of Object.entries(novo)) if (!contaVazia(v)) limpo[k] = v;
    const antigo = planosRef.current[id] ?? {};
    setPlanos((p) => ({ ...p, [id]: limpo }));
    marcar(id, [...Object.keys(antigo), ...Object.keys(limpo)]);
  }, [ativaId, marcar]);

  const limpar = useCallback(() => substituir({}), [substituir]);

  const criar = useCallback(async (d: DadosEmpresa) => {
    const nova = await repo.criar(d);
    setEmpresas((l) => [...l, nova].sort(porNome));
    carregados.current.add(nova.id);
    setPlanos((p) => ({ ...p, [nova.id]: {} }));
    selecionar(nova.id);
    return nova;
  }, [repo, selecionar]);

  const atualizar = useCallback(async (id: string, d: DadosEmpresa) => {
    const e = await repo.atualizar(id, d);
    setEmpresas((l) => l.map((x) => (x.id === id ? e : x)).sort(porNome));
  }, [repo]);

  const excluir = useCallback(async (id: string) => {
    await repo.excluir(id);
    setEmpresas((l) => l.filter((x) => x.id !== id));
    setPlanos((p) => { const c = { ...p }; delete c[id]; return c; });
    carregados.current.delete(id);
    delete pendentes.current[id];
    if (ativaId === id) selecionar(null);
  }, [repo, ativaId, selecionar]);

  const tentarDeNovo = useCallback(() => {
    setEstado("carregando");
    setErro(null);
    setPlanoErro(null);
    setTentativa((t) => t + 1);
  }, []);

  const empresa = empresas.find((e) => e.id === ativaId) ?? null;
  const planoAtivo = ativaId ? planos[ativaId] : undefined;

  const navegar = useCallback((destino: DestinoNavegacao) => { aoNavegar?.(destino); }, [aoNavegar]);

  const valor: EmpresasCtx = {
    estado, erro, empresas, empresa, selecionar, navegar, criar, atualizar, excluir, tentarDeNovo,
    mapa: planoAtivo ?? SEM_MAPA,
    planoCarregando: !!ativaId && planoAtivo === undefined && !planoErro,
    planoErro, definir, substituir, limpar,
    gravacao, erroGravacao, salvarAgora: gravarPendentes,
  };
  return <Ctx.Provider value={valor}>{children}</Ctx.Provider>;
}
