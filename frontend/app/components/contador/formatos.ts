/* Funções puras de formato e validação do módulo Contador (sem React, fáceis de testar). */

export const somenteDigitos = (s: string): string => (s ?? "").replace(/\D/g, "");

/* CNPJ com os dígitos verificadores corretos (14 dígitos, sem todos iguais). */
export function cnpjValido(valor: string): boolean {
  const d = somenteDigitos(valor);
  if (d.length !== 14 || /^(\d)\1{13}$/.test(d)) return false;
  const digito = (base: string, pesos: number[]) => {
    const soma = base.split("").reduce((acc, ch, i) => acc + Number(ch) * pesos[i], 0);
    const resto = soma % 11;
    return resto < 2 ? 0 : 11 - resto;
  };
  const p1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2];
  const p2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2];
  const d1 = digito(d.slice(0, 12), p1);
  const d2 = digito(d.slice(0, 12) + d1, p2);
  return d1 === Number(d[12]) && d2 === Number(d[13]);
}

/* 12345678000195 -> 12.345.678/0001-95 (aceita digitação parcial). */
export function formatarCnpj(valor: string): string {
  const d = somenteDigitos(valor).slice(0, 14);
  let s = d.slice(0, 2);
  if (d.length > 2) s += "." + d.slice(2, 5);
  if (d.length > 5) s += "." + d.slice(5, 8);
  if (d.length > 8) s += "/" + d.slice(8, 12);
  if (d.length > 12) s += "-" + d.slice(12, 14);
  return s;
}

/* Máscara de data enquanto digita: 30112026 -> 30/11/2026. */
export function mascararData(valor: string): string {
  const d = somenteDigitos(valor).slice(0, 8);
  let s = d.slice(0, 2);
  if (d.length > 2) s += "/" + d.slice(2, 4);
  if (d.length > 4) s += "/" + d.slice(4, 8);
  return s;
}

/* dd/mm/aaaa existente no calendário (ex.: 31/02/2026 não vale). */
export function dataValida(s: string): boolean {
  const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec((s ?? "").trim());
  if (!m) return false;
  const dia = Number(m[1]), mes = Number(m[2]), ano = Number(m[3]);
  if (ano < 1900 || ano > 2100 || mes < 1 || mes > 12 || dia < 1) return false;
  const ultimo = new Date(ano, mes, 0).getDate();
  return dia <= ultimo;
}

const dois = (n: number) => String(n).padStart(2, "0");

/* Último dia do mês anterior ao de referência, no formato dd/mm/aaaa (data comum de fechamento). */
export function ultimoDiaMesAnterior(ref: Date = new Date()): string {
  const d = new Date(ref.getFullYear(), ref.getMonth(), 0);
  return `${dois(d.getDate())}/${dois(d.getMonth() + 1)}/${d.getFullYear()}`;
}

/* Nome seguro para arquivo: minúsculas, sem acento, com hífen. */
export function slug(s: string, max = 40): string {
  const t = (s ?? "")
    .normalize("NFD").replace(/[̀-ͯ]/g, "")
    .toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  return t.slice(0, max).replace(/-+$/g, "");
}
