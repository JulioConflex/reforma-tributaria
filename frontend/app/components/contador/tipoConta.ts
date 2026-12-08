/*
 * Tipo da conta (ativo, passivo, receita, despesa ou redutora): sempre que a tela ou um arquivo cita o
 * nome de uma conta, o tipo vai junto. A redutora reduz uma conta de outro tipo e tem "(-)" no nome.
 */
import type { TipoConta } from "./tipos";

/* Rótulo curto: vai na etiqueta ao lado do nome da conta e na coluna "Tipo da conta" dos arquivos. */
export const ROTULO_TIPO_CONTA: Record<TipoConta, string> = {
  ativo: "Ativo",
  passivo: "Passivo",
  receita: "Receita",
  despesa: "Despesa",
  redutora_ativo: "Redutora do ativo",
  redutora_passivo: "Redutora do passivo",
  redutora_receita: "Redutora da receita",
  redutora_despesa: "Redutora da despesa",
};

/* Frase completa, para a dica que aparece ao pousar o mouse na etiqueta. */
export const DESCRICAO_TIPO_CONTA: Record<TipoConta, string> = {
  ativo: "Conta do ativo",
  passivo: "Conta do passivo",
  receita: "Conta de receita",
  despesa: "Conta de despesa",
  redutora_ativo: "Conta redutora do ativo: reduz o saldo de uma conta do ativo",
  redutora_passivo: "Conta redutora do passivo: reduz o saldo de uma conta do passivo",
  redutora_receita: "Conta redutora da receita: reduz o saldo de uma conta de receita",
  redutora_despesa: "Conta redutora da despesa: reduz o saldo de uma conta de despesa",
};

/* As classes ficam escritas por extenso porque o Tailwind só gera o que aparece literalmente no código. */
export const ESTILO_TIPO_CONTA: Record<TipoConta, string> = {
  ativo: "bg-sky-50 text-sky-700 border-sky-200",
  passivo: "bg-violet-50 text-violet-700 border-violet-200",
  receita: "bg-emerald-50 text-emerald-700 border-emerald-200",
  despesa: "bg-rose-50 text-rose-700 border-rose-200",
  redutora_ativo: "bg-white text-sky-700 border-sky-300 border-dashed",
  redutora_passivo: "bg-white text-violet-700 border-violet-300 border-dashed",
  redutora_receita: "bg-white text-emerald-700 border-emerald-300 border-dashed",
  redutora_despesa: "bg-white text-rose-700 border-rose-300 border-dashed",
};

export const rotuloTipoConta = (t: TipoConta | undefined): string => (t ? ROTULO_TIPO_CONTA[t] ?? "" : "");
