"use client";

/*
 * Janela "Exportar para a Domínio": escolhe a empresa (o plano de contas dela e o Código
 * Matriz/Filial do cadastro vão no arquivo), confere os códigos reduzidos das contas usadas
 * e baixa o .txt no padrão de importação de lançamentos da Domínio.
 */

import { useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { FieldLabel, SelectField, TextField } from "../ui";
import { usePlano } from "./cadastro";
import { Botao, Campo, baixarArquivo } from "./comum";
import { montarDominio, reduzidoValido, textoDominio } from "./dominio";
import { AvisoEstadoEmpresas } from "./Empresas";
import { dataValida, mascararData, slug, somenteDigitos, ultimoDiaMesAnterior } from "./formatos";
import type { GrupoLancamento } from "./tipos";

const CELULA = "w-full rounded-lg bg-white text-ink-900 text-[13px] font-medium py-1.5 px-2.5 hairline-strong focus:outline-none focus:ring-2 focus:ring-brand-400/40 transition";
const LINHAS_NA_PREVIA = 8;

const temValor = (g: GrupoLancamento) => g.linhas.some((l) => l.debito > 0 || l.credito > 0);

export default function ExportarDominio({
  grupos, nomeArquivo, dataSugerida, onFechar,
}: { grupos: GrupoLancamento[]; nomeArquivo: string; dataSugerida?: string; onFechar: () => void }) {
  const {
    estado, empresas, empresa, selecionar, navegar, mapa, definir, planoCarregando, planoErro, tentarDeNovo,
    gravacao, erroGravacao, salvarAgora,
  } = usePlano();

  const [dataPadrao, setDataPadrao] = useState(() => (dataSugerida && dataValida(dataSugerida) ? dataSugerida : ultimoDiaMesAnterior()));
  const [datas, setDatas] = useState<Record<number, string>>({});
  const [codHistorico, setCodHistorico] = useState("");
  const [textoHistorico, setTextoHistorico] = useState("");
  const [agruparLote, setAgruparLote] = useState(false);
  const [baixadoTexto, setBaixadoTexto] = useState<string | null>(null);

  useEffect(() => {
    const aoTecla = (e: KeyboardEvent) => { if (e.key === "Escape") onFechar(); };
    document.addEventListener("keydown", aoTecla);
    const anterior = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", aoTecla);
      document.body.style.overflow = anterior;
    };
  }, [onFechar]);

  const datasPreenchidas = useMemo(() => {
    const o: Record<number, string> = {};
    for (const [k, v] of Object.entries(datas)) if (v.trim()) o[Number(k)] = v.trim();
    return o;
  }, [datas]);

  const matrizFilial = empresa?.codigo_matriz_filial ?? "";
  const resultado = useMemo(
    () => montarDominio(grupos, mapa, { dataPadrao, datas: datasPreenchidas, matrizFilial, codHistorico, textoHistorico, agruparLote }),
    [grupos, mapa, dataPadrao, datasPreenchidas, matrizFilial, codHistorico, textoHistorico, agruparLote],
  );
  const texto = useMemo(() => textoDominio(resultado.linhas), [resultado.linhas]);

  const problemas: string[] = [];
  if (!empresa) problemas.push("Escolha a empresa: o plano de contas dela e o Código Matriz/Filial do cadastro vão no arquivo.");
  else if (!matrizFilial) problemas.push(`A empresa "${empresa.nome}" não tem Código Matriz/Filial. Edite o cadastro na seção Empresas.`);
  if (empresa && planoErro) problemas.push("O plano de contas da empresa não foi carregado: sem ele o arquivo sairia sem os códigos das contas.");
  else if (empresa && planoCarregando) problemas.push("Aguarde o carregamento do plano de contas da empresa.");
  else if (empresa && resultado.semCodigo.length) {
    problemas.push(`Falta o código reduzido de ${resultado.semCodigo.length} ${resultado.semCodigo.length === 1 ? "conta" : "contas"} (campos em destaque na lista abaixo).`);
  }
  problemas.push(...resultado.erros);

  const podeBaixar = !!empresa && !planoCarregando && !planoErro && resultado.semCodigo.length === 0 && problemas.length === 0;
  const jaBaixado = texto !== "" && baixadoTexto === texto;

  const baixar = () => {
    if (!podeBaixar || !empresa) return;
    baixarArquivo(`dominio-${slug(empresa.nome, 30)}-${nomeArquivo}.txt`, texto, "text/plain;charset=utf-8");
    setBaixadoTexto(texto);
  };

  const gruposComValor = grupos.map((g, i) => ({ g, i })).filter(({ g }) => temValor(g));
  const previa = resultado.linhas.slice(0, LINHAS_NA_PREVIA).map((l) => l.split(";"));
  const editavel = !!empresa && !planoCarregando && !planoErro;

  return createPortal(
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ink-900/60 backdrop-blur-sm"
      onMouseDown={(e) => { if (e.target === e.currentTarget) onFechar(); }}
      role="dialog" aria-modal="true" aria-labelledby="exportar-dominio-titulo"
    >
      <div className="w-full max-w-4xl rounded-2xl bg-white shadow-2xl flex flex-col max-h-[92vh] overflow-hidden">
        <div className="flex items-start justify-between gap-4 px-4 sm:px-6 py-4 border-b border-ink-100">
          <div>
            <div id="exportar-dominio-titulo" className="font-display font-bold text-[17px] text-ink-900">Exportar para a Domínio</div>
            <div className="text-[12px] text-ink-500 mt-0.5 leading-snug">
              Gera o arquivo de lançamentos contábeis no padrão de importação da Domínio, com as contas pelo código reduzido da empresa escolhida.
            </div>
          </div>
          <button
            type="button" onClick={onFechar} aria-label="Fechar"
            className="w-8 h-8 shrink-0 flex items-center justify-center rounded-lg text-ink-400 hover:text-ink-700 hover:bg-ink-100 transition-colors"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>

        <div className="overflow-y-auto px-4 sm:px-6 py-5 space-y-6 flex-1">
          {estado !== "ok" ? (
            <AvisoEstadoEmpresas />
          ) : empresas.length === 0 ? (
            <div className="rounded-xl bg-amber-50 border border-amber-200 px-4 py-4 text-[13px] text-amber-900 leading-relaxed">
              <div className="font-semibold">Nenhuma empresa cadastrada.</div>
              <p className="mt-1">Cada empresa tem o seu plano de contas e o seu Código Matriz/Filial. Cadastre a empresa primeiro.</p>
              <div className="mt-3"><Botao onClick={() => { navegar("empresas"); onFechar(); }}>Ir para o cadastro de empresas</Botao></div>
            </div>
          ) : (
            <>
              <section>
                <div className="grid sm:grid-cols-[1fr_auto] gap-4 items-end">
                  <Campo rotulo="Empresa" className="mb-0">
                    <SelectField value={empresa?.id ?? ""} onChange={(v) => selecionar(v || null)}>
                      <option value="">Selecione a empresa…</option>
                      {empresas.map((e) => <option key={e.id} value={e.id}>{e.nome}</option>)}
                    </SelectField>
                  </Campo>
                  <div className="rounded-lg bg-ink-50 px-4 py-2.5 min-w-[190px]">
                    <div className="text-[10.5px] uppercase tracking-[0.08em] text-ink-500 font-semibold">Código Matriz/Filial</div>
                    <div className="font-display text-[18px] font-bold tab-num leading-tight">
                      {empresa ? (matrizFilial || <span className="text-amber-700 text-[13px]">não informado</span>) : <span className="text-ink-300">-</span>}
                    </div>
                  </div>
                </div>
                {planoErro && (
                  <div className="mt-3 rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-[12.5px] text-red-700 flex flex-wrap items-center justify-between gap-2">
                    <span>{planoErro}</span>
                    <Botao onClick={tentarDeNovo}>Tentar de novo</Botao>
                  </div>
                )}
                {empresa && planoCarregando && <p className="text-[12px] text-ink-500 mt-2">Carregando o plano de contas da empresa…</p>}
              </section>

              <section className="grid sm:grid-cols-2 gap-x-5">
                <Campo rotulo="Data dos lançamentos" dica="Vale para todos os lançamentos. Para datas diferentes, use a lista abaixo.">
                  <TextField value={dataPadrao} onChange={(v) => setDataPadrao(mascararData(v))} placeholder="dd/mm/aaaa" inputMode="numeric" autoComplete="off" />
                </Campo>
                <Campo rotulo="Código do histórico (opcional)" dica="Código de um histórico padrão cadastrado na Domínio. Em branco, a coluna sai vazia.">
                  <TextField value={codHistorico} onChange={(v) => setCodHistorico(somenteDigitos(v).slice(0, 10))} placeholder="ex.: 12" inputMode="numeric" autoComplete="off" />
                </Campo>
                <Campo
                  rotulo="Complemento do histórico (opcional)" className="mb-4 sm:col-span-2"
                  dica="Em branco, cada linha leva o título do lançamento e o histórico da conta. Se preencher, o mesmo texto vai em todas as linhas."
                >
                  <TextField value={textoHistorico} onChange={setTextoHistorico} maxLength={200} placeholder="ex.: FATURAMENTO CONTRAPRESTAÇÃO - 11/2026" autoComplete="off" />
                </Campo>

                {gruposComValor.length > 1 && (
                  <details className="sm:col-span-2 mb-4 rounded-xl border border-ink-100 px-4 py-3">
                    <summary className="cursor-pointer text-[12.5px] font-semibold text-ink-700">Datas diferentes por lançamento</summary>
                    <div className="mt-3 space-y-2">
                      {gruposComValor.map(({ g, i }) => (
                        <div key={i} className="grid grid-cols-[1fr_130px] gap-3 items-center">
                          <span className="text-[12.5px] text-ink-700 leading-snug">{g.titulo}</span>
                          <input
                            value={datas[i] ?? ""} onChange={(e) => setDatas((d) => ({ ...d, [i]: mascararData(e.target.value) }))}
                            placeholder={dataPadrao || "dd/mm/aaaa"} inputMode="numeric" aria-label={`Data de ${g.titulo}`} className={`${CELULA} tab-num`}
                          />
                        </div>
                      ))}
                      <p className="text-[11px] text-ink-400 leading-snug">Campo em branco usa a data dos lançamentos acima.</p>
                    </div>
                  </details>
                )}

                <label className="sm:col-span-2 flex items-start gap-2.5 text-[12.5px] text-ink-700 leading-snug cursor-pointer">
                  <input
                    type="checkbox" checked={agruparLote} onChange={(e) => setAgruparLote(e.target.checked)}
                    className="mt-0.5 h-4 w-4 shrink-0 accent-brand-500"
                  />
                  <span>
                    <span className="font-semibold">Marcar o início do lote só na primeira linha de cada lançamento.</span>{" "}
                    Desmarcado, todas as linhas saem com Inicia Lote igual a 1, como no seu arquivo de exemplo. Use esta opção só se a sua Domínio
                    importar assim os lançamentos com várias contas; na dúvida, teste primeiro com um arquivo pequeno.
                  </span>
                </label>
              </section>

              {empresa && resultado.usadas.length > 0 && (
                <section>
                  <FieldLabel>Contas usadas neste arquivo e o código reduzido de cada uma</FieldLabel>
                  <div className="rounded-xl border border-ink-100 overflow-hidden">
                    <table className="w-full text-[12.5px]">
                      <thead>
                        <tr className="text-[10.5px] uppercase tracking-[0.08em] text-ink-400 bg-ink-50">
                          <th className="text-left font-semibold px-4 py-2">Conta</th>
                          <th className="text-left font-semibold px-3 py-2 w-[150px]">Código reduzido</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-ink-100/70">
                        {resultado.usadas.map((c) => {
                          const m = mapa[c.chave];
                          const faltando = !reduzidoValido(m?.reduzido);
                          return (
                            <tr key={c.chave} className={faltando && editavel ? "bg-amber-50/70" : ""}>
                              <td className="px-4 py-2 text-ink-800">
                                {m?.nome || c.nome}
                                {m?.codigo && <span className="ml-2 font-mono text-[11px] text-ink-400">{m.codigo}</span>}
                              </td>
                              <td className="px-3 py-1.5">
                                <input
                                  value={m?.reduzido ?? ""} disabled={!editavel} inputMode="numeric" maxLength={10} placeholder="ex.: 73"
                                  onChange={(e) => definir(c.chave, "reduzido", somenteDigitos(e.target.value).slice(0, 10))}
                                  aria-label={`Código reduzido de ${c.nome}`}
                                  className={`${CELULA} font-mono ${faltando && editavel ? "ring-2 ring-amber-300" : ""} disabled:opacity-50`}
                                />
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                  <p className="text-[11.5px] text-ink-400 mt-1.5 leading-snug">
                    O que você digitar aqui fica salvo no plano de contas da empresa
                    {gravacao === "salvando" && " (salvando…)"}
                    {gravacao === "salvo" && " (salvo)"}.
                  </p>
                  {gravacao === "erro" && (
                    <div className="mt-2 rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-[12.5px] text-red-700 flex flex-wrap items-center justify-between gap-2">
                      <span>Os códigos ainda não foram salvos no sistema: {erroGravacao}</span>
                      <Botao onClick={salvarAgora}>Tentar salvar de novo</Botao>
                    </div>
                  )}
                </section>
              )}

              {previa.length > 0 && (
                <section>
                  <FieldLabel>Prévia do arquivo</FieldLabel>
                  <div className="rounded-xl border border-ink-100 overflow-x-auto">
                    <table className="w-full text-[12px] min-w-[720px]">
                      <thead>
                        <tr className="text-[10.5px] uppercase tracking-[0.06em] text-ink-400 bg-ink-50">
                          {["Data", "Débito", "Crédito", "Valor", "Hist.", "Complemento", "Lote", "Filial"].map((c) => (
                            <th key={c} className="text-left font-semibold px-3 py-2 whitespace-nowrap">{c}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-ink-100/70">
                        {previa.map((c, i) => (
                          <tr key={i} className="tab-num">
                            <td className="px-3 py-1.5 whitespace-nowrap">{c[0]}</td>
                            <td className="px-3 py-1.5 font-mono">{c[1]}</td>
                            <td className="px-3 py-1.5 font-mono">{c[2]}</td>
                            <td className="px-3 py-1.5 text-right whitespace-nowrap">{c[3]}</td>
                            <td className="px-3 py-1.5">{c[4]}</td>
                            <td className="px-3 py-1.5 text-ink-600">{c[5]}</td>
                            <td className="px-3 py-1.5">{c[6]}</td>
                            <td className="px-3 py-1.5">{c[7]}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <p className="text-[11.5px] text-ink-400 mt-1.5 leading-snug">
                    {resultado.linhas.length > LINHAS_NA_PREVIA && `Mostrando ${LINHAS_NA_PREVIA} de ${resultado.linhas.length} linhas. `}
                    Cada linha do arquivo liga uma conta de débito a uma de crédito: os lançamentos com várias contas de um lado
                    são abertos em pares, e a soma por conta continua igual à dos lançamentos do módulo.
                  </p>
                </section>
              )}

              {problemas.length > 0 && (
                <div role="alert" className="rounded-xl bg-amber-50 border border-amber-200 px-4 py-3 text-[12.5px] text-amber-900 leading-relaxed">
                  <div className="font-semibold mb-1">Antes de baixar:</div>
                  <ul className="list-disc pl-4 space-y-1">{problemas.map((p, i) => <li key={i}>{p}</li>)}</ul>
                  {empresa && !matrizFilial && (
                    <div className="mt-2"><Botao onClick={() => { navegar("empresas"); onFechar(); }}>Abrir o cadastro de empresas</Botao></div>
                  )}
                </div>
              )}
              {jaBaixado && (
                <div role="status" className="rounded-xl bg-emerald-50 border border-emerald-200 px-4 py-3 text-[12.5px] text-emerald-800">
                  Arquivo baixado com {resultado.linhas.length} {resultado.linhas.length === 1 ? "linha" : "linhas"}.
                </div>
              )}
            </>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 px-4 sm:px-6 py-3.5 border-t border-ink-100 bg-ink-50/60">
          <span className="text-[12px] text-ink-500 tab-num">
            {resultado.linhas.length > 0 ? `${resultado.linhas.length} ${resultado.linhas.length === 1 ? "linha" : "linhas"} no arquivo` : ""}
          </span>
          <div className="flex gap-2">
            <Botao onClick={onFechar}>Fechar</Botao>
            <Botao variante="primario" onClick={baixar} disabled={!podeBaixar}>Baixar arquivo (.txt)</Botao>
          </div>
        </div>
      </div>
    </div>,
    document.body,
  );
}
