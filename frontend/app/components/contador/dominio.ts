/*
 * Arquivo de importação de lançamentos contábeis da Domínio (planilha modelo em CSV).
 * Colunas, separadas por ponto e vírgula e sem cabeçalho:
 *   Data ; Cód. Conta Débito ; Cód. Conta Crédito ; Valor ; Cód. Histórico ;
 *   Complemento Histórico ; Inicia Lote ; Código Matriz/Filial
 * As contas vão pelo código reduzido (só o número), o valor com vírgula decimal e sem
 * separador de milhar.
 *
 * Cada lançamento do módulo vira linhas de um de dois jeitos, como nos arquivos de exemplo:
 *  - padrão, com um débito e um crédito: uma linha só, com as duas contas, Inicia Lote igual
 *    a 1 e o Código Matriz/Filial;
 *  - aberto, com mais de uma conta de um lado: uma linha para cada conta, só com o código do
 *    débito ou só com o do crédito e o valor daquela conta (os débitos primeiro, depois os
 *    créditos). Apenas a primeira linha leva Inicia Lote igual a 1 e o Código Matriz/Filial;
 *    nas demais essas duas colunas ficam vazias.
 */
import type { GrupoLancamento, LinhaLancamento, TipoConta } from "./tipos";
import { dataValida, somenteDigitos } from "./formatos";

export type PlanoReduzido = Record<string, { reduzido?: string } | undefined>;

export interface OpcoesDominio {
  dataPadrao: string;                // dd/mm/aaaa, vale para os lançamentos sem data própria
  datas: Record<number, string>;     // data própria de cada lançamento (índice do grupo)
  matrizFilial: string;              // Código Matriz/Filial da empresa
  codHistorico: string;              // código do histórico (opcional)
  textoHistorico: string;            // texto único do complemento (vazio: monta pelo lançamento)
}

export interface Partida {
  linha: LinhaLancamento;
  centavos: number;
}

export interface PartidasGrupo {
  debitos: Partida[];
  creditos: Partida[];
  fecha: boolean;                    // débitos e créditos têm o mesmo total
  aberto: boolean;                   // mais de uma conta de um lado: sai como lançamento aberto
}

export interface ContaUsada { chave: string; nome: string; tipo?: TipoConta }

export interface ResultadoDominio {
  linhas: string[];
  erros: string[];
  usadas: ContaUsada[];
  semCodigo: ContaUsada[];           // contas usadas sem código reduzido válido
  abertos: number;                   // lançamentos que saíram como lançamento aberto
}

export const centavos = (v: number): number => Math.round((v ?? 0) * 100);

/* 14477491 centavos -> "144774,91" (sem milhar, como no arquivo de exemplo da Domínio). */
export const valorBR = (c: number): string => (c / 100).toFixed(2).replace(".", ",");

/* Tira o que quebraria o CSV (ponto e vírgula, aspas, quebras de linha) e limita o tamanho. */
export function limparTexto(s: string, max = 200): string {
  return (s ?? "").replace(/[;"\r\n\t]+/g, " ").replace(/\s+/g, " ").trim().slice(0, max).trim();
}

/*
 * Separa as partidas de um lançamento: as contas de débito e as de crédito que têm valor, cada
 * uma na ordem em que aparece. "fecha" é falso quando débitos e créditos não têm o mesmo total.
 * Só um débito e um crédito é o lançamento padrão; qualquer outra combinação é lançamento aberto.
 */
export function partidasDoGrupo(g: GrupoLancamento): PartidasGrupo {
  const debitos = g.linhas.map((l) => ({ linha: l, centavos: centavos(l.debito) })).filter((p) => p.centavos > 0);
  const creditos = g.linhas.map((l) => ({ linha: l, centavos: centavos(l.credito) })).filter((p) => p.centavos > 0);
  const soma = (ps: Partida[]) => ps.reduce((t, p) => t + p.centavos, 0);
  return {
    debitos,
    creditos,
    fecha: soma(debitos) === soma(creditos),
    aberto: !(debitos.length === 1 && creditos.length === 1),
  };
}

/*
 * Complemento do histórico: o texto único, se houver; senão o título do lançamento e o histórico da conta.
 * Sai sempre em letras maiúsculas, como a Domínio pede.
 */
function complemento(g: GrupoLancamento, descricao: string, textoUnico: string): string {
  const maiusculas = (s: string) => s.toLocaleUpperCase("pt-BR");
  const fixo = limparTexto(maiusculas(textoUnico ?? ""));
  if (fixo) return fixo;
  const partes = [g.titulo];
  if (descricao && descricao !== g.titulo) partes.push(descricao);
  return limparTexto(maiusculas(partes.join(" - ")));
}

/* Contas que aparecem nos lançamentos (com valor), sem repetir, na ordem em que surgem. */
export function contasUsadas(grupos: GrupoLancamento[]): ContaUsada[] {
  const vistas = new Set<string>();
  const out: ContaUsada[] = [];
  for (const g of grupos) {
    for (const l of g.linhas) {
      if (!(l.debito > 0 || l.credito > 0) || vistas.has(l.conta)) continue;
      vistas.add(l.conta);
      out.push({ chave: l.conta, nome: l.conta_nome, tipo: l.conta_tipo });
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
  const reduzido = (conta: string) => (plano[conta]?.reduzido ?? "").trim();
  const linhas: string[] = [];
  let abertos = 0;

  grupos.forEach((g, gi) => {
    const data = (op.datas[gi] ?? op.dataPadrao).trim();
    const { debitos, creditos, fecha, aberto } = partidasDoGrupo(g);
    if (!debitos.length && !creditos.length) return;
    if (!dataValida(data)) erros.push(`Data inválida em "${g.titulo}": use dd/mm/aaaa.`);
    if (!fecha) erros.push(`O lançamento "${g.titulo}" não fecha: débitos e créditos têm totais diferentes.`);

    if (!aberto) {
      const [d] = debitos;
      const [c] = creditos;
      linhas.push([
        data,
        reduzido(d.linha.conta),
        reduzido(c.linha.conta),
        valorBR(d.centavos),
        codHist,
        complemento(g, c.linha.historico || d.linha.historico, op.textoHistorico),
        "1",
        matriz,
      ].join(";"));
      return;
    }

    abertos++;
    const partidas = [
      ...debitos.map((p) => ({ ...p, lado: "D" as const })),
      ...creditos.map((p) => ({ ...p, lado: "C" as const })),
    ];
    partidas.forEach((p, k) => {
      const conta = reduzido(p.linha.conta);
      linhas.push([
        data,
        p.lado === "D" ? conta : "",
        p.lado === "C" ? conta : "",
        valorBR(p.centavos),
        codHist,
        complemento(g, p.linha.historico, op.textoHistorico),
        k === 0 ? "1" : "",
        k === 0 ? matriz : "",
      ].join(";"));
    });
  });

  if (!linhas.length) erros.push("Não há lançamentos com valor para exportar.");
  return { linhas, erros, usadas, semCodigo, abertos };
}

/* Texto final do arquivo: uma linha por partida (ou por par, no lançamento padrão), separadas por CRLF e sem quebra depois da última (como o modelo). */
export const textoDominio = (linhas: string[]): string => linhas.join("\r\n");
