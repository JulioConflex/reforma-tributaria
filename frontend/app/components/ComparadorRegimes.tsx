"use client";

import { useEffect, useRef, useState } from "react";
import type { Setor, ComparadorResult, ComparativoRegime } from "./types";
import { UFS, API } from "./types";
import { useConfigOverrides } from "./ConfigOverridesContext";
import { FieldLabel, SelectField, brl, CurrencyField, parseBRL, mensagemErro } from "./ui";
import AvisoSetor from "./AvisoSetor";
import CamposOperadora, { baseMargem, aceitaCooperativa } from "./CamposOperadora";
import SeletorCenario, { campoCenario, setorComCenario } from "./CenarioReducao";
import SeletorPresuncao, { campoPresuncao } from "./SeletorPresuncao";
import TransitionTimeline from "./Timeline";
import CreditoEntrada, { type ModoCredito } from "./CreditoEntrada";

// Espelha _CREDITO_POR_REGIME (api/reforma/routes/recomendacao.py), usado no modo automático.
const PADROES_CREDITO = [
  { rotulo: "MEI e Simples Nacional", pct: 0 },
  { rotulo: "Lucro Presumido", pct: 30 },
  { rotulo: "Lucro Real", pct: 50 },
];

interface Props {
  setores: Setor[];
  ano: number;
  setAno: (n: number) => void;
  sharedSetorId: string;
  sharedCenario: string;
  sharedPresuncao?: string;
  sharedUf: string;
}

export default function ComparadorRegimes({ setores, ano, setAno, sharedSetorId, sharedCenario, sharedPresuncao, sharedUf }: Props) {
  const configOverrides = useConfigOverrides();
  const [valor, setValor] = useState("");
  const [faturamento, setFaturamento] = useState("");
  const [credito, setCredito] = useState(0);
  const [creditoModo, setCreditoModo] = useState<ModoCredito>("automatico");
  const [setorId, setSetorId] = useState(sharedSetorId || "comercio_geral");
  // Enquadramento do setor (ex.: construção civil com ou sem a redução de 50%). Vazio = padrão; zera ao trocar de setor.
  const [cenario, setCenario] = useState(sharedCenario || "");
  // Presunção do Lucro Presumido escolhida (vazio = a padrão do setor); zera ao trocar de setor.
  const [presuncao, setPresuncao] = useState(sharedPresuncao || "");
  const trocarSetor = (id: string) => { setSetorId(id); setCenario(""); setPresuncao(""); };
  const [uf, setUf] = useState(sharedUf || "SP");
  const [folhaPagamento, setFolhaPagamento] = useState("");
  const [despesasMensais, setDespesasMensais] = useState("");
  const [issManual, setIssManual] = useState("");
  // Operadoras de planos de saúde: eventos pagos (base do IBS/CBS pela margem) e marca de cooperativa
  const [eventosPagos, setEventosPagos] = useState("");
  const [cooperativa, setCooperativa] = useState(false);

  const [result, setResult] = useState<ComparadorResult | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(false);

  // PDF modal state
  const [pdfModalOpen, setPdfModalOpen] = useState(false);
  const [pdfGerado, setPdfGerado] = useState(false);
  const [pdfCarregando, setPdfCarregando] = useState(false);
  const [pdfErro, setPdfErro] = useState<string | null>(null);
  const [pdfForm, setPdfForm] = useState({
    razao_social: "",
    cnpj: "",
    regime_atual: "",
    resultado_financeiro: "",
    perfil_clientes: "",
    objetivo_estudo: [] as string[],
    contador_nome: "",
    contador_crc: "",
  });
  const modalRef = useRef<HTMLDivElement>(null);

  const setor = setores.find((s) => s.id === setorId);
  const mostrarFatorR = setor?.anexo_simples === "FATOR_R";
  const mostrarISS = setor?.tipo === "servico";
  const operadoraMargem = baseMargem(setor);
  const operadoraCooperativa = aceitaCooperativa(setor) && cooperativa;

  // Pre-preenche ISS com o padrão do setor ao trocar de setor
  useEffect(() => {
    const s = setores.find((s) => s.id === setorId);
    if (s?.tipo === "servico" && s.iss_padrao != null) {
      setIssManual(String((s.iss_padrao * 100).toFixed(1)).replace(".", ","));
    } else {
      setIssManual("");
    }
  }, [setorId, setores]);

  useEffect(() => {
    if (setores.length === 0) return;
    const t = setTimeout(() => comparar(), 280);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [valor, faturamento, credito, creditoModo, setorId, cenario, presuncao, uf, ano, folhaPagamento, despesasMensais, issManual, eventosPagos, cooperativa, setores.length]);

  const comparar = async () => {
    setCarregando(true);
    setErro(null);
    try {
      const body: Record<string, unknown> = {
        faturamento_anual: parseBRL(faturamento),
        setor_id: setorId,
        ...campoCenario(setor, cenario),
        ...campoPresuncao(presuncao),
        uf, ano,
        valor: parseBRL(valor),
        percentual_credito_entrada: creditoModo === "personalizado" ? credito / 100 : 0,
        credito_manual: creditoModo === "personalizado",
        config_overrides: configOverrides,
      };
      if (mostrarFatorR && parseBRL(folhaPagamento) > 0) {
        body.folha_pagamento_mensal = parseBRL(folhaPagamento);
      }
      if (parseBRL(despesasMensais) > 0) {
        body.despesas_mensais = parseBRL(despesasMensais);
      }
      if (operadoraMargem) {
        if (parseBRL(eventosPagos) > 0) body.eventos_pagos_mensais = parseBRL(eventosPagos);
        if (operadoraCooperativa) body.cooperativa = true;
      }
      if (mostrarISS && issManual) {
        const issVal = parseFloat(issManual.replace(",", "."));
        if (!isNaN(issVal) && issVal >= 0 && issVal <= 5) {
          body.aliquota_iss = issVal / 100;
        }
      }
      const res = await fetch(`${API}/comparar-regimes`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!res.ok) throw new Error("Erro ao comparar regimes");
      setResult(await res.json());
    } catch (e: unknown) {
      setErro(e instanceof Error ? e.message : "Erro desconhecido");
    } finally {
      setCarregando(false);
    }
  };

  const gerarPDF = async () => {
    if (!result) return;
    setPdfCarregando(true);
    setPdfErro(null);
    try {
      const regime = pdfForm.regime_atual || "lucro_presumido";
      const payload = {
        empresa_nome: pdfForm.razao_social || "Empresa",
        contador_nome: pdfForm.contador_nome || undefined,
        contador_crc: pdfForm.contador_crc || undefined,
        // Mesma regra de crédito da comparação na tela: o estudo impresso traz a recomendação que o usuário viu.
        credito_manual: creditoModo === "personalizado",
        input_data: {
          config_overrides: configOverrides,
          valor: parseBRL(valor),
          regime,
          setor_id: setorId,
          ...campoCenario(setor, cenario),
          ...campoPresuncao(presuncao),
          uf,
          ano,
          percentual_credito_entrada: creditoModo === "personalizado" ? credito / 100 : 0,
          ...(faturamento ? { faturamento_anual: parseBRL(faturamento) } : {}),
          ...(mostrarFatorR && folhaPagamento ? { folha_pagamento_mensal: parseBRL(folhaPagamento) } : {}),
          ...(despesasMensais ? { despesas_mensais: parseBRL(despesasMensais) } : {}),
          ...(operadoraMargem && parseBRL(eventosPagos) > 0 ? { eventos_pagos_mensais: parseBRL(eventosPagos) } : {}),
          ...(operadoraMargem && operadoraCooperativa ? { cooperativa: true } : {}),
          ...(mostrarISS && issManual ? (() => {
            const v = parseFloat(issManual.replace(",", "."));
            return !isNaN(v) && v >= 0 && v <= 5 ? { aliquota_iss: v / 100 } : {};
          })() : {}),
        },
      };
      const res = await fetch(`${API}/gerar-estudo`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!res.ok) {
        const d = await res.json().catch(() => ({}));
        throw new Error(mensagemErro(d, "Erro ao gerar estudo"));
      }
      const html = await res.text();
      const blob = new Blob([html], { type: "text/html" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      const nome = pdfForm.razao_social.replace(/\s+/g, "_").substring(0, 40) || "Empresa";
      a.href = url;
      a.download = `Estudo_Tributario_${nome}_${ano}.html`;
      a.click();
      URL.revokeObjectURL(url);
      setPdfGerado(true);
    } catch (e: unknown) {
      setPdfErro(e instanceof Error ? e.message : "Erro desconhecido");
    } finally {
      setPdfCarregando(false);
    }
  };

  const disponiveis = result?.comparativo.filter((c) => c.disponivel) ?? [];
  const piorTotal = disponiveis.length ? Math.max(...disponiveis.map((c) => c.total_novo ?? 0)) : 1;

  const podGerarPDF =
    parseBRL(valor) > 0 &&
    parseBRL(faturamento) > 0 &&
    result !== null &&
    disponiveis.length > 0;

  return (
    <div className="grid lg:grid-cols-[400px_1fr] gap-6 mt-7 lg:items-start">
      {/* ── Form ── */}
      <aside className="rounded-2xl bg-white hairline-strong p-6 lg:p-7 lg:sticky lg:top-6 self-start lg:max-h-[calc(100vh-3rem)] lg:overflow-y-auto">
        <div className="mb-5">
          <div className="text-[11px] uppercase tracking-[0.10em] text-brand-500 font-semibold">Regime ideal</div>
          <h2 className="font-display text-[20px] font-bold text-ink-900 mt-0.5 leading-tight">4 regimes lado a lado</h2>
          <p className="text-[12.5px] text-ink-500 mt-1.5 leading-snug">
            Descubra qual regime paga menos imposto para o seu negócio.
          </p>
        </div>

        <div className="mb-4">
          <FieldLabel>Valor da operação típica</FieldLabel>
          <CurrencyField value={valor} onChange={setValor} />
        </div>

        <div className="mb-4">
          <FieldLabel>Faturamento anual</FieldLabel>
          <CurrencyField value={faturamento} onChange={setFaturamento} />
          <p className="text-[11.5px] text-ink-400 mt-1.5">Determina quais regimes são elegíveis.</p>
        </div>

        <div className="mb-4">
          <FieldLabel>
            Despesas médias mensais{" "}
            <span className="normal-case font-normal text-ink-400">(p/ Lucro Real)</span>
          </FieldLabel>
          <CurrencyField value={despesasMensais} onChange={setDespesasMensais} />
          <p className="text-[11.5px] text-ink-400 mt-1.5">Inclui o IRPJ/CSLL do Lucro Real na comparação (carga total).</p>
        </div>

        <CreditoEntrada
          modo={creditoModo}
          onModo={setCreditoModo}
          valor={credito}
          onValor={setCredito}
          faturamentoAnual={parseBRL(faturamento)}
          setor={setorComCenario(setor, cenario)}
          padroes={PADROES_CREDITO}
        />

        <div className="grid grid-cols-3 gap-3 mb-4">
          <div className="col-span-2">
            <FieldLabel>Setor</FieldLabel>
            <SelectField value={setorId} onChange={trocarSetor}>
              {setores.map((s) => <option key={s.id} value={s.id}>{s.nome}</option>)}
            </SelectField>
            <AvisoSetor setor={setor} />
          </div>
          <div>
            <FieldLabel>UF</FieldLabel>
            <SelectField value={uf} onChange={setUf}>
              {UFS.map((u) => <option key={u} value={u}>{u}</option>)}
            </SelectField>
          </div>
        </div>

        <SeletorCenario setor={setor} value={cenario} onChange={setCenario} />

        <SeletorPresuncao setor={setor} value={presuncao} onChange={setPresuncao} />

        <CamposOperadora
          setor={setor}
          eventos={eventosPagos} setEventos={setEventosPagos}
          cooperativa={cooperativa} setCooperativa={setCooperativa}
          className="mb-4"
        />

        {mostrarFatorR && (
          <div className="mb-4 anim-in">
            <FieldLabel>
              Folha de pagamento mensal{" "}
              <span className="normal-case font-normal text-ink-400">(opcional)</span>
            </FieldLabel>
            <CurrencyField value={folhaPagamento} onChange={setFolhaPagamento} />
            <div className="text-[11.5px] text-amber-700 mt-1.5">⚖️ Necessário p/ Fator R</div>
          </div>
        )}

        {mostrarISS && (
          <div className="mb-4 anim-in">
            <FieldLabel>Alíquota de ISS do seu município</FieldLabel>
            <div className="relative">
              <input
                type="number"
                min={2} max={5} step={0.5}
                value={issManual}
                onChange={(e) => setIssManual(e.target.value)}
                placeholder="Ex: 3"
                className="w-full rounded-lg border border-ink-200 bg-white px-3.5 py-2.5 text-[14px] text-ink-900 focus:outline-none focus:border-brand-400 focus:ring-2 focus:ring-brand-100 pr-8"
              />
              <span className="absolute right-3 top-1/2 -translate-y-1/2 text-[13px] text-ink-400 pointer-events-none">%</span>
            </div>
            <p className="text-[11.5px] text-ink-400 mt-1.5 leading-snug">
              Varia por município (2% a 5%). No Simples Nacional já está no DAS.
            </p>
          </div>
        )}

        <div className="mt-5 pt-4 border-t border-ink-100">
          <div className="text-[11px] uppercase tracking-[0.08em] text-ink-400 font-semibold mb-3">Limites de faturamento</div>
          <ul className="space-y-2 text-[12px]">
            {[
              { reg: "MEI",             val: "R$ 81 mil", fits: parseBRL(faturamento) <= 81000 },
              { reg: "Simples Nacional", val: operadoraCooperativa ? "vedado a cooperativa" : "R$ 4,8 mi", fits: parseBRL(faturamento) <= 4800000 && !operadoraCooperativa },
              { reg: "Lucro Presumido",  val: "R$ 78 mi",  fits: parseBRL(faturamento) <= 78000000 },
              { reg: "Lucro Real",       val: "Qualquer",  fits: true },
            ].map((l) => (
              <li key={l.reg} className="flex items-center justify-between">
                <span className="flex items-center gap-2">
                  <span className={`w-1.5 h-1.5 rounded-full ${l.fits ? "bg-emerald-500" : "bg-ink-300"}`} />
                  <span className={l.fits ? "text-ink-700" : "text-ink-400"}>{l.reg}</span>
                </span>
                <span className="tab-num text-ink-500">{l.val}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="mt-6 flex items-center gap-2 text-[12px] text-ink-400">
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-brand-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-2 w-2 bg-brand-400" />
          </span>
          {carregando ? "Comparando…" : "Comparação em tempo real"}
        </div>
      </aside>

      {/* ── Result ── */}
      <section className="space-y-6 lg:sticky lg:top-6 lg:max-h-[calc(100vh-3rem)] lg:overflow-y-auto lg:pr-1 lg:pb-6">
        {erro && <div className="rounded-2xl bg-red-50 border border-red-200 px-5 py-4 text-sm text-red-700">{erro}</div>}

        {setor?.regime_especifico?.bloquear_simulacao && (
          <div className="rounded-2xl border border-red-200 bg-red-50 px-5 py-4 text-[13px] text-red-800 leading-relaxed">
            <strong>{setor.regime_especifico.nome}</strong>: a aba Regime ideal não calcula este regime, então não exibe resultado.
            Consulte o aviso ao lado e a LC 214/2025 ({setor.regime_especifico.artigos}).
          </div>
        )}

        {result && !setor?.regime_especifico?.bloquear_simulacao && (
          <>
            <TransitionTimeline ano={ano} setAno={setAno} />

            {result.valores_projetados && (
              <div className="rounded-2xl border border-amber-300 bg-amber-50 px-5 py-4 flex gap-3">
                <span className="text-amber-500 text-xl shrink-0 mt-0.5">⚠️</span>
                <div>
                  <p className="font-semibold text-amber-900 text-[13.5px] mb-1">
                    Resultados baseados em projeções, sujeitos a alteração
                  </p>
                  <p className="text-[12.5px] text-amber-800 leading-relaxed">
                    A lei não fixa as alíquotas de referência: cabem ao Senado, por resolução, com cálculo do TCU
                    (LC 214/2025, Arts. 18 e 349). O Senado fixou a CBS de 2027 em 10,5% (PRS 76/2026, aprovado em
                    9/12/2026), abaixo dos 11,3% calculados pelo TCU; as referências dos demais anos e a do IBS ainda não
                    foram definidas. Para esses anos, as alíquotas usadas nesta aba são projeções do simulador (CBS 10,5% e
                    IBS 17,5%, total de 28%) e podem diferir do que o Senado vier a fixar.
                    Para <strong>Simples Nacional e MEI</strong>, a LC 214/2025 traz as tabelas do DAS com CBS e IBS
                    (Anexos XVIII a XXIII) e permite optar pelo regime regular de IBS/CBS (Art. 41, §3º); os valores
                    exibidos são estimativas. Os resultados reais poderão ser diferentes.
                  </p>
                </div>
              </div>
            )}

            {/* Hero, melhor regime */}
            <div className="rounded-2xl bg-white hairline overflow-hidden">
              <div className="grid lg:grid-cols-12">
                <div className="lg:col-span-7 p-7 lg:p-9 border-r border-ink-100/70">
                  <div className="flex items-center gap-2 mb-4">
                    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border bg-emerald-50 text-emerald-700 border-emerald-100 text-[11px] font-semibold">
                      <svg width="10" height="10" viewBox="0 0 12 12" fill="none">
                        <path d="M2 6l3 3 5-6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                      </svg>
                      Regime mais vantajoso
                    </span>
                    <span className="text-[11.5px] text-ink-400 font-medium">em {ano} · {result.setor}</span>
                  </div>

                  {result.regime_mais_vantajoso_nome ? (
                    <>
                      <div className="font-display text-[44px] leading-[1.05] font-bold text-ink-900 tracking-tight">
                        {result.regime_mais_vantajoso_nome}
                      </div>
                      <p className="mt-3 text-[14px] text-ink-500 leading-relaxed max-w-xl">
                        {(() => {
                          const melhor = disponiveis.find((d) => d.regime === result.regime_mais_vantajoso);
                          if (!melhor || disponiveis.length < 2 || parseBRL(valor) <= 0) return result.obs;
                          const pior = disponiveis.reduce((a, b) => ((a.total_novo ?? 0) >= (b.total_novo ?? 0) ? a : b));
                          const economiaAno = ((pior.total_novo ?? 0) - (melhor.total_novo ?? 0)) / parseBRL(valor) * parseBRL(faturamento);
                          return <>Pode economizar até <strong className="text-emerald-600 tab-num">{brl(economiaAno)}/ano</strong> em comparação com {pior.nome}, considerando seu faturamento de {brl(parseBRL(faturamento) || 0)}.</>;
                        })()}
                      </p>
                    </>
                  ) : (
                    <div className="text-ink-500 italic">Nenhum regime disponível para este setor.</div>
                  )}
                </div>

                <div className="lg:col-span-5 p-7 lg:p-9 mesh-bone">
                  <div className="text-[11px] uppercase tracking-[0.10em] text-ink-500 font-semibold mb-1">Ranking de carga</div>
                  <h3 className="font-display text-[15px] font-bold text-ink-900 mb-4">Por operação de {brl(parseBRL(valor) || 0)}</h3>
                  <ul className="space-y-3">
                    {[...disponiveis].sort((a, b) => (a.total_novo ?? 0) - (b.total_novo ?? 0)).map((c, i) => {
                      const melhor = c.regime === result.regime_mais_vantajoso;
                      const w = piorTotal > 0 ? ((c.total_novo ?? 0) / piorTotal) * 100 : 0;
                      return (
                        <li key={c.regime}>
                          <div className="flex items-baseline justify-between mb-1">
                            <span className={`text-[12.5px] font-medium ${melhor ? "text-emerald-700" : "text-ink-600"}`}>
                              <span className="font-mono tab-num text-[10px] text-ink-400 mr-1">#{i + 1}</span>
                              {c.nome}
                            </span>
                            <span className={`tab-num text-[12.5px] font-semibold ${melhor ? "text-emerald-600" : "text-ink-700"}`}>
                              {brl(c.total_novo ?? 0)}
                            </span>
                          </div>
                          <div className="h-1.5 rounded-full overflow-hidden bg-ink-100">
                            <div className="h-full rounded-full transition-all" style={{ width: `${w}%`, background: melhor ? "#10B981" : "#01D1FF" }} />
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              </div>
            </div>

            {/* Tabela */}
            <div className="rounded-2xl bg-white hairline overflow-hidden">
              <div className="px-6 lg:px-7 pt-6 pb-4">
                <div className="text-[11px] uppercase tracking-[0.10em] text-ink-500 font-semibold mb-0.5">Comparação detalhada</div>
                <h3 className="font-display text-[17px] font-bold text-ink-900 leading-tight">Sistema atual vs reforma · por regime</h3>
                <p className="text-[11.5px] text-ink-400 mt-0.5">Carga total por operação, inclui IRPJ/CSLL.</p>
              </div>
              <div className="px-2 lg:px-4 pb-4">
                <table className="w-full text-[13px]">
                  <thead>
                    <tr className="text-[10.5px] uppercase tracking-[0.08em] text-ink-400 font-semibold">
                      <th className="text-left py-2.5 px-4">Regime</th>
                      <th className="text-right py-2.5 px-4">Sistema atual</th>
                      <th className="text-right py-2.5 px-4">Novo sistema</th>
                      <th className="text-right py-2.5 px-4">Δ</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.comparativo.map((c) => (
                      <RegimeRow key={c.regime} c={c} melhor={c.regime === result.regime_mais_vantajoso} ano={ano} />
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="rounded-2xl bg-amber-50 border border-amber-200 px-6 lg:px-7 py-5 flex gap-4">
              <div className="w-10 h-10 shrink-0 rounded-xl bg-white shadow-sm flex items-center justify-center text-[18px]">⚠️</div>
              <div>
                <div className="font-semibold text-amber-900 text-[14px]">Comparação por carga total, inclui IRPJ/CSLL</div>
                <p className="text-[12.5px] text-amber-800 mt-1 leading-relaxed">
                  Os totais já somam <strong>IRPJ</strong> e <strong>CSLL</strong>: no Simples e no MEI eles já estão no DAS; no Lucro Presumido pela presunção legal; no Lucro Real sobre o lucro (receita − despesas).
                  {!despesasMensais && <strong> Informe as despesas médias mensais para o Lucro Real entrar com a carga completa.</strong>}
                  {" "}Estimativa informativa, confirme com seu contador.
                </p>
              </div>
            </div>

            {/* PDF button */}
            <div className={`rounded-2xl px-6 lg:px-7 py-5 flex items-center justify-between gap-4 ${podGerarPDF ? "bg-white hairline" : "bg-ink-50 border border-ink-200"}`}>
              <div>
                <div className="font-semibold text-ink-900 text-[14px]">Estudo Tributário Completo</div>
                {podGerarPDF ? (
                  <p className="text-[12.5px] text-ink-500 mt-0.5">
                    Gere um relatório profissional em PDF com toda a análise comparativa e conclusão.
                  </p>
                ) : (
                  <div className="mt-1.5 space-y-1">
                    <p className="text-[12px] text-amber-700 font-medium">Preencha os campos da aba Regime ideal antes de gerar o PDF:</p>
                    <ul className="text-[11.5px] text-amber-700 space-y-0.5">
                      {parseBRL(valor) <= 0 && <li className="flex items-center gap-1.5"><span className="w-1 h-1 rounded-full bg-amber-500 shrink-0" />Valor da operação típica</li>}
                      {parseBRL(faturamento) <= 0 && <li className="flex items-center gap-1.5"><span className="w-1 h-1 rounded-full bg-amber-500 shrink-0" />Faturamento anual</li>}
                      {!result && parseBRL(valor) > 0 && parseBRL(faturamento) > 0 && <li className="flex items-center gap-1.5"><span className="w-1 h-1 rounded-full bg-amber-500 shrink-0" />Aguardando cálculo...</li>}
                    </ul>
                  </div>
                )}
              </div>
              <button
                onClick={() => {
                  if (!podGerarPDF) return;
                  setPdfModalOpen(true);
                  setPdfGerado(false);
                  setPdfErro(null);
                }}
                disabled={!podGerarPDF}
                className="shrink-0 inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-[13px] font-semibold transition-colors shadow-sm disabled:bg-ink-200 disabled:text-ink-400 disabled:shadow-none bg-brand-500 hover:bg-brand-600 active:bg-brand-700 text-white"
              >
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                  <polyline points="14 2 14 8 20 8" />
                  <line x1="16" y1="13" x2="8" y2="13" />
                  <line x1="16" y1="17" x2="8" y2="17" />
                  <polyline points="10 9 9 9 8 9" />
                </svg>
                Gerar PDF
              </button>
            </div>
          </>
        )}

        {/* PDF Modal */}
        {pdfModalOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ink-900/60 backdrop-blur-sm">
            <div
              ref={modalRef}
              className="w-full max-w-lg rounded-2xl bg-white shadow-2xl flex flex-col max-h-[90vh] overflow-hidden"
            >
              {/* Modal header */}
              <div className="flex items-center justify-between px-6 py-4 border-b border-ink-100">
                <div>
                  <div className="font-display font-bold text-[17px] text-ink-900">Estudo Tributário Completo</div>
                  <div className="text-[12px] text-ink-500 mt-0.5">Preencha os dados e baixe o estudo em HTML, abra no navegador e use Ctrl+P para salvar como PDF</div>
                </div>
                <button
                  onClick={() => setPdfModalOpen(false)}
                  className="w-8 h-8 flex items-center justify-center rounded-lg text-ink-400 hover:text-ink-700 hover:bg-ink-100 transition-colors"
                >
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" />
                  </svg>
                </button>
              </div>

              {/* Modal body */}
              <div className="overflow-y-auto px-6 py-5 space-y-5 flex-1">
                {pdfGerado && (
                  <div className="rounded-xl bg-emerald-50 border border-emerald-200 px-4 py-3 text-[13px] text-emerald-800 font-medium flex items-center gap-2">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                      <polyline points="20 6 9 17 4 12" />
                    </svg>
                    Estudo gerado! Abra o arquivo HTML no navegador e use Ctrl+P → Salvar como PDF.
                  </div>
                )}
                {pdfErro && (
                  <div className="rounded-xl bg-red-50 border border-red-200 px-4 py-3 text-[13px] text-red-700">{pdfErro}</div>
                )}

                {/* Identificação */}
                <div className="grid grid-cols-[1fr_auto] gap-3">
                  <div>
                    <FieldLabel>Razão Social <span className="text-red-500">*</span></FieldLabel>
                    <input
                      className="w-full border border-ink-200 rounded-xl px-3.5 py-2.5 text-[13.5px] text-ink-900 outline-none focus:border-brand-400 focus:ring-2 focus:ring-brand-100 transition-all"
                      placeholder="Nome completo da empresa"
                      value={pdfForm.razao_social}
                      onChange={(e) => setPdfForm((f) => ({ ...f, razao_social: e.target.value }))}
                    />
                  </div>
                  <div className="w-44">
                    <FieldLabel>CNPJ <span className="text-ink-400 font-normal">(opcional)</span></FieldLabel>
                    <input
                      className="w-full border border-ink-200 rounded-xl px-3.5 py-2.5 text-[13.5px] text-ink-900 outline-none focus:border-brand-400 focus:ring-2 focus:ring-brand-100 transition-all"
                      placeholder="00.000.000/0001-00"
                      value={pdfForm.cnpj}
                      onChange={(e) => setPdfForm((f) => ({ ...f, cnpj: e.target.value }))}
                    />
                  </div>
                </div>

                {/* Regime atual */}
                <div>
                  <FieldLabel>Regime tributário atual</FieldLabel>
                  <div className="flex flex-wrap gap-2 mt-1">
                    {[
                      { v: "mei", l: "MEI" },
                      { v: "simples_nacional", l: "Simples Nacional" },
                      { v: "lucro_presumido", l: "Lucro Presumido" },
                      { v: "lucro_real", l: "Lucro Real" },
                    ].map(({ v, l }) => (
                      <button
                        key={v}
                        onClick={() => setPdfForm((f) => ({ ...f, regime_atual: f.regime_atual === v ? "" : v }))}
                        className={`px-3.5 py-1.5 rounded-lg text-[12.5px] font-medium border transition-all ${
                          pdfForm.regime_atual === v
                            ? "bg-brand-500 text-white border-brand-500"
                            : "bg-white text-ink-600 border-ink-200 hover:border-brand-300 hover:text-brand-600"
                        }`}
                      >
                        {l}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Resultado financeiro */}
                <div>
                  <FieldLabel>Resultado financeiro atual</FieldLabel>
                  <div className="flex gap-2 mt-1">
                    {[
                      { v: "lucrativa", l: "Lucrativa", cor: "emerald" },
                      { v: "equilibrio", l: "Em equilíbrio", cor: "amber" },
                      { v: "prejuizo", l: "Em prejuízo", cor: "red" },
                    ].map(({ v, l, cor }) => {
                      const sel = pdfForm.resultado_financeiro === v;
                      const paleta: Record<string, string> = {
                        emerald: sel ? "bg-emerald-500 text-white border-emerald-500" : "bg-white text-ink-600 border-ink-200 hover:border-emerald-300 hover:text-emerald-700",
                        amber:   sel ? "bg-amber-400 text-white border-amber-400"   : "bg-white text-ink-600 border-ink-200 hover:border-amber-300 hover:text-amber-700",
                        red:     sel ? "bg-red-500 text-white border-red-500"       : "bg-white text-ink-600 border-ink-200 hover:border-red-300 hover:text-red-600",
                      };
                      return (
                        <button
                          key={v}
                          onClick={() => setPdfForm((f) => ({ ...f, resultado_financeiro: f.resultado_financeiro === v ? "" : v }))}
                          className={`flex-1 py-1.5 rounded-lg text-[12.5px] font-medium border transition-all ${paleta[cor]}`}
                        >
                          {l}
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Perfil de clientes */}
                <div>
                  <FieldLabel>Perfil dos clientes</FieldLabel>
                  <p className="text-[11px] text-ink-400 mb-1.5">Impacta a análise de crédito CBS/IBS cedido ao cliente.</p>
                  <div className="flex gap-2 mt-1">
                    {[
                      { v: "pf", l: "Maioria Pessoa Física", sub: "B2C" },
                      { v: "pj", l: "Maioria Pessoa Jurídica", sub: "B2B" },
                      { v: "misto", l: "Misto", sub: "PF + PJ" },
                    ].map(({ v, l, sub }) => {
                      const sel = pdfForm.perfil_clientes === v;
                      return (
                        <button
                          key={v}
                          onClick={() => setPdfForm((f) => ({ ...f, perfil_clientes: f.perfil_clientes === v ? "" : v }))}
                          className={`flex-1 py-2 rounded-lg text-[12px] font-medium border transition-all flex flex-col items-center gap-0.5 ${
                            sel ? "bg-brand-500 text-white border-brand-500" : "bg-white text-ink-600 border-ink-200 hover:border-brand-300 hover:text-brand-600"
                          }`}
                        >
                          <span>{l}</span>
                          <span className={`text-[10px] font-normal ${sel ? "text-brand-100" : "text-ink-400"}`}>{sub}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Objetivo */}
                <div>
                  <FieldLabel>Objetivo do estudo</FieldLabel>
                  <p className="text-[11px] text-ink-400 mb-1.5">Pode marcar mais de uma opção.</p>
                  <div className="flex flex-col gap-2 mt-1">
                    {[
                      { v: "comparar", l: "Comparar regimes disponíveis", d: "Análise neutra, qual regime paga menos?" },
                      { v: "mudanca", l: "Planejar mudança de regime", d: "Foco em viabilidade e timing de transição" },
                      { v: "reforma", l: "Avaliar impacto da Reforma Tributária", d: "Foco nos efeitos do CBS/IBS a partir de 2027" },
                    ].map(({ v, l, d }) => {
                      const sel = pdfForm.objetivo_estudo.includes(v);
                      return (
                        <button
                          key={v}
                          onClick={() => setPdfForm((f) => ({
                            ...f,
                            objetivo_estudo: sel
                              ? f.objetivo_estudo.filter((x) => x !== v)
                              : [...f.objetivo_estudo, v],
                          }))}
                          className={`w-full text-left px-4 py-2.5 rounded-xl border transition-all flex items-start gap-3 ${
                            sel ? "bg-brand-50 border-brand-400 ring-1 ring-brand-200" : "bg-white border-ink-200 hover:border-brand-200"
                          }`}
                        >
                          <span className={`mt-0.5 w-4 h-4 shrink-0 rounded flex items-center justify-center border-2 transition-all ${
                            sel ? "bg-brand-500 border-brand-500" : "border-ink-300"
                          }`}>
                            {sel && (
                              <svg width="10" height="10" viewBox="0 0 12 12" fill="none">
                                <path d="M2 6l3 3 5-5" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                              </svg>
                            )}
                          </span>
                          <div>
                            <div className={`text-[13px] font-semibold ${sel ? "text-brand-700" : "text-ink-800"}`}>{l}</div>
                            <div className={`text-[11.5px] mt-0.5 ${sel ? "text-brand-500" : "text-ink-400"}`}>{d}</div>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Contador */}
                <div className="grid grid-cols-2 gap-3 pt-1 border-t border-ink-100">
                  <div>
                    <FieldLabel>Nome do contador <span className="text-ink-400 font-normal">(opcional)</span></FieldLabel>
                    <input
                      className="w-full border border-ink-200 rounded-xl px-3.5 py-2.5 text-[13.5px] text-ink-900 outline-none focus:border-brand-400 focus:ring-2 focus:ring-brand-100 transition-all"
                      placeholder="Nome completo"
                      value={pdfForm.contador_nome}
                      onChange={(e) => setPdfForm((f) => ({ ...f, contador_nome: e.target.value }))}
                    />
                  </div>
                  <div>
                    <FieldLabel>CRC <span className="text-ink-400 font-normal">(opcional)</span></FieldLabel>
                    <input
                      className="w-full border border-ink-200 rounded-xl px-3.5 py-2.5 text-[13.5px] text-ink-900 outline-none focus:border-brand-400 focus:ring-2 focus:ring-brand-100 transition-all"
                      placeholder="000000/O-0"
                      value={pdfForm.contador_crc}
                      onChange={(e) => setPdfForm((f) => ({ ...f, contador_crc: e.target.value }))}
                    />
                  </div>
                </div>
              </div>

              {/* Modal footer */}
              <div className="px-6 py-4 border-t border-ink-100 flex items-center justify-between gap-3 bg-ink-50/50">
                <p className="text-[11px] text-ink-400 leading-tight max-w-xs">
                  Os dados da aba Regime ideal já estão incluídos. Apenas a Razão Social é obrigatória.
                </p>
                <div className="flex items-center gap-2 shrink-0">
                  <button
                    onClick={() => setPdfModalOpen(false)}
                    className="px-4 py-2 rounded-xl text-[13px] font-medium text-ink-600 hover:bg-ink-100 transition-colors"
                  >
                    Cancelar
                  </button>
                  <button
                    onClick={gerarPDF}
                    disabled={!pdfForm.razao_social.trim() || pdfCarregando}
                    className="px-5 py-2.5 rounded-xl bg-brand-500 hover:bg-brand-600 disabled:bg-ink-200 disabled:text-ink-400 text-white text-[13px] font-semibold transition-colors flex items-center gap-2"
                  >
                    {pdfCarregando ? (
                      <>
                        <svg className="animate-spin" width="14" height="14" viewBox="0 0 24 24" fill="none">
                          <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3" opacity="0.25" />
                          <path d="M12 2a10 10 0 0 1 10 10" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
                        </svg>
                        Gerando...
                      </>
                    ) : (
                      "Baixar PDF"
                    )}
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}

function RegimeRow({ c, melhor, ano }: { c: ComparativoRegime; melhor: boolean; ano: number }) {
  if (!c.disponivel) {
    return (
      <tr className="border-t border-ink-100 bg-ink-50/30">
        <td className="py-3.5 px-4">
          <div className="flex items-center gap-2.5">
            <span className="text-[10px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded bg-red-50 text-red-700 border border-red-100">Vedado</span>
            <div>
              <div className="text-ink-400 line-through text-[13px]">{c.nome}</div>
              <div className="text-[11.5px] text-red-600 mt-0.5 max-w-md leading-tight">{c.motivo_indisponivel}</div>
            </div>
          </div>
        </td>
        <td colSpan={3} className="text-center text-ink-300 text-[12px]">-</td>
      </tr>
    );
  }
  const positivo = (c.diferenca ?? 0) > 0;
  return (
    <tr className={`border-t border-ink-100 transition-colors hover:bg-ink-50/40 ${melhor ? "bg-emerald-50/40" : ""}`}>
      <td className="py-3.5 px-4">
        <div className="flex items-center gap-2.5">
          {melhor && <span className="text-[10px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded bg-emerald-500 text-white">✓ Melhor</span>}
          <div>
            <div className={`text-[14px] font-semibold ${melhor ? "text-emerald-700" : "text-ink-900"}`}>{c.nome}</div>
            <div className="text-[11.5px] text-ink-500 mt-0.5">{c.descricao}</div>
            {ano >= 2027 && (c.regime === "simples_nacional" || c.regime === "mei") && (
              <div className="text-[10.5px] text-amber-700 mt-0.5 font-medium">Estimativa · regime híbrido</div>
            )}
            {(c.credito_aplicado ?? 0) > 0 && (
              <div className="text-[10.5px] text-ink-400 mt-0.5">Crédito de entrada considerado: {c.credito_aplicado}%</div>
            )}
          </div>
        </div>
      </td>
      <td className="py-3.5 px-4 text-right">
        <div className="tab-num text-ink-800 font-semibold">{brl(c.total_atual ?? 0)}</div>
        <div className="text-[11px] text-ink-400 tab-num">{(c.percentual_atual ?? 0).toFixed(2)}%</div>
      </td>
      <td className="py-3.5 px-4 text-right">
        <div className={`tab-num font-bold ${melhor ? "text-emerald-700" : "text-ink-900"}`}>{brl(c.total_novo ?? 0)}</div>
        <div className="text-[11px] text-ink-400 tab-num">{(c.percentual_novo ?? 0).toFixed(2)}%</div>
        {(c.irpj_csll_estimado ?? 0) > 0 && (
          <div className="text-[10px] text-ink-400 tab-num mt-0.5">incl. IRPJ/CSLL {brl(c.irpj_csll_estimado ?? 0)}</div>
        )}
      </td>
      <td className="py-3.5 px-4 text-right">
        <div className={`tab-num font-bold ${positivo ? "text-red-600" : "text-emerald-600"}`}>
          {positivo ? "+" : ""}{brl(c.diferenca ?? 0)}
        </div>
        <div className={`text-[11px] tab-num ${positivo ? "text-red-500" : "text-emerald-500"}`}>
          {(c.diferenca_percentual ?? 0) > 0 ? "+" : ""}{(c.diferenca_percentual ?? 0).toFixed(1)}%
        </div>
      </td>
    </tr>
  );
}
