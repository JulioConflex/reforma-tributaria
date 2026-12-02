"use client";

import { useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import type { Setor } from "./types";
import { CurrencyField, FieldLabel, brl, parseBRL } from "./ui";
import TooltipGlossario from "./TooltipGlossario";

export type ModoCredito = "automatico" | "personalizado";
type Origem = "inicial" | "manual" | "assistente";
type Efeito = "gera" | "limitado" | "nao_gera";

const CREDITO_INICIAL = 40;

interface Categoria {
  id: string;
  efeito: Efeito;
  titulo: string;
  dica: string;
  base: string;
}

/* Regras de crédito de CBS/IBS (LC 214/2025) aplicadas a cada tipo de compra. */
const CATEGORIAS: Categoria[] = [
  {
    id: "mercadorias", efeito: "gera",
    titulo: "Mercadorias para revenda e matérias-primas",
    dica: "De fornecedor do regime regular, com nota fiscal e CBS/IBS destacado.",
    base: "Art. 47",
  },
  {
    id: "utilidades", efeito: "gera",
    titulo: "Energia, água, telecom, internet e frete",
    dica: "Usados na atividade da empresa.",
    base: "Art. 47",
  },
  {
    id: "servicos", efeito: "gera",
    titulo: "Serviços de terceiros e aluguel de empresas",
    dica: "Contabilidade, marketing, TI, manutenção e aluguel comercial de pessoa jurídica.",
    base: "Art. 47",
  },
  {
    id: "capital", efeito: "gera",
    titulo: "Máquinas, equipamentos e veículos da atividade",
    dica: "Use a média mensal dos investimentos do ano. O crédito é integral e imediato.",
    base: "Art. 108",
  },
  {
    id: "hibrido", efeito: "gera",
    titulo: "Fornecedores do Simples Híbrido",
    dica: "Optantes que recolhem CBS/IBS pelo regime regular geram crédito integral.",
    base: "Art. 41, §3",
  },
  {
    id: "simples", efeito: "limitado",
    titulo: "Fornecedores do Simples (DAS comum)",
    dica: "O crédito fica limitado ao CBS/IBS que o fornecedor devia no Simples, em regra pequeno. Não entra na conta.",
    base: "Art. 47, §9",
  },
  {
    id: "folha", efeito: "nao_gera",
    titulo: "Folha de pagamento e encargos",
    dica: "Não há CBS/IBS embutido nesses custos.",
    base: "",
  },
  {
    id: "informal", efeito: "nao_gera",
    titulo: "Compras sem nota ou de pessoa física",
    dica: "Sem CBS/IBS destacado não há crédito. Aluguel pago a pessoa física só gera crédito se o locador for contribuinte.",
    base: "Arts. 47 e 251",
  },
  {
    id: "pessoal", efeito: "nao_gera",
    titulo: "Uso e consumo pessoal",
    dica: "Joias, obras de arte, bebidas alcoólicas, tabaco, armas, recreação, estética e bens fornecidos a sócios e empregados (há exceções no §3º).",
    base: "Art. 57",
  },
];

const GRUPOS: { efeito: Efeito; titulo: string; chip: string; barra: string }[] = [
  { efeito: "gera", titulo: "Geram crédito", chip: "bg-emerald-50 text-emerald-700 border-emerald-100", barra: "bg-emerald-500" },
  { efeito: "limitado", titulo: "Crédito limitado", chip: "bg-amber-50 text-amber-700 border-amber-100", barra: "bg-amber-400" },
  { efeito: "nao_gera", titulo: "Não geram crédito", chip: "bg-ink-100 text-ink-500 border-ink-200", barra: "bg-ink-300" },
];

const TEXTO_ORIGEM: Record<Origem, string> = {
  inicial: `Ponto de partida de ${CREDITO_INICIAL}%. Calcule pelas suas compras para personalizar.`,
  manual: "Informado manualmente.",
  assistente: "Calculado pelo assistente com as compras informadas.",
};

const fmtPct = (n: number) => `${n.toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`;

interface Props {
  modo: ModoCredito;
  onModo: (m: ModoCredito) => void;
  valor: number;
  onValor: (n: number) => void;
  faturamentoAnual: number;
  setor?: Setor;
  padroes: { rotulo: string; pct: number }[];
}

export default function CreditoEntrada({ modo, onModo, valor, onValor, faturamentoAnual, setor, padroes }: Props) {
  const [aberto, setAberto] = useState(false);
  const [compras, setCompras] = useState<Record<string, string>>({});
  const [origem, setOrigem] = useState<Origem | null>(null);

  useEffect(() => {
    if (!aberto) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setAberto(false); };
    document.addEventListener("keydown", onKey);
    const anterior = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = anterior;
    };
  }, [aberto]);

  const reducaoVenda = setor?.reducao_aliquota;
  const calc = useMemo(() => {
    const por: Record<Efeito, number> = { gera: 0, limitado: 0, nao_gera: 0 };
    for (const c of CATEGORIAS) por[c.efeito] += parseBRL(compras[c.id] ?? "");
    const total = por.gera + por.limitado + por.nao_gera;
    const fatMensal = faturamentoAnual / 12;
    const reducao = Math.min(1, Math.max(0, reducaoVenda ?? 0));
    const denom = fatMensal * (1 - reducao);
    const bruto = denom > 0 ? (por.gera / denom) * 100 : 0;
    return { por, total, fatMensal, reducao, denom, bruto, pct: Math.min(100, bruto) };
  }, [compras, faturamentoAnual, reducaoVenda]);

  const personalizar = () => {
    if (origem === null) {
      onValor(CREDITO_INICIAL);
      setOrigem("inicial");
    }
    onModo("personalizado");
  };

  const alterarValor = (n: number) => {
    onValor(Math.max(0, Math.min(100, Math.round(n) || 0)));
    setOrigem("manual");
  };

  const aplicar = () => {
    onValor(Math.round(calc.pct));
    setOrigem("assistente");
    onModo("personalizado");
    setAberto(false);
  };

  const semFaturamento = faturamentoAnual <= 0;
  const aliquotaZero = calc.reducao >= 1;
  const creditoVedado = Boolean(setor?.credito_vedado);
  const formula = calc.reducao > 0
    ? `${brl(calc.por.gera)} ÷ (${brl(calc.fatMensal)} × ${fmtPct((1 - calc.reducao) * 100)})`
    : `${brl(calc.por.gera)} ÷ ${brl(calc.fatMensal)}`;

  return (
    <div className="mb-4">
      <FieldLabel>
        <TooltipGlossario termo="credito_entrada">Crédito de entrada</TooltipGlossario>
      </FieldLabel>

      {modo === "automatico" ? (
        <div className="rounded-lg bg-brand-50 border border-brand-100 px-3.5 py-3">
          <div className="flex items-start justify-between gap-3">
            <div className="text-[12.5px] text-brand-700 leading-snug flex-1">
              <div className="font-semibold mb-1">Padrão do sistema por regime</div>
              <ul className="space-y-0.5">
                {padroes.map((p) => (
                  <li key={p.rotulo} className="flex justify-between gap-6 tab-num">
                    <span>{p.rotulo}</span>
                    <strong className="text-brand-800">{p.pct}%</strong>
                  </li>
                ))}
              </ul>
            </div>
            <button
              onClick={personalizar}
              className="text-[12px] font-semibold text-brand-600 hover:text-brand-700 whitespace-nowrap"
            >
              Personalizar
            </button>
          </div>
          <p className="text-[11px] text-ink-500 mt-2 leading-snug">
            Estimativas genéricas, não são regra da Receita. Personalize para refletir as compras reais da empresa.
          </p>
        </div>
      ) : (
        <div>
          <div className="flex items-center justify-between mb-1.5">
            <div className="text-[13px] font-semibold text-ink-700 tab-num">{valor}%</div>
            <button
              onClick={() => onModo("automatico")}
              className="text-[11px] font-medium text-ink-400 hover:text-ink-700"
            >
              Voltar a automático
            </button>
          </div>
          <div className="flex items-center gap-3">
            <input
              type="range" min={0} max={100} step={1} value={valor}
              onChange={(e) => alterarValor(parseInt(e.target.value))}
              className="rng w-full"
              aria-label="Crédito de entrada em porcentagem"
            />
            <div className="relative w-20 shrink-0">
              <input
                type="number" min={0} max={100} step={1} value={valor}
                onChange={(e) => alterarValor(Number(e.target.value))}
                className="w-full rounded-lg border border-ink-200 bg-white px-2.5 py-1.5 pr-6 text-[13px] text-ink-900 tab-num focus:outline-none focus:border-brand-400 focus:ring-2 focus:ring-brand-100"
                aria-label="Crédito de entrada, valor exato"
              />
              <span className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[12px] text-ink-400 pointer-events-none">%</span>
            </div>
          </div>
          {origem && <p className="text-[11.5px] text-ink-400 mt-1.5 leading-snug">{TEXTO_ORIGEM[origem]}</p>}
          <button
            onClick={() => setAberto(true)}
            className="mt-2.5 w-full inline-flex items-center justify-center gap-2 rounded-lg border border-brand-200 bg-brand-50 hover:bg-brand-100 text-brand-700 text-[12.5px] font-semibold py-2 transition-colors"
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <rect x="4" y="2" width="16" height="20" rx="2" />
              <line x1="8" y1="6" x2="16" y2="6" />
              <line x1="8" y1="11" x2="8.01" y2="11" /><line x1="12" y1="11" x2="12.01" y2="11" /><line x1="16" y1="11" x2="16.01" y2="11" />
              <line x1="8" y1="15" x2="8.01" y2="15" /><line x1="12" y1="15" x2="12.01" y2="15" /><line x1="16" y1="15" x2="16.01" y2="15" />
            </svg>
            Calcular pelas minhas compras
          </button>
          <p className="text-[11.5px] text-ink-400 mt-2 leading-snug">
            Vale igual para Lucro Presumido e Lucro Real, que são regime regular de CBS/IBS e têm o mesmo direito a crédito. Simples e MEI ficam sem crédito.
          </p>
          {creditoVedado && (
            <p className="text-[11.5px] text-amber-700 mt-1.5 leading-snug">
              Neste setor o sistema considera o crédito sobre insumos vedado (regime específico), então o valor não altera o CBS/IBS.
            </p>
          )}
        </div>
      )}

      {aberto && createPortal(
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ink-900/60 backdrop-blur-sm"
          onMouseDown={(e) => { if (e.target === e.currentTarget) setAberto(false); }}
          role="dialog"
          aria-modal="true"
          aria-labelledby="credito-assistente-titulo"
        >
          <div className="w-full max-w-2xl rounded-2xl bg-white shadow-2xl flex flex-col max-h-[90vh] overflow-hidden">
            <div className="flex items-start justify-between gap-4 px-4 sm:px-6 py-4 border-b border-ink-100">
              <div>
                <div id="credito-assistente-titulo" className="font-display font-bold text-[17px] text-ink-900">
                  Calcular meu crédito de entrada
                </div>
                <div className="text-[12px] text-ink-500 mt-0.5 leading-snug">
                  Informe a média mensal de cada tipo de compra. Os artigos citados são da LC 214/2025.
                </div>
              </div>
              <button
                onClick={() => setAberto(false)}
                className="w-8 h-8 shrink-0 flex items-center justify-center rounded-lg text-ink-400 hover:text-ink-700 hover:bg-ink-100 transition-colors"
                aria-label="Fechar"
              >
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" />
                </svg>
              </button>
            </div>

            <div className="overflow-y-auto px-4 sm:px-6 py-5 space-y-5 flex-1">
              {semFaturamento && (
                <div className="rounded-xl bg-amber-50 border border-amber-200 px-4 py-3 text-[12.5px] text-amber-800">
                  Informe o faturamento anual no formulário do comparador para calcular o percentual.
                </div>
              )}
              {aliquotaZero && !semFaturamento && (
                <div className="rounded-xl bg-amber-50 border border-amber-200 px-4 py-3 text-[12.5px] text-amber-800">
                  O setor selecionado tem alíquota zero na venda, então não há CBS/IBS a compensar e o crédito não altera o resultado.
                </div>
              )}
              {creditoVedado && (
                <div className="rounded-xl bg-amber-50 border border-amber-200 px-4 py-3 text-[12.5px] text-amber-800">
                  Neste setor o sistema considera o crédito sobre insumos vedado (regime específico), então o valor não altera o CBS/IBS.
                </div>
              )}

              {GRUPOS.map((g) => (
                <div key={g.efeito}>
                  <div className="flex items-center gap-2 mb-2">
                    <span className={`inline-flex items-center px-2 py-0.5 rounded-full border text-[10.5px] font-semibold uppercase tracking-wider ${g.chip}`}>
                      {g.titulo}
                    </span>
                  </div>
                  <ul className="space-y-3">
                    {CATEGORIAS.filter((c) => c.efeito === g.efeito).map((c) => (
                      <li key={c.id} className="grid grid-cols-[1fr_8.5rem] sm:grid-cols-[1fr_10rem] gap-3 items-start">
                        <div>
                          <div className="text-[13px] font-medium text-ink-800 leading-snug">
                            {c.titulo}
                            {c.base && (
                              <span className="ml-2 align-middle inline-block px-1.5 py-0.5 rounded bg-ink-100 text-ink-500 text-[10px] font-semibold uppercase tracking-wide">
                                {c.base}
                              </span>
                            )}
                          </div>
                          <div className="text-[11.5px] text-ink-400 mt-0.5 leading-snug">{c.dica}</div>
                        </div>
                        <CurrencyField
                          value={compras[c.id] ?? ""}
                          onChange={(v) => setCompras((s) => ({ ...s, [c.id]: v }))}
                        />
                      </li>
                    ))}
                  </ul>
                </div>
              ))}

              {calc.total > 0 && (
                <div>
                  <div className="flex h-2 rounded-full overflow-hidden bg-ink-100" aria-hidden="true">
                    {GRUPOS.map((g) => (
                      <div key={g.efeito} className={g.barra} style={{ width: `${(calc.por[g.efeito] / calc.total) * 100}%` }} />
                    ))}
                  </div>
                  <p className="text-[11.5px] text-ink-500 mt-1.5 tab-num">
                    {fmtPct((calc.por.gera / calc.total) * 100)} das compras informadas geram crédito ({brl(calc.por.gera)} de {brl(calc.total)} por mês).
                  </p>
                </div>
              )}

              <details className="rounded-xl border border-ink-100 bg-ink-50/60 px-4 py-3 text-[12px] text-ink-600 leading-relaxed">
                <summary className="cursor-pointer font-semibold text-ink-700">Como o cálculo funciona</summary>
                <ul className="mt-2 space-y-1.5 list-disc pl-4">
                  <li>O CBS/IBS é não cumulativo: imposto devido = alíquota × (vendas menos compras com direito a crédito). Por isso crédito (%) = compras com crédito ÷ vendas.</li>
                  <li>Se o seu setor tem redução de alíquota na venda, o divisor considera só a parte da alíquota que você cobra.</li>
                  <li>Premissa: as compras pagam a alíquota cheia. Se você compra itens com redução ou alíquota zero, informe só o valor que gera crédito.</li>
                  <li>Créditos presumidos de produtor rural, transportador autônomo, resíduos recicláveis e bens usados de pessoa física (Arts. 168 a 171) não entram na conta. Se existirem, some a diferença ao percentual final.</li>
                  <li>É uma estimativa de planejamento. O crédito real depende das notas de entrada, do regime dos fornecedores e do recolhimento do imposto por eles.</li>
                </ul>
              </details>
            </div>

            <div className="px-4 sm:px-6 py-4 border-t border-ink-100 flex flex-wrap items-center justify-between gap-3 bg-ink-50/50">
              <div className="min-w-0">
                <div className="text-[11px] uppercase tracking-[0.08em] text-ink-500 font-semibold">Crédito estimado</div>
                <div className="flex items-baseline gap-2">
                  <span className="font-display text-[26px] font-bold text-ink-900 tab-num leading-none">
                    {calc.denom > 0 ? fmtPct(calc.pct) : "-"}
                  </span>
                  {calc.bruto > 100 && <span className="text-[11px] text-amber-700">limitado a 100%</span>}
                </div>
                {calc.denom > 0 && <div className="text-[11px] text-ink-400 mt-1 tab-num truncate">{formula}</div>}
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <button
                  onClick={() => setAberto(false)}
                  className="px-4 py-2 rounded-xl text-[13px] font-medium text-ink-600 hover:bg-ink-100 transition-colors"
                >
                  Cancelar
                </button>
                <button
                  onClick={aplicar}
                  disabled={calc.denom <= 0}
                  className="px-5 py-2.5 rounded-xl bg-brand-500 hover:bg-brand-600 disabled:bg-ink-200 disabled:text-ink-400 text-white text-[13px] font-semibold transition-colors"
                >
                  {calc.denom > 0 ? `Aplicar ${Math.round(calc.pct)}%` : "Aplicar"}
                </button>
              </div>
            </div>
          </div>
        </div>,
        document.body,
      )}
    </div>
  );
}
