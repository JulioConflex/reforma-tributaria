"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { API } from "../types";
import { FieldLabel, TextField, mensagemErro, parseBRL } from "../ui";
import type { Catalogo, GrupoLancamento, ItemResumo } from "./tipos";

/* ── Formatação ─────────────────────────────────────────────────── */
export const n2 = (v: number) =>
  (v ?? 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const csvNum = (v: number) => (v ?? 0).toFixed(2).replace(".", ",");

/* Percentual digitado ("4,48" ou "0.04") para número. Diferente de parseBRL, o ponto aqui é decimal. */
export function pctNum(s: string): number {
  const n = parseFloat((s || "").trim().replace(/\s/g, "").replace(",", "."));
  return isNaN(n) ? 0 : n;
}
/* Número para o texto de um campo de percentual, sem zeros sobrando ("4,48", "0,04", "11"). */
export function pctTexto(n: number, casas = 4): string {
  return (n ?? 0).toLocaleString("pt-BR", { maximumFractionDigits: casas });
}

/* ── Catálogo de contas e operações (uma busca por sessão) ─────── */
let catalogoEmCache: Catalogo | null = null;

export function useCatalogo() {
  const [cat, setCat] = useState<Catalogo | null>(catalogoEmCache);
  const [erro, setErro] = useState<string | null>(null);
  useEffect(() => {
    if (catalogoEmCache) return;
    let vivo = true;
    fetch(`${API}/contador/catalogo`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error("Não foi possível carregar o catálogo de contas."))))
      .then((d: Catalogo) => {
        catalogoEmCache = d;
        if (vivo) setCat(d);
      })
      .catch((e: unknown) => {
        if (vivo) setErro(e instanceof Error ? e.message : "Erro ao carregar o catálogo.");
      });
    return () => { vivo = false; };
  }, []);
  return { cat, erro };
}

/* ── Chamada com atraso (recalcula enquanto o usuário digita) ───── */
export function usePost<T>(caminho: string, corpo: unknown | null, atraso = 350) {
  const [dados, setDados] = useState<T | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(false);
  const chave = corpo === null ? null : JSON.stringify(corpo);

  useEffect(() => {
    if (chave === null) return;
    let cancelado = false;
    const t = setTimeout(async () => {
      setCarregando(true);
      try {
        const r = await fetch(`${API}${caminho}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: chave,
        });
        const j = await r.json().catch(() => null);
        if (cancelado) return;
        if (!r.ok) {
          setErro(mensagemErro(j, "Não foi possível calcular."));
          setDados(null);
        } else {
          setDados(j as T);
          setErro(null);
        }
      } catch {
        if (!cancelado) setErro("Falha de conexão com o servidor.");
      } finally {
        if (!cancelado) setCarregando(false);
      }
    }, atraso);
    return () => { cancelado = true; clearTimeout(t); };
  }, [caminho, chave, atraso]);

  return {
    dados: chave === null ? null : dados,
    erro: chave === null ? null : erro,
    carregando: chave === null ? false : carregando,
  };
}

/* ── Plano de contas do usuário (guardado só neste navegador) ──── */
export type MapaContas = Record<string, { codigo: string; nome: string }>;
const CHAVE_PLANO = "contador_plano_contas_v1";

function lerPlano(): MapaContas {
  if (typeof window === "undefined") return {};
  try {
    const v = JSON.parse(localStorage.getItem(CHAVE_PLANO) || "{}");
    return v && typeof v === "object" ? (v as MapaContas) : {};
  } catch {
    return {};
  }
}

interface PlanoCtx {
  mapa: MapaContas;
  definir: (chave: string, campo: "codigo" | "nome", valor: string) => void;
  substituir: (novo: MapaContas) => void;
  limpar: () => void;
}
const Ctx = createContext<PlanoCtx>({ mapa: {}, definir: () => {}, substituir: () => {}, limpar: () => {} });

export function PlanoProvider({ children }: { children: ReactNode }) {
  const [mapa, setMapa] = useState<MapaContas>(lerPlano);
  const gravar = (m: MapaContas) => {
    setMapa(m);
    try { localStorage.setItem(CHAVE_PLANO, JSON.stringify(m)); } catch { /* sem armazenamento: segue só em memória */ }
  };
  const definir = (chave: string, campo: "codigo" | "nome", valor: string) => {
    const atual = mapa[chave] ?? { codigo: "", nome: "" };
    const novo = { ...atual, [campo]: valor };
    const copia = { ...mapa };
    if (!novo.codigo && !novo.nome) delete copia[chave];
    else copia[chave] = novo;
    gravar(copia);
  };
  return <Ctx.Provider value={{ mapa, definir, substituir: gravar, limpar: () => gravar({}) }}>{children}</Ctx.Provider>;
}

export function usePlano() {
  return useContext(Ctx);
}

/* ── Campos numéricos compactos e grade editável (aceita colar do Excel) ── */
const CELULA = "w-full rounded-lg bg-white text-ink-900 text-[13px] font-medium py-1.5 px-2 hairline-strong focus:outline-none focus:ring-2 focus:ring-brand-400/40 transition";

/* Texto digitado para o formato 10.000,00 (mesma regra do CurrencyField). */
export function formatarDigitacao(raw: string): string {
  let s = raw.replace(/[^\d,]/g, "");
  const i = s.indexOf(",");
  if (i >= 0) s = s.slice(0, i + 1) + s.slice(i + 1).replace(/,/g, "").slice(0, 2);
  const [intRaw, decRaw] = s.split(",");
  const intClean = (intRaw || "").replace(/^0+(?=\d)/, "");
  const intFmt = intClean ? Number(intClean).toLocaleString("pt-BR") : (s.startsWith(",") ? "0" : "");
  return decRaw !== undefined ? `${intFmt || "0"},${decRaw}` : intFmt;
}

function moedaTexto(n: number): string {
  return n.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

/* Número vindo do Excel ("1.234,56", "1234,56", "R$ 1.234,56" ou "1234.56") para o texto do campo. */
function numeroColado(v: string): string {
  let s = v.replace(/R\$|\s/g, "");
  if (!s) return "";
  if (s.includes(",")) s = s.replace(/\./g, "").replace(",", ".");
  const n = parseFloat(s);
  return isNaN(n) ? "" : moedaTexto(Math.abs(n));
}

export function CelulaMoeda({
  value, onChange, rotulo, linha, coluna, negativo = false,
}: { value: string; onChange: (v: string) => void; rotulo: string; linha?: number; coluna?: number; negativo?: boolean }) {
  const aoDigitar = (raw: string) => {
    const f = formatarDigitacao(raw);
    onChange(negativo && raw.trim().startsWith("-") ? "-" + f : f);
  };
  return (
    <input
      type="text" inputMode={negativo ? "text" : "decimal"} value={value} placeholder="0,00" aria-label={rotulo}
      data-linha={linha} data-coluna={coluna}
      onChange={(e) => aoDigitar(e.target.value)}
      onBlur={() => { if (value) onChange(moedaTexto(parseBRL(value))); }}
      className={`${CELULA} text-right tab-num`}
    />
  );
}

export type Linha = Record<string, string>;
export interface ColunaGrade { chave: string; rotulo: string; tipo: "texto" | "moeda"; largura?: number }

export function GradeEditavel({
  colunas, linhas, onChange, novaLinha, rotuloAdicionar = "Adicionar linha", max = 36,
}: {
  colunas: ColunaGrade[]; linhas: Linha[]; onChange: (l: Linha[]) => void;
  novaLinha: () => Linha; rotuloAdicionar?: string; max?: number;
}) {
  const alterar = (i: number, chave: string, v: string) =>
    onChange(linhas.map((l, k) => (k === i ? { ...l, [chave]: v } : l)));

  /* Colar várias células do Excel: distribui por linhas e colunas a partir da célula em foco. */
  const aoColar = (e: React.ClipboardEvent) => {
    const alvo = e.target as HTMLElement;
    const r = Number(alvo.dataset.linha);
    const c = Number(alvo.dataset.coluna);
    if (Number.isNaN(r) || Number.isNaN(c) || alvo.dataset.linha === undefined) return;
    const texto = e.clipboardData.getData("text").replace(/\r/g, "").replace(/\n+$/, "");
    if (!/[\t\n]/.test(texto)) return; // uma célula só: o campo trata sozinho
    e.preventDefault();
    const novas = linhas.map((l) => ({ ...l }));
    texto.split("\n").forEach((linhaTxt, i) => {
      const idx = r + i;
      if (idx >= max) return;
      while (novas.length <= idx) novas.push(novaLinha());
      linhaTxt.split("\t").forEach((v, j) => {
        const col = colunas[c + j];
        if (col) novas[idx][col.chave] = col.tipo === "moeda" ? numeroColado(v) : v.trim();
      });
    });
    onChange(novas);
  };

  return (
    <div>
      <div className="overflow-x-auto -mx-1" onPaste={aoColar}>
        <table className="w-full text-[12.5px]" style={{ minWidth: colunas.reduce((s, c) => s + (c.largura ?? 120), 40) }}>
          <thead>
            <tr className="text-[10.5px] uppercase tracking-[0.06em] text-ink-400 align-bottom">
              {colunas.map((c) => (
                <th key={c.chave} className={`font-semibold px-1 pb-1.5 leading-tight ${c.tipo === "moeda" ? "text-right" : "text-left"}`} style={{ width: c.largura }}>
                  {c.rotulo}
                </th>
              ))}
              <th className="w-8" />
            </tr>
          </thead>
          <tbody>
            {linhas.map((l, i) => (
              <tr key={i}>
                {colunas.map((c, j) => (
                  <td key={c.chave} className="px-1 py-1">
                    {c.tipo === "texto" ? (
                      <input
                        value={l[c.chave] ?? ""} onChange={(e) => alterar(i, c.chave, e.target.value)}
                        data-linha={i} data-coluna={j} aria-label={c.rotulo} className={CELULA}
                      />
                    ) : (
                      <CelulaMoeda value={l[c.chave] ?? ""} onChange={(v) => alterar(i, c.chave, v)} rotulo={c.rotulo} linha={i} coluna={j} />
                    )}
                  </td>
                ))}
                <td className="px-1 py-1 text-center">
                  <button
                    type="button" onClick={() => onChange(linhas.filter((_, k) => k !== i))} disabled={linhas.length === 1}
                    aria-label="Remover linha" className="p-1 rounded-lg text-ink-300 hover:text-red-500 disabled:opacity-20 transition"
                  >
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round"><path d="M18 6L6 18M6 6l12 12" /></svg>
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-2 flex items-center gap-3 flex-wrap">
        <Botao variante="fantasma" onClick={() => onChange([...linhas, novaLinha()])} disabled={linhas.length >= max}>+ {rotuloAdicionar}</Botao>
        <span className="text-[11px] text-ink-400">Dica: copie as células no Excel e cole na primeira célula da grade; linhas e colunas se distribuem sozinhas.</span>
      </div>
    </div>
  );
}

/* ── Arquivos e área de transferência ───────────────────────────── */
export async function copiarTexto(t: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(t);
    return true;
  } catch {
    return false;
  }
}

export function baixarArquivo(nome: string, conteudo: string, tipo = "text/csv;charset=utf-8") {
  const blob = new Blob(["﻿" + conteudo], { type: tipo });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = nome;
  a.click();
  URL.revokeObjectURL(url);
}

function linhasExportacao(grupos: GrupoLancamento[], mapa: MapaContas) {
  const out: { grupo: string; codigo: string; conta: string; debito: number; credito: number; historico: string }[] = [];
  for (const g of grupos) {
    for (const l of g.linhas) {
      const m = mapa[l.conta];
      out.push({
        grupo: g.titulo, codigo: m?.codigo ?? "", conta: m?.nome || l.conta_nome,
        debito: l.debito, credito: l.credito, historico: l.historico,
      });
    }
  }
  return out;
}

export function csvLancamentos(grupos: GrupoLancamento[], mapa: MapaContas): string {
  const aspas = (s: string) => `"${s.replace(/"/g, '""')}"`;
  const cab = ["Grupo", "Código", "Conta", "Débito", "Crédito", "Histórico"].join(";");
  const corpo = linhasExportacao(grupos, mapa).map((l) =>
    [aspas(l.grupo), aspas(l.codigo), aspas(l.conta), l.debito ? csvNum(l.debito) : "", l.credito ? csvNum(l.credito) : "", aspas(l.historico)].join(";"));
  return [cab, ...corpo].join("\r\n");
}

export function tsvLancamentos(grupos: GrupoLancamento[], mapa: MapaContas): string {
  const cab = ["Grupo", "Código", "Conta", "Débito", "Crédito", "Histórico"].join("\t");
  const corpo = linhasExportacao(grupos, mapa).map((l) =>
    [l.grupo, l.codigo, l.conta, l.debito ? csvNum(l.debito) : "", l.credito ? csvNum(l.credito) : "", l.historico].join("\t"));
  return [cab, ...corpo].join("\n");
}

/* ── Peças visuais ──────────────────────────────────────────────── */
export function Botao({
  children, onClick, variante = "secundario", disabled, type = "button", className = "",
}: {
  children: ReactNode; onClick?: () => void; variante?: "primario" | "secundario" | "fantasma";
  disabled?: boolean; type?: "button" | "submit"; className?: string;
}) {
  const base = "inline-flex items-center justify-center gap-1.5 rounded-lg text-[12.5px] font-semibold transition disabled:opacity-40";
  const v = variante === "primario"
    ? "px-4 py-2 bg-brand-500 hover:bg-brand-600 text-white"
    : variante === "secundario"
      ? "px-3 py-1.5 bg-white border border-ink-200 text-ink-700 hover:border-brand-300 hover:text-brand-700"
      : "px-2 py-1 text-brand-600 hover:text-brand-700";
  return <button type={type} onClick={onClick} disabled={disabled} className={`${base} ${v} ${className}`}>{children}</button>;
}

export function Segmentado<T extends string>({
  opcoes, valor, onChange,
}: { opcoes: { valor: T; rotulo: string }[]; valor: T; onChange: (v: T) => void }) {
  return (
    <div className="inline-flex flex-wrap gap-1 rounded-xl bg-ink-100/70 p-1">
      {opcoes.map((o) => (
        <button
          type="button" key={o.valor} onClick={() => onChange(o.valor)}
          className={`px-3 py-1.5 rounded-lg text-[12.5px] font-semibold transition-all ${
            valor === o.valor ? "bg-white text-brand-700 shadow-sm" : "text-ink-500 hover:text-ink-800"
          }`}
        >
          {o.rotulo}
        </button>
      ))}
    </div>
  );
}

export function Campo({ rotulo, dica, children, className = "mb-4" }: { rotulo: string; dica?: string; children: ReactNode; className?: string }) {
  return (
    <div className={className}>
      <FieldLabel>{rotulo}</FieldLabel>
      {children}
      {dica && <p className="text-[11px] text-ink-400 mt-1.5 leading-snug">{dica}</p>}
    </div>
  );
}

export function PctField({ value, onChange, placeholder = "0,00" }: { value: string; onChange: (v: string) => void; placeholder?: string }) {
  return <TextField value={value} onChange={(v) => onChange(v.replace(/[^\d.,]/g, ""))} suffix="%" inputMode="decimal" placeholder={placeholder} />;
}

export function Cartao({ eyebrow, titulo, children, direita }: { eyebrow?: string; titulo: string; children: ReactNode; direita?: ReactNode }) {
  return (
    <div className="rounded-2xl bg-white hairline overflow-hidden">
      <div className="px-6 lg:px-7 pt-5 pb-3 border-b border-ink-100/70 flex items-start justify-between gap-4">
        <div>
          {eyebrow && <div className="text-[11px] uppercase tracking-[0.10em] text-ink-500 font-semibold mb-0.5">{eyebrow}</div>}
          <h3 className="font-display text-[17px] font-bold text-ink-900">{titulo}</h3>
        </div>
        {direita && <div className="shrink-0 flex items-center gap-2 flex-wrap justify-end">{direita}</div>}
      </div>
      <div className="px-6 lg:px-7 py-5">{children}</div>
    </div>
  );
}

export function Avisos({ itens, titulo = "Pontos de atenção" }: { itens: string[]; titulo?: string }) {
  if (!itens.length) return null;
  return (
    <div className="rounded-2xl bg-amber-50 border border-amber-100 px-5 py-4 text-[12.5px] text-amber-800 leading-relaxed">
      <div className="font-semibold mb-1.5">{titulo}</div>
      <ul className="space-y-1.5 list-disc pl-4">
        {itens.map((a, i) => <li key={i}>{a}</li>)}
      </ul>
    </div>
  );
}

export function ErroBox({ msg }: { msg: string }) {
  return <div className="rounded-2xl bg-red-50 border border-red-200 px-5 py-4 text-sm text-red-700">{msg}</div>;
}

export function Vazio({ texto }: { texto: string }) {
  return (
    <div className="rounded-2xl bg-white hairline flex flex-col items-center justify-center py-20 text-center">
      <div className="w-12 h-12 rounded-full bg-brand-50 flex items-center justify-center mb-4">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#01D1FF" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M4 5h16M4 12h16M4 19h10" />
        </svg>
      </div>
      <p className="text-[14px] text-ink-500 max-w-xs">{texto}</p>
    </div>
  );
}

export function ListaResumo({ itens }: { itens: ItemResumo[] }) {
  return (
    <div className="space-y-1.5">
      {itens.map((x, i) => (
        <div
          key={i}
          className={`flex items-baseline justify-between gap-4 ${x.destaque ? "border-t border-ink-200 pt-2 mt-2" : ""}`}
        >
          <span className={`text-[13px] ${x.destaque ? "font-semibold text-ink-900" : "text-ink-600"}`}>{x.rotulo}</span>
          <span className={`tab-num font-display ${x.destaque ? "text-[18px] font-bold text-ink-900" : "text-[14px] font-semibold text-ink-800"}`}>
            R$ {n2(x.valor)}
          </span>
        </div>
      ))}
    </div>
  );
}

/* Botões de exportação dos lançamentos: copiar para o Excel (tabulado) e baixar CSV. */
export function BarraExportar({ grupos, nomeArquivo }: { grupos: GrupoLancamento[]; nomeArquivo: string }) {
  const { mapa } = usePlano();
  const [copiado, setCopiado] = useState(false);
  const copiar = async () => {
    if (await copiarTexto(tsvLancamentos(grupos, mapa))) {
      setCopiado(true);
      setTimeout(() => setCopiado(false), 1800);
    }
  };
  return (
    <>
      <Botao onClick={copiar}>{copiado ? "Copiado" : "Copiar para o Excel"}</Botao>
      <Botao onClick={() => baixarArquivo(`${nomeArquivo}.csv`, csvLancamentos(grupos, mapa))}>Baixar CSV</Botao>
    </>
  );
}

/* Botões para um texto longo (memorando, nota explicativa): copiar e baixar .txt. */
export function BarraTexto({ texto, nomeArquivo }: { texto: string; nomeArquivo: string }) {
  const [copiado, setCopiado] = useState(false);
  const copiar = async () => {
    if (await copiarTexto(texto)) {
      setCopiado(true);
      setTimeout(() => setCopiado(false), 1800);
    }
  };
  return (
    <>
      <Botao onClick={copiar}>{copiado ? "Copiado" : "Copiar texto"}</Botao>
      <Botao onClick={() => baixarArquivo(`${nomeArquivo}.txt`, texto, "text/plain;charset=utf-8")}>Baixar .txt</Botao>
    </>
  );
}

/* Lançamentos em partidas dobradas, com o código da conta do plano do usuário quando houver. */
export function TabelaLancamentos({ grupos }: { grupos: GrupoLancamento[] }) {
  const { mapa } = usePlano();
  return (
    <div className="space-y-4">
      {grupos.map((g, gi) => (
        <div key={gi} className="rounded-xl border border-ink-100 overflow-hidden">
          <div className="px-4 py-2.5 bg-ink-50 border-b border-ink-100">
            <div className="text-[12.5px] font-semibold text-ink-800">{g.titulo}</div>
            {g.descricao && <div className="text-[11.5px] text-ink-500 mt-0.5 leading-snug">{g.descricao}</div>}
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-[12.5px]">
              <thead>
                <tr className="text-[10.5px] uppercase tracking-[0.08em] text-ink-400">
                  <th className="text-left font-semibold px-4 py-2">Conta</th>
                  <th className="text-right font-semibold px-3 py-2 w-[112px]">Débito</th>
                  <th className="text-right font-semibold px-3 py-2 w-[112px]">Crédito</th>
                  <th className="text-left font-semibold px-4 py-2 hidden md:table-cell">Histórico</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-ink-100/70">
                {g.linhas.map((l, i) => {
                  const m = mapa[l.conta];
                  const credora = l.credito > 0 && l.debito === 0;
                  return (
                    <tr key={i}>
                      <td className={`py-2 pr-3 ${credora ? "pl-9" : "pl-4"} text-ink-800`}>
                        {credora && <span className="text-ink-400 mr-1">a</span>}
                        {m?.codigo && <span className="font-mono text-[11px] text-ink-400 mr-2">{m.codigo}</span>}
                        {m?.nome || l.conta_nome}
                      </td>
                      <td className="px-3 py-2 text-right tab-num text-ink-900">{l.debito ? n2(l.debito) : ""}</td>
                      <td className="px-3 py-2 text-right tab-num text-ink-900">{l.credito ? n2(l.credito) : ""}</td>
                      <td className="px-4 py-2 text-ink-500 hidden md:table-cell">{l.historico}</td>
                    </tr>
                  );
                })}
              </tbody>
              <tfoot>
                <tr className="border-t border-ink-200 bg-ink-50/60 font-semibold">
                  <td className="px-4 py-2 text-ink-600">
                    Total{" "}
                    <span className={`ml-2 text-[11px] font-medium ${g.equilibrado ? "text-emerald-700" : "text-red-600"}`}>
                      {g.equilibrado ? "débitos = créditos" : "não fecha: confira os valores"}
                    </span>
                  </td>
                  <td className="px-3 py-2 text-right tab-num">{n2(g.total_debito)}</td>
                  <td className="px-3 py-2 text-right tab-num">{n2(g.total_credito)}</td>
                  <td className="hidden md:table-cell" />
                </tr>
              </tfoot>
            </table>
          </div>
        </div>
      ))}
    </div>
  );
}
