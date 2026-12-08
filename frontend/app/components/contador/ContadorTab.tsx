"use client";

import { useState } from "react";
import type { Setor } from "../types";
import { PlanoProvider } from "./comum";
import Fechamento2026 from "./Fechamento2026";
import Lancamentos from "./Lancamentos";
import PlanoContas from "./PlanoContas";
import SaudeANS from "./SaudeANS";
import CreditoFinanceiro from "./CreditoFinanceiro";
import RazaoCreditos from "./RazaoCreditos";

type Secao = "fechamento" | "lancamentos" | "saude" | "juros" | "razao" | "plano";

const SECOES: { id: Secao; rotulo: string; dica: string }[] = [
  { id: "fechamento", rotulo: "Fechamento 2026", dica: "Política, memorando e nota explicativa" },
  { id: "lancamentos", rotulo: "Lançamentos", dica: "Partidas dobradas por operação" },
  { id: "saude", rotulo: "Saúde (ANS)", dica: "Base de caixa das operadoras" },
  { id: "juros", rotulo: "Crédito sobre juros", dica: "Empréstimos, Art. 194" },
  { id: "razao", rotulo: "Razão de créditos", dica: "Saldos e conciliação com o portal" },
  { id: "plano", rotulo: "Plano de contas", dica: "Seus códigos nos lançamentos" },
];

export default function ContadorTab({ setores }: { setores: Setor[] }) {
  const [secao, setSecao] = useState<Secao>("fechamento");

  return (
    <PlanoProvider>
      <div className="mt-7">
        <div className="text-[11px] uppercase tracking-[0.10em] text-brand-500 font-semibold">Módulo Contador</div>
        <h1 className="font-display text-[26px] font-bold text-ink-900 leading-tight mt-0.5">Contabilização do IBS e da CBS</h1>
        <p className="text-[13px] text-ink-500 mt-1.5 leading-snug max-w-3xl">
          Lançamentos e papéis de trabalho baseados no treinamento da Dickel Consultores (10/11/2026) e na Orientação Técnica CFC nº 1/2026.
          São modelos sugeridos, a homologar pelo contador responsável: não substituem o julgamento profissional nem o plano de contas da entidade.
        </p>

        <nav className="mt-5 flex gap-2 overflow-x-auto pb-1" aria-label="Seções do módulo Contador">
          {SECOES.map((s) => (
            <button
              key={s.id} type="button" onClick={() => setSecao(s.id)}
              aria-current={secao === s.id ? "page" : undefined}
              className={`shrink-0 text-left px-4 py-2.5 rounded-xl border transition ${
                secao === s.id ? "bg-brand-50 border-brand-300" : "bg-white border-ink-200 hover:border-brand-300"
              }`}
            >
              <div className={`text-[13px] font-semibold ${secao === s.id ? "text-brand-700" : "text-ink-700"}`}>{s.rotulo}</div>
              <div className="text-[11px] text-ink-400 leading-tight">{s.dica}</div>
            </button>
          ))}
        </nav>
      </div>

      {secao === "fechamento" && <Fechamento2026 />}
      {secao === "lancamentos" && <Lancamentos setores={setores} />}
      {secao === "saude" && <SaudeANS />}
      {secao === "juros" && <CreditoFinanceiro />}
      {secao === "razao" && <RazaoCreditos />}
      {secao === "plano" && <PlanoContas />}
    </PlanoProvider>
  );
}
