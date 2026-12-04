import type { Setor } from "./types";

/* Aviso de regime específico da LC 214/2025 que o simulador não reproduz por inteiro. */
export default function AvisoSetor({ setor }: { setor?: Setor }) {
  const r = setor?.regime_especifico;
  if (!r || r.modelado) return null;
  const bloqueia = Boolean(r.bloquear_simulacao);
  return (
    <div
      role="note"
      className={`mt-2 rounded-lg border px-3 py-2 text-[11.5px] leading-snug ${
        bloqueia ? "bg-red-50 border-red-200 text-red-800" : "bg-amber-50 border-amber-200 text-amber-800"
      }`}
    >
      <div className="font-semibold">
        {bloqueia ? "Regime específico não simulado" : "Simulação parcial"}: {r.nome}
      </div>
      {r.aviso && <p className="mt-0.5">{r.aviso}</p>}
      {r.artigos && <p className="mt-0.5 opacity-80">{r.artigos}</p>}
    </div>
  );
}
