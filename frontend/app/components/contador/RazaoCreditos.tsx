"use client";

import { useState } from "react";
import { TextField, parseBRL } from "../ui";
import {
  Avisos, BarraExportar, Cartao, CelulaMoeda, ErroBox, TabelaLancamentos, Vazio, n2, usePost,
} from "./comum";
import type { RazaoTributoResultado, ResultadoRazao } from "./tipos";

type Campo =
  | "a_apropriar_inicial" | "entradas" | "estornos_a_apropriar" | "apropriado_no_periodo"
  | "apropriado_inicial" | "estornos_apropriado" | "utilizado_compensacao" | "pedido_ressarcimento"
  | "debitos_periodo" | "resultado_apuracao_assistida";
type Entrada = Record<Campo, string>;

const vazio = (): Entrada => ({
  a_apropriar_inicial: "", entradas: "", estornos_a_apropriar: "", apropriado_no_periodo: "",
  apropriado_inicial: "", estornos_apropriado: "", utilizado_compensacao: "", pedido_ressarcimento: "",
  debitos_periodo: "", resultado_apuracao_assistida: "",
});

interface LinhaForm { chave: Campo; rotulo: string; dica?: string; secao?: string; negativo?: boolean }

const LINHAS: LinhaForm[] = [
  { chave: "a_apropriar_inicial", rotulo: "Saldo inicial a apropriar", secao: "Crédito a apropriar" },
  { chave: "entradas", rotulo: "(+) Créditos destacados nas notas de entrada" },
  { chave: "estornos_a_apropriar", rotulo: "(-) Estornos e devoluções" },
  { chave: "apropriado_no_periodo", rotulo: "(-) Passou para apropriado no período", dica: "Quando o débito do fornecedor foi extinto: informação da apuração assistida ou da DeRE." },
  { chave: "apropriado_inicial", rotulo: "Saldo inicial apropriado", secao: "Crédito apropriado" },
  { chave: "estornos_apropriado", rotulo: "(-) Estornos" },
  { chave: "utilizado_compensacao", rotulo: "(-) Utilizado na compensação com débitos" },
  { chave: "pedido_ressarcimento", rotulo: "(-) Pedido de ressarcimento" },
  { chave: "debitos_periodo", rotulo: "Débitos do período (notas emitidas)", secao: "Apuração" },
  { chave: "resultado_apuracao_assistida", rotulo: "Resultado no portal da apuração assistida", dica: "Opcional, para conciliar. Positivo é devedor e negativo é credor.", negativo: true },
];

const paraApi = (e: Entrada) => ({
  a_apropriar_inicial: parseBRL(e.a_apropriar_inicial), entradas: parseBRL(e.entradas),
  estornos_a_apropriar: parseBRL(e.estornos_a_apropriar), apropriado_no_periodo: parseBRL(e.apropriado_no_periodo),
  apropriado_inicial: parseBRL(e.apropriado_inicial), estornos_apropriado: parseBRL(e.estornos_apropriado),
  utilizado_compensacao: parseBRL(e.utilizado_compensacao), pedido_ressarcimento: parseBRL(e.pedido_ressarcimento),
  debitos_periodo: parseBRL(e.debitos_periodo),
  resultado_apuracao_assistida: e.resultado_apuracao_assistida.trim() === "" ? null : parseBRL(e.resultado_apuracao_assistida),
});

function Linha({ rotulo, valor, negrito, sinal }: { rotulo: string; valor: number; negrito?: boolean; sinal?: "+" | "-" }) {
  return (
    <div className={`flex items-baseline justify-between gap-3 py-1 ${negrito ? "border-t border-ink-200 mt-1 pt-2 font-semibold text-ink-900" : "text-ink-600"}`}>
      <span className="text-[12.5px]">{rotulo}</span>
      <span className="tab-num text-[13px]">{sinal && valor !== 0 ? `${sinal} ` : ""}{n2(valor)}</span>
    </div>
  );
}

function BlocoTributo({ r }: { r: RazaoTributoResultado }) {
  return (
    <div className="rounded-2xl bg-white hairline px-6 py-5">
      <h4 className="font-display text-[17px] font-bold text-ink-900 mb-3">{r.nome}</h4>
      <div className="text-[10.5px] uppercase tracking-[0.08em] text-ink-500 font-semibold mb-1">A apropriar</div>
      <Linha rotulo="Saldo inicial" valor={r.a_apropriar.inicial} />
      <Linha rotulo="Entradas do período" valor={r.a_apropriar.entradas} sinal="+" />
      <Linha rotulo="Estornos" valor={r.a_apropriar.estornos} sinal="-" />
      <Linha rotulo="Passou para apropriado" valor={r.a_apropriar.apropriado} sinal="-" />
      <Linha rotulo="Saldo final a apropriar" valor={r.a_apropriar.final} negrito />

      <div className="text-[10.5px] uppercase tracking-[0.08em] text-ink-500 font-semibold mt-4 mb-1">Apropriado</div>
      <Linha rotulo="Saldo inicial" valor={r.apropriado.inicial} />
      <Linha rotulo="Vindo de a apropriar" valor={r.apropriado.apropriado} sinal="+" />
      <Linha rotulo="Estornos" valor={r.apropriado.estornos} sinal="-" />
      <Linha rotulo="Utilizado na compensação" valor={r.apropriado.utilizado} sinal="-" />
      <Linha rotulo="Pedido de ressarcimento" valor={r.apropriado.pedido_ressarcimento} sinal="-" />
      <Linha rotulo="Saldo final apropriado" valor={r.apropriado.final} negrito />

      <div className="text-[10.5px] uppercase tracking-[0.08em] text-ink-500 font-semibold mt-4 mb-1">Apuração do período</div>
      <Linha rotulo="Débitos das notas emitidas" valor={r.debitos} />
      <Linha rotulo="Crédito utilizado" valor={r.apropriado.utilizado} sinal="-" />
      <Linha rotulo={r.resultado_contabil >= 0 ? "Resultado: a pagar" : "Resultado: a recuperar"} valor={Math.abs(r.resultado_contabil)} negrito />
    </div>
  );
}

export default function RazaoCreditos() {
  const [periodo, setPeriodo] = useState("");
  const [ibs, setIbs] = useState<Entrada>(vazio);
  const [cbs, setCbs] = useState<Entrada>(vazio);

  const algumValor = [ibs, cbs].some((e) => Object.values(e).some((v) => v.trim() !== ""));
  const corpo = algumValor ? { periodo, ibs: paraApi(ibs), cbs: paraApi(cbs) } : null;
  const { dados, erro, carregando } = usePost<ResultadoRazao>("/contador/creditos/razao", corpo);

  const carregarExemplo = () => {
    setPeriodo("Jan/2027");
    setIbs({ ...vazio(), a_apropriar_inicial: "100,00", entradas: "50,00", apropriado_no_periodo: "120,00", apropriado_inicial: "10,00", utilizado_compensacao: "80,00", debitos_periodo: "200,00", resultado_apuracao_assistida: "120,00" });
    setCbs({ ...vazio(), a_apropriar_inicial: "1.000,00", entradas: "500,00", apropriado_no_periodo: "1.200,00", apropriado_inicial: "100,00", utilizado_compensacao: "800,00", debitos_periodo: "2.000,00", resultado_apuracao_assistida: "1.500,00" });
  };

  const inconsistencias = dados ? [...dados.ibs.inconsistencias, ...dados.cbs.inconsistencias] : [];
  const grupos = dados ? [...dados.ibs.grupos, ...dados.cbs.grupos] : [];

  return (
    <div className="mt-6 space-y-5">
      <Cartao
        eyebrow="Razão auxiliar de créditos" titulo="Movimento do período"
        direita={<button type="button" onClick={carregarExemplo} className="text-[12.5px] font-semibold text-brand-600 hover:text-brand-700 transition">Carregar exemplo ilustrativo</button>}
      >
        <p className="text-[12.5px] text-ink-500 leading-snug mb-4 max-w-3xl">
          O crédito de IBS e CBS passa por estágios: nasce <strong>a apropriar</strong> na entrada da nota, vira <strong>apropriado</strong> quando o débito da etapa
          anterior é extinto (Art. 27) e só então pode ser <strong>utilizado</strong> na compensação ou pedido em ressarcimento. Preencha o movimento do mês para
          ver os saldos, os lançamentos e conciliar com a apuração assistida.
        </p>
        <div className="max-w-xs mb-4">
          <div className="text-[10.5px] uppercase tracking-[0.08em] text-ink-500 font-semibold mb-1">Período</div>
          <TextField value={periodo} onChange={setPeriodo} placeholder="Ex.: jan/2027" />
        </div>
        <div className="overflow-x-auto -mx-1">
          <table className="w-full text-[13px] min-w-[560px]">
            <thead>
              <tr className="text-[10.5px] uppercase tracking-[0.08em] text-ink-400">
                <th className="text-left font-semibold px-1 pb-2" />
                <th className="text-right font-semibold px-1 pb-2 w-[170px]">IBS</th>
                <th className="text-right font-semibold px-1 pb-2 w-[170px]">CBS</th>
              </tr>
            </thead>
            <tbody>
              {LINHAS.map((l) => (
                <tr key={l.chave} className="align-top">
                  <td className="px-1 py-1.5 pr-4">
                    {l.secao && <div className="text-[10.5px] uppercase tracking-[0.08em] text-brand-600 font-semibold pt-2 pb-1">{l.secao}</div>}
                    <div className="text-ink-700">{l.rotulo}</div>
                    {l.dica && <div className="text-[11px] text-ink-400 leading-snug">{l.dica}</div>}
                  </td>
                  <td className="px-1 py-1.5 align-bottom">
                    <CelulaMoeda value={ibs[l.chave]} onChange={(v) => setIbs((e) => ({ ...e, [l.chave]: v }))} rotulo={`${l.rotulo}, IBS`} negativo={l.negativo} />
                  </td>
                  <td className="px-1 py-1.5 align-bottom">
                    <CelulaMoeda value={cbs[l.chave]} onChange={(v) => setCbs((e) => ({ ...e, [l.chave]: v }))} rotulo={`${l.rotulo}, CBS`} negativo={l.negativo} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="mt-3 flex items-center gap-2 text-[12px] text-ink-400">
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-brand-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-2 w-2 bg-brand-400" />
          </span>
          {carregando ? "Calculando…" : "Atualiza ao digitar"}
        </div>
      </Cartao>

      {erro && <ErroBox msg={erro} />}
      {!dados && !erro && <Vazio texto="Preencha o movimento do período para ver os saldos de crédito de IBS e CBS." />}

      {dados && (
        <>
          {inconsistencias.length > 0 && (
            <div className="rounded-2xl bg-red-50 border border-red-200 px-5 py-4 text-[12.5px] text-red-700 leading-relaxed">
              <div className="font-semibold mb-1">Confira os valores informados</div>
              <ul className="list-disc pl-4 space-y-1">{inconsistencias.map((t, i) => <li key={i}>{t}</li>)}</ul>
            </div>
          )}

          <div className="grid md:grid-cols-2 gap-4">
            <BlocoTributo r={dados.ibs} />
            <BlocoTributo r={dados.cbs} />
          </div>

          {dados.conciliacao.length > 0 && (
            <Cartao eyebrow="Contabilidade x portal" titulo="Conciliação com a apuração assistida">
              <div className="space-y-4">
                {dados.conciliacao.map((c) => (
                  <div key={c.tributo} className={`rounded-xl border px-4 py-3.5 ${c.conciliado ? "border-emerald-200 bg-emerald-50" : "border-amber-200 bg-amber-50"}`}>
                    <div className="flex items-center justify-between gap-3 flex-wrap">
                      <div className={`text-[13px] font-semibold ${c.conciliado ? "text-emerald-800" : "text-amber-800"}`}>
                        {c.tributo}: {c.conciliado ? "conciliado" : "divergente"}
                      </div>
                      <div className="text-[12.5px] tab-num text-ink-700">
                        Contabilidade {n2(c.resultado_contabil)} · Portal {n2(c.resultado_portal)}
                        {!c.conciliado && <strong className="ml-2 text-amber-800">Diferença {n2(c.diferenca)}</strong>}
                      </div>
                    </div>
                    {c.sugestoes.length > 0 && (
                      <ul className="mt-2 list-disc pl-4 space-y-1 text-[12px] text-amber-800 leading-snug">{c.sugestoes.map((s, i) => <li key={i}>{s}</li>)}</ul>
                    )}
                  </div>
                ))}
              </div>
            </Cartao>
          )}

          {grupos.length > 0 && (
            <Cartao
              eyebrow="Modelo sugerido, a homologar" titulo="Lançamentos do período"
              direita={<BarraExportar grupos={grupos} nomeArquivo="razao-creditos-ibs-cbs" />}
            >
              <TabelaLancamentos grupos={grupos} />
            </Cartao>
          )}

          <Avisos itens={dados.avisos} />
        </>
      )}
    </div>
  );
}
