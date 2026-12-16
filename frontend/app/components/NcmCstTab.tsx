"use client";

import { useEffect, useState } from "react";
import { API } from "./types";

interface NcmResult {
  codigo: string;
  capitulo: string;
  encontrado: boolean;
  descricao_capitulo?: string;
  categoria?: string;
  categoria_nome?: string;
  categoria_descricao?: string;
  reducao_pct?: number;
  cbs_referencia?: number;
  ibs_referencia?: number;
  cbs_efetiva?: number;
  ibs_efetiva?: number;
  is_aliquota?: number;
  is_descricao?: string;
  total_efetivo?: number;
  cst_sugerido?: string;
  cclasstrib_sugerido?: string;
  cclasstrib_nome?: string | null;
  cst_is_sugerido?: string | null;
  cclasstrib_is_sugerido?: string | null;
  observacao?: string;
  mensagem?: string;
  anexo?: string;
  anexo_titulo?: string;
  item_anexo?: string;
  descricao_item?: string;
  artigo?: string;
  base_legal?: string;
  condicao?: string | null;
  ambiguo?: boolean;
  aviso?: string;
  tratamentos_alternativos?: Alternativa[];
  itens_mesmo_codigo?: { item: string; descricao: string }[];
  itens_relacionados?: Relacionado[];
  total_itens_relacionados?: number;
  imposto_seletivo?: { grupo: string; condicoes: string[]; base_legal: string };
}

interface Alternativa {
  anexo: string;
  item: string | null;
  artigo: string | null;
  reducao_pct: number;
  cclasstrib: string | null;
  condicao: string | null;
  motivo: string;
}

interface Relacionado {
  anexo: string;
  item: string | null;
  descricao: string;
  tratamento: string;
  reducao_pct: number;
  artigo: string;
}

interface Referencia {
  ano: number;
  cbs_pct: number;
  ibs_pct: number;
  total_pct: number;
  provisoria: boolean;
}

interface CstItem {
  codigo: string;
  nome: string;
  descricao: string;
  quando_usar: string;
  gera_credito: boolean;
  credito_parcial?: boolean;
}

interface CclassTrib {
  codigo: string;
  nome: string;
  cst: string;
  descricao: string;
  reducao_cbs_pct: number;
  reducao_ibs_pct: number;
  artigo: string;
  credito: string;
}

function corCategoriaBadge(cat?: string) {
  if (!cat) return "bg-ink-100 text-ink-600";
  if (cat === "ISENTO_CBN" || cat === "IMUNE" || cat.startsWith("ZERO_")) return "bg-emerald-50 text-emerald-700 border border-emerald-200";
  if (cat === "VARIAVEL") return "bg-amber-50 text-amber-800 border border-amber-200";
  if (["REDUZIDO_60", "FARMACEUTICO", "SAUDE", "EDUCACAO", "AGRO_INPUT"].some((c) => cat.includes(c))) {
    return "bg-blue-50 text-blue-700 border border-blue-200";
  }
  if (cat.startsWith("IS_")) return "bg-amber-50 text-amber-800 border border-amber-200";
  return "bg-ink-100 text-ink-600";
}

export default function NcmCstTab() {
  const [ncmInput, setNcmInput] = useState("");
  const [ncmResult, setNcmResult] = useState<NcmResult | null>(null);
  const [buscando, setBuscando] = useState(false);
  const [erroNcm, setErroNcm] = useState<string | null>(null);

  const [cstData, setCstData] = useState<{ cst: CstItem[]; cclass_trib: CclassTrib[] } | null>(null);
  const [carregandoCst, setCarregandoCst] = useState(false);
  const [abaAtiva, setAbaAtiva] = useState<"ncm" | "cst">("ncm");
  const [referencia, setReferencia] = useState<Referencia | null>(null);

  useEffect(() => {
    fetch(`${API}/aliquotas-referencia`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => setReferencia(d))
      .catch(() => {});
  }, []);

  async function buscarNcm() {
    if (!ncmInput.trim()) return;
    setBuscando(true);
    setErroNcm(null);
    try {
      const r = await fetch(`${API}/ncm/${ncmInput.replace(/\D/g, "")}`);
      const data = await r.json();
      setNcmResult(data);
    } catch {
      setErroNcm("Falha ao consultar o NCM. Verifique a conexão com o servidor.");
    } finally {
      setBuscando(false);
    }
  }

  async function carregarCst() {
    if (cstData) return;
    setCarregandoCst(true);
    try {
      const r = await fetch(`${API}/cst`);
      setCstData(await r.json());
    } catch {
      // silencioso
    } finally {
      setCarregandoCst(false);
    }
  }

  function trocarAba(aba: "ncm" | "cst") {
    setAbaAtiva(aba);
    if (aba === "cst") carregarCst();
  }

  // Alíquotas de referência sem arredondar: no mínimo 2 casas (10,50) e até 4 quando a alíquota tem (3,675).
  const pct = (n: number) => n.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 4 });
  const resumoRef = (reducao: number) =>
    referencia
      ? `CBS ${pct(referencia.cbs_pct * (1 - reducao))}% + IBS ${pct(referencia.ibs_pct * (1 - reducao))}% = ${pct(referencia.total_pct * (1 - reducao))}%`
      : "Carregando alíquotas de referência";

  return (
    <div className="mt-7 max-w-4xl mx-auto space-y-5">
      {/* Cabeçalho */}
      <div className="rounded-2xl bg-white hairline-strong p-6">
        <div className="text-[11px] uppercase tracking-[0.10em] text-brand-500 font-semibold mb-1">
          Ferramentas da Reforma
        </div>
        <h2 className="font-display text-[22px] font-bold text-ink-900 leading-tight">
          NCM / NBS e CST
        </h2>
        <p className="mt-1.5 text-[13.5px] text-ink-500 leading-relaxed">
          Consulte a alíquota efetiva de CBS e IBS por código NCM, com a base legal nos anexos da LC 214/2025, e verifique os CST corretos para os novos documentos fiscais.
        </p>
      </div>

      {/* Seletor de sub-aba */}
      <div className="flex gap-1 p-1 bg-ink-100 rounded-xl w-fit">
        {(["ncm", "cst"] as const).map((a) => (
          <button
            key={a}
            onClick={() => trocarAba(a)}
            className={`px-5 py-2 rounded-lg text-[13px] font-semibold transition-all ${
              abaAtiva === a
                ? "bg-white text-brand-700 shadow-sm"
                : "text-ink-500 hover:text-ink-800"
            }`}
          >
            {a === "ncm" ? "NCM / NBS" : "CST / cClassTrib"}
          </button>
        ))}
      </div>

      {/* Painel NCM */}
      {abaAtiva === "ncm" && (
        <div className="space-y-5">
          {/* Busca */}
          <div className="rounded-2xl bg-white hairline-strong p-6">
            <h3 className="text-[15px] font-semibold text-ink-900 mb-4">Consultar código NCM</h3>
            <div className="flex gap-3">
              <div className="flex-1">
                <input
                  type="text"
                  value={ncmInput}
                  onChange={(e) => setNcmInput(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && buscarNcm()}
                  placeholder="Ex: 02013000, 3004, 22, 87..."
                  className="w-full rounded-xl border border-ink-200 bg-white px-4 py-3 text-[14px] text-ink-900 focus:outline-none focus:border-brand-400 focus:ring-2 focus:ring-brand-100 font-mono tracking-wide"
                  maxLength={12}
                />
                <p className="text-[11.5px] text-ink-400 mt-1.5">
                  Digite o código completo (8 dígitos), posição (4 dígitos) ou capítulo (2 dígitos).
                </p>
              </div>
              <button
                onClick={buscarNcm}
                disabled={buscando || !ncmInput.trim()}
                className="px-5 py-3 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-[13.5px] font-semibold transition disabled:opacity-50 whitespace-nowrap self-start"
              >
                {buscando ? "Buscando…" : "Consultar"}
              </button>
            </div>
            {erroNcm && (
              <div className="mt-3 rounded-lg bg-red-50 border border-red-200 px-4 py-2.5 text-[12.5px] text-red-700">
                {erroNcm}
              </div>
            )}
          </div>

          {/* Resultado */}
          {ncmResult && (
            <div className="rounded-2xl bg-white hairline-strong p-6 space-y-5">
              {!ncmResult.encontrado ? (
                <p className="text-[13.5px] text-ink-600">{ncmResult.mensagem}</p>
              ) : (
                <>
                  <div className="flex items-start justify-between gap-4 flex-wrap">
                    <div>
                      <div className="font-mono text-[24px] font-bold text-ink-900 tracking-widest">
                        {ncmResult.codigo}
                      </div>
                      <div className="text-[13.5px] text-ink-500 mt-0.5">
                        Capítulo {ncmResult.capitulo}, {ncmResult.descricao_capitulo}
                      </div>
                    </div>
                    <span className={`px-3 py-1 rounded-full text-[11.5px] font-semibold shrink-0 ${corCategoriaBadge(ncmResult.categoria)}`}>
                      {ncmResult.categoria_nome}
                    </span>
                  </div>

                  {/* Métricas */}
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    {[
                      {
                        label: "CBS efetiva",
                        value: `${pct(ncmResult.cbs_efetiva ?? 0)}%`,
                        sub: `Ref. ${pct(ncmResult.cbs_referencia ?? 0)}%`,
                      },
                      {
                        label: "IBS efetiva",
                        value: `${pct(ncmResult.ibs_efetiva ?? 0)}%`,
                        sub: "Estado + Município",
                      },
                      {
                        label: "Redução",
                        value: `${ncmResult.reducao_pct?.toFixed(0)}%`,
                        sub: "Desconto legal",
                      },
                      {
                        label: "Total CBS+IBS",
                        value: `${pct(ncmResult.total_efetivo ?? 0)}%`,
                        sub: ncmResult.is_aliquota ? `+IS ${ncmResult.is_aliquota?.toFixed(1)}%` : "Sem IS",
                      },
                    ].map((m) => (
                      <div key={m.label} className="rounded-xl border border-ink-100 bg-ink-50 px-4 py-3">
                        <div className="text-[11px] text-ink-500 uppercase tracking-[0.08em] font-medium">
                          {m.label}
                        </div>
                        <div className="text-[20px] font-bold text-ink-900 tab-num leading-tight mt-0.5">
                          {m.value}
                        </div>
                        <div className="text-[11px] text-ink-400 mt-0.5">{m.sub}</div>
                      </div>
                    ))}
                  </div>

                  {/* Base legal */}
                  {ncmResult.base_legal && (
                    <div className="rounded-xl border border-ink-100 bg-ink-50 px-4 py-3 space-y-1.5">
                      <div className="text-[12px] text-ink-500">
                        <span className="font-medium text-ink-700">Base legal:</span> {ncmResult.base_legal}
                      </div>
                      {ncmResult.descricao_item && (
                        <div className="text-[12.5px] text-ink-700 leading-snug">{ncmResult.descricao_item}</div>
                      )}
                      {ncmResult.condicao && (
                        <div className="text-[12px] text-ink-500 leading-snug">
                          <span className="font-medium text-ink-700">Condição:</span> {ncmResult.condicao}
                        </div>
                      )}
                    </div>
                  )}
                  {ncmResult.ambiguo && (
                    <div className="rounded-xl bg-amber-50 border border-amber-200 px-4 py-3 text-[12.5px] text-amber-800 leading-snug">
                      O tratamento depende do produto concreto: o mesmo NCM aparece em mais de um dispositivo da lei.
                      O resultado acima mostra o enquadramento mais conservador, sem o benefício maior.
                    </div>
                  )}
                  {ncmResult.aviso && (
                    <div className="rounded-xl bg-amber-50 border border-amber-200 px-4 py-3 text-[12.5px] text-amber-800 leading-snug">
                      {ncmResult.aviso}
                    </div>
                  )}

                  {/* CST */}
                  <div className="flex items-center gap-4 rounded-xl bg-brand-50 border border-brand-100 px-5 py-3">
                    <div className="text-[11px] uppercase tracking-[0.10em] text-brand-600 font-semibold">
                      CST sugerido
                    </div>
                    <div className="font-mono text-[22px] font-bold text-brand-800">
                      {ncmResult.cst_sugerido}
                    </div>
                    <div className="text-[12.5px] text-brand-700 ml-1 leading-snug">
                      {ncmResult.categoria_descricao}
                    </div>
                  </div>

                  {ncmResult.cclasstrib_sugerido && (
                    <div className="flex items-center gap-4 rounded-xl bg-ink-50 border border-ink-100 px-5 py-3">
                      <div className="text-[11px] uppercase tracking-[0.10em] text-ink-500 font-semibold">
                        cClassTrib sugerido
                      </div>
                      <div className="font-mono text-[22px] font-bold text-ink-800">
                        {ncmResult.cclasstrib_sugerido}
                      </div>
                      {ncmResult.cclasstrib_nome && (
                        <div className="text-[12.5px] text-ink-600 ml-1 leading-snug">
                          {ncmResult.cclasstrib_nome}
                        </div>
                      )}
                    </div>
                  )}

                  {ncmResult.cst_is_sugerido && (
                    <div className="text-[12px] text-amber-800 bg-amber-50 border border-amber-200 rounded-xl px-4 py-2.5">
                      Imposto Seletivo: CST do IS {ncmResult.cst_is_sugerido}
                      {ncmResult.cclasstrib_is_sugerido ? `, cClassTrib do IS ${ncmResult.cclasstrib_is_sugerido}` : ""}.
                    </div>
                  )}

                  {/* IS */}
                  {(ncmResult.is_aliquota ?? 0) > 0 && (
                    <div className="rounded-xl bg-amber-50 border border-amber-200 px-4 py-3">
                      <div className="text-[12px] font-semibold text-amber-800 mb-0.5">
                        Imposto Seletivo (IS)
                      </div>
                      <div className="text-[12.5px] text-amber-700">{ncmResult.is_descricao}</div>
                    </div>
                  )}

                  {ncmResult.imposto_seletivo && (
                    <div className="text-[12px] text-amber-800">
                      Incide Imposto Seletivo: {ncmResult.imposto_seletivo.grupo} ({ncmResult.imposto_seletivo.base_legal}).
                      {ncmResult.imposto_seletivo.condicoes.length > 0 && ` ${ncmResult.imposto_seletivo.condicoes.join(" ")}`}
                    </div>
                  )}

                  {ncmResult.tratamentos_alternativos && ncmResult.tratamentos_alternativos.length > 0 && (
                    <div className="rounded-xl border border-ink-100 px-4 py-3">
                      <div className="text-[12px] font-semibold text-ink-800 mb-1.5">Outros tratamentos possíveis</div>
                      <ul className="space-y-1.5">
                        {ncmResult.tratamentos_alternativos.map((a, i) => (
                          <li key={i} className="text-[12px] text-ink-600 leading-snug">
                            <span className="font-semibold text-ink-800">{a.reducao_pct.toFixed(0)}% de redução</span>
                            {a.artigo ? `, ${a.artigo}` : ""}
                            {a.item ? ` (Anexo ${a.anexo}, item ${a.item})` : a.anexo ? ` (${a.anexo})` : ""}
                            {a.cclasstrib ? `, cClassTrib ${a.cclasstrib}` : ""}
                            {a.condicao ? `. ${a.condicao}` : ""}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {ncmResult.itens_mesmo_codigo && ncmResult.itens_mesmo_codigo.length > 0 && (
                    <div className="rounded-xl border border-ink-100 px-4 py-3">
                      <div className="text-[12px] font-semibold text-ink-800 mb-1.5">Outros produtos do mesmo anexo com este NCM</div>
                      <ul className="space-y-1">
                        {ncmResult.itens_mesmo_codigo.map((it) => (
                          <li key={it.item} className="text-[12px] text-ink-600 leading-snug">
                            Item {it.item}: {it.descricao}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {ncmResult.itens_relacionados && ncmResult.itens_relacionados.length > 0 && (
                    <div className="rounded-xl border border-ink-100 px-4 py-3">
                      <div className="text-[12px] font-semibold text-ink-800 mb-1.5">
                        Itens dos anexos dentro deste código
                        {ncmResult.total_itens_relacionados && ncmResult.total_itens_relacionados > ncmResult.itens_relacionados.length
                          ? ` (${ncmResult.itens_relacionados.length} de ${ncmResult.total_itens_relacionados})`
                          : ""}
                      </div>
                      <ul className="space-y-1.5">
                        {ncmResult.itens_relacionados.map((it, i) => (
                          <li key={i} className="text-[12px] text-ink-600 leading-snug">
                            <span className="font-semibold text-ink-800">{it.reducao_pct.toFixed(0)}%</span>
                            {`, Anexo ${it.anexo}${it.item ? `, item ${it.item}` : ""} (${it.artigo}): ${it.descricao}`}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <p className="text-[11.5px] text-ink-400">{ncmResult.observacao}</p>
                </>
              )}
            </div>
          )}

          {/* Tabela rápida */}
          <div className="rounded-2xl bg-white hairline-strong p-6">
            <h3 className="text-[13.5px] font-semibold text-ink-900 mb-4">
              Categorias tributárias, referência rápida
            </h3>
            <div className="grid sm:grid-cols-2 gap-3">
              {[
                {
                  label: "Tributado integralmente",
                  desc: resumoRef(0),
                  cor: "bg-ink-50 border-ink-200",
                  exemplos: "Eletrodomésticos, vestuário, serviços gerais",
                },
                {
                  label: "Redução de 60%",
                  desc: resumoRef(0.6),
                  cor: "bg-blue-50 border-blue-200",
                  exemplos: "Alimentos do Anexo VII, medicamentos, dispositivos médicos, insumos agropecuários, higiene (Anexo VIII)",
                },
                {
                  label: "Alíquota zero (Anexos I e XV)",
                  desc: "CBS 0% + IBS 0% = 0%",
                  cor: "bg-emerald-50 border-emerald-200",
                  exemplos: "Cesta Básica: arroz, feijão, leite, carnes, café, açúcar, sal. Hortícolas, frutas e ovos",
                },
                {
                  label: "Com Imposto Seletivo (Anexo XVII)",
                  desc: "CBS + IBS + IS (alíquota do IS por lei ordinária)",
                  cor: "bg-amber-50 border-amber-200",
                  exemplos: "Cigarros, bebidas alcoólicas e açucaradas, veículos, aeronaves, embarcações, bens minerais",
                },
              ].map((c) => (
                <div key={c.label} className={`rounded-xl border px-4 py-3 ${c.cor}`}>
                  <div className="text-[13px] font-semibold text-ink-800">{c.label}</div>
                  <div className="text-[13px] font-bold text-ink-900 tab-num mt-0.5">{c.desc}</div>
                  <div className="text-[11.5px] text-ink-500 mt-0.5">{c.exemplos}</div>
                </div>
              ))}
            </div>
            <p className="text-[11px] text-ink-400 mt-3">
              {referencia
                ? `Alíquotas de referência plenas (${referencia.ano}): CBS ${pct(referencia.cbs_pct)}% e IBS ${pct(referencia.ibs_pct)}%${referencia.provisoria ? ", valores projetados" : ""}. `
                : ""}
              Taxas transitórias se aplicam de 2026 a 2032.
            </p>
          </div>
        </div>
      )}

      {/* Painel CST */}
      {abaAtiva === "cst" && (
        <div className="space-y-5">
          {carregandoCst ? (
            <div className="text-center py-16 text-ink-400 text-[14px]">Carregando…</div>
          ) : cstData ? (
            <>
              <div className="rounded-2xl bg-white hairline-strong p-6">
                <h3 className="text-[15px] font-semibold text-ink-900 mb-1">
                  CST, Código de Situação Tributária (CBS/IBS)
                </h3>
                <p className="text-[13px] text-ink-500 mb-5">
                  Código de 3 dígitos que indica o tratamento tributário de CBS/IBS no item do documento fiscal (tabela oficial da Receita Federal). O percentual de redução vem do cClassTrib.
                </p>
                <div className="space-y-3">
                  {cstData.cst.map((item) => (
                    <div key={item.codigo} className="rounded-xl border border-ink-100 p-4">
                      <div className="flex items-start gap-3">
                        <div className="font-mono text-[20px] font-bold text-brand-700 w-10 shrink-0 mt-0.5">
                          {item.codigo}
                        </div>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-start justify-between gap-2 flex-wrap">
                            <div className="text-[13.5px] font-semibold text-ink-900">{item.nome}</div>
                            <span
                              className={`shrink-0 px-2.5 py-0.5 rounded-full text-[11px] font-semibold ${
                                item.credito_parcial
                                  ? "bg-amber-50 text-amber-800 border border-amber-200"
                                  : item.gera_credito
                                  ? "bg-blue-50 text-blue-700 border border-blue-200"
                                  : "bg-ink-100 text-ink-500"
                              }`}
                            >
                              {item.credito_parcial ? "Crédito conforme cClassTrib" : item.gera_credito ? "Gera crédito" : "Sem crédito"}
                            </span>
                          </div>
                          <div className="text-[12.5px] text-ink-600 leading-relaxed mt-0.5 mb-1.5">
                            {item.descricao}
                          </div>
                          <div className="text-[12px] text-ink-500">
                            <span className="font-medium text-ink-700">Quando usar:</span>{" "}
                            {item.quando_usar}
                          </div>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="rounded-2xl bg-white hairline-strong p-6">
                <h3 className="text-[15px] font-semibold text-ink-900 mb-1">
                  cClassTrib, Classificação Tributária
                </h3>
                <p className="text-[13px] text-ink-500 mb-5">
                  Código de 6 dígitos que enquadra a operação (base legal, redução de alíquota e regra de crédito). Seleção dos códigos mais usados; a tabela oficial completa tem mais de 150 códigos.
                </p>
                <div className="space-y-3">
                  {cstData.cclass_trib.map((item) => (
                    <div key={item.codigo} className="rounded-xl border border-ink-100 p-4">
                      <div className="flex items-start gap-3">
                        <div className="font-mono text-[18px] font-bold text-brand-700 w-[88px] shrink-0 mt-0.5">
                          {item.codigo}
                        </div>
                        <div className="flex-1">
                          <div className="text-[13.5px] font-semibold text-ink-900 mb-0.5">{item.nome}</div>
                          <div className="text-[12.5px] text-ink-600 leading-relaxed mb-1.5">
                            {item.descricao}
                          </div>
                          <div className="text-[12px] text-ink-500 mb-1">
                            <span className="font-medium text-ink-700">Redução:</span>{" "}
                            {item.reducao_cbs_pct === item.reducao_ibs_pct
                              ? `${item.reducao_cbs_pct}% de CBS e IBS`
                              : `${item.reducao_cbs_pct}% de CBS e ${item.reducao_ibs_pct}% de IBS`}
                            {item.artigo ? ` · ${item.artigo}, LC 214/2025` : ""}
                          </div>
                          <div className="text-[12px] text-ink-500">
                            <span className="font-medium text-ink-700">Crédito:</span> {item.credito}
                          </div>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </>
          ) : (
            <div className="text-center py-16 text-ink-400 text-[14px]">
              Falha ao carregar dados. Verifique o servidor.
            </div>
          )}
        </div>
      )}
    </div>
  );
}
