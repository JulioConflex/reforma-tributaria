"use client";

import { useState, type ReactNode } from "react";
import type { SimulacaoResult, DetalheTributo, FatorRInfo, IrpjCsllInfo, RecomendacaoItem, MemoriaCalculo, SimplesNacionalComparativo } from "./types";
import { brl, NumberTicker, Sparkline, ValueBar, Chip, ConflexMark } from "./ui";
import TooltipGlossario from "./TooltipGlossario";
import TransitionTimeline, { CRONOGRAMA } from "./Timeline";

interface InputData {
  valor: string;
  regime: string;
  setor_id: string;
  uf: string;
  ano: number;
  percentual_credito_entrada: number;
  pis_cofins_regime: string;
  faturamento_anual?: string;
  folha_pagamento_mensal?: string;
  faturamento_mensal?: string;
  despesas_mensais?: string;
  aliquota_iss?: string;
}

interface Props {
  resultado: SimulacaoResult;
  ano: number;
  setAno: (n: number) => void;
  inputData?: InputData;
}

export default function ResultadoSimulacao({ resultado, ano, setAno, inputData }: Props) {
  return (
    <div className="space-y-6">
      <TransitionTimeline ano={ano} setAno={setAno} />

      {resultado.valores_projetados && (
        <div className="rounded-2xl border border-amber-300 bg-amber-50 px-5 py-4 flex gap-3">
          <span className="text-amber-500 text-xl shrink-0 mt-0.5">⚠️</span>
          <div>
            <p className="font-semibold text-amber-900 text-[13.5px] mb-0.5">
              Resultados baseados em projeções, sujeitos a alteração
            </p>
            <p className="text-[12.5px] text-amber-800 leading-relaxed">
              A lei não fixa as alíquotas de referência: cabem ao Senado, por resolução, com cálculo do TCU (LC 214/2025, Arts. 18 e 349).
              O Senado fixou a CBS de 2027 em 10,5% (PRS 76/2026, aprovado em 9/12/2026), abaixo dos 11,3% calculados pelo TCU.
              Para os demais anos, as alíquotas usadas aqui (CBS 10,5% e IBS 17,5%, total de 28%) são projeções do simulador, pois o Senado fixa as referências ano a ano (Art. 349) e o IBS ainda não tem referência definida.
              Os valores exibidos são estimativas e <strong>poderão ser diferentes</strong> quando os valores definitivos forem divulgados.
              Consulte seu contador antes de tomar decisões estratégicas.
            </p>
          </div>
        </div>
      )}

      <HeroDelta r={resultado} />

      {/* MEI incompatível */}
      {resultado.mei_incompativel && (
        <div className="rounded-2xl border border-red-200 bg-red-50 px-6 py-5">
          <div className="font-bold text-red-800 text-[15px] mb-1">⛔ MEI não permitido para esta atividade</div>
          <p className="text-[13px] text-red-700 leading-relaxed">{resultado.mei_motivo}</p>
        </div>
      )}

      {/* Fator R */}
      {resultado.fator_r_info?.aplicavel && <FatorRCard info={resultado.fator_r_info} />}

      {/* Alerta */}
      {resultado.alerta && (
        <div className="rounded-2xl bg-amber-50 border border-amber-200 px-5 py-3.5 text-sm text-amber-800">
          {resultado.alerta}
        </div>
      )}

      {/* IS aviso */}
      {resultado.is_aplicavel && (
        <div className="rounded-2xl bg-amber-50 border border-amber-200 px-5 py-3.5 text-[13px] text-amber-900">
          <strong>⚠️ Imposto Seletivo (MP 1.399/2026), vigência 02/02/2027:</strong>{" "}
          O IS incide sobre a base da operação e ainda compõe a base de cálculo do CBS e IBS, ampliando a carga total.
        </div>
      )}

      <Breakdown r={resultado} />

      {resultado.reducao_setor_aplicada >= 60 && resultado.ano >= 2027 && (
        <CashbackTributarioCard reducao={resultado.reducao_setor_aplicada} />
      )}

      {resultado.simples_por_fora && (
        <SimplesComparativoCard comp={resultado.simples_por_fora} ano={resultado.ano} />
      )}

      {resultado.regime === "simples_nacional" && (
        <SimplesGuiaCard ano={resultado.ano} />
      )}

      {resultado.memoria_calculo && <MemoriaCalculoCard m={resultado.memoria_calculo} r={resultado} />}

      <NarrativeCard r={resultado} />

      {resultado.irpj_csll_info && <IrpjCsllCard info={resultado.irpj_csll_info} />}

      {resultado.recomendacoes?.length > 0 && <RecomendacoesCard recs={resultado.recomendacoes} />}

      <ProjectionDetail r={resultado} ano={ano} setAno={setAno} />

      <BaseLegal />
    </div>
  );
}

/* ─────────────────────── GERAR ESTUDO ─── */

/* ─────────────────────────────────────────────── HERO ─── */
function HeroDelta({ r }: { r: SimulacaoResult }) {
  const aumento = r.economia_ou_acrescimo > 0;
  const diferencaAbs = Math.abs(r.economia_ou_acrescimo);
  const pctAbs = Math.abs(r.economia_percentual);

  const semafaro =
    pctAbs < 2  ? { label: "Impacto neutro", chip: "bg-amber-50 text-amber-700 border-amber-100", dot: "bg-amber-400" } :
    aumento     ? { label: "Aumento de carga", chip: "bg-red-50 text-red-700 border-red-100", dot: "bg-red-500" } :
                  { label: "Redução de carga", chip: "bg-emerald-50 text-emerald-700 border-emerald-100", dot: "bg-emerald-500" };

  // Sparkline data, backend já retorna projecao_2026_2033
  const sparkData = r.projecao_2026_2033.map((p) => ({
    ano: p.ano,
    percentual_sobre_valor: p.percentual_sobre_valor,
  }));
  const cronograma = CRONOGRAMA.find((c) => c.ano === r.ano);

  return (
    <div className="rounded-2xl overflow-hidden bg-white hairline">
      <div className="grid lg:grid-cols-12">
        <div className="lg:col-span-7 p-7 lg:p-9 border-r border-ink-100/70">
          <div className="flex items-center gap-2 mb-4">
            <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-[11px] font-semibold ${semafaro.chip}`}>
              <span className={`w-1.5 h-1.5 rounded-full ${semafaro.dot}`} />
              {semafaro.label}
            </span>
            <span className="text-[11.5px] text-ink-400 font-medium">
              em {r.ano} · operação de {brl(r.valor_operacao)}
            </span>
          </div>

          <div className="flex items-baseline gap-2">
            <span className={`font-display text-[64px] leading-none font-bold tab-num ${aumento ? "text-red-600" : "text-emerald-600"}`}>
              {aumento ? "+" : "−"}<NumberTicker value={diferencaAbs} />
            </span>
          </div>
          <div className="mt-2 text-ink-500 text-[14px]">
            por operação · <span className="font-semibold text-ink-700 tab-num">{aumento ? "+" : "−"}{pctAbs.toFixed(1)}%</span>
            <span className="ml-2 text-ink-400">{aumento ? "a mais" : "a menos"} que o sistema atual</span>
          </div>

          <div className="grid grid-cols-2 gap-5 mt-7 pt-6 border-t border-ink-100">
            <div>
              <div className="text-[11px] uppercase tracking-[0.08em] text-ink-400 font-semibold mb-1.5">Sistema atual</div>
              <div className="font-display text-[26px] font-bold text-ink-900 tab-num leading-tight">
                <NumberTicker value={r.sistema_atual.total} />
              </div>
              <div className="text-[12px] text-ink-500 mt-0.5 tab-num">
                {r.sistema_atual.percentual_sobre_valor.toFixed(2)}% do valor
              </div>
            </div>
            <div>
              <div className="text-[11px] uppercase tracking-[0.08em] text-brand-500 font-semibold mb-1.5">Novo sistema</div>
              <div className="font-display text-[26px] font-bold text-brand-800 tab-num leading-tight">
                <NumberTicker value={r.sistema_novo.total} />
              </div>
              <div className="text-[12px] text-brand-600 mt-0.5 tab-num">
                {r.sistema_novo.percentual_sobre_valor.toFixed(2)}% do valor
              </div>
            </div>
          </div>
        </div>

        <div className="lg:col-span-5 p-7 lg:p-9 mesh-bone">
          <div className="flex items-center justify-between">
            <div className="text-[11px] uppercase tracking-[0.10em] text-ink-500 font-semibold">Carga 2026 → 2033</div>
            <div className="text-[11px] font-mono text-ink-400 tab-num">% sobre operação</div>
          </div>
          <div className="mt-4">
            <Sparkline data={sparkData} currentAno={r.ano} w={420} h={130} />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="font-display text-2xl font-bold text-ink-900 tab-num">
              {r.sistema_novo.percentual_sobre_valor.toFixed(1)}%
            </span>
            <span className="text-[12.5px] text-ink-500">em {r.ano}{cronograma ? ` · ${cronograma.fase}` : ""}</span>
          </div>
          {r.reducao_setor_aplicada > 0 && (
            <div className="mt-3 inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-brand-50 border border-brand-100 text-[11px] text-brand-700 font-semibold">
              <svg width="10" height="10" viewBox="0 0 12 12" fill="none">
                <path d="M2 6l3 3 5-6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              Redução setorial {r.reducao_setor_aplicada.toFixed(0)}% · LC 214/2025
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

/* ─────────────────────────────────────────────── BREAKDOWN ─── */
function nomeFriendly(nome: string) {
  if (nome.startsWith("CBS")) return "CBS, Federal";
  if (nome.startsWith("IBS")) return "IBS, Estadual/Municipal";
  // ISS DEVE vir antes de IS, "ISS" começa com "IS" mas são tributos distintos:
  // ISS = imposto municipal sobre serviços (extingue em 2033)
  // IS  = Imposto Seletivo, "imposto do pecado" (bebidas, tabaco, veículos, etc.)
  if (nome.startsWith("ISS") && nome.includes("vigente")) return "ISS, Municipal (extingue em 2033)";
  if (nome.startsWith("ISS")) return "ISS, Municipal";
  if (nome.startsWith("IS ") || nome === "IS") return "IS, Imposto Seletivo";
  if (nome.startsWith("PIS")) return "PIS, Federal";
  if (nome.startsWith("COFINS")) return "COFINS, Federal";
  if (nome.startsWith("ICMS")) return nome.replace(/ICMS \((\w{2})\)/, "ICMS, Estadual ($1)");
  if (nome.startsWith("DAS")) return "DAS, Simples Nacional";
  return nome;
}

function Breakdown({ r }: { r: SimulacaoResult }) {
  const [showLegal, setShowLegal] = useState(false);
  const all = [...r.sistema_atual.detalhes, ...r.sistema_novo.detalhes];
  const max = Math.max(...all.map((i) => i.valor), 1);

  return (
    <div className="rounded-2xl bg-white hairline overflow-hidden">
      <div className="px-6 lg:px-7 pt-6 pb-4 flex items-start justify-between">
        <div>
          <div className="text-[11px] uppercase tracking-[0.10em] text-ink-500 font-semibold mb-0.5">Comparação detalhada</div>
          <h3 className="font-display text-[17px] font-bold text-ink-900 leading-tight">Tributo por tributo</h3>
        </div>
        <button
          onClick={() => setShowLegal((s) => !s)}
          className="text-[12px] font-medium text-ink-400 hover:text-brand-600 transition"
        >
          {showLegal ? "Ocultar detalhes técnicos" : "Detalhes técnicos"}
        </button>
      </div>

      <div className="grid lg:grid-cols-2 divide-y lg:divide-y-0 lg:divide-x divide-ink-100">
        <BreakdownColumn
          title="Sistema atual"
          subtitle="Como você paga hoje"
          total={r.sistema_atual.total}
          pct={r.sistema_atual.percentual_sobre_valor}
          detalhes={r.sistema_atual.detalhes}
          max={max}
          showLegal={showLegal}
          color="#5F6E84"
        />
        <BreakdownColumn
          title="Novo sistema"
          subtitle="LC 214/2025, IBS + CBS"
          total={r.sistema_novo.total}
          pct={r.sistema_novo.percentual_sobre_valor}
          detalhes={r.sistema_novo.detalhes}
          max={max}
          showLegal={showLegal}
          color="#01D1FF"
          highlight
        />
      </div>

      <div className="px-6 lg:px-7 py-3.5 border-t border-ink-100 bg-ink-50/40 text-[11.5px] text-ink-500 leading-relaxed flex gap-2">
        <span className="text-brand-400 shrink-0">ℹ️</span>
        <span>
          <strong className="text-ink-700">Cálculo “por fora”:</strong> no novo sistema, IBS e CBS são somados ao preço e calculados sobre uma base que exclui os demais tributos, diferente do ICMS/ISS atuais, que são “por dentro” (embutidos no preço). Compras e insumos da atividade geram crédito de IBS/CBS; uso/consumo pessoal não.
        </span>
      </div>
    </div>
  );
}

function BreakdownColumn({
  title, subtitle, total, pct, detalhes, max, showLegal, color, highlight,
}: {
  title: string; subtitle: string; total: number; pct: number;
  detalhes: DetalheTributo[]; max: number; showLegal: boolean; color: string; highlight?: boolean;
}) {
  return (
    <div className={`px-6 lg:px-7 py-6 ${highlight ? "bg-gradient-to-br from-brand-50/40 to-transparent" : ""}`}>
      <div className="flex items-baseline justify-between mb-1">
        <div>
          <div className={`text-[11px] uppercase tracking-[0.08em] font-semibold ${highlight ? "text-brand-600" : "text-ink-400"}`}>{title}</div>
          <div className="text-[12px] text-ink-500 mt-0.5">{subtitle}</div>
        </div>
        <div className="text-right">
          <div className={`font-display text-2xl font-bold tab-num ${highlight ? "text-brand-800" : "text-ink-900"}`}>{brl(total)}</div>
          <div className="text-[11.5px] text-ink-500 tab-num">{pct.toFixed(2)}% da operação</div>
        </div>
      </div>

      <ul className="mt-5 space-y-3">
        {detalhes.map((d, i) => d.separador ? (
          <li key={i} className="rounded-lg bg-brand-50 border border-brand-100 px-3 py-2">
            <div className="flex items-baseline justify-between gap-3 text-[13px]">
              <span className="text-brand-700 font-semibold">= {nomeFriendly(d.nome)}</span>
              <span className="font-bold text-brand-800 tab-num">{brl(d.valor)}</span>
            </div>
            {showLegal && d.formula && (
              <div className="mt-1 text-[10.5px] text-brand-600/80 font-mono leading-snug">{d.formula}</div>
            )}
          </li>
        ) : (
          <li key={i} className={d.informativo ? "opacity-60" : ""}>
            <div className="flex items-baseline justify-between gap-3 text-[13px]">
              <span className="text-ink-700">
                {nomeFriendly(d.nome)}
                {d.informativo && <span className="ml-1.5 text-[10px] font-normal text-ink-400">(não entra no total)</span>}
              </span>
              <span className="tab-num text-ink-500 shrink-0">
                <span className="text-ink-400">{d.aliquota_aplicada.toFixed(2)}%</span>
                <span className="mx-2 text-ink-200">·</span>
                <span className="font-semibold text-ink-800">{brl(d.valor)}</span>
              </span>
            </div>
            <div className="mt-1.5"><ValueBar value={d.valor} max={max} color={color} /></div>
            {showLegal && (
              <div className="mt-1 space-y-0.5">
                {d.formula && <div className="text-[10.5px] text-ink-500 font-mono leading-snug">{d.formula}</div>}
                <div className="text-[10.5px] text-ink-400 italic">{d.base_legal}</div>
              </div>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

/* ─────────────────────────────────────────── MEMÓRIA DE CÁLCULO ─── */
function pctBR(x: number) {
  return (x * 100).toFixed(2).replace(".", ",") + "%";
}

/** Alíquota de referência sem arredondar: no mínimo 2 casas (10,50%) e até 4 quando a alíquota tem (3,675%). */
function pctRef(x: number) {
  return (x * 100).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 4 }) + "%";
}

function MemoSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div>
      <div className="text-[11px] uppercase tracking-[0.08em] text-ink-400 font-semibold mb-2">{title}</div>
      <dl className="grid sm:grid-cols-2 gap-x-6 gap-y-0.5">{children}</dl>
    </div>
  );
}

function MemoRow({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-b border-ink-50 py-1">
      <dt className="text-[12.5px] text-ink-500">{k}</dt>
      <dd className="text-[12.5px] font-semibold text-ink-800 tab-num text-right">{v}</dd>
    </div>
  );
}

function MemoSteps({ title, detalhes, accent, showFormulas }: { title: string; detalhes: DetalheTributo[]; accent?: boolean; showFormulas?: boolean }) {
  return (
    <div>
      <div className={`text-[11px] uppercase tracking-[0.08em] font-semibold mb-2 ${accent ? "text-brand-600" : "text-ink-400"}`}>{title}</div>
      <ul className="divide-y divide-ink-100/70 rounded-xl border border-ink-100 overflow-hidden">
        {detalhes.map((d, i) => d.separador ? (
          <li key={i} className="px-4 py-3 bg-brand-50/80 border-l-4 border-brand-400">
            <div className="flex items-baseline justify-between gap-4">
              <span className="text-[13px] font-bold text-brand-800">= {nomeFriendly(d.nome)}</span>
              <span className="text-[13px] font-bold text-brand-900 tab-num">{brl(d.valor)}</span>
            </div>
            {showFormulas && d.formula && (
              <div className="mt-1.5 text-[10.5px] text-brand-600/80 font-mono leading-relaxed">{d.formula}</div>
            )}
          </li>
        ) : (
          <li key={i} className={`px-4 py-3 ${d.informativo ? "opacity-60" : ""}`}>
            <div className="flex items-baseline justify-between gap-4">
              <span className="text-[13px] font-semibold text-ink-800">{nomeFriendly(d.nome)}</span>
              <span className="text-right shrink-0">
                <span className="text-[12px] text-ink-400 tab-num">{d.aliquota_aplicada.toFixed(2)}%</span>
                <span className="mx-2 text-ink-200">·</span>
                <span className="text-[13px] font-bold text-ink-900 tab-num">{brl(d.valor)}</span>
              </span>
            </div>
            {showFormulas && d.formula && (
              <div className="mt-1.5 text-[10.5px] text-ink-400 font-mono leading-relaxed">{d.formula}</div>
            )}
            {d.informativo && (
              <div className="mt-1 text-[11px] text-ink-400">(informativo, não entra no total)</div>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

function MemoriaCalculoCard({ m, r }: { m: MemoriaCalculo; r: SimulacaoResult }) {
  const [open, setOpen] = useState(false);
  const [showFormulas, setShowFormulas] = useState(false);
  return (
    <div className="rounded-2xl bg-white hairline overflow-hidden">
      <button
        onClick={() => setOpen((s) => !s)}
        className="w-full px-6 lg:px-7 py-5 flex items-center justify-between text-left"
      >
        <div>
          <div className="text-[11px] uppercase tracking-[0.10em] text-ink-500 font-semibold mb-0.5">Transparência</div>
          <h3 className="font-display text-[17px] font-bold text-ink-900 leading-tight">Memória de cálculo</h3>
          <p className="text-[12.5px] text-ink-500 mt-0.5">Quanto cada tributo representa, para validar com seu contador.</p>
        </div>
        <span className={`shrink-0 ml-4 w-7 h-7 rounded-full bg-ink-50 border border-ink-200 flex items-center justify-center text-ink-500 text-lg leading-none transition-transform ${open ? "rotate-45" : ""}`}>+</span>
      </button>

      {open && (
        <div className="px-6 lg:px-7 pb-7 space-y-6 anim-in">
          <MemoSection title="Dados da simulação">
            <MemoRow k="Valor da operação" v={brl(m.valor_operacao)} />
            <MemoRow k="Regime" v={m.regime.replace(/_/g, " ")} />
            <MemoRow k="Setor" v={m.setor_nome} />
            {m.cenario_reducao && <MemoRow k="Cenário de enquadramento" v={m.cenario_reducao} />}
            <MemoRow k="Estado · Ano" v={`${m.uf} · ${m.ano}`} />
            <MemoRow k="Crédito de entrada" v={pctBR(m.percentual_credito_entrada)} />
            {m.faturamento_mensal != null && <MemoRow k="Faturamento mensal" v={brl(m.faturamento_mensal)} />}
            {m.despesas_mensais != null && <MemoRow k="Despesas mensais" v={brl(m.despesas_mensais)} />}
          </MemoSection>

          <MemoSteps title="Sistema atual, tributo a tributo" detalhes={r.sistema_atual.detalhes} showFormulas={showFormulas} />
          <MemoSteps title="Novo sistema (reforma), tributo a tributo" detalhes={r.sistema_novo.detalhes} accent showFormulas={showFormulas} />

          {/* Toggle fórmulas detalhadas */}
          <div className="flex items-center gap-3 pt-1">
            <button
              onClick={() => setShowFormulas((s) => !s)}
              className="text-[12px] font-medium text-ink-400 hover:text-brand-600 transition underline underline-offset-2 decoration-dotted"
            >
              {showFormulas ? "Ocultar fórmulas detalhadas" : "Ver fórmulas detalhadas (para contadores)"}
            </button>
          </div>

          {showFormulas && (
            <MemoSection title={`Alíquotas de referência em ${m.ano}`}>
              <MemoRow k="CBS (federal)" v={pctRef(m.cbs_percentual)} />
              <MemoRow k="IBS (estadual/municipal)" v={pctRef(m.ibs_percentual)} />
              <MemoRow k="ICMS ainda em vigor" v={pctBR(m.icms_fator)} />
              <MemoRow k="ISS ainda em vigor" v={pctBR(m.iss_fator)} />
              {m.reducao_setor > 0 && <MemoRow k="Redução setorial IBS/CBS" v={pctBR(m.reducao_setor)} />}
              <MemoRow k={`ICMS ${m.uf}`} v={pctBR(m.aliquota_icms_uf)} />
              {m.iss_setor > 0 && <MemoRow k="ISS do setor" v={pctBR(m.iss_setor)} />}
              <MemoRow k="PIS/COFINS" v={m.pis_cofins_ativo ? "Em vigor" : "Extintos"} />
            </MemoSection>
          )}

          {m.passos_irpj_csll.length > 0 && showFormulas && (
            <div>
              <div className="text-[11px] uppercase tracking-[0.08em] text-ink-400 font-semibold mb-2">IRPJ / CSLL, à parte (a reforma não altera)</div>
              <ul className="space-y-1.5">
                {m.passos_irpj_csll.map((p, i) => (
                  <li key={i} className="text-[12.5px] leading-snug">
                    <span className="font-semibold text-ink-700">{p.rotulo}: </span>
                    <span className="text-ink-500 font-mono">{p.formula}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {m.observacoes.length > 0 && (
            <ul className="pt-4 border-t border-ink-100 space-y-1.5">
              {m.observacoes.map((o, i) => (
                <li key={i} className="text-[11.5px] text-ink-400 leading-relaxed flex gap-2">
                  <span className="text-brand-400 shrink-0">•</span>{o}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}

/* ──────────────────────────── CASHBACK TRIBUTARIO ─── */
function CashbackTributarioCard({ reducao }: { reducao: number }) {
  const semCbsIbs = reducao >= 100;
  return (
    <div className="rounded-2xl bg-emerald-50 border border-emerald-200 px-6 py-5">
      <div className="text-[11px] uppercase tracking-[0.10em] text-emerald-700 font-semibold mb-1">
        Cashback tributário
      </div>
      <h3 className="font-display text-[16px] font-bold text-emerald-900 leading-tight mb-2">
        Devolução de CBS/IBS para famílias de baixa renda (CadÚnico)
      </h3>
      {semCbsIbs ? (
        <p className="text-[12.5px] text-emerald-800 leading-relaxed">
          Seu setor tem redução total (alíquota zero), então não há CBS/IBS a ser devolvido via cashback.
        </p>
      ) : (
        <>
          <p className="text-[12.5px] text-emerald-800 leading-relaxed">
            Para clientes pessoas físicas de famílias inscritas no CadÚnico (renda per capita de até meio salário mínimo),
            parte do CBS/IBS pago no consumo é devolvida, a CBS pela União e o IBS por Estados, DF e Municípios:
          </p>
          <ul className="mt-2 space-y-1 text-[12px] text-emerald-800 leading-relaxed list-none">
            <li>• Botijão de gás de até 13 kg, energia elétrica, água, esgoto, gás canalizado e telecomunicações: 100% da CBS e 20% do IBS</li>
            <li>• Demais consumos: 20% da CBS e 20% do IBS</li>
          </ul>
        </>
      )}
      <p className="mt-3 text-[11px] text-emerald-600 leading-snug">
        Base legal: LC 214/2025, Arts. 112 a 124 (percentuais no Art. 118). A devolução da CBS vale para o consumo a partir de janeiro de 2027 e a do IBS a partir de janeiro de 2029 (Art. 123).
      </p>
    </div>
  );
}

/* ────────────────────────────── SIMPLES NORMAL vs POR FORA ─── */
function SimplesComparativoCard({ comp, ano }: { comp: SimplesNacionalComparativo; ano: number }) {
  const iguais = comp.diferenca_custo === 0;

  return (
    <div className="rounded-2xl bg-white hairline overflow-hidden">
      <div className="px-6 lg:px-7 pt-6 pb-4 border-b border-ink-100/70">
        <div className="text-[11px] uppercase tracking-[0.10em] text-brand-500 font-semibold mb-0.5">
          Simples Nacional · {ano}
        </div>
        <h3 className="font-display text-[17px] font-bold text-ink-900 leading-tight">
          Normal vs Híbrido, qual vale mais para o seu negócio?
        </h3>
        <p className="text-[12.5px] text-ink-500 mt-1 leading-snug">
          A partir de 2027, empresas do Simples podem optar pelo regime Híbrido: recolher IBS e CBS
          separados do DAS pela alíquota plena, abrindo crédito integral para clientes B2B.
        </p>
      </div>

      {/* Estimativa + fim do crédito presumido */}
      {!iguais && (
        <div className="px-6 lg:px-7 pt-4 pb-0 space-y-2.5">
          <div className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3.5 flex gap-2.5">
            <span className="shrink-0 mt-0.5 text-amber-500 text-base">⚠️</span>
            <div className="space-y-1">
              <p className="text-[12px] text-amber-800 leading-relaxed">
                <strong className="font-semibold text-amber-900">Valores são ESTIMATIVAS, não é o que você vai pagar de fato.</strong>{" "}
                A regulamentação do CBS/IBS dentro do DAS ainda será publicada pelo CG-IBS. Os números reais poderão ser diferentes.
              </p>
              <p className="text-[11.5px] text-amber-700 leading-relaxed">
                <strong>Fim do crédito presumido de 9,25%:</strong> clientes no Lucro Real que compravam de você e usavam 9,25% de crédito de PIS/COFINS
                perderão esse benefício. No Simples Tradicional, o crédito passa a ser proporcional apenas ao CBS/IBS efetivo dentro do DAS, muito menor.
              </p>
            </div>
          </div>
        </div>
      )}

      {iguais ? (
        <div className="px-6 lg:px-7 py-5 text-[13px] text-ink-600">
          Em 2026, as duas opções são equivalentes, IBS/CBS estão em fase-teste simbólica.
        </div>
      ) : (
        <div className="grid sm:grid-cols-2 divide-y sm:divide-y-0 sm:divide-x divide-ink-100 mt-4">
          {/* ── Normal ── */}
          <div className="px-6 lg:px-7 py-6">
            <div className="text-[11px] uppercase tracking-[0.08em] text-ink-400 font-semibold mb-2">
              Simples Tradicional
            </div>
            <div className="font-display text-[28px] font-bold text-ink-900 tab-num leading-tight">
              {brl(comp.total_normal)}
            </div>
            <div className="text-[12px] text-ink-500 mt-0.5">tudo no DAS · menor complexidade</div>

            <div className="mt-5 pt-5 border-t border-ink-100">
              <div className="text-[11px] text-ink-500 mb-1 uppercase tracking-wide font-semibold">
                Crédito que seu cliente B2B recupera
              </div>
              <div className="font-display text-[20px] font-bold text-red-600 tab-num">
                Mínimo (~1% do valor)
              </div>
              <div className="text-[11px] text-ink-400 mt-0.5 leading-snug">
                CBS/IBS dentro do DAS com alíquota reduzida, crédito muito menor que o regime regular (LC 214/2025, Art. 47 §9)
              </div>
            </div>

            <div className="mt-4 rounded-xl bg-ink-50 border border-ink-100 px-4 py-3">
              <div className="text-[11px] font-semibold text-ink-700 mb-1">Quando é melhor</div>
              <p className="text-[11.5px] text-ink-500 leading-snug">{comp.quando_b2c}</p>
            </div>
          </div>

          {/* ── Híbrido ── */}
          <div className="px-6 lg:px-7 py-6 bg-gradient-to-br from-brand-50/50 to-transparent">
            <div className="text-[11px] uppercase tracking-[0.08em] text-brand-600 font-semibold mb-2">
              Simples Híbrido
            </div>
            <div className="font-display text-[28px] font-bold text-brand-800 tab-num leading-tight">
              {brl(comp.total_por_fora)}
            </div>
            <div className="text-[12px] text-brand-600 mt-0.5">
              DAS + CBS + IBS separados
              {comp.diferenca_custo > 0 && (
                <span className="ml-1.5 text-[11px] text-ink-400 font-normal">
                  (+{brl(comp.diferenca_custo)} vs tradicional)
                </span>
              )}
            </div>

            <div className="mt-5 pt-5 border-t border-brand-100/60">
              <div className="text-[11px] text-ink-500 mb-1 uppercase tracking-wide font-semibold">
                Crédito que seu cliente B2B recupera
              </div>
              <div className="font-display text-[20px] font-bold text-brand-700 tab-num">
                {brl(comp.credito_cliente_por_fora)}
              </div>
              <div className="text-[11px] text-ink-400 mt-0.5 leading-snug">
                crédito integral de IBS + CBS pela alíquota plena, igual ao regime regular
              </div>
            </div>

            <div className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2.5">
              <p className="text-[11px] text-red-700 leading-snug">
                <strong>Irretratabilidade:</strong> se usar ressarcimento em dinheiro do saldo credor, fica preso no Híbrido por até 2 anos mesmo que deixe de ser vantajoso.
              </p>
            </div>

            <div className="mt-3 rounded-xl bg-brand-50 border border-brand-100 px-4 py-3">
              <div className="text-[11px] font-semibold text-brand-700 mb-1">Quando é melhor</div>
              <p className="text-[11.5px] text-brand-800 leading-snug">{comp.quando_b2b}</p>
            </div>
          </div>
        </div>
      )}

    </div>
  );
}

/* ─────────────── SIMPLES, JANELA DECISAO + OBRIGACOES ────────── */
function SimplesGuiaCard({ ano }: { ano: number }) {
  if (ano < 2027) return null;

  return (
    <div className="rounded-2xl bg-white hairline overflow-hidden">
      <div className="px-6 lg:px-7 pt-5 pb-4 border-b border-ink-100/70 flex items-start gap-3">
        <span className="text-2xl shrink-0">📋</span>
        <div>
          <div className="text-[11px] uppercase tracking-[0.10em] text-amber-600 font-semibold mb-0.5">
            Simples Nacional · Ação Necessária
          </div>
          <h3 className="font-display text-[16px] font-bold text-ink-900 leading-tight">
            Decisão e obrigações antes de 2027
          </h3>
        </div>
      </div>

      <div className="p-6 lg:p-7 space-y-5">
        {/* Janela de decisão */}
        <div>
          <div className="text-[11px] font-semibold text-ink-500 uppercase tracking-wide mb-2">
            Janela de decisão, Tradicional ou Híbrido
          </div>
          <div className="space-y-2">
            {[
              { prazo: "Set/2026 (encerrada)", desc: "Foi a janela para optar pelo regime regular de IBS e CBS no semestre de jan a jun de 2027 (LC 123, Art. 13, § 10). Quem não optou segue no DAS comum nesse semestre.", urgente: false },
              { prazo: "Mar/2027 (próxima janela)", desc: "Define a opção para o semestre de jul a dez de 2027. A opção é irretratável no semestre.", urgente: true },
              { prazo: "Semestral", desc: "Depois disso, uma janela a cada seis meses: setembro (para o semestre iniciado em janeiro) e março (para o iniciado em julho).", urgente: false },
            ].map(({ prazo, desc, urgente }) => (
              <div key={prazo} className={`rounded-lg px-3.5 py-2.5 flex gap-3 items-start ${urgente ? "bg-amber-50 border border-amber-200" : "bg-ink-50 border border-ink-100"}`}>
                <span className={`text-[11px] font-bold shrink-0 mt-0.5 ${urgente ? "text-amber-700" : "text-ink-500"}`}>{prazo}</span>
                <span className={`text-[12px] leading-snug ${urgente ? "text-amber-800" : "text-ink-600"}`}>{desc}</span>
              </div>
            ))}
          </div>
          <p className="text-[11px] text-ink-400 mt-2 leading-snug">
            Condição obrigatória: empresa sem débitos fiscais em aberto. A Receita Federal antecipou notificações de exclusão em 2026.
          </p>
        </div>

        {/* Novas obrigações */}
        <div>
          <div className="text-[11px] font-semibold text-ink-500 uppercase tracking-wide mb-2">
            Novas obrigações acessórias
          </div>
          <div className="space-y-1.5">
            {[
              { prazo: "01/09/2026", label: "Emissor Nota Fiscal Nacional", desc: "ME e EPP passam a emitir NF pelo sistema nacional unificado." },
              { prazo: "Jan/2027", label: "Destaque de CBS e IBS na NF", desc: "Obrigatório em toda nota, inclusive no Simples Tradicional." },
              { prazo: "Jan/2027", label: "NBS, Nomenclatura Brasileira de Serviços", desc: "Novo campo que classifica o tipo de serviço. Erros afetam o crédito do comprador." },
              { prazo: "Jan/2027", label: "cClassTrib, Código de Classificação Tributária", desc: "Identidade da operação para o Fisco. Obrigatório em toda NF-e." },
            ].map(({ prazo, label, desc }) => (
              <div key={label} className="flex gap-3 items-start bg-ink-50 rounded-lg px-3.5 py-2.5">
                <span className="text-[10px] font-semibold text-brand-600 shrink-0 mt-0.5 min-w-[56px]">{prazo}</span>
                <div>
                  <div className="text-[12px] font-semibold text-ink-800">{label}</div>
                  <div className="text-[11px] text-ink-500 leading-snug">{desc}</div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Globalização de receitas */}
        <div className="rounded-xl bg-amber-50 border border-amber-200 px-4 py-3.5">
          <div className="text-[11.5px] font-semibold text-amber-900 mb-1">Globalização de Receitas, novo risco ao limite</div>
          <p className="text-[11.5px] text-amber-800 leading-relaxed">
            A Receita Federal passará a somar o faturamento de outras fontes para verificar o limite de R$ 4,8 mi:
            faturamento do sócio como autônomo (PF), outros CNPJs em que o sócio é administrador, taxas adicionais cobradas ao cliente,
            aluguel de equipamentos e receitas de licenciamento ligadas à atividade.
          </p>
        </div>

        {/* Checklist rápido */}
        <div>
          <div className="text-[11px] font-semibold text-ink-500 uppercase tracking-wide mb-2">
            Checklist antes de setembro/2026
          </div>
          <div className="space-y-1">
            {[
              "Quitar todos os débitos fiscais (obrigatório para exercer a opção)",
              "Mapear perfil da clientela: % B2B x B2C, clientes PJ precisam de crédito?",
              "Simular com o contador: Tradicional vs Híbrido (carga x competitividade)",
              "Atualizar software de NF para o Emissor Nacional (obrigatório a partir de 01/09/2026)",
              "Verificar NBS e cClassTrib corretos para cada serviço/produto",
              "Revisar contratos B2B, fim do crédito presumido de 9,25% pode pressionar preços",
            ].map((item) => (
              <div key={item} className="flex gap-2 items-start text-[12px] text-ink-600 leading-snug">
                <span className="text-ink-400 shrink-0 mt-0.5">☐</span>
                <span>{item}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

/* ─────────────────────────────────────────────── NARRATIVE ─── */
function NarrativeCard({ r }: { r: SimulacaoResult }) {
  return (
    <div className="rounded-2xl bg-brand-800 mesh-navy text-ink-100 px-7 py-7 overflow-hidden relative">
      <div className="absolute right-6 top-1/2 -translate-y-1/2 opacity-[0.13] pointer-events-none">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/conflex-c.png" alt="" className="h-[240px] w-auto block" />
      </div>
      <div className="relative">
        <div className="flex flex-wrap gap-2 mb-4 text-[11px]">
          <Chip label="Setor" value={r.setor_nome} />
          <Chip label="Regime" value={r.regime.replace(/_/g, " ")} />
          <Chip label="UF" value={r.uf} />
          <Chip label="Ano" value={r.ano} />
          {r.memoria_calculo?.cenario_reducao && (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-amber-400/15 border border-amber-300/30 text-amber-200 font-medium">
              Cenário: {r.memoria_calculo.cenario_reducao}
            </span>
          )}
          {r.reducao_setor_aplicada > 0 && (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-brand-400/20 border border-brand-400/30 text-brand-200 font-medium">
              Redução {r.reducao_setor_aplicada.toFixed(0)}% · LC 214/2025
            </span>
          )}
        </div>
        <p className="text-[15px] leading-[1.6] text-ink-100 max-w-3xl">{r.narrativa}</p>
        <div className="mt-4 text-[11.5px] text-brand-300 font-medium">{r.descricao_ano}</div>
      </div>
    </div>
  );
}

/* ─────────────────────────────────────────────── PROJECTION ─ */
function ProjectionDetail({ r, ano, setAno }: { r: SimulacaoResult; ano: number; setAno: (n: number) => void }) {
  return (
    <div className="rounded-2xl bg-white hairline px-6 lg:px-7 py-6">
      <div className="text-[11px] uppercase tracking-[0.10em] text-ink-500 font-semibold mb-0.5">Projeção ano a ano</div>
      <h3 className="font-display text-[17px] font-bold text-ink-900 leading-tight mb-4">
        Como sua carga evolui de 2026 a 2033
      </h3>
      <div className="overflow-x-auto -mx-1">
        <table className="w-full text-[13px]">
          <thead>
            <tr className="text-[10.5px] uppercase tracking-[0.08em] text-ink-400 font-semibold">
              <th className="text-left py-2 px-2">Ano</th>
              <th className="text-left py-2 px-2 hidden sm:table-cell">Fase</th>
              <th className="text-right py-2 px-2">Total</th>
              <th className="text-right py-2 px-2">% op.</th>
              <th className="text-right py-2 px-2">Δ vs atual</th>
            </tr>
          </thead>
          <tbody>
            {r.projecao_2026_2033.map((p) => {
              const ativo = p.ano === ano;
              const negativa = p.diferenca < 0;
              return (
                <tr
                  key={p.ano}
                  onClick={() => setAno(p.ano)}
                  className={`cursor-pointer border-t border-ink-100 transition ${ativo ? "bg-brand-50/50 font-semibold" : "hover:bg-ink-50"}`}
                >
                  <td className="py-2.5 px-2 tab-num">
                    <span className={ativo ? "text-brand-700" : "text-ink-700"}>{p.ano}</span>
                    {p.ano >= 2027 && <sup className="ml-0.5 text-amber-500 text-[9px] font-bold">Estimativa</sup>}
                    {ativo && <span className="ml-1.5 text-brand-400">●</span>}
                  </td>
                  <td className="py-2.5 px-2 text-ink-500 hidden sm:table-cell">{p.descricao}</td>
                  <td className="py-2.5 px-2 text-right tab-num text-ink-900">{brl(p.total_sistema_novo)}</td>
                  <td className="py-2.5 px-2 text-right tab-num text-ink-500">{p.percentual_sobre_valor.toFixed(2)}%</td>
                  <td className={`py-2.5 px-2 text-right tab-num font-semibold ${negativa ? "text-emerald-600" : "text-red-600"}`}>
                    {p.diferenca > 0 ? "+" : ""}{brl(p.diferenca)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-ink-400 mt-3 pt-3 border-t border-ink-100">
        <span className="font-semibold text-amber-600">Estimativa</span> Anos 2027-2033: valores estimados com alíquotas de referência provisórias
        (CBS 10,5% + IBS 17,5% = 28%; a CBS de 2027 já foi fixada pelo Senado em 10,5%), sujeitas a fixação anual pelo Senado Federal com cálculo do TCU (Arts. 18 e 349).
        Cronograma da transição: LC 214/2025, Arts. 342 a 348; fixação das alíquotas de referência: Arts. 349 a 369.
      </p>
    </div>
  );
}

/* ─────────────────────────────────────────────── FATOR R ─── */
function FatorRCard({ info }: { info: FatorRInfo }) {
  const semFolha = info.fator_r_calculado == null;
  return (
    <div className="rounded-2xl border border-amber-200 bg-amber-50 p-5 space-y-3">
      <div className="flex items-start gap-2">
        <span className="text-amber-600 text-lg mt-0.5">⚖️</span>
        <div>
          <h4 className="font-semibold text-amber-900 text-[14px]">Fator R, Qual Anexo do Simples se aplica?</h4>
          <p className="text-[12.5px] text-amber-800 mt-0.5 leading-relaxed">{info.mensagem}</p>
        </div>
      </div>

      {semFolha && info.cenario_iii && info.cenario_v && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div className="rounded-lg border border-green-200 bg-white px-3 py-3">
            <div className="text-[11.5px] font-semibold text-green-700 mb-1">Cenário A, Fator R ≥ 28% → Anexo III</div>
            <div className="text-[20px] font-bold text-green-800 tab-num">{brl(info.cenario_iii.total)}</div>
            <div className="text-[11px] text-green-600">Alíquota efetiva: {info.cenario_iii.aliquota_efetiva.toFixed(2)}%</div>
          </div>
          <div className="rounded-lg border border-orange-200 bg-white px-3 py-3">
            <div className="text-[11.5px] font-semibold text-orange-700 mb-1">Cenário B, Fator R &lt; 28% → Anexo V</div>
            <div className="text-[20px] font-bold text-orange-800 tab-num">{brl(info.cenario_v.total)}</div>
            <div className="text-[11px] text-orange-600">Alíquota efetiva: {info.cenario_v.aliquota_efetiva.toFixed(2)}%</div>
          </div>
        </div>
      )}
    </div>
  );
}

/* ─────────────────────────────────────────────── IRPJ/CSLL ─ */
function IrpjCsllCard({ info }: { info: IrpjCsllInfo }) {
  if (info.incluido_no_das) {
    return (
      <div className="rounded-2xl border border-green-200 bg-green-50 px-5 py-4 flex items-start gap-3">
        <span className="text-xl shrink-0 mt-0.5">✅</span>
        <div>
          <p className="font-semibold text-green-800 text-[14px]">IRPJ e CSLL já incluídos no DAS</p>
          <p className="text-[12.5px] text-green-700 mt-1">{info.mensagem_leigo}</p>
        </div>
      </div>
    );
  }
  if (info.estimavel) {
    const totalPct = (info.irpj_percentual ?? 0) + (info.csll_percentual ?? 0);
    const totalVal = (info.irpj_estimado ?? 0) + (info.csll_estimado ?? 0);
    return (
      <div className="rounded-2xl border border-amber-200 bg-amber-50 px-5 py-4 space-y-3">
        <div className="flex items-start gap-3">
          <span className="text-xl shrink-0 mt-0.5">⚠️</span>
          <div>
            <p className="font-semibold text-amber-900 text-[14px]">
              IRPJ e CSLL <span className="underline decoration-dotted">não estão incluídos</span>
            </p>
            <p className="text-[12.5px] text-amber-800 mt-1 leading-relaxed">
              A Reforma não extingue o <TooltipGlossario termo="irpj">IRPJ</TooltipGlossario> e a <TooltipGlossario termo="csll">CSLL</TooltipGlossario>.
              Eles continuam sendo apurados sobre o lucro, separadamente.
            </p>
          </div>
        </div>
        <div className="rounded-lg border border-amber-200 bg-white/70 px-4 py-3 grid grid-cols-3 gap-2 text-xs">
          <div className="rounded bg-amber-100 px-3 py-2 text-center">
            <p className="text-amber-700 font-medium">IRPJ</p>
            <p className="text-amber-900 font-bold mt-0.5 tab-num">≈ {brl(info.irpj_estimado ?? 0)}</p>
            <p className="text-amber-600 text-[10px] tab-num">{(info.irpj_percentual ?? 0).toFixed(2)}%</p>
          </div>
          <div className="rounded bg-amber-100 px-3 py-2 text-center">
            <p className="text-amber-700 font-medium">CSLL</p>
            <p className="text-amber-900 font-bold mt-0.5 tab-num">≈ {brl(info.csll_estimado ?? 0)}</p>
            <p className="text-amber-600 text-[10px] tab-num">{(info.csll_percentual ?? 0).toFixed(2)}%</p>
          </div>
          <div className="rounded bg-amber-200 px-3 py-2 text-center">
            <p className="text-amber-700 font-medium">Total</p>
            <p className="text-amber-900 font-bold mt-0.5 tab-num">≈ {brl(totalVal)}</p>
            <p className="text-amber-600 text-[10px] tab-num">{totalPct.toFixed(2)}%</p>
          </div>
        </div>
        {info.mensagem_leigo && (
          <p className="text-[11.5px] text-amber-800 leading-relaxed">{info.mensagem_leigo}</p>
        )}
      </div>
    );
  }
  return (
    <div className="rounded-2xl border border-amber-200 bg-amber-50 px-5 py-4 flex items-start gap-3">
      <span className="text-xl shrink-0 mt-0.5">⚠️</span>
      <div>
        <p className="font-semibold text-amber-900 text-[14px]">IRPJ e CSLL não estão incluídos</p>
        <p className="text-[12.5px] text-amber-800 mt-1">{info.mensagem_leigo}</p>
      </div>
    </div>
  );
}

/* ─────────────────────────────────────────────── RECS ──── */
function RecomendacoesCard({ recs }: { recs: RecomendacaoItem[] }) {
  const PRIO = {
    alta:  { chip: "bg-red-50 text-red-700 border-red-100",       label: "Prioridade alta" },
    media: { chip: "bg-amber-50 text-amber-700 border-amber-100", label: "Prioridade média" },
    baixa: { chip: "bg-ink-100 text-ink-600 border-ink-200",      label: "Acompanhamento" },
  } as const;
  return (
    <div className="rounded-2xl bg-white hairline px-6 lg:px-7 py-6">
      <div className="text-[11px] uppercase tracking-[0.10em] text-ink-500 font-semibold mb-0.5">O que fazer agora</div>
      <h3 className="font-display text-[17px] font-bold text-ink-900 leading-tight mb-4">Próximos passos recomendados</h3>
      <ul className="grid sm:grid-cols-2 gap-3">
        {recs.map((r, i) => {
          const p = PRIO[r.prioridade];
          return (
            <li key={i} className="rounded-xl bg-ink-50/60 hairline p-4 flex gap-3">
              <div className="w-9 h-9 shrink-0 rounded-lg bg-white shadow-sm flex items-center justify-center text-[18px]">{r.icone}</div>
              <div className="min-w-0 flex-1">
                <span className={`inline-block text-[10px] font-semibold uppercase tracking-wider px-1.5 py-0.5 rounded-md border ${p.chip} mb-1`}>{p.label}</span>
                <div className="text-[13.5px] font-semibold text-ink-900 leading-tight">{r.titulo}</div>
                <p className="text-[12.5px] text-ink-500 leading-relaxed mt-1">{r.texto}</p>
              </div>
            </li>
          );
        })}
      </ul>
      <div className="mt-4 pt-4 border-t border-ink-100 text-[11.5px] text-ink-400">
        Simulação informativa. Consulte seu contador antes de tomar decisões estratégicas.
      </div>
    </div>
  );
}

/* ─────────────────────────────────────────────── BASE LEGAL ─── */
function BaseLegal() {
  const items = [
    { code: "LC 214/2025", label: "CBS, IBS, IS e cronograma 2026-2033" },
    { code: "EC 132/2023", label: "Reforma constitucional, IVA Dual" },
    { code: "LC 123/2006", label: "Simples Nacional e MEI" },
    { code: "LC 116/2003", label: "ISS (vigente até extinção gradual)" },
  ];
  return (
    <div className="rounded-2xl bg-white hairline px-6 lg:px-7 py-6">
      <div className="text-[11px] uppercase tracking-[0.10em] text-ink-500 font-semibold mb-0.5">Base legal</div>
      <h3 className="font-display text-[15px] font-bold text-ink-900 leading-tight mb-4">Marcos legais utilizados nos cálculos</h3>
      <ul className="grid sm:grid-cols-2 gap-x-6 gap-y-2.5">
        {items.map((i) => (
          <li key={i.code} className="flex items-baseline gap-3">
            <span className="font-mono text-[11.5px] font-semibold text-brand-700 tab-num">{i.code}</span>
            <span className="text-[12.5px] text-ink-600">{i.label}</span>
          </li>
        ))}
      </ul>
      <p className="mt-4 pt-4 border-t border-ink-100 text-[11.5px] text-ink-400 leading-relaxed">
        Alíquotas de referência do IBS (17,5%) e da CBS (10,5%, já fixada pelo Senado para 2027) são projeções do simulador para os demais anos, sujeitas a resolução do Senado Federal com cálculo do TCU (LC 214/2025, Arts. 18 e 349).
      </p>
    </div>
  );
}
