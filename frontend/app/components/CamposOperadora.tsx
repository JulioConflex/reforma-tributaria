"use client";

import type { Setor } from "./types";
import { FieldLabel, CurrencyField } from "./ui";

/** Setor cuja base de IBS e CBS é a margem em caixa (planos de saúde, Art. 235). */
export function baseMargem(setor?: Setor): boolean {
  return setor?.regime_calculo === "margem";
}

/** Setor em que a operadora pode ser cooperativa (Art. 234, III e IV). */
export function aceitaCooperativa(setor?: Setor): boolean {
  return Boolean(setor?.permite_cooperativa);
}

interface Props {
  setor?: Setor;
  eventos: string;
  setEventos: (v: string) => void;
  cooperativa: boolean;
  setCooperativa: (v: boolean) => void;
  className?: string;
}

/**
 * Campos das operadoras de planos de saúde: eventos pagos (reduzem a base do IBS e da CBS, Art. 235) e a marca de
 * cooperativa (a operadora cooperativa fica sujeita ao regime dos planos de saúde e ao das cooperativas ao mesmo tempo).
 * Só aparece para o setor de base por margem.
 */
export default function CamposOperadora({ setor, eventos, setEventos, cooperativa, setCooperativa, className = "mb-5" }: Props) {
  if (!baseMargem(setor)) return null;
  const mostraCoop = aceitaCooperativa(setor);
  return (
    <div className={`${className} anim-in rounded-lg bg-ink-50/70 border border-ink-100 p-3.5 space-y-3`}>
      <div className="text-[11px] uppercase tracking-[0.08em] text-ink-500 font-semibold">
        Operadora de plano de saúde{" "}
        <span className="normal-case font-normal text-ink-400">(base pela margem, Art. 235)</span>
      </div>

      <div>
        <FieldLabel>Eventos pagos no mês</FieldLabel>
        <CurrencyField value={eventos} onChange={setEventos} />
        <p className="text-[11.5px] text-ink-400 mt-1.5 leading-snug">
          Custo assistencial efetivamente pago no mês (inclui reembolsos e corresponsabilidade cedida). Sai da base do IBS e da CBS,
          que passa a ser o valor informado menos os eventos pagos. Se quiser, some aqui também as comissões de intermediação e a taxa
          de administração pagas (Art. 235, II, c e d).
        </p>
      </div>

      {mostraCoop && (
        <div>
          <FieldLabel>A operadora é uma cooperativa?</FieldLabel>
          <div className="flex gap-4">
            {([false, true] as const).map((opt) => (
              <label key={String(opt)} className="flex items-center gap-1.5 cursor-pointer text-[13px] text-ink-700">
                <input
                  type="radio"
                  name="operadoraCooperativa"
                  checked={cooperativa === opt}
                  onChange={() => setCooperativa(opt)}
                  className="accent-brand-600"
                />
                {opt ? "Sim" : "Não"}
              </label>
            ))}
          </div>
          {cooperativa ? (
            <p className="text-[11.5px] text-ink-500 mt-1.5 leading-snug">
              Vale o regime dos planos de saúde (Arts. 234 a 243) e o das cooperativas (Arts. 271 e 272) ao mesmo tempo. A venda de
              planos segue a base do Art. 235; os cooperados podem transferir créditos à cooperativa (Art. 272), o que pode ser
              refletido no crédito de entrada. O Simples Nacional não está disponível, e as regras próprias de PIS/COFINS e de
              IRPJ/CSLL das cooperativas não são calculadas.
            </p>
          ) : (
            <p className="text-[11.5px] text-ink-400 mt-1.5 leading-snug">
              Marque “Sim” para cooperativas operadoras de planos de saúde e cooperativas de seguro saúde.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
