"use client";

import { FieldLabel, SelectField } from "./ui";
import type { Setor } from "./types";

/* Presunção do Lucro Presumido (Lei 9.249/1995, Arts. 15 e 20): percentual da receita bruta que vira base do IRPJ e da CSLL.
   Cada setor traz a presunção da sua atividade típica, mas a empresa pode ter outra (ex.: construção só com mão de obra tem 32%,
   e a construção por empreitada com todos os materiais tem 8% e 12%). O usuário escolhe, e a simulação recalcula.

   Os ids espelham PRESUNCOES_LP em api/reforma/engine/regras.py, que valida o que chega. Vazio é a presunção padrão do setor. */

export interface OpcaoPresuncao {
  id: string;
  irpj: number;                      // fração (0,08 = 8%)
  csll: number;
  atividade: string;
}

export const PRESUNCOES_LP: OpcaoPresuncao[] = [
  { id: "8_12", irpj: 0.08, csll: 0.12,
    atividade: "Comércio, indústria, transporte de cargas, serviços hospitalares e construção por empreitada com fornecimento de todos os materiais." },
  { id: "16_12", irpj: 0.16, csll: 0.12,
    atividade: "Transporte de passageiros." },
  { id: "32_32", irpj: 0.32, csll: 0.32,
    atividade: "Serviços em geral, intermediação, locação e construção só com mão de obra (sem fornecer os materiais)." },
  { id: "1_6_12", irpj: 0.016, csll: 0.12,
    atividade: "Revenda de combustíveis e gás natural." },
];

const pct = (f: number) => `${(f * 100).toFixed(1).replace(/\.0$/, "").replace(".", ",")}%`;
const par = (irpj: number, csll: number) => `${pct(irpj)} IRPJ / ${pct(csll)} CSLL`;

/** Presunção padrão do setor: a do cadastro ou, sem ela, 8% e 12% para produtos e 32% e 32% para serviços. */
export function presuncaoPadrao(setor: Setor | undefined): { irpj: number; csll: number } {
  const produto = setor?.tipo === "produto";
  return {
    irpj: setor?.presuncao_irpj ?? (produto ? 0.08 : 0.32),
    csll: setor?.presuncao_csll ?? (produto ? 0.12 : 0.32),
  };
}

/** Campo `presuncao_lp` da requisição: só vai quando o usuário escolheu uma presunção. */
export function campoPresuncao(id: string): { presuncao_lp?: string } {
  return PRESUNCOES_LP.some((p) => p.id === id) ? { presuncao_lp: id } : {};
}

interface Props {
  setor: Setor | undefined;
  value: string;                      // "" = presunção padrão do setor
  onChange: (id: string) => void;
  className?: string;
}

export default function SeletorPresuncao({ setor, value, onChange, className = "mb-4" }: Props) {
  const padrao = presuncaoPadrao(setor);
  const escolhida = PRESUNCOES_LP.find((p) => p.id === value);

  return (
    <div className={`min-w-0 ${className}`}>
      <FieldLabel>Presunção do Lucro Presumido (IRPJ / CSLL)</FieldLabel>
      <SelectField value={value} onChange={onChange}>
        <option value="">Padrão do setor ({pct(padrao.irpj)} / {pct(padrao.csll)})</option>
        {PRESUNCOES_LP.map((p) => (
          <option key={p.id} value={p.id}>{par(p.irpj, p.csll)}</option>
        ))}
      </SelectField>
      <p className="mt-1.5 text-[11.5px] leading-snug text-ink-400">
        {escolhida
          ? <>{escolhida.atividade} </>
          : <>Presunção da atividade típica do setor. </>}
        Se a receita for mista, confirme com o contador qual parte se enquadra em cada percentual. Acima de R$ 5 milhões por ano, a presunção da parcela excedente é acrescida (LC 224/2025 e LC 239/2026).
      </p>
    </div>
  );
}
