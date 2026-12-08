/* Tipos das respostas da API do módulo Contador (/api/py/contador). */

export interface LinhaLancamento {
  conta: string;
  conta_nome: string;
  debito: number;
  credito: number;
  historico: string;
}

export interface GrupoLancamento {
  titulo: string;
  descricao: string;
  linhas: LinhaLancamento[];
  total_debito: number;
  total_credito: number;
  equilibrado: boolean;
}

export interface ItemResumo {
  rotulo: string;
  valor: number;
  destaque?: boolean;
}

export interface ContaCatalogo {
  chave: string;
  nome: string;
  grupo: string;
  natureza: "devedora" | "credora";
  redutora: boolean;
  teste: boolean;
  perfil: string;
  uso: string;
  fonte: string;
}

export interface OperacaoCatalogo {
  id: string;
  grupo: string;
  nome: string;
  descricao: string;
}

export interface ItemChecklist {
  id: string;
  a_confirmar: boolean;
  texto: string;
}

export interface AlertaDere {
  texto: string;
  fonte: string;
  a_confirmar: boolean;
}

export interface ContaReferenciaAns {
  codigo: string;
  nome: string;
  nivel: string;
  uso: string;
}

export interface Catalogo {
  contas: ContaCatalogo[];
  ans_codigos: Record<string, Record<string, string>>;
  plano_ans_referencia: ContaReferenciaAns[];
  operacoes: OperacaoCatalogo[];
  argumentos_2026: { reconhecer: string[]; nao_reconhecer: string[] };
  etapas_2026: { n: number; titulo: string; texto: string }[];
  checklist_2026: ItemChecklist[];
  alertas_dere: AlertaDere[];
  aliquota_financeira: Record<string, number>;
  aviso_modelo: string;
}

export interface AliquotasMotor {
  ano: number;
  setor_id: string;
  setor_nome: string;
  reducao_setor_pct: number;
  cbs: number;
  ibs_total: number;
  ibs_estadual: number;
  ibs_municipal: number;
  simbolico: boolean;
  observacao: string;
}

export interface EventoImobilizacao {
  tipo_evento: string;
  modelo: string;
  autor: string;
  campos: { campo: string; valor: number }[];
}

export interface ResultadoLancamento {
  operacao: string;
  titulo: string;
  fase: string;
  resumo: ItemResumo[];
  grupos: GrupoLancamento[];
  avisos: string[];
  fontes: string[];
  extras: { base_depreciacao?: number; evento_imobilizacao?: EventoImobilizacao };
  equilibrado: boolean;
}

export type PoliticaFechamento = "reconhecer" | "nao_reconhecer" | "nada_a_registrar";

export interface ResultadoFechamento {
  sugestao: { politica: PoliticaFechamento; titulo: string; motivos: string[] };
  politica_adotada: PoliticaFechamento;
  argumentos: { reconhecer: string[]; nao_reconhecer: string[] };
  etapas: { n: number; titulo: string; texto: string }[];
  checklist: ItemChecklist[];
  totais: {
    debitos_ibs: number; debitos_cbs: number; creditos_ibs: number; creditos_cbs: number;
    resultado_ibs: number; resultado_cbs: number;
  };
  lancamentos: { registro: GrupoLancamento[]; encerramento: GrupoLancamento[] };
  memorando: string;
  nota_explicativa: string;
  avisos: string[];
}

export interface MesSaudeResultado {
  rotulo: string;
  receitas: number;
  deducoes: number;
  resultado: number;
  base_apos_extracao: number;
  base_negativa_gerada: number;
  compensacao_base_negativa: number;
  base_tributavel: number;
  saldo_base_negativa: number;
  cbs: number;
  ibs: number;
  ibs_estadual: number;
  ibs_municipal: number;
  total: number;
  carga_sobre_recebido_pct: number;
  competencia: {
    contraprestacoes_emitidas: number;
    eventos_competencia: number;
    descasamento_receita: number;
    descasamento_eventos: number;
    imposto_por_competencia: number;
    diferenca_vs_caixa: number;
    leitura: string;
  } | null;
  lancamentos: GrupoLancamento[];
}

export interface ResultadoSaude {
  aliquotas: {
    ano: number; cbs_pct: number; ibs_pct: number; ibs_estadual_pct: number; ibs_municipal_pct: number;
    reducao_pct: number; origem: string;
  };
  meses: MesSaudeResultado[];
  totais: {
    receitas: number; deducoes: number; base: number; cbs: number; ibs: number; recebido: number;
    total: number; saldo_base_negativa_final: number;
  };
  avisos: string[];
  dere: AlertaDere[];
  contas_ans: Record<string, string>;
}

export interface LinhaCreditoFinanceiro {
  rotulo: string;
  valor_parcela: number;
  principal: number;
  despesa_financeira: number;
  selic_sobre_principal: number;
  base_credito: number;
  credito: number;
  credito_cbs: number;
  credito_ibs: number;
}

export interface ResultadoCreditoFinanceiro {
  aliquota_pct: number;
  origem_aliquota: string;
  linhas: LinhaCreditoFinanceiro[];
  totais: { despesa: number; base: number; credito: number; cbs: number; ibs: number };
  grupos: GrupoLancamento[];
  avisos: string[];
  fontes: string[];
}

export interface RazaoTributoResultado {
  nome: string;
  a_apropriar: { inicial: number; entradas: number; estornos: number; apropriado: number; final: number };
  apropriado: {
    inicial: number; apropriado: number; estornos: number; utilizado: number;
    pedido_ressarcimento: number; final: number;
  };
  debitos: number;
  resultado_contabil: number;
  total_creditos_final: number;
  grupos: GrupoLancamento[];
  inconsistencias: string[];
}

export interface ResultadoRazao {
  periodo: string;
  ibs: RazaoTributoResultado;
  cbs: RazaoTributoResultado;
  conciliacao: {
    tributo: string; resultado_contabil: number; resultado_portal: number;
    diferenca: number; conciliado: boolean; sugestoes: string[];
  }[];
  avisos: string[];
}
