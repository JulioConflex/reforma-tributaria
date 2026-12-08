"use client";

import { useState } from "react";
import { CurrencyField, SelectField, TextField, parseBRL } from "../ui";
import BarraExportar from "./BarraExportar";
import {
  Avisos, BarraTexto, Campo, Cartao, ErroBox, Segmentado, TabelaLancamentos, n2, usePost,
} from "./comum";
import type { PoliticaFechamento, ResultadoFechamento } from "./tipos";

type Escolha = "" | "reconhecer" | "nao_reconhecer";

const ROTULO_POLITICA: Record<PoliticaFechamento, string> = {
  reconhecer: "Reconhecer o passivo e o crédito",
  nao_reconhecer: "Não reconhecer, com nota explicativa",
  nada_a_registrar: "Nada a registrar",
};

export default function Fechamento2026() {
  const [perfil, setPerfil] = useState<"geral" | "ans">("geral");
  const [regime, setRegime] = useState<"regular" | "simples">("regular");
  const [razao, setRazao] = useState("");
  const [cnpj, setCnpj] = useState("");
  const [responsavel, setResponsavel] = useState("");
  const [dataBase, setDataBase] = useState("31/12/2026");
  const [cumpre, setCumpre] = useState("sim");
  const [risco, setRisco] = useState("baixo");
  const [escolha, setEscolha] = useState<Escolha>("");
  const [debIbs, setDebIbs] = useState("");
  const [debCbs, setDebCbs] = useState("");
  const [ibsAp, setIbsAp] = useState("");
  const [ibsApr, setIbsApr] = useState("");
  const [cbsAp, setCbsAp] = useState("");
  const [cbsApr, setCbsApr] = useState("");
  const [feitos, setFeitos] = useState<Record<string, boolean>>({});

  const simples = regime === "simples";
  const { dados, erro, carregando } = usePost<ResultadoFechamento>("/contador/fechamento-2026", {
    perfil, regime,
    razao_social: razao, cnpj, responsavel, data_fechamento: dataBase,
    cumpre_acessorias: cumpre, risco_descumprimento: risco,
    politica: escolha || null,
    debitos_ibs: parseBRL(debIbs), debitos_cbs: parseBRL(debCbs),
    creditos_ibs_a_apropriar: parseBRL(ibsAp), creditos_ibs_apropriado: parseBRL(ibsApr),
    creditos_cbs_a_apropriar: parseBRL(cbsAp), creditos_cbs_apropriado: parseBRL(cbsApr),
  });

  const adotada = dados?.politica_adotada;
  const divergeDaSugestao = !!dados && dados.sugestao.politica !== dados.politica_adotada && dados.politica_adotada !== "nada_a_registrar";
  const nomeArquivo = (razao.trim() || "entidade").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

  return (
    <div className="grid lg:grid-cols-[400px_1fr] gap-6 mt-6">
      {/* ── Formulário ── */}
      <aside className="rounded-2xl bg-white hairline-strong p-6 lg:p-7 self-start">
        <div className="mb-5">
          <div className="text-[11px] uppercase tracking-[0.10em] text-brand-500 font-semibold">Período de teste</div>
          <h2 className="font-display text-[20px] font-bold text-ink-900 mt-0.5 leading-tight">Fechamento de 2026</h2>
          <p className="text-[12.5px] text-ink-500 mt-1.5 leading-snug">
            Em 2026 há IBS (0,1%) e CBS (0,9%) de teste, e o recolhimento é dispensado para quem cumprir as obrigações
            acessórias. A OT CFC nº 1/2026 não diz se o passivo deve ser reconhecido: a decisão é do contador, e aqui você a documenta.
          </p>
        </div>

        <Campo rotulo="Tipo de entidade">
          <Segmentado
            valor={perfil} onChange={setPerfil}
            opcoes={[{ valor: "geral", rotulo: "Empresa em geral" }, { valor: "ans", rotulo: "Operadora de saúde (ANS)" }]}
          />
        </Campo>

        <Campo rotulo="Regime tributário">
          <Segmentado
            valor={regime} onChange={setRegime}
            opcoes={[{ valor: "regular", rotulo: "Lucro Real ou Presumido" }, { valor: "simples", rotulo: "Simples Nacional" }]}
          />
        </Campo>

        <Campo rotulo="Razão social"><TextField value={razao} onChange={setRazao} placeholder="Nome da entidade" /></Campo>
        <div className="grid grid-cols-2 gap-3">
          <Campo rotulo="CNPJ"><TextField value={cnpj} onChange={setCnpj} placeholder="00.000.000/0000-00" /></Campo>
          <Campo rotulo="Data-base"><TextField value={dataBase} onChange={setDataBase} /></Campo>
        </div>
        <Campo rotulo="Contador responsável"><TextField value={responsavel} onChange={setResponsavel} placeholder="Nome e CRC" /></Campo>

        {!simples && (
          <>
            <div className="grid grid-cols-2 gap-3">
              <Campo rotulo="Cumpriu as acessórias?" dica="Campos de IBS e CBS nas notas.">
                <SelectField value={cumpre} onChange={setCumpre}>
                  <option value="sim">Sim</option>
                  <option value="parcial">Em parte</option>
                  <option value="nao">Não</option>
                </SelectField>
              </Campo>
              <Campo rotulo="Risco de descumprir" dica="Avaliação da entidade.">
                <SelectField value={risco} onChange={setRisco}>
                  <option value="baixo">Baixo</option>
                  <option value="medio">Médio</option>
                  <option value="alto">Alto</option>
                </SelectField>
              </Campo>
            </div>

            <Campo rotulo="Política adotada" dica="Por padrão o sistema segue a sugestão; escolha outra se o seu julgamento for diferente.">
              <Segmentado
                valor={escolha} onChange={setEscolha}
                opcoes={[
                  { valor: "", rotulo: "Seguir a sugestão" },
                  { valor: "reconhecer", rotulo: "Reconhecer" },
                  { valor: "nao_reconhecer", rotulo: "Não reconhecer" },
                ]}
              />
            </Campo>

            <div className="mt-5 pt-5 border-t border-ink-100">
              <div className="text-[10.5px] uppercase tracking-[0.08em] text-ink-500 font-semibold mb-3">
                Valores apurados em 2026 (acumulado do ano)
              </div>
              <div className="grid grid-cols-2 gap-3">
                <Campo rotulo="IBS nas notas emitidas"><CurrencyField value={debIbs} onChange={setDebIbs} /></Campo>
                <Campo rotulo="CBS nas notas emitidas"><CurrencyField value={debCbs} onChange={setDebCbs} /></Campo>
                <Campo rotulo="Crédito IBS a apropriar"><CurrencyField value={ibsAp} onChange={setIbsAp} /></Campo>
                <Campo rotulo="Crédito IBS apropriado"><CurrencyField value={ibsApr} onChange={setIbsApr} /></Campo>
                <Campo rotulo="Crédito CBS a apropriar"><CurrencyField value={cbsAp} onChange={setCbsAp} /></Campo>
                <Campo rotulo="Crédito CBS apropriado"><CurrencyField value={cbsApr} onChange={setCbsApr} /></Campo>
              </div>
              <p className="text-[11px] text-ink-400 leading-snug">
                Pode vir do extrato da apuração assistida da CBS no portal ou do controle das notas de 2026.
                Os valores são informativos: em 2026 não há recolhimento para quem cumpre as acessórias.
              </p>
            </div>
          </>
        )}

        <div className="mt-6 pt-5 border-t border-ink-100 flex items-center gap-2 text-[12px] text-ink-400">
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-brand-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-2 w-2 bg-brand-400" />
          </span>
          {carregando ? "Atualizando…" : "Os papéis de trabalho atualizam enquanto você digita"}
        </div>
      </aside>

      {/* ── Resultado ── */}
      <section className="space-y-5 min-w-0">
        {erro && <ErroBox msg={erro} />}

        {dados && (
          <>
            <div className="rounded-2xl bg-brand-800 mesh-navy text-ink-100 overflow-hidden relative">
              <div className="relative p-7 lg:p-8">
                <div className="text-[11px] uppercase tracking-[0.10em] text-brand-300 font-semibold mb-1">Política sugerida para 2026</div>
                <h3 className="font-display text-[24px] leading-tight font-bold text-white">{dados.sugestao.titulo}</h3>
                <ul className="mt-4 space-y-2 text-[13.5px] text-ink-200 leading-relaxed list-disc pl-5">
                  {dados.sugestao.motivos.map((m, i) => <li key={i}>{m}</li>)}
                </ul>
                {adotada && (
                  <div className="mt-5 inline-flex items-center gap-2 rounded-full bg-white/10 border border-white/15 px-3 py-1.5 text-[12px] font-semibold text-white">
                    Política no memorando: {ROTULO_POLITICA[adotada]}
                  </div>
                )}
                {divergeDaSugestao && (
                  <p className="mt-3 text-[12.5px] text-brand-200 leading-snug">
                    Você escolheu uma política diferente da sugestão. Registre no memorando os fundamentos técnicos dessa escolha.
                  </p>
                )}
              </div>
            </div>

            {adotada !== "nada_a_registrar" && (
              <div className="grid md:grid-cols-2 gap-4">
                {([
                  ["reconhecer", "A favor de reconhecer", "Item 28 da OT CFC nº 1/2026", dados.argumentos.reconhecer],
                  ["nao_reconhecer", "A favor de não reconhecer", "Item 29 da OT CFC nº 1/2026", dados.argumentos.nao_reconhecer],
                ] as const).map(([id, titulo, fonte, itens]) => (
                  <div
                    key={id}
                    className={`rounded-2xl bg-white px-5 py-5 ${adotada === id ? "border-2 border-brand-400" : "hairline"}`}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <h4 className="font-display text-[15px] font-bold text-ink-900">{titulo}</h4>
                      {adotada === id && (
                        <span className="text-[10.5px] font-semibold uppercase tracking-[0.08em] text-brand-700 bg-brand-50 rounded-full px-2 py-0.5">Adotada</span>
                      )}
                    </div>
                    <div className="text-[11px] text-ink-400 mb-3">{fonte}</div>
                    <ul className="space-y-1.5 text-[12.5px] text-ink-600 leading-snug list-disc pl-4">
                      {itens.map((t, i) => <li key={i}>{t}</li>)}
                    </ul>
                  </div>
                ))}
              </div>
            )}

            {adotada !== "nada_a_registrar" && (
              <Cartao eyebrow="Item 30 da OT CFC nº 1/2026" titulo="As quatro etapas da documentação">
                <div className="grid sm:grid-cols-2 gap-3">
                  {dados.etapas.map((e) => (
                    <div key={e.n} className="rounded-xl border border-ink-100 px-4 py-3.5 flex gap-3">
                      <div className="w-7 h-7 rounded-full bg-brand-50 text-brand-700 font-display font-bold text-[13px] flex items-center justify-center shrink-0">{e.n}</div>
                      <div>
                        <div className="text-[13px] font-semibold text-ink-900">{e.titulo}</div>
                        <p className="text-[12px] text-ink-500 leading-snug mt-0.5">{e.texto}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </Cartao>
            )}

            {adotada !== "nada_a_registrar" && (
              <Cartao eyebrow="Informativo" titulo="Valores apurados em 2026">
                <div className="overflow-x-auto">
                  <table className="w-full text-[13px]">
                    <thead>
                      <tr className="text-[10.5px] uppercase tracking-[0.08em] text-ink-400">
                        <th className="text-left font-semibold pb-2" />
                        <th className="text-right font-semibold pb-2 pl-6">IBS</th>
                        <th className="text-right font-semibold pb-2 pl-6">CBS</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-ink-100/70">
                      <tr><td className="py-2 text-ink-600">Débitos nas notas emitidas</td><td className="py-2 pl-6 text-right tab-num">{n2(dados.totais.debitos_ibs)}</td><td className="py-2 pl-6 text-right tab-num">{n2(dados.totais.debitos_cbs)}</td></tr>
                      <tr><td className="py-2 text-ink-600">Créditos nas notas de entrada</td><td className="py-2 pl-6 text-right tab-num">{n2(dados.totais.creditos_ibs)}</td><td className="py-2 pl-6 text-right tab-num">{n2(dados.totais.creditos_cbs)}</td></tr>
                      <tr className="font-semibold">
                        <td className="py-2 text-ink-900">Resultado (positivo: a pagar; negativo: a recuperar)</td>
                        <td className="py-2 pl-6 text-right tab-num">{n2(dados.totais.resultado_ibs)}</td>
                        <td className="py-2 pl-6 text-right tab-num">{n2(dados.totais.resultado_cbs)}</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </Cartao>
            )}

            {adotada === "reconhecer" && (
              <>
                <Cartao
                  eyebrow="Modelo sugerido, a homologar" titulo="Lançamentos durante 2026"
                  direita={<BarraExportar grupos={dados.lancamentos.registro} nomeArquivo={`fechamento-2026-registro-${nomeArquivo}`} dataSugerida={dataBase} />}
                >
                  <TabelaLancamentos grupos={dados.lancamentos.registro} />
                </Cartao>
                <Cartao
                  eyebrow="Modelo sugerido, a homologar" titulo="Baixa em 31/12/2026"
                  direita={<BarraExportar grupos={dados.lancamentos.encerramento} nomeArquivo={`fechamento-2026-baixa-${nomeArquivo}`} dataSugerida={dataBase} />}
                >
                  <TabelaLancamentos grupos={dados.lancamentos.encerramento} />
                </Cartao>
              </>
            )}

            <Cartao
              eyebrow="Papel de trabalho" titulo="Memorando técnico"
              direita={<BarraTexto texto={dados.memorando} nomeArquivo={`memorando-fechamento-2026-${nomeArquivo}`} />}
            >
              <pre className="whitespace-pre-wrap font-sans text-[13px] leading-relaxed text-ink-800 bg-ink-50 rounded-xl p-4 max-h-[460px] overflow-auto">{dados.memorando}</pre>
            </Cartao>

            <Cartao
              eyebrow="Demonstrações contábeis" titulo="Nota explicativa"
              direita={<BarraTexto texto={dados.nota_explicativa} nomeArquivo={`nota-explicativa-2026-${nomeArquivo}`} />}
            >
              <pre className="whitespace-pre-wrap font-sans text-[13px] leading-relaxed text-ink-800 bg-ink-50 rounded-xl p-4 max-h-[360px] overflow-auto">{dados.nota_explicativa}</pre>
              <p className="text-[11.5px] text-ink-400 mt-2.5 leading-snug">
                Texto-base: ajuste ao padrão das suas demonstrações e complete o que estiver entre colchetes.
              </p>
            </Cartao>

            {adotada !== "nada_a_registrar" && (
              <Cartao eyebrow="Antes de fechar" titulo="Lista de conferência">
                <ul className="space-y-2.5">
                  {dados.checklist.map((c) => (
                    <li key={c.id}>
                      <label className="flex items-start gap-2.5 cursor-pointer">
                        <input
                          type="checkbox" checked={!!feitos[c.id]} className="mt-0.5 accent-brand-600"
                          onChange={(e) => setFeitos((f) => ({ ...f, [c.id]: e.target.checked }))}
                        />
                        <span className={`text-[13px] leading-snug ${feitos[c.id] ? "text-ink-400 line-through" : "text-ink-700"}`}>
                          {c.texto}
                          {c.a_confirmar && (
                            <span className="ml-2 align-middle text-[10px] font-semibold uppercase tracking-[0.06em] text-amber-700 bg-amber-50 border border-amber-100 rounded-full px-1.5 py-0.5 no-underline">
                              Confirmar
                            </span>
                          )}
                        </span>
                      </label>
                    </li>
                  ))}
                </ul>
              </Cartao>
            )}

            <Avisos itens={dados.avisos} />
          </>
        )}
      </section>
    </div>
  );
}
