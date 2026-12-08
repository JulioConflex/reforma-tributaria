"use client";

import { useState } from "react";
import type { Setor } from "../types";
import { API } from "../types";
import { CurrencyField, SelectField, TextField, mensagemErro, parseBRL } from "../ui";
import { useConfigOverrides } from "../ConfigOverridesContext";
import {
  Avisos, BarraExportar, Botao, Campo, Cartao, ErroBox, ListaResumo, PctField, Segmentado, TabelaLancamentos, Vazio,
  n2, pctNum, pctTexto, useCatalogo, usePost,
} from "./comum";
import type { AliquotasMotor, ResultadoLancamento } from "./tipos";

const CICLO = ["apropriacao_credito", "compensacao", "recolhimento", "pedido_ressarcimento", "recebimento_ressarcimento"];
const MULTA_JUROS = ["multa_juros_pagos", "multa_juros_recebidos"];
const ACEITA_TESTE = ["venda", "compra", "imobilizado"];
const ANOS = [2026, 2027, 2028, 2029, 2030, 2031, 2032, 2033];

const ROTULO_VALOR: Record<string, string> = {
  venda: "Valor da venda (sem IBS e CBS)",
  compra: "Valor da compra (sem IBS e CBS)",
  imobilizado: "Valor do bem (sem IBS e CBS)",
  devolucao_compra: "Valor devolvido (sem IBS e CBS)",
  adiantamento: "Valor total da operação (sem IBS e CBS)",
};

interface Exemplo {
  fonte: string;
  modo?: "aliquotas" | "valores";
  valor?: string; total?: string;
  aliq?: [string, string, string];
  vals?: [string, string, string];
  original?: string; meses?: string; pct?: string;
}

/* Números dos slides do treinamento da Dickel, para conferir o resultado com o material. */
const EXEMPLOS: Record<string, Exemplo> = {
  venda: { fonte: "slide 13", valor: "10.000,00", aliq: ["0,04", "0,04", "4,48"] },
  compra: { fonte: "slide 18", valor: "10.000,00", aliq: ["0,07", "0,07", "7,84"] },
  imobilizado: { fonte: "slide 31", modo: "valores", total: "10.000,00", vals: ["3,77", "3,77", "655,70"] },
  devolucao_compra: { fonte: "slide 18", valor: "10.000,00", aliq: ["0,07", "0,07", "7,84"] },
  adiantamento: { fonte: "slide 38", valor: "10.000,00", pct: "30", aliq: ["0,1", "0,1", "11,2"] },
  multa_juros_pagos: { fonte: "slides 24 e 28", original: "10.798,00", meses: "3", aliq: ["0,07", "0,07", "7,84"] },
  multa_juros_recebidos: { fonte: "slides 24 e 28", original: "10.798,00", meses: "3", aliq: ["0,07", "0,07", "7,84"] },
  apropriacao_credito: { fonte: "ilustrativo", vals: ["14,00", "", "784,00"] },
  compensacao: { fonte: "ilustrativo", vals: ["14,00", "", "784,00"] },
  recolhimento: { fonte: "ilustrativo", vals: ["14,00", "", "784,00"] },
  pedido_ressarcimento: { fonte: "ilustrativo", vals: ["14,00", "", "784,00"] },
  recebimento_ressarcimento: { fonte: "ilustrativo", vals: ["14,00", "", "784,00"] },
};

export default function Lancamentos({ setores }: { setores: Setor[] }) {
  const configOverrides = useConfigOverrides();
  const { cat, erro: erroCat } = useCatalogo();

  const [op, setOp] = useState("venda");
  const [fase, setFase] = useState<"regular" | "teste_2026">("regular");
  const [modo, setModo] = useState<"aliquotas" | "valores">("aliquotas");
  const [valor, setValor] = useState("");
  const [totalDoc, setTotalDoc] = useState("");
  const [aIbsUf, setAIbsUf] = useState("");
  const [aIbsMun, setAIbsMun] = useState("");
  const [aCbs, setACbs] = useState("");
  const [vIbsUf, setVIbsUf] = useState("");
  const [vIbsMun, setVIbsMun] = useState("");
  const [vCbs, setVCbs] = useState("");
  const [modeloReceita, setModeloReceita] = useState<"por_fora" | "com_deducao">("por_fora");
  const [contaDebito, setContaDebito] = useState("despesa");
  const [geraCredito, setGeraCredito] = useState(true);
  const [contaAtivo, setContaAtivo] = useState("estoque");
  const [estadoCredito, setEstadoCredito] = useState("a_apropriar");
  const [pctAntecipado, setPctAntecipado] = useState("30");
  const [valorOriginal, setValorOriginal] = useState("");
  const [multaPct, setMultaPct] = useState("2");
  const [jurosPct, setJurosPct] = useState("1");
  const [formaAtraso, setFormaAtraso] = useState<"meses" | "datas" | "total">("meses");
  const [meses, setMeses] = useState("");
  const [vencimento, setVencimento] = useState("");
  const [pagamento, setPagamento] = useState("");
  const [totalMJ, setTotalMJ] = useState("");
  const [contrapartida, setContrapartida] = useState<"reduz_despesa" | "conta_redutora">("reduz_despesa");
  const [custoAssist, setCustoAssist] = useState(false);
  const [setorId, setSetorId] = useState("comercio_geral");
  const [ano, setAno] = useState(2027);
  const [msgAliq, setMsgAliq] = useState<string | null>(null);
  const [buscando, setBuscando] = useState(false);

  const ciclo = CICLO.includes(op);
  const multaJuros = MULTA_JUROS.includes(op);
  const aceitaTeste = ACEITA_TESTE.includes(op);
  const faseEfetiva = aceitaTeste ? fase : "regular";
  const usaAliquotas = multaJuros || (!ciclo && modo === "aliquotas");

  const trocarOperacao = (id: string) => {
    setOp(id);
    if (!ACEITA_TESTE.includes(id)) setFase("regular");
  };
  const trocarFase = (f: "regular" | "teste_2026") => {
    setFase(f);
    if (f === "teste_2026") setAno(2026);
    else if (ano === 2026) setAno(2027);
  };

  const carregarExemplo = () => {
    const ex = EXEMPLOS[op];
    if (!ex) return;
    setFase("regular");
    setModo(ex.modo ?? "aliquotas");
    setValor(ex.valor ?? ""); setTotalDoc(ex.total ?? "");
    if (ex.aliq) { setAIbsUf(ex.aliq[0]); setAIbsMun(ex.aliq[1]); setACbs(ex.aliq[2]); }
    if (ex.vals) { setVIbsUf(ex.vals[0]); setVIbsMun(ex.vals[1]); setVCbs(ex.vals[2]); }
    if (ex.original) { setValorOriginal(ex.original); setFormaAtraso("meses"); setMeses(ex.meses ?? ""); setMultaPct("2"); setJurosPct("1"); }
    if (ex.pct) setPctAntecipado(ex.pct);
  };

  const preencherAliquotas = async () => {
    setBuscando(true);
    setMsgAliq(null);
    try {
      const r = await fetch(`${API}/contador/aliquotas`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ setor_id: setorId, ano, config_overrides: configOverrides }),
      });
      const j = await r.json();
      if (!r.ok) throw new Error(mensagemErro(j, "Não foi possível buscar as alíquotas."));
      const a = j as AliquotasMotor;
      setAIbsUf(pctTexto(a.ibs_estadual));
      setAIbsMun(pctTexto(a.ibs_municipal));
      setACbs(pctTexto(a.cbs));
      const red = a.reducao_setor_pct ? `redução do setor de ${pctTexto(a.reducao_setor_pct)}%` : "sem redução de alíquota";
      setMsgAliq(`${a.setor_nome}, ${a.ano}: CBS ${pctTexto(a.cbs)}% e IBS ${pctTexto(a.ibs_total)}% (${red}). ${a.observacao}`);
    } catch (e) {
      setMsgAliq(e instanceof Error ? e.message : "Erro ao buscar as alíquotas.");
    } finally {
      setBuscando(false);
    }
  };

  function montarCorpo(): Record<string, unknown> | null {
    const base = { operacao: op, fase: faseEfetiva };
    if (ciclo) {
      const ibs = parseBRL(vIbsUf);
      const cbs = parseBRL(vCbs);
      if (ibs <= 0 && cbs <= 0) return null;
      return { ...base, valores: { ibs_estadual: ibs, ibs_municipal: 0, cbs } };
    }
    const aliq = { ibs_estadual: pctNum(aIbsUf), ibs_municipal: pctNum(aIbsMun), cbs: pctNum(aCbs) };
    if (multaJuros) {
      const original = parseBRL(valorOriginal);
      if (original <= 0) return null;
      let atraso: Record<string, unknown>;
      if (formaAtraso === "meses") {
        if (meses.trim() === "") return null;
        atraso = { meses_atraso: pctNum(meses) };
      } else if (formaAtraso === "datas") {
        if (!vencimento || !pagamento) return null;
        atraso = { vencimento, pagamento };
      } else {
        if (parseBRL(totalMJ) <= 0) return null;
        atraso = { total_multa_juros: parseBRL(totalMJ) };
      }
      return {
        ...base, valor_original: original, multa_pct: pctNum(multaPct), juros_am_pct: pctNum(jurosPct), ...atraso,
        aliquotas: aliq, contrapartida_credito: contrapartida, origem_custo_assistencial: custoAssist, modelo_receita: modeloReceita,
      };
    }
    const comuns = {
      modelo_receita: modeloReceita, conta_debito: contaDebito, gera_credito: geraCredito, conta_ativo: contaAtivo,
      estado_credito: estadoCredito, percentual_antecipado: pctNum(pctAntecipado),
    };
    if (modo === "valores") {
      const total = parseBRL(totalDoc);
      if (total <= 0) return null;
      return {
        ...base, ...comuns, modo: "valores", valor_total_documento: total,
        valores: { ibs_estadual: parseBRL(vIbsUf), ibs_municipal: parseBRL(vIbsMun), cbs: parseBRL(vCbs) },
      };
    }
    const v = parseBRL(valor);
    if (v <= 0) return null;
    return { ...base, ...comuns, modo: "aliquotas", valor: v, aliquotas: aliq };
  }

  const { dados, erro, carregando } = usePost<ResultadoLancamento>("/contador/lancamentos", montarCorpo());

  if (erroCat) return <div className="mt-6"><ErroBox msg={erroCat} /></div>;
  if (!cat) return <div className="mt-6 text-[13px] text-ink-500">Carregando…</div>;

  const grupos: { nome: string; itens: typeof cat.operacoes }[] = [];
  for (const o of cat.operacoes) {
    const g = grupos.find((x) => x.nome === o.grupo);
    if (g) g.itens.push(o);
    else grupos.push({ nome: o.grupo, itens: [o] });
  }
  const operacaoAtual = cat.operacoes.find((o) => o.id === op);
  const exemplo = EXEMPLOS[op];

  return (
    <div className="grid lg:grid-cols-[400px_1fr] gap-6 mt-6">
      {/* ── Formulário ── */}
      <aside className="rounded-2xl bg-white hairline-strong p-6 lg:p-7 self-start">
        <div className="mb-5">
          <div className="text-[11px] uppercase tracking-[0.10em] text-brand-500 font-semibold">Partidas dobradas</div>
          <h2 className="font-display text-[20px] font-bold text-ink-900 mt-0.5 leading-tight">Gerador de lançamentos</h2>
          <p className="text-[12.5px] text-ink-500 mt-1.5 leading-snug">
            Escolha a operação e os valores: o sistema monta os lançamentos de IBS e CBS no modelo do treinamento da Dickel, com o código das contas do seu plano.
          </p>
        </div>

        <Campo rotulo="Operação" dica={operacaoAtual?.descricao}>
          <SelectField value={op} onChange={trocarOperacao}>
            {grupos.map((g) => (
              <optgroup key={g.nome} label={g.nome}>
                {g.itens.map((o) => <option key={o.id} value={o.id}>{o.nome}</option>)}
              </optgroup>
            ))}
          </SelectField>
        </Campo>

        {aceitaTeste && (
          <Campo rotulo="Quando" dica={fase === "teste_2026" ? "Em 2026 o valor comercial segue como hoje; o registro guarda só o IBS e a CBS destacados, com contrapartida redutora." : undefined}>
            <Segmentado
              valor={fase} onChange={trocarFase}
              opcoes={[{ valor: "regular", rotulo: "2027 em diante" }, { valor: "teste_2026", rotulo: "Período de teste (2026)" }]}
            />
          </Campo>
        )}

        {ciclo && (
          <div className="grid grid-cols-2 gap-3">
            <Campo rotulo="Valor de IBS"><CurrencyField value={vIbsUf} onChange={setVIbsUf} /></Campo>
            <Campo rotulo="Valor de CBS"><CurrencyField value={vCbs} onChange={setVCbs} /></Campo>
          </div>
        )}

        {multaJuros && (
          <>
            <Campo rotulo="Valor original do documento (com IBS e CBS)"><CurrencyField value={valorOriginal} onChange={setValorOriginal} /></Campo>
            <div className="grid grid-cols-2 gap-3">
              <Campo rotulo="Multa"><PctField value={multaPct} onChange={setMultaPct} /></Campo>
              <Campo rotulo="Juros ao mês"><PctField value={jurosPct} onChange={setJurosPct} /></Campo>
            </div>
            <Campo rotulo="Atraso">
              <Segmentado
                valor={formaAtraso} onChange={setFormaAtraso}
                opcoes={[{ valor: "meses", rotulo: "Meses" }, { valor: "datas", rotulo: "Datas" }, { valor: "total", rotulo: "Total cobrado" }]}
              />
              <div className="mt-2.5">
                {formaAtraso === "meses" && <TextField value={meses} onChange={(v) => setMeses(v.replace(/[^\d.,]/g, ""))} inputMode="decimal" placeholder="Meses de atraso" />}
                {formaAtraso === "datas" && (
                  <div className="grid grid-cols-2 gap-3">
                    <div><div className="text-[10.5px] text-ink-400 mb-1">Vencimento</div><TextField type="date" value={vencimento} onChange={setVencimento} /></div>
                    <div><div className="text-[10.5px] text-ink-400 mb-1">Pagamento</div><TextField type="date" value={pagamento} onChange={setPagamento} /></div>
                  </div>
                )}
                {formaAtraso === "total" && <CurrencyField value={totalMJ} onChange={setTotalMJ} placeholder="Multa + juros cobrados" />}
              </div>
              <p className="text-[11px] text-ink-400 mt-1.5 leading-snug">
                {formaAtraso === "datas" ? "Conta os meses cheios entre o vencimento e o pagamento." : "Multa e juros sobre o valor original, como no estudo."}
              </p>
            </Campo>
          </>
        )}

        {!ciclo && !multaJuros && (
          <>
            <Campo rotulo="Como informar o IBS e a CBS">
              <Segmentado
                valor={modo} onChange={setModo}
                opcoes={[{ valor: "aliquotas", rotulo: "Pelas alíquotas" }, { valor: "valores", rotulo: "Valores da nota" }]}
              />
            </Campo>
            {modo === "aliquotas" ? (
              <Campo rotulo={ROTULO_VALOR[op] ?? "Valor (sem IBS e CBS)"}><CurrencyField value={valor} onChange={setValor} /></Campo>
            ) : (
              <>
                <Campo rotulo="Valor total da nota (com IBS e CBS)"><CurrencyField value={totalDoc} onChange={setTotalDoc} /></Campo>
                <div className="grid grid-cols-3 gap-3">
                  <Campo rotulo="IBS estadual"><CurrencyField value={vIbsUf} onChange={setVIbsUf} /></Campo>
                  <Campo rotulo="IBS municipal"><CurrencyField value={vIbsMun} onChange={setVIbsMun} /></Campo>
                  <Campo rotulo="CBS"><CurrencyField value={vCbs} onChange={setVCbs} /></Campo>
                </div>
              </>
            )}
          </>
        )}

        {usaAliquotas && (
          <>
            <div className="grid grid-cols-3 gap-3">
              <Campo rotulo="IBS estadual"><PctField value={aIbsUf} onChange={setAIbsUf} /></Campo>
              <Campo rotulo="IBS municipal"><PctField value={aIbsMun} onChange={setAIbsMun} /></Campo>
              <Campo rotulo="CBS"><PctField value={aCbs} onChange={setACbs} /></Campo>
            </div>
            <div className="mb-4 rounded-lg border border-ink-100 bg-ink-50 px-3.5 py-3">
              <div className="text-[10.5px] uppercase tracking-[0.08em] text-ink-500 font-semibold mb-2">Alíquotas do sistema</div>
              <div className="grid grid-cols-[1fr_88px] gap-2">
                <SelectField value={setorId} onChange={setSetorId}>
                  {setores.map((s) => <option key={s.id} value={s.id}>{s.nome}</option>)}
                </SelectField>
                <SelectField value={String(ano)} onChange={(v) => setAno(parseInt(v))}>
                  {ANOS.map((a) => <option key={a} value={a}>{a}</option>)}
                </SelectField>
              </div>
              <div className="mt-2 flex items-center gap-2">
                <Botao onClick={preencherAliquotas} disabled={buscando}>{buscando ? "Buscando…" : "Preencher com as alíquotas do sistema"}</Botao>
              </div>
              {msgAliq && <p className="text-[11px] text-ink-500 mt-2 leading-snug">{msgAliq}</p>}
              <p className="text-[11px] text-ink-400 mt-2 leading-snug">
                A divisão do IBS entre Estado e Município em partes iguais é uma premissa do sistema: ajuste se a operação for de outro ente.
              </p>
            </div>
          </>
        )}

        {op === "venda" && faseEfetiva === "regular" && (
          <Campo rotulo="Apresentação da receita" dica="Os dois modelos do treinamento: tributo por fora (a receita já sai sem IBS e CBS) ou receita bruta com dedução.">
            <Segmentado
              valor={modeloReceita} onChange={setModeloReceita}
              opcoes={[{ valor: "por_fora", rotulo: "Tributo por fora" }, { valor: "com_deducao", rotulo: "Receita com dedução" }]}
            />
          </Campo>
        )}

        {op === "compra" && (
          <>
            <Campo rotulo="Conta de débito da compra">
              <SelectField value={contaDebito} onChange={setContaDebito}>
                <option value="despesa">Despesa ou custo</option>
                <option value="estoque">Estoques</option>
                <option value="custo_assistencial">Custo assistencial (operadora)</option>
              </SelectField>
            </Campo>
            {contaDebito !== "custo_assistencial" && (
              <label className="flex items-start gap-2 cursor-pointer mb-4">
                <input type="checkbox" checked={geraCredito} onChange={(e) => setGeraCredito(e.target.checked)} className="mt-0.5 accent-brand-600" />
                <span className="text-[12.5px] text-ink-700 leading-snug">A compra gera crédito de IBS e CBS (desmarque para uso e consumo pessoal ou documento sem direito a crédito)</span>
              </label>
            )}
          </>
        )}

        {(op === "devolucao_compra" || op === "adiantamento") && (
          <Campo rotulo={op === "adiantamento" ? "Conta do bem ou serviço recebido" : "Conta que recebeu a compra"}>
            <SelectField value={contaAtivo} onChange={setContaAtivo}>
              <option value="estoque">Estoques</option>
              <option value="despesa">Despesa ou custo</option>
              <option value="custo_assistencial">Custo assistencial (operadora)</option>
              <option value="imobilizado">Imobilizado</option>
            </SelectField>
          </Campo>
        )}

        {op === "devolucao_compra" && (
          <Campo rotulo="Situação do crédito da compra original">
            <SelectField value={estadoCredito} onChange={setEstadoCredito}>
              <option value="a_apropriar">A apropriar (débito do fornecedor ainda não extinto)</option>
              <option value="apropriado">Apropriado e ainda não utilizado</option>
              <option value="utilizado">Já utilizado na apuração</option>
            </SelectField>
          </Campo>
        )}

        {op === "adiantamento" && (
          <Campo rotulo="Percentual pago antecipadamente"><PctField value={pctAntecipado} onChange={setPctAntecipado} /></Campo>
        )}

        {op === "multa_juros_pagos" && (
          <>
            <Campo rotulo="Contrapartida do crédito" dica="O estudo mostra as duas formas.">
              <SelectField value={contrapartida} onChange={(v) => setContrapartida(v as "reduz_despesa" | "conta_redutora")}>
                <option value="reduz_despesa">Reduz a despesa financeira</option>
                <option value="conta_redutora">Conta redutora específica</option>
              </SelectField>
            </Campo>
            <label className="flex items-start gap-2 cursor-pointer mb-4">
              <input type="checkbox" checked={custoAssist} onChange={(e) => setCustoAssist(e.target.checked)} className="mt-0.5 accent-brand-600" />
              <span className="text-[12.5px] text-ink-700 leading-snug">A multa e os juros vêm de custo assistencial (operadora de saúde)</span>
            </label>
          </>
        )}

        {op === "multa_juros_recebidos" && (
          <Campo rotulo="Apresentação da receita">
            <Segmentado
              valor={modeloReceita} onChange={setModeloReceita}
              opcoes={[{ valor: "por_fora", rotulo: "Tributo por fora" }, { valor: "com_deducao", rotulo: "Receita com dedução" }]}
            />
          </Campo>
        )}

        <div className="mt-5 pt-4 border-t border-ink-100 flex items-center justify-between gap-3 flex-wrap">
          {exemplo ? (
            <Botao variante="fantasma" onClick={carregarExemplo}>Carregar exemplo do estudo ({exemplo.fonte})</Botao>
          ) : <span />}
          <span className="flex items-center gap-2 text-[12px] text-ink-400">
            <span className="relative flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-brand-400 opacity-75" />
              <span className="relative inline-flex rounded-full h-2 w-2 bg-brand-400" />
            </span>
            {carregando ? "Calculando…" : "Atualiza ao digitar"}
          </span>
        </div>
      </aside>

      {/* ── Resultado ── */}
      <section className="space-y-5 min-w-0">
        {erro && <ErroBox msg={erro} />}

        {!dados && !erro && <Vazio texto="Escolha a operação e informe os valores para ver os lançamentos de IBS e CBS." />}

        {dados && (
          <>
            <div className="rounded-2xl bg-white hairline px-6 lg:px-7 py-6">
              <div className="flex items-center gap-2 mb-1">
                <div className="text-[11px] uppercase tracking-[0.10em] text-ink-500 font-semibold">Resumo da operação</div>
                {dados.fase === "teste_2026" && (
                  <span className="text-[10px] font-semibold uppercase tracking-[0.06em] text-amber-700 bg-amber-50 border border-amber-100 rounded-full px-1.5 py-0.5">Período de teste</span>
                )}
              </div>
              <h3 className="font-display text-[19px] font-bold text-ink-900 mb-4">{dados.titulo}</h3>
              <ListaResumo itens={dados.resumo} />
            </div>

            <Cartao
              eyebrow="Modelo sugerido, a homologar" titulo="Lançamentos"
              direita={<BarraExportar grupos={dados.grupos} nomeArquivo={`lancamentos-${dados.operacao}`} />}
            >
              <TabelaLancamentos grupos={dados.grupos} />
            </Cartao>

            {dados.extras.evento_imobilizacao && (
              <Cartao eyebrow="Controle e NF-e" titulo="Imobilizado: depreciação e evento de imobilização">
                <div className="grid sm:grid-cols-2 gap-4 text-[13px]">
                  <div className="rounded-xl border border-ink-100 px-4 py-3.5">
                    <div className="text-[10.5px] uppercase tracking-[0.08em] text-ink-500 font-semibold mb-1">Base de depreciação</div>
                    <div className="font-display text-[20px] font-bold text-ink-900 tab-num">R$ {n2(dados.extras.base_depreciacao ?? 0)}</div>
                    <p className="text-[11.5px] text-ink-500 mt-1 leading-snug">Custo do bem sem o IBS e a CBS, que foram recuperados como crédito.</p>
                  </div>
                  <div className="rounded-xl border border-ink-100 px-4 py-3.5">
                    <div className="text-[10.5px] uppercase tracking-[0.08em] text-ink-500 font-semibold mb-1">Evento da NF-e</div>
                    <div className="text-ink-800 leading-snug">
                      Tipo <strong className="font-mono">{dados.extras.evento_imobilizacao.tipo_evento}</strong>, {dados.extras.evento_imobilizacao.modelo}.
                      <div className="text-[11.5px] text-ink-500 mt-0.5">Autor: {dados.extras.evento_imobilizacao.autor}</div>
                      <ul className="mt-1.5 space-y-0.5">
                        {dados.extras.evento_imobilizacao.campos.map((c) => (
                          <li key={c.campo} className="flex justify-between tab-num"><span className="font-mono text-[12px]">{c.campo}</span><span>{n2(c.valor)}</span></li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </div>
              </Cartao>
            )}

            <Avisos itens={dados.avisos} />
            {dados.fontes.length > 0 && (
              <p className="text-[11.5px] text-ink-400 px-1 leading-snug">Fontes: {dados.fontes.join(" · ")}</p>
            )}
          </>
        )}
      </section>
    </div>
  );
}
