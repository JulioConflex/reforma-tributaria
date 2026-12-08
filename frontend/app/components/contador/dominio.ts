/*
 * Arquivo de importação de lançamentos contábeis da Domínio (planilha modelo em CSV).
 * Colunas, separadas por ponto e vírgula e sem cabeçalho:
 *   Data ; Cód. Conta Débito ; Cód. Conta Crédito ; Valor ; Cód. Histórico ;
 *   Complemento Histórico ; Inicia Lote ; Código Matriz/Filial
 * As contas vão pelo código reduzido (só o número), o valor com vírgula decimal e sem
 * separador de milhar. Cada linha liga UMA conta de débito a UMA de crédito: os
 * lançamentos do módulo, que podem ter várias contas de um lado, são abertos em pares.
 */
import type { GrupoLancamento, LinhaLancamento } from "./tipos";
import { dataValida, somenteDigitos } from "./formatos";

export type PlanoReduzido = Record<string, { reduzido?: string } | undefined>;

export interface OpcoesDominio {
  dataPadrao: string;                // dd/mm/aaaa, vale para os lançamentos sem data própria
  datas: Record<number, string>;     // data própria de cada lançamento (índice do grupo)
  matrizFilial: string;              // Código Matriz/Filial da empresa
  codHistorico: string;              // código do histórico (opcional)
  textoHistorico: string;            // texto único do complemento (vazio: monta pelo lançamento)
  agruparLote: boolean;              // true: "1" só na primeira linha de cada lançamento
}

export interface ParContas {
  deb: LinhaLancamento;
  cred: LinhaLancamento;
  centavos: number;
}

export interface ContaUsada { chave: string; nome: string }

export interface ResultadoDominio {
  linhas: string[];
  erros: string[];
  usadas: ContaUsada[];
  semCodigo: ContaUsada[];           // contas usadas sem código reduzido válido
}

export const centavos = (v: number): number => Math.round((v ?? 0) * 100);

/* 14477491 centavos -> "144774,91" (sem milhar, como no arquivo de exemplo da Domínio). */
export const valorBR = (c: number): string => (c / 100).toFixed(2).replace(".", ",");

/* Tira o que quebraria o CSV (ponto e vírgula, aspas, quebras de linha) e limita o tamanho. */
export function limparTexto(s: string, max = 200): string {
  return (s ?? "").replace(/[;"\r\n\t]+/g, " ").replace(/\s+/g, " ").trim().slice(0, max).trim();
}

/*
 * Abre um lançamento (várias contas de débito e de crédito) em pares débito/crédito.
 * Primeiro casa as linhas de valor igual, na ordem; o que sobrar é casado em sequência.
 * "fecha" é falso quando débitos e créditos não têm o mesmo total.
 */
export function paresDoGrupo(g: GrupoLancamento): { pares: ParContas[]; fecha: boolean } {
  const deb = g.linhas.map((l, i) => ({ l, i, resto: centavos(l.debito) })).filter((x) => x.resto > 0);
  const cred = g.linhas.map((l, i) => ({ l, i, resto: centavos(l.credito) })).filter((x) => x.resto > 0);
  const brutos: { d: (typeof deb)[number]; c: (typeof cred)[number]; v: number }[] = [];

  for (const d of deb) {
    const c = cred.find((x) => x.resto > 0 && x.resto === d.resto);
    if (c) {
      brutos.push({ d, c, v: d.resto });
      d.resto = 0;
      c.resto = 0;
    }
  }

  let i = 0;
  let j = 0;
  for (;;) {
    while (i < deb.length && deb[i].resto === 0) i++;
    while (j < cred.length && cred[j].resto === 0) j++;
    if (i >= deb.length || j >= cred.length) break;
    const v = Math.min(deb[i].resto, cred[j].resto);
    brutos.push({ d: deb[i], c: cred[j], v });
    deb[i].resto -= v;
    cred[j].resto -= v;
  }

  const fecha = deb.every((x) => x.resto === 0) && cred.every((x) => x.resto === 0);
  brutos.sort(
    (a, b) =>
      Math.min(a.d.i, a.c.i) - Math.min(b.d.i, b.c.i) || Math.max(a.d.i, a.c.i) - Math.max(b.d.i, b.c.i),
  );
  return { pares: brutos.map((b) => ({ deb: b.d.l, cred: b.c.l, centavos: b.v })), fecha };
}

/* Complemento do histórico de um par: o texto único, se houver; senão título do lançamento e descrição da linha. */
function complementoDoPar(g: GrupoLancamento, par: ParContas, textoUnico: string): string {
  const fixo = limparTexto(textoUnico);
  if (fixo) return fixo;
  const nd = g.linhas.filter((l) => l.debito > 0).length;
  const nc = g.linhas.filter((l) => l.credito > 0).length;
  const primeira = nd > nc ? par.deb : nc > nd ? par.cred : par.cred.historico ? par.cred : par.deb;
  const segunda = primeira === par.deb ? par.cred : par.deb;
  const descricao = primeira.historico || segunda.historico;
  const partes = [g.titulo];
  if (descricao && descricao !== g.titulo) partes.push(descricao);
  return limparTexto(partes.join(" - "));
}

/* Contas que aparecem nos lançamentos (com valor), sem repetir, na ordem em que surgem. */
export function contasUsadas(grupos: GrupoLancamento[]): ContaUsada[] {
  const vistas = new Set<string>();
  const out: ContaUsada[] = [];
  for (const g of grupos) {
    for (const l of g.linhas) {
      if (!(l.debito > 0 || l.credito > 0) || vistas.has(l.conta)) continue;
      vistas.add(l.conta);
      out.push({ chave: l.conta, nome: l.conta_nome });
    }
  }
  return out;
}

export const reduzidoValido = (s: string | undefined): boolean => /^\d{1,10}$/.test((s ?? "").trim());

export function montarDominio(grupos: GrupoLancamento[], plano: PlanoReduzido, op: OpcoesDominio): ResultadoDominio {
  const erros: string[] = [];
  const usadas = contasUsadas(grupos);
  const semCodigo = usadas.filter((c) => !reduzidoValido(plano[c.chave]?.reduzido));
  const matriz = somenteDigitos(op.matrizFilial);
  const codHist = somenteDigitos(op.codHistorico);
  const linhas: string[] = [];

  grupos.forEach((g, gi) => {
    const data = (op.datas[gi] ?? op.dataPadrao).trim();
    const { pares, fecha } = paresDoGrupo(g);
    if (!pares.length) return;
    if (!dataValida(data)) erros.push(`Data inválida em "${g.titulo}": use dd/mm/aaaa.`);
    if (!fecha) erros.push(`O lançamento "${g.titulo}" não fecha: débitos e créditos têm totais diferentes.`);
    pares.forEach((p, k) => {
      linhas.push([
        data,
        (plano[p.deb.conta]?.reduzido ?? "").trim(),
        (plano[p.cred.conta]?.reduzido ?? "").trim(),
        valorBR(p.centavos),
        codHist,
        complementoDoPar(g, p, op.textoHistorico),
        op.agruparLote ? (k === 0 ? "1" : "") : "1",
        matriz,
      ].join(";"));
    });
  });

  if (!linhas.length) erros.push("Não há lançamentos com valor para exportar.");
  return { linhas, erros, usadas, semCodigo };
}

/* Texto final do arquivo: uma linha por par, separadas por CRLF e sem quebra depois da última (como o modelo). */
export const textoDominio = (linhas: string[]): string => linhas.join("\r\n");
