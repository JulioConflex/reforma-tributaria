"use client";

import { useId } from "react";
import type { CenarioReducao, Setor } from "./types";

/* Alguns setores têm um enquadramento que depende de interpretação. Hoje é a construção civil: obras de
   edificação, infraestrutura e saneamento têm redução de 50% (Arts. 252, V, e 261), mas um serviço fora
   desse conceito paga a alíquota cheia. O usuário escolhe o cenário e a simulação recalcula.

   O estado de cada tela guarda o id do cenário escolhido. Vazio é o cenário padrão do setor, e é assim
   que a tela volta ao normal quando o usuário troca de setor. */

function cenarioAlternativo(setor: Setor | undefined, id: string): CenarioReducao | undefined {
  const c = id ? setor?.cenarios_reducao?.find((x) => x.id === id) : undefined;
  return c && !c.padrao ? c : undefined;
}

/** Cenário em vigor: o escolhido ou, com o id vazio (ou desconhecido), o padrão do setor. */
export function cenarioAtual(setor: Setor | undefined, id: string): CenarioReducao | undefined {
  const lista = setor?.cenarios_reducao;
  return lista?.find((c) => c.id === id) ?? lista?.find((c) => c.padrao);
}

/** Redução de alíquota efetiva: a do cenário escolhido ou, no cenário padrão, a do próprio setor. */
export function reducaoEfetiva(setor: Setor | undefined, id: string): number {
  return cenarioAlternativo(setor, id)?.reducao ?? setor?.reducao_aliquota ?? 0;
}

/** Campo `cenario_reducao` da requisição. Vai vazio no cenário padrão e quando o setor não oferece o
    cenário, porque o backend recusa um cenário que não existe no setor. */
export function campoCenario(setor: Setor | undefined, id: string): { cenario_reducao?: string } {
  const c = cenarioAlternativo(setor, id);
  return c ? { cenario_reducao: c.id } : {};
}

/** Cópia do setor com a redução do cenário escolhido, para contas feitas na tela (ex.: assistente de crédito). */
export function setorComCenario(setor: Setor | undefined, id: string): Setor | undefined {
  return setor && cenarioAlternativo(setor, id) ? { ...setor, reducao_aliquota: reducaoEfetiva(setor, id) } : setor;
}

interface Props {
  setor: Setor | undefined;
  value: string;                      // "" = cenário padrão do setor
  onChange: (id: string) => void;
  className?: string;                 // margem do bloco, que muda de uma tela para outra
}

/* Escolha entre os enquadramentos do setor. Não aparece em setores que têm um só. */
export default function SeletorCenario({ setor, value, onChange, className = "mb-4" }: Props) {
  const nome = useId();
  const cenarios = setor?.cenarios_reducao ?? [];
  if (cenarios.length < 2) return null;
  const atual = cenarioAtual(setor, value);

  return (
    <fieldset className={`min-w-0 ${className}`}>
      <legend className="mb-1.5 block text-[11px] font-medium uppercase tracking-[0.08em] text-ink-500">
        Cenário de enquadramento
      </legend>
      <div className="flex flex-col gap-1.5">
        {cenarios.map((c) => {
          const ativo = atual?.id === c.id;
          return (
            <label
              key={c.id}
              className={`flex cursor-pointer items-start gap-2.5 rounded-lg border px-3 py-2.5 transition-colors ${
                ativo ? "border-brand-400 bg-brand-50" : "border-ink-200 bg-white hover:border-brand-300"
              }`}
            >
              <input
                type="radio"
                name={nome}
                value={c.id}
                checked={ativo}
                onChange={() => onChange(c.padrao ? "" : c.id)}
                className="mt-0.5 accent-brand-600"
              />
              <span className="min-w-0">
                <span className="block text-[12.5px] font-semibold leading-snug text-ink-900">{c.rotulo}</span>
                <span className="mt-0.5 block text-[11px] leading-snug text-ink-500">{c.descricao}</span>
              </span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}
