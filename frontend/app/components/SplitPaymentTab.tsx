"use client";

import { useEffect, useState } from "react";
import type { Setor, SimulacaoResult, DetalheTributo } from "./types";
import { REGIMES, UFS, API } from "./types";
import { useConfigOverrides } from "./ConfigOverridesContext";
import { FieldLabel, SelectField, CurrencyField, parseBRL, brl, NumberTicker } from "./ui";
import AvisoSetor from "./AvisoSetor";
import SeletorCenario, { campoCenario } from "./CenarioReducao";
import { AlertaOperadoraANS } from "./Simulador";

const CREDITO_AUTO: Record<string, number> = {
  simples_nacional: 0, mei: 0, lucro_presumido: 0, lucro_real: 0,
};

const ANOS = [2026, 2027, 2028, 2029, 2030, 2031, 2032, 2033];

interface Props {
  setores: Setor[];
}

export default function SplitPaymentTab({ setores }: Props) {
  const configOverrides = useConfigOverrides();
  const [valor, setValor] = useState("");
  const [regime, setRegime] = useState("lucro_presumido");
  const [setorId, setSetorId] = useState("comercio_geral");
  // Enquadramento do setor (ex.: construção civil com ou sem a redução de 50%). Vazio = padrão; zera ao trocar de setor.
  const [cenario, setCenario] = useState("");
  const trocarSetor = (id: string) => { setSetorId(id); setCenario(""); };
  const [uf, setUf] = useState("SP");
  const [ano, setAno] = useState(2029);
  const [credito, setCredito] = useState(0);
  const [pisCofinsRegime, setPisCofinsRegime] = useState<"cumulativo" | "nao_cumulativo">("nao_cumulativo");

  const [result, setResult] = useState<SimulacaoResult | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(false);

  useEffect(() => {
    setCredito(CREDITO_AUTO[regime] ?? 0);
  }, [regime]);

  useEffect(() => {
    setPisCofinsRegime(regime === "lucro_real" ? "nao_cumulativo" : "cumulativo");
  }, [regime]);

  useEffect(() => {
    if (setores.length === 0 || !valor) return;
    const t = setTimeout(() => calcular(), 300);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [valor, regime, setorId, cenario, uf, ano, credito, pisCofinsRegime, setores.length]);

  const setor = setores.find((s) => s.id === setorId);

  const calcular = async () => {
    const v = parseBRL(valor);
    if (v <= 0) return;
    setCarregando(true);
    setErro(null);
    try {
      const res = await fetch(`${API}/simular`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          valor: v,
          regime,
          setor_id: setorId,
          ...campoCenario(setor, cenario),
          uf,
          ano,
          percentual_credito_entrada: credito / 100,
          pis_cofins_regime: pisCofinsRegime,
          config_overrides: configOverrides,
        }),
      });
      if (!res.ok) throw new Error("Erro ao calcular");
      setResult(await res.json());
    } catch (e: unknown) {
      setErro(e instanceof Error ? e.message : "Erro desconhecido");
    } finally {
      setCarregando(false);
    }
  };

  // Extrai IBS e CBS do resultado
  const ibs = result?.sistema_novo.detalhes.find((d: DetalheTributo) => d.nome.startsWith("IBS") && !d.separador && !d.informativo);
  const cbs = result?.sistema_novo.detalhes.find((d: DetalheTributo) => d.nome.startsWith("CBS") && !d.separador && !d.informativo);
  // O split payment segrega o débito destacado na nota (antes dos créditos de entrada), Arts. 31 e 32.
  // O IBS e a CBS são cobrados do cliente por fora do preço (Art. 12, §2º, I): o vendedor recebe o preço.
  const ibsRetido = ibs?.valor_bruto ?? ibs?.valor ?? 0;
  const cbsRetida = cbs?.valor_bruto ?? cbs?.valor ?? 0;
  const totalRetido = ibsRetido + cbsRetida;
  const impostoLiquido = (ibs?.valor ?? 0) + (cbs?.valor ?? 0);
  const creditoRecuperavel = Math.max(0, totalRetido - impostoLiquido);
  const totalCliente = (result?.valor_operacao ?? 0) + totalRetido;
  const valorLiquido = result?.valor_operacao ?? 0;
  const pctRetido = totalCliente > 0 ? (totalRetido / totalCliente) * 100 : 0;

  return (
    <div className="grid lg:grid-cols-[400px_1fr] gap-6 mt-7">
      {/* ── Formulário ── */}
      <aside className="rounded-2xl bg-white hairline-strong p-6 lg:p-7 lg:sticky lg:top-6 self-start">
        <div className="mb-5">
          <div className="text-[11px] uppercase tracking-[0.10em] text-brand-500 font-semibold">Retenção automática</div>
          <h2 className="font-display text-[20px] font-bold text-ink-900 mt-0.5 leading-tight">Split Payment</h2>
          <p className="text-[12.5px] text-ink-500 mt-1.5 leading-snug">
            Quanto o banco retém automaticamente na hora do pagamento.
          </p>
        </div>

        <div className="mb-4">
          <FieldLabel>Preço da operação (sem IBS/CBS)</FieldLabel>
          <CurrencyField value={valor} onChange={setValor} placeholder="100.000,00" />
        </div>

        <div className="mb-4">
          <FieldLabel>Regime tributário</FieldLabel>
          <SelectField value={regime} onChange={setRegime}>
            {REGIMES.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
          </SelectField>
        </div>

        {(regime === "lucro_presumido" || regime === "lucro_real") && (
          <div className="mb-4 rounded-lg border border-ink-100 bg-ink-50 px-3.5 py-2.5">
            <div className="text-[10.5px] uppercase tracking-[0.08em] text-ink-500 font-semibold mb-2">PIS / COFINS</div>
            {regime === "lucro_presumido" ? (
              <div className="text-[12px] text-ink-600 flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full bg-ink-400 inline-block" />
                Cumulativo <span className="font-normal text-ink-400 ml-1">(obrigatório, 0,65% + 3%)</span>
              </div>
            ) : (
              <div className="flex flex-col gap-1.5">
                {(["nao_cumulativo", "cumulativo"] as const).map((opt) => (
                  <label key={opt} className="flex items-start gap-2 cursor-pointer">
                    <input type="radio" name="pisCofinsSplit" value={opt}
                      checked={pisCofinsRegime === opt} onChange={() => setPisCofinsRegime(opt)}
                      className="mt-0.5 accent-brand-600" />
                    <div>
                      <span className="text-[12.5px] font-medium text-ink-700">
                        {opt === "nao_cumulativo" ? "Não Cumulativo" : "Cumulativo"}
                      </span>
                      <span className="text-[11px] text-ink-400 block leading-snug">
                        {opt === "nao_cumulativo"
                          ? "1,65% + 7,6% com crédito (regra geral Lucro Real)"
                          : "0,65% + 3% sem crédito, entidades financeiras e equiparadas (Lei 9.718/98, Art. 14)"}
                      </span>
                    </div>
                  </label>
                ))}
              </div>
            )}
          </div>
        )}

        <div className="grid grid-cols-3 gap-3 mb-4">
          <div className="col-span-2">
            <FieldLabel>Setor</FieldLabel>
            <SelectField value={setorId} onChange={trocarSetor}>
              {setores.map((s) => <option key={s.id} value={s.id}>{s.nome}</option>)}
            </SelectField>
            <AvisoSetor setor={setor} />
            {setorId === "operadoras_planos_saude_odontologicos" && <AlertaOperadoraANS />}
          </div>
          <div>
            <FieldLabel>UF</FieldLabel>
            <SelectField value={uf} onChange={setUf}>
              {UFS.map((u) => <option key={u} value={u}>{u}</option>)}
            </SelectField>
          </div>
        </div>

        <SeletorCenario setor={setor} value={cenario} onChange={setCenario} />

        <div className="mb-4">
          <FieldLabel>Ano</FieldLabel>
          <SelectField value={String(ano)} onChange={(v) => setAno(parseInt(v))}>
            {ANOS.map((a) => <option key={a} value={a}>{a}</option>)}
          </SelectField>
        </div>

        <div className="mb-4">
          <FieldLabel>Crédito de entrada estimado</FieldLabel>
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-[13px] font-semibold text-ink-700 tab-num">{credito}%</span>
          </div>
          <input
            type="range" min={0} max={80} step={5} value={credito}
            onChange={(e) => setCredito(parseInt(e.target.value))}
            className="rng w-full"
          />
          <p className="text-[11px] text-ink-400 mt-1.5 leading-snug">
            Seus créditos de IBS/CBS sobre compras reduzem o imposto líquido. O banco retém o bruto; você recupera via compensação.
          </p>
        </div>

        <div className="mt-6 pt-5 border-t border-ink-100 flex items-center gap-2 text-[12px] text-ink-400">
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-brand-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-2 w-2 bg-brand-400" />
          </span>
          {carregando ? "Calculando…" : "Recalculando em tempo real"}
        </div>
      </aside>

      {/* ── Resultado ── */}
      <section className="space-y-5">
        {erro && (
          <div className="rounded-2xl bg-red-50 border border-red-200 px-5 py-4 text-sm text-red-700">{erro}</div>
        )}

        {!result && !erro && (
          <div className="rounded-2xl bg-white hairline flex flex-col items-center justify-center py-20 text-center">
            <div className="w-12 h-12 rounded-full bg-brand-50 flex items-center justify-center mb-4">
              <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#01D1FF" strokeWidth="2">
                <path d="M12 2v20M2 12h20" />
              </svg>
            </div>
            <p className="text-[14px] text-ink-500 max-w-xs">Digite o valor da nota para ver quanto será retido automaticamente pelo Split Payment.</p>
          </div>
        )}

        {result && (
          <>
            {/* Hero, retenção */}
            <div className="rounded-2xl bg-brand-800 mesh-navy text-ink-100 overflow-hidden relative">
              <div className="absolute right-6 top-1/2 -translate-y-1/2 opacity-[0.10] pointer-events-none">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src="/conflex-c.png" alt="" className="h-[220px] w-auto block" />
              </div>
              <div className="relative grid lg:grid-cols-[1fr,auto] gap-6 items-center p-7 lg:p-9">
                <div>
                  <div className="text-[11px] uppercase tracking-[0.10em] text-brand-300 font-semibold mb-1">
                    Retido automaticamente · {ano}
                  </div>
                  <div className="font-display text-[52px] leading-none font-bold text-white tab-num">
                    <NumberTicker value={totalRetido} />
                  </div>
                  <p className="text-[14px] text-ink-200 mt-3 leading-relaxed max-w-md">
                    Numa operação de <strong className="text-white tab-num">{brl(result.valor_operacao)}</strong> (preço, sem IBS/CBS),
                    o cliente paga <strong className="text-white tab-num">{brl(totalCliente)}</strong>: o banco separa{" "}
                    <strong className="text-brand-300 tab-num">{brl(totalRetido)}</strong> direto para o governo
                    e deposita o preço na sua conta.
                  </p>
                </div>
                <div className="relative w-[150px] h-[150px] shrink-0 mx-auto">
                  <RetencaoDonut pct={pctRetido} />
                </div>
              </div>
            </div>

            {/* Breakdown IBS + CBS */}
            <div className="rounded-2xl bg-white hairline overflow-hidden">
              <div className="px-6 lg:px-7 pt-6 pb-2 border-b border-ink-100/70">
                <div className="text-[11px] uppercase tracking-[0.10em] text-ink-500 font-semibold mb-0.5">Composição da retenção</div>
                <h3 className="font-display text-[17px] font-bold text-ink-900">IBS + CBS detalhados</h3>
              </div>

              <div className="divide-y divide-ink-100/60">
                {[
                  { label: "IBS, Imposto sobre Bens e Serviços", tributo: ibs, cor: "#01D1FF", desc: "Estadual + municipal. Retido na fonte pelo intermediador de pagamento." },
                  { label: "CBS, Contribuição sobre Bens e Serviços", tributo: cbs, cor: "#6366F1", desc: "Federal. Substitui PIS e COFINS. Também retido na fonte." },
                ].map(({ label, tributo, cor, desc }) => (
                  <div key={label} className="px-6 lg:px-7 py-5 flex items-start justify-between gap-4">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ background: cor }} />
                        <span className="text-[13px] font-semibold text-ink-900">{label}</span>
                      </div>
                      <p className="text-[12px] text-ink-500 leading-snug ml-[18px]">{desc}</p>
                      <div className="mt-2 ml-[18px]">
                        <BarraTributo valor={tributo?.valor_bruto ?? tributo?.valor ?? 0} max={totalRetido > 0 ? totalRetido : 1} cor={cor} />
                      </div>
                    </div>
                    <div className="text-right shrink-0">
                      <div className="font-display text-[20px] font-bold tab-num text-ink-900">{brl(tributo?.valor_bruto ?? tributo?.valor ?? 0)}</div>
                      <div className="text-[12px] text-ink-400 tab-num">
                        {(result.valor_operacao > 0 ? ((tributo?.valor_bruto ?? tributo?.valor ?? 0) / result.valor_operacao) * 100 : 0).toFixed(2).replace(".", ",")}% do preço
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Fluxo de caixa */}
            <div className="rounded-2xl bg-white hairline px-6 lg:px-7 py-6">
              <div className="text-[11px] uppercase tracking-[0.10em] text-ink-500 font-semibold mb-0.5">Fluxo de caixa</div>
              <h3 className="font-display text-[17px] font-bold text-ink-900 mb-5">O que entra na sua conta</h3>

              <div className="space-y-3">
                <LinhaFluxo label="Total pago pelo cliente (preço + IBS + CBS)" valor={totalCliente} tipo="neutro" />
                <LinhaFluxo label={`IBS separado pelo banco (${ano})`} valor={-ibsRetido} tipo="saida" />
                <LinhaFluxo label={`CBS separada pelo banco (${ano})`} valor={-cbsRetida} tipo="saida" />
                <div className="border-t border-ink-200 pt-3">
                  <LinhaFluxo label="Valor depositado na sua conta (o preço da operação)" valor={valorLiquido} tipo="entrada" destaque />
                </div>
              </div>

              <p className="mt-4 text-[12px] text-ink-500 leading-snug">
                O imposto não é descontado do seu preço: ele é cobrado do cliente por fora (Art. 12, §2º, I). O que muda é que
                ele deixa de passar pelo seu caixa até o vencimento, o que reduz o capital de giro.
              </p>

              {credito > 0 && creditoRecuperavel > 0 && (
                <div className="mt-4 rounded-xl bg-emerald-50 border border-emerald-100 px-4 py-3">
                  <div className="text-[12px] font-semibold text-emerald-800 mb-0.5">Crédito de entrada estimado ({credito}%)</div>
                  <p className="text-[12px] text-emerald-700 leading-snug">
                    O banco separa o débito destacado na nota, mas seus créditos de compras reduzem o imposto a pagar de{" "}
                    <strong className="tab-num">{brl(totalRetido)}</strong> para <strong className="tab-num">{brl(impostoLiquido)}</strong>.
                    Os <strong className="tab-num">{brl(creditoRecuperavel)}</strong> separados a mais viram saldo a recuperar na apuração mensal
                    (Art. 45, §3º, II), que você compensa ou pede em ressarcimento, em 30, 60 ou 180 dias (Art. 39).
                  </p>
                </div>
              )}
            </div>

            {/* Aviso legal */}
            <div className="rounded-2xl bg-amber-50 border border-amber-100 px-5 py-4 text-[12.5px] text-amber-800 leading-relaxed">
              <strong>Atenção:</strong> o split payment será implantado de forma gradual, em datas definidas por ato conjunto do Comitê Gestor do IBS e da RFB (LC 214/2025, Arts. 31 a 35). Em 2026, o IBS e a CBS são dispensados para quem cumprir as obrigações acessórias (Art. 348, §1º). Os valores acima mostram o procedimento padrão (débito destacado na nota), com a alíquota do ano selecionado. No procedimento simplificado, o banco retém um percentual preestabelecido por setor ou contribuinte (Art. 33) e o comprador não toma crédito sobre o valor retido (Art. 33, §7º, II).
            </div>
          </>
        )}
      </section>
    </div>
  );
}

function RetencaoDonut({ pct }: { pct: number }) {
  const c = 75, r = 58, stroke = 18;
  const circ = 2 * Math.PI * r;
  const ofs = circ * (1 - pct / 100);
  return (
    <svg viewBox="0 0 150 150" className="w-full h-full">
      <circle cx={c} cy={c} r={r} stroke="rgba(255,255,255,.10)" strokeWidth={stroke} fill="none" />
      <circle cx={c} cy={c} r={r} stroke="#01D1FF" strokeWidth={stroke} fill="none"
        strokeDasharray={circ} strokeDashoffset={ofs}
        transform={`rotate(-90 ${c} ${c})`} strokeLinecap="round" />
      <text x={c} y={c - 5} textAnchor="middle" fill="#fff" fontSize="24" fontWeight="700" className="tab-num">
        {pct.toFixed(1)}%
      </text>
      <text x={c} y={c + 14} textAnchor="middle" fill="#56DEFF" fontSize="9" fontWeight="600" letterSpacing="1.5">
        RETIDO
      </text>
    </svg>
  );
}

function BarraTributo({ valor, max, cor }: { valor: number; max: number; cor: string }) {
  const w = max > 0 ? Math.min(100, (valor / max) * 100) : 0;
  return (
    <div className="h-1.5 rounded-full overflow-hidden bg-ink-100 w-full max-w-xs">
      <div className="h-full rounded-full transition-all" style={{ width: `${w}%`, background: cor }} />
    </div>
  );
}

function LinhaFluxo({ label, valor, tipo, destaque }: { label: string; valor: number; tipo: "neutro" | "saida" | "entrada"; destaque?: boolean }) {
  const cor = tipo === "saida" ? "text-red-600" : tipo === "entrada" ? "text-emerald-700" : "text-ink-700";
  const prefix = tipo === "saida" ? "−" : tipo === "entrada" ? "+" : "";
  const absValor = Math.abs(valor);
  return (
    <div className={`flex items-center justify-between gap-4 ${destaque ? "rounded-xl bg-ink-50/80 hairline px-4 py-3" : "px-1"}`}>
      <span className={`text-[13px] ${destaque ? "font-semibold text-ink-900" : "text-ink-600"}`}>{label}</span>
      <span className={`font-display tab-num font-bold ${destaque ? "text-[20px]" : "text-[15px]"} ${cor}`}>
        {prefix}{brl(absValor)}
      </span>
    </div>
  );
}
