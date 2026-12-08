"use client";

import { useState } from "react";
import { CurrencyField, SelectField, parseBRL } from "../ui";
import { useConfigOverrides } from "../ConfigOverridesContext";
import {
  Avisos, BarraExportar, Campo, Cartao, ErroBox, GradeEditavel, PctField, Segmentado, TabelaLancamentos, Vazio,
  n2, pctNum, usePost, type ColunaGrade, type Linha,
} from "./comum";
import type { ResultadoSaude } from "./tipos";

const ANOS = [2026, 2027, 2028, 2029, 2030, 2031, 2032, 2033];

const COL_BASE: ColunaGrade[] = [
  { chave: "rotulo", rotulo: "Mês", tipo: "texto", largura: 84 },
  { chave: "rec", rotulo: "Contraprestações recebidas", tipo: "moeda", largura: 124 },
  { chave: "fin", rotulo: "Receitas financeiras liquidadas", tipo: "moeda", largura: 124 },
  { chave: "evp", rotulo: "Eventos pagos", tipo: "moeda", largura: 118 },
  { chave: "can", rotulo: "Cancelamentos e restituições", tipo: "moeda", largura: 118 },
  { chave: "int", rotulo: "Intermediação paga", tipo: "moeda", largura: 112 },
  { chave: "tax", rotulo: "Taxa de administração paga", tipo: "moeda", largura: 118 },
];
const COL_COMPETENCIA: ColunaGrade[] = [
  { chave: "emi", rotulo: "Contraprestações emitidas (competência)", tipo: "moeda", largura: 136 },
  { chave: "evc", rotulo: "Eventos de competência", tipo: "moeda", largura: 124 },
];

const vazia = (rotulo = ""): Linha => ({ rotulo, rec: "", fin: "", evp: "", can: "", int: "", tax: "", emi: "", evc: "" });

export default function SaudeANS() {
  const configOverrides = useConfigOverrides();
  const [carteira, setCarteira] = useState<"medico_hospitalar" | "odontologica">("medico_hospitalar");
  const [ano, setAno] = useState(2027);
  const [origemAliq, setOrigemAliq] = useState<"sistema" | "manual">("sistema");
  const [cbs, setCbs] = useState("");
  const [ibs, setIbs] = useState("");
  const [extrair, setExtrair] = useState(true);
  const [baseNeg, setBaseNeg] = useState("");
  const [comparar, setComparar] = useState(false);
  const [meses, setMeses] = useState<Linha[]>([vazia("Mês 1"), vazia("Mês 2"), vazia("Mês 3")]);
  const [mesVisivel, setMesVisivel] = useState(0);

  const colunas = comparar ? [...COL_BASE, ...COL_COMPETENCIA] : COL_BASE;
  const temValor = meses.some((m) => ["rec", "fin", "evp", "can", "int", "tax"].some((k) => parseBRL(m[k] ?? "") > 0));
  const manualCompleto = origemAliq === "sistema" || (cbs.trim() !== "" && ibs.trim() !== "");

  const corpo = temValor && manualCompleto ? {
    ano, carteira,
    cbs_pct: origemAliq === "manual" ? pctNum(cbs) : null,
    ibs_pct: origemAliq === "manual" ? pctNum(ibs) : null,
    extrair_imposto_da_base: extrair,
    base_negativa_inicial: parseBRL(baseNeg),
    meses: meses.map((m) => ({
      rotulo: m.rotulo ?? "",
      contraprestacoes_recebidas: parseBRL(m.rec ?? ""),
      receitas_financeiras_liquidadas: parseBRL(m.fin ?? ""),
      eventos_pagos: parseBRL(m.evp ?? ""),
      cancelamentos_restituicoes: parseBRL(m.can ?? ""),
      intermediacao_paga: parseBRL(m.int ?? ""),
      taxa_administracao_paga: parseBRL(m.tax ?? ""),
      contraprestacoes_emitidas: comparar && (m.emi ?? "") !== "" ? parseBRL(m.emi) : null,
      eventos_competencia: comparar && (m.evc ?? "") !== "" ? parseBRL(m.evc) : null,
    })),
    config_overrides: configOverrides,
  } : null;

  const { dados, erro, carregando } = usePost<ResultadoSaude>("/contador/saude/apuracao", corpo);

  const carregarExemplo = () => {
    setAno(2027); setOrigemAliq("manual"); setCbs("4,48"); setIbs("0,04"); setExtrair(true); setBaseNeg("");
    setMeses([{ ...vazia("Slide 10"), rec: "5.000,00", evp: "2.090,40" }]);
    setMesVisivel(0);
  };

  const mesAtual = dados ? dados.meses[Math.min(mesVisivel, dados.meses.length - 1)] : null;
  const temCompetencia = !!dados && dados.meses.some((m) => m.competencia);
  const todosLancamentos = dados ? dados.meses.flatMap((m) => m.lancamentos) : [];

  return (
    <div className="grid lg:grid-cols-[400px_1fr] gap-6 mt-6">
      {/* ── Parâmetros ── */}
      <aside className="rounded-2xl bg-white hairline-strong p-6 lg:p-7 self-start">
        <div className="mb-5">
          <div className="text-[11px] uppercase tracking-[0.10em] text-brand-500 font-semibold">Regime específico, Arts. 234 a 243</div>
          <h2 className="font-display text-[20px] font-bold text-ink-900 mt-0.5 leading-tight">Planos de saúde: base de caixa</h2>
          <p className="text-[12.5px] text-ink-500 mt-1.5 leading-snug">
            O IBS e a CBS das operadoras incidem sobre o que foi recebido no mês, menos o custo assistencial efetivamente pago (Art. 235), com alíquota
            de referência reduzida em 60% (Art. 237). Informe o movimento de cada mês na grade ao lado.
          </p>
        </div>

        <Campo rotulo="Carteira" dica="Define só os códigos sugeridos da ANS nos lançamentos.">
          <Segmentado
            valor={carteira} onChange={setCarteira}
            opcoes={[{ valor: "medico_hospitalar", rotulo: "Médico-hospitalar" }, { valor: "odontologica", rotulo: "Odontológica" }]}
          />
        </Campo>

        <Campo rotulo="Ano">
          <SelectField value={String(ano)} onChange={(v) => setAno(parseInt(v))}>
            {ANOS.map((a) => <option key={a} value={a}>{a}</option>)}
          </SelectField>
        </Campo>

        <Campo rotulo="Alíquotas" dica="Do sistema: referência do ano com a redução de 60% do setor de operadoras (e os ajustes do painel de administração).">
          <Segmentado
            valor={origemAliq} onChange={setOrigemAliq}
            opcoes={[{ valor: "sistema", rotulo: "Do sistema" }, { valor: "manual", rotulo: "Informar" }]}
          />
          {origemAliq === "manual" && (
            <div className="grid grid-cols-2 gap-3 mt-2.5">
              <div><div className="text-[10.5px] text-ink-400 mb-1">CBS</div><PctField value={cbs} onChange={setCbs} /></div>
              <div><div className="text-[10.5px] text-ink-400 mb-1">IBS (estadual + municipal)</div><PctField value={ibs} onChange={setIbs} /></div>
            </div>
          )}
          {dados && (
            <p className="text-[11.5px] text-ink-500 mt-2 leading-snug">
              Em uso: CBS {dados.aliquotas.cbs_pct.toLocaleString("pt-BR", { maximumFractionDigits: 4 })}% e IBS {dados.aliquotas.ibs_pct.toLocaleString("pt-BR", { maximumFractionDigits: 4 })}%
              ({dados.aliquotas.origem}).
            </p>
          )}
        </Campo>

        <label className="flex items-start gap-2 cursor-pointer mb-4">
          <input type="checkbox" checked={extrair} onChange={(e) => setExtrair(e.target.checked)} className="mt-0.5 accent-brand-600" />
          <span className="text-[12.5px] text-ink-700 leading-snug">
            Extrair o imposto do valor recebido (divide a base por 1 mais as alíquotas, como no slide 10 do estudo)
          </span>
        </label>

        <Campo rotulo="Base negativa de períodos anteriores" dica="Saldo ainda não compensado, dentro dos 5 anos do Art. 301.">
          <CurrencyField value={baseNeg} onChange={setBaseNeg} />
        </Campo>

        <label className="flex items-start gap-2 cursor-pointer mb-2">
          <input type="checkbox" checked={comparar} onChange={(e) => setComparar(e.target.checked)} className="mt-0.5 accent-brand-600" />
          <span className="text-[12.5px] text-ink-700 leading-snug">Comparar com a competência (adiciona duas colunas à grade)</span>
        </label>

        <div className="mt-5 pt-4 border-t border-ink-100 flex items-center justify-between gap-3 flex-wrap">
          <button type="button" onClick={carregarExemplo} className="text-[12.5px] font-semibold text-brand-600 hover:text-brand-700 transition">
            Carregar exemplo do estudo (slide 10)
          </button>
          <span className="flex items-center gap-2 text-[12px] text-ink-400">
            <span className="relative flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-brand-400 opacity-75" />
              <span className="relative inline-flex rounded-full h-2 w-2 bg-brand-400" />
            </span>
            {carregando ? "Calculando…" : "Atualiza ao digitar"}
          </span>
        </div>
      </aside>

      {/* ── Movimento e resultado ── */}
      <section className="space-y-5 min-w-0">
        <Cartao eyebrow="Entrada de dados" titulo="Movimento mensal">
          <GradeEditavel
            colunas={colunas} linhas={meses} onChange={setMeses}
            novaLinha={() => vazia("")} rotuloAdicionar="Adicionar mês"
          />
        </Cartao>

        {erro && <ErroBox msg={erro} />}
        {!dados && !erro && <Vazio texto="Informe o movimento de pelo menos um mês para calcular o IBS e a CBS pelo caixa." />}

        {dados && (
          <>
            <div className="rounded-2xl bg-brand-800 mesh-navy text-ink-100 overflow-hidden">
              <div className="p-7 lg:p-8">
                <div className="text-[11px] uppercase tracking-[0.10em] text-brand-300 font-semibold mb-1">Imposto do período, pelo caixa</div>
                <div className="font-display text-[44px] leading-none font-bold text-white tab-num">R$ {n2(dados.totais.total)}</div>
                <div className="mt-5 grid grid-cols-2 md:grid-cols-4 gap-3 text-[12.5px]">
                  {[
                    ["CBS", `R$ ${n2(dados.totais.cbs)}`],
                    ["IBS", `R$ ${n2(dados.totais.ibs)}`],
                    ["Base tributável", `R$ ${n2(dados.totais.base)}`],
                    ["Base negativa a compensar", `R$ ${n2(dados.totais.saldo_base_negativa_final)}`],
                  ].map(([k, v]) => (
                    <div key={k} className="rounded-xl bg-white/[0.06] border border-white/10 px-3.5 py-2.5">
                      <div className="text-ink-300">{k}</div>
                      <div className="text-white font-semibold tab-num mt-0.5">{v}</div>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <Cartao eyebrow="Apuração mensal (Art. 300)" titulo="Base e imposto por mês">
              <div className="overflow-x-auto -mx-1">
                <table className="w-full text-[12.5px] min-w-[860px]">
                  <thead>
                    <tr className="text-[10.5px] uppercase tracking-[0.06em] text-ink-400 align-bottom">
                      {["Mês", "Receitas", "Deduções", "Base", "Base neg. gerada", "Compensada", "Base tributável", "CBS", "IBS", "Total", "Saldo base neg."].map((h, i) => (
                        <th key={h} className={`font-semibold px-1.5 pb-2 leading-tight ${i === 0 ? "text-left" : "text-right"}`}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-ink-100/70">
                    {dados.meses.map((m, i) => (
                      <tr key={i}>
                        <td className="px-1.5 py-2 font-medium text-ink-800">{m.rotulo}</td>
                        <td className="px-1.5 py-2 text-right tab-num">{n2(m.receitas)}</td>
                        <td className="px-1.5 py-2 text-right tab-num">{n2(m.deducoes)}</td>
                        <td className="px-1.5 py-2 text-right tab-num">{n2(m.base_apos_extracao)}</td>
                        <td className="px-1.5 py-2 text-right tab-num">{m.base_negativa_gerada ? n2(m.base_negativa_gerada) : ""}</td>
                        <td className="px-1.5 py-2 text-right tab-num">{m.compensacao_base_negativa ? n2(m.compensacao_base_negativa) : ""}</td>
                        <td className="px-1.5 py-2 text-right tab-num font-medium">{n2(m.base_tributavel)}</td>
                        <td className="px-1.5 py-2 text-right tab-num">{n2(m.cbs)}</td>
                        <td className="px-1.5 py-2 text-right tab-num">{n2(m.ibs)}</td>
                        <td className="px-1.5 py-2 text-right tab-num font-semibold text-ink-900">{n2(m.total)}</td>
                        <td className="px-1.5 py-2 text-right tab-num text-ink-500">{m.saldo_base_negativa ? n2(m.saldo_base_negativa) : ""}</td>
                      </tr>
                    ))}
                  </tbody>
                  <tfoot>
                    <tr className="border-t border-ink-200 font-semibold">
                      <td className="px-1.5 py-2 text-ink-600">Total</td>
                      <td className="px-1.5 py-2 text-right tab-num">{n2(dados.totais.receitas)}</td>
                      <td className="px-1.5 py-2 text-right tab-num">{n2(dados.totais.deducoes)}</td>
                      <td colSpan={3} />
                      <td className="px-1.5 py-2 text-right tab-num">{n2(dados.totais.base)}</td>
                      <td className="px-1.5 py-2 text-right tab-num">{n2(dados.totais.cbs)}</td>
                      <td className="px-1.5 py-2 text-right tab-num">{n2(dados.totais.ibs)}</td>
                      <td className="px-1.5 py-2 text-right tab-num text-ink-900">{n2(dados.totais.total)}</td>
                      <td />
                    </tr>
                  </tfoot>
                </table>
              </div>
              <p className="text-[11.5px] text-ink-400 mt-3 leading-snug">
                Receitas: contraprestações recebidas mais receitas financeiras liquidadas. Deduções: eventos pagos, cancelamentos e restituições, intermediação e taxa de administração.
                {dados.aliquotas.ano === 2026 ? " Em 2026 o recolhimento é dispensado para quem cumpre as acessórias (Art. 348)." : ""}
              </p>
            </Cartao>

            {temCompetencia && (
              <Cartao eyebrow="Para o fechamento contábil" titulo="Competência x caixa">
                <p className="text-[12.5px] text-ink-500 leading-snug mb-4">
                  A contabilidade das operadoras segue a competência (regime da ANS), mas o tributo segue o caixa. A diferença entre os dois explica o que ocorre no balanço entre um mês e outro.
                </p>
                <div className="overflow-x-auto -mx-1">
                  <table className="w-full text-[12.5px] min-w-[640px]">
                    <thead>
                      <tr className="text-[10.5px] uppercase tracking-[0.06em] text-ink-400 align-bottom">
                        <th className="text-left font-semibold px-1.5 pb-2">Mês</th>
                        <th className="text-right font-semibold px-1.5 pb-2">Imposto pelo caixa</th>
                        <th className="text-right font-semibold px-1.5 pb-2">Imposto se fosse competência</th>
                        <th className="text-right font-semibold px-1.5 pb-2">Diferença</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-ink-100/70 align-top">
                      {dados.meses.filter((m) => m.competencia).map((m, i) => (
                        <tr key={i}>
                          <td className="px-1.5 py-2 font-medium text-ink-800">{m.rotulo}</td>
                          <td className="px-1.5 py-2 text-right tab-num">{n2(m.total)}</td>
                          <td className="px-1.5 py-2 text-right tab-num">{n2(m.competencia!.imposto_por_competencia)}</td>
                          <td className="px-1.5 py-2 text-right tab-num font-semibold">{n2(m.competencia!.diferenca_vs_caixa)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <ul className="mt-4 space-y-2 text-[12.5px] text-ink-600 leading-snug list-disc pl-4">
                  {dados.meses.filter((m) => m.competencia).map((m, i) => (
                    <li key={i}><strong className="text-ink-800">{m.rotulo}:</strong> {m.competencia!.leitura}</li>
                  ))}
                </ul>
              </Cartao>
            )}

            <Cartao
              eyebrow="Modelo sugerido, a homologar" titulo="Lançamentos da apuração"
              direita={<BarraExportar grupos={todosLancamentos} nomeArquivo="apuracao-planos-de-saude" />}
            >
              {dados.meses.length > 1 && (
                <div className="mb-4 max-w-xs">
                  <SelectField value={String(Math.min(mesVisivel, dados.meses.length - 1))} onChange={(v) => setMesVisivel(parseInt(v))}>
                    {dados.meses.map((m, i) => <option key={i} value={i}>{m.rotulo}</option>)}
                  </SelectField>
                </div>
              )}
              {mesAtual && <TabelaLancamentos grupos={mesAtual.lancamentos} />}
              <p className="text-[11.5px] text-ink-400 mt-3 leading-snug">
                A exportação leva os lançamentos de todos os meses. No plano da ANS as deduções ficam em (-) Tributos Diretos de Operações de Assistência
                (federal para a CBS, estadual e municipal para o IBS): use a aba Plano de contas para aplicar esses códigos.
              </p>
            </Cartao>

            <Cartao eyebrow="Pontos em aberto" titulo="Alertas da DeRE e do estudo">
              <ul className="space-y-2.5">
                {dados.dere.map((a, i) => (
                  <li key={i} className="text-[12.5px] text-ink-700 leading-snug">
                    {a.texto}
                    {a.a_confirmar && (
                      <span className="ml-2 align-middle text-[10px] font-semibold uppercase tracking-[0.06em] text-amber-700 bg-amber-50 border border-amber-100 rounded-full px-1.5 py-0.5">Confirmar</span>
                    )}
                    <div className="text-[11px] text-ink-400 mt-0.5">{a.fonte}</div>
                  </li>
                ))}
              </ul>
            </Cartao>

            <Avisos itens={dados.avisos} />
          </>
        )}
      </section>
    </div>
  );
}
