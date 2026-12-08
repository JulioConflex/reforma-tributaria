"use client";

import { useState } from "react";
import { SelectField, parseBRL } from "../ui";
import { useConfigOverrides } from "../ConfigOverridesContext";
import {
  Avisos, BarraExportar, Campo, Cartao, ErroBox, GradeEditavel, PctField, Segmentado, TabelaLancamentos, Vazio,
  n2, pctNum, usePost, type ColunaGrade, type Linha,
} from "./comum";
import type { ResultadoCreditoFinanceiro } from "./tipos";

const ANOS = [2027, 2028, 2029, 2030, 2031, 2032, 2033];

const COLUNAS: ColunaGrade[] = [
  { chave: "rotulo", rotulo: "Parcela (data)", tipo: "texto", largura: 110 },
  { chave: "valor", rotulo: "Valor da parcela", tipo: "moeda", largura: 140 },
  { chave: "principal", rotulo: "Principal contido na parcela", tipo: "moeda", largura: 150 },
  { chave: "selic", rotulo: "Selic sobre o principal", tipo: "moeda", largura: 150 },
];

const vazia = (): Linha => ({ rotulo: "", valor: "", principal: "", selic: "" });

export default function CreditoFinanceiro() {
  const configOverrides = useConfigOverrides();
  const [ano, setAno] = useState(2027);
  const [origem, setOrigem] = useState<"lei" | "manual">("lei");
  const [aliq, setAliq] = useState("");
  const [parcelas, setParcelas] = useState<Linha[]>([vazia(), vazia(), vazia()]);

  const preenchidas = parcelas.filter((p) => parseBRL(p.valor ?? "") > 0);
  const corpo = preenchidas.length > 0 && (origem === "lei" || aliq.trim() !== "") ? {
    ano,
    aliquota_pct: origem === "manual" ? pctNum(aliq) : null,
    parcelas: preenchidas.map((p) => ({
      rotulo: p.rotulo ?? "", valor_parcela: parseBRL(p.valor), principal: parseBRL(p.principal ?? ""),
      selic_sobre_principal: parseBRL(p.selic ?? ""),
    })),
    config_overrides: configOverrides,
  } : null;

  const { dados, erro, carregando } = usePost<ResultadoCreditoFinanceiro>("/contador/credito-financeiro", corpo);

  const carregarExemplo = () => {
    setAno(2027); setOrigem("lei");
    setParcelas([
      { rotulo: "11/09/2023", valor: "2.635.021,58", principal: "1.666.666,67", selic: "674.049,99" },
      { rotulo: "11/09/2024", valor: "2.201.784,58", principal: "1.666.666,67", selic: "374.052,20" },
      { rotulo: "11/09/2025", valor: "1.978.494,63", principal: "1.666.666,67", selic: "217.235,07" },
    ]);
  };

  return (
    <div className="grid lg:grid-cols-[400px_1fr] gap-6 mt-6">
      <aside className="rounded-2xl bg-white hairline-strong p-6 lg:p-7 self-start">
        <div className="mb-5">
          <div className="text-[11px] uppercase tracking-[0.10em] text-brand-500 font-semibold">Art. 194 da LC 214/2025</div>
          <h2 className="font-display text-[20px] font-bold text-ink-900 mt-0.5 leading-tight">Crédito sobre juros de empréstimo</h2>
          <p className="text-[12.5px] text-ink-500 mt-1.5 leading-snug">
            Quem toma crédito de instituição financeira pode apropriar IBS e CBS sobre os juros efetivamente pagos, pelo regime de caixa: da parcela
            paga saem o principal e a Selic sobre o principal, e sobre o que sobra aplica-se a alíquota dos serviços financeiros.
          </p>
        </div>

        <Campo rotulo="Ano do pagamento">
          <SelectField value={String(ano)} onChange={(v) => setAno(parseInt(v))}>
            {ANOS.map((a) => <option key={a} value={a}>{a}</option>)}
          </SelectField>
        </Campo>

        <Campo
          rotulo="Alíquota dos serviços financeiros"
          dica="Do Art. 233 (soma de IBS e CBS): 10,85% em 2027 e 2028, 11,00% em 2029, 11,15%, 11,30%, 11,50% e 12,50% em 2033."
        >
          <Segmentado
            valor={origem} onChange={setOrigem}
            opcoes={[{ valor: "lei", rotulo: "Do Art. 233" }, { valor: "manual", rotulo: "Informar" }]}
          />
          {origem === "manual" && <div className="mt-2.5"><PctField value={aliq} onChange={setAliq} placeholder="10,85" /></div>}
          {dados && <p className="text-[11.5px] text-ink-500 mt-2 leading-snug">Em uso: {dados.aliquota_pct.toLocaleString("pt-BR", { maximumFractionDigits: 4 })}% ({dados.origem_aliquota}).</p>}
        </Campo>

        <div className="mt-5 pt-4 border-t border-ink-100 flex items-center justify-between gap-3 flex-wrap">
          <button type="button" onClick={carregarExemplo} className="text-[12.5px] font-semibold text-brand-600 hover:text-brand-700 transition">
            Carregar exemplo do estudo (slide 35)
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

      <section className="space-y-5 min-w-0">
        <Cartao eyebrow="Entrada de dados" titulo="Parcelas pagas">
          <GradeEditavel colunas={COLUNAS} linhas={parcelas} onChange={setParcelas} novaLinha={vazia} rotuloAdicionar="Adicionar parcela" max={120} />
          <p className="text-[11.5px] text-ink-400 mt-3 leading-snug">
            O principal e a Selic sobre o principal constam do demonstrativo da instituição financeira ou da planilha de amortização do contrato.
          </p>
        </Cartao>

        {erro && <ErroBox msg={erro} />}
        {!dados && !erro && <Vazio texto="Informe pelo menos uma parcela paga para calcular o crédito de IBS e CBS sobre os juros." />}

        {dados && (
          <>
            <div className="rounded-2xl bg-brand-800 mesh-navy text-ink-100 overflow-hidden">
              <div className="p-7 lg:p-8">
                <div className="text-[11px] uppercase tracking-[0.10em] text-brand-300 font-semibold mb-1">Crédito de IBS e CBS sobre os juros pagos</div>
                <div className="font-display text-[44px] leading-none font-bold text-white tab-num">R$ {n2(dados.totais.credito)}</div>
                <div className="mt-5 grid grid-cols-2 md:grid-cols-4 gap-3 text-[12.5px]">
                  {[
                    ["Despesa financeira paga", `R$ ${n2(dados.totais.despesa)}`],
                    ["Base do crédito", `R$ ${n2(dados.totais.base)}`],
                    ["CBS (estimativa)", `R$ ${n2(dados.totais.cbs)}`],
                    ["IBS (estimativa)", `R$ ${n2(dados.totais.ibs)}`],
                  ].map(([k, v]) => (
                    <div key={k} className="rounded-xl bg-white/[0.06] border border-white/10 px-3.5 py-2.5">
                      <div className="text-ink-300">{k}</div>
                      <div className="text-white font-semibold tab-num mt-0.5">{v}</div>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <Cartao eyebrow="Cálculo por parcela" titulo="Da parcela ao crédito">
              <div className="overflow-x-auto -mx-1">
                <table className="w-full text-[12.5px] min-w-[780px]">
                  <thead>
                    <tr className="text-[10.5px] uppercase tracking-[0.06em] text-ink-400 align-bottom">
                      {["Parcela", "Valor da parcela", "(-) Principal", "= Despesa financeira", "(-) Selic s/ principal", "= Base do crédito", "Crédito"].map((h, i) => (
                        <th key={h} className={`font-semibold px-1.5 pb-2 leading-tight ${i === 0 ? "text-left" : "text-right"}`}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-ink-100/70">
                    {dados.linhas.map((l, i) => (
                      <tr key={i}>
                        <td className="px-1.5 py-2 font-medium text-ink-800">{l.rotulo}</td>
                        <td className="px-1.5 py-2 text-right tab-num">{n2(l.valor_parcela)}</td>
                        <td className="px-1.5 py-2 text-right tab-num">{n2(l.principal)}</td>
                        <td className="px-1.5 py-2 text-right tab-num">{n2(l.despesa_financeira)}</td>
                        <td className="px-1.5 py-2 text-right tab-num">{n2(l.selic_sobre_principal)}</td>
                        <td className="px-1.5 py-2 text-right tab-num font-medium">{n2(l.base_credito)}</td>
                        <td className="px-1.5 py-2 text-right tab-num font-semibold text-ink-900">{n2(l.credito)}</td>
                      </tr>
                    ))}
                  </tbody>
                  <tfoot>
                    <tr className="border-t border-ink-200 font-semibold">
                      <td className="px-1.5 py-2 text-ink-600">Total</td>
                      <td colSpan={2} />
                      <td className="px-1.5 py-2 text-right tab-num">{n2(dados.totais.despesa)}</td>
                      <td />
                      <td className="px-1.5 py-2 text-right tab-num">{n2(dados.totais.base)}</td>
                      <td className="px-1.5 py-2 text-right tab-num text-ink-900">{n2(dados.totais.credito)}</td>
                    </tr>
                  </tfoot>
                </table>
              </div>
            </Cartao>

            <Cartao
              eyebrow="Modelo sugerido, a homologar" titulo="Lançamentos do crédito"
              direita={<BarraExportar grupos={dados.grupos} nomeArquivo="credito-sobre-juros-art-194" />}
            >
              <TabelaLancamentos grupos={dados.grupos} />
            </Cartao>

            <Avisos itens={dados.avisos} />
            <p className="text-[11.5px] text-ink-400 px-1 leading-snug">Fontes: {dados.fontes.join(" · ")}</p>
          </>
        )}
      </section>
    </div>
  );
}
