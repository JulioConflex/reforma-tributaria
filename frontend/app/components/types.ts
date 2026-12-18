/* Enquadramento alternativo de um setor cuja redução depende de interpretação (hoje, a construção civil).
   O cenário `padrao` mantém a redução do setor; os demais a substituem na simulação. */
export interface CenarioReducao {
  id: string;
  rotulo: string;
  descricao: string;
  reducao: number;                  // fração de 0 a 1 (0,5 = redução de 50%)
  padrao?: boolean;
}

export interface Setor {
  id: string;
  nome: string;
  tipo: "produto" | "servico";
  reducao_aliquota: number;
  presuncao_irpj?: number;          // Lucro Presumido: presunção do IRPJ da atividade típica do setor (fração)
  presuncao_csll?: number;          // idem para a CSLL
  is_aplicavel: boolean;
  credito_adquirente?: string;      // "vedado": quem compra deste setor não toma crédito (ex.: bares e restaurantes, Art. 276)
  simples_vedado?: boolean;         // atividade vedada ao Simples Nacional (LC 123, Art. 17)
  simples_vedado_motivo?: string;
  // Regime específico da LC 214/2025 (Título V) que o simulador não reproduz por inteiro
  regime_especifico?: {
    nome: string;
    artigos?: string;
    modelado: boolean;
    aviso?: string;
    bloquear_simulacao?: boolean;  // o resultado numérico não representa a carga real
  };
  cenarios_reducao?: CenarioReducao[];  // setor com mais de um enquadramento possível: o usuário escolhe qual simular
  obs: string;
  // MEI + Simples Nacional metadata
  anexo_simples?: string;           // "I" | "II" | "III" | "IV" | "V" | "FATOR_R"
  mei_permitido?: boolean;
  mei_restricao?: string | null;    // "profissao_regulamentada" | "escala_industrial" | "atividade_vedada"
  mei_conselho?: string | null;     // "CRM" | "OAB" | "CRC" etc.
  // ISS
  iss_padrao?: number;              // alíquota de referência do setor (2%, 5%); null para produtos
  // PIS/COFINS especial (ex.: operadoras ANS, regime cumulativo obrigatório com alíquotas próprias)
  pis_aliquota_especial?: number;
  cofins_aliquota_especial?: number;
  // Planos de saúde: "margem" = a base de IBS/CBS é a margem em caixa (receita menos eventos pagos, Art. 235)
  regime_calculo?: string;
  permite_cooperativa?: boolean;    // a operadora pode ser cooperativa (Arts. 271 e 272)
}

export interface DetalheTributo {
  nome: string;
  aliquota_aplicada: number;
  valor: number;
  base_legal: string;
  formula?: string | null;
  informativo?: boolean;  // exibido mas não somado ao total (ex.: CBS/IBS simbólicos em 2026)
  separador?: boolean;    // linha de subtotal/contexto (base de cálculo), não é tributo
  valor_bruto?: number | null; // CBS/IBS: débito destacado na nota, antes dos créditos (o que o split payment segrega)
}

export interface ResultadoSistema {
  total: number;
  percentual_sobre_valor: number;
  detalhes: DetalheTributo[];
}

export interface ProjecaoAnual {
  ano: number;
  descricao: string;
  total_sistema_novo: number;
  percentual_sobre_valor: number;
  total_sistema_atual: number;
  diferenca: number;
}

export interface RecomendacaoItem {
  titulo: string;
  texto: string;
  icone: string;
  prioridade: "alta" | "media" | "baixa";
}

export interface CenarioFatorR {
  anexo: string;
  aliquota_efetiva: number;
  total: number;
  percentual_sobre_valor: number;
}

export interface FatorRInfo {
  aplicavel: boolean;
  fator_r_calculado?: number | null;
  anexo_usado: string;
  cenario_iii?: CenarioFatorR | null;
  cenario_v?: CenarioFatorR | null;
  folha_minima_para_iii?: number | null;
  mensagem: string;
}

export interface ComparativoRegime {
  regime: string;
  nome: string;
  descricao: string;
  disponivel: boolean;
  motivo_indisponivel?: string | null;
  total_atual?: number | null;
  percentual_atual?: number | null;
  total_novo?: number | null;
  percentual_novo?: number | null;
  diferenca?: number | null;
  diferenca_percentual?: number | null;
  economia_anual_estimada?: number | null;
  irpj_csll_estimado?: number | null;
  credito_aplicado?: number | null;  // % de crédito de entrada usado no cálculo deste regime
}

export interface ComparadorResult {
  valor_base: number;
  setor: string;
  uf: string;
  ano: number;
  comparativo: ComparativoRegime[];
  regime_mais_vantajoso: string | null;
  regime_mais_vantajoso_nome: string | null;
  obs: string;
  valores_projetados?: boolean;
  eventos_pagos_mensais?: number;
  cooperativa?: boolean;
}

export interface IrpjCsllInfo {
  incluido_no_das: boolean;
  estimavel: boolean;
  irpj_estimado?: number | null;
  csll_estimado?: number | null;
  irpj_percentual?: number | null;
  csll_percentual?: number | null;
  adicional_irpj_possivel?: boolean;
  mensagem_leigo: string;
  // Lucro Presumido: presunção legal, média efetiva e acréscimo acima de R$ 5 mi/ano (frações). A CSLL tem acréscimo próprio
  // porque ele só começa em abril de 2026 e em março de 2027.
  presuncao_irpj_base?: number | null;
  presuncao_csll_base?: number | null;
  presuncao_irpj_efetiva?: number | null;
  presuncao_csll_efetiva?: number | null;
  acrescimo_presuncao?: number | null;
  acrescimo_presuncao_csll?: number | null;
}

export interface PassoMemoria {
  rotulo: string;
  formula: string;
  valor: number;
}

export interface MemoriaCalculo {
  valor_operacao: number;
  regime: string;
  setor_nome: string;
  uf: string;
  ano: number;
  percentual_credito_entrada: number;
  faturamento_mensal?: number | null;
  despesas_mensais?: number | null;
  reducao_setor: number;
  aliquota_icms_uf: number;
  iss_setor: number;
  cbs_percentual: number;
  ibs_percentual: number;
  icms_fator: number;
  iss_fator: number;
  pis_cofins_ativo: boolean;
  passos_irpj_csll: PassoMemoria[];
  observacoes: string[];
  cenario_reducao?: string | null;  // rótulo do cenário de enquadramento, quando difere do padrão do setor
  eventos_pagos_mensais?: number | null;  // operadoras de planos de saúde: eventos pagos deduzidos da base de CBS/IBS
  cooperativa?: boolean;                  // operadora cooperativa (Arts. 271 e 272)
}

export interface SimplesNacionalComparativo {
  sistema_novo_por_fora: ResultadoSistema;
  total_normal: number;
  total_por_fora: number;
  diferenca_custo: number;
  credito_cliente_normal: number;
  credito_cliente_por_fora: number;
  aviso: string;
  quando_b2c: string;
  quando_b2b: string;
}

export interface SimulacaoResult {
  valor_operacao: number;
  regime: string;
  setor_nome: string;
  ano: number;
  uf: string;
  sistema_atual: ResultadoSistema;
  sistema_novo: ResultadoSistema;
  economia_ou_acrescimo: number;
  economia_percentual: number;
  reducao_setor_aplicada: number;
  is_aplicavel: boolean;
  descricao_ano: string;
  alerta?: string;
  narrativa: string;
  recomendacoes: RecomendacaoItem[];
  projecao_2026_2033: ProjecaoAnual[];
  fator_r_info?: FatorRInfo | null;
  mei_incompativel?: boolean;
  mei_motivo?: string | null;
  irpj_csll_info?: IrpjCsllInfo | null;
  memoria_calculo?: MemoriaCalculo | null;
  simples_por_fora?: SimplesNacionalComparativo | null;
  valores_projetados?: boolean;
}

export interface MarkupResult {
  custo: number;
  margem_desejada: number;
  despesas_fixas_percentual: number;
  preco_venda_sistema_atual: number;
  preco_venda_sistema_novo: number;
  diferenca_preco: number;
  markup_atual: number;
  markup_novo: number;
  carga_tributaria_atual_percentual: number;
  carga_tributaria_nova_percentual: number;
  aliquota_efetiva_nova: number;
  obs_split_payment: string;
  detalhes_atual: DetalheTributo[];
  detalhes_novo: DetalheTributo[];
  aviso_impossivel?: boolean;
  soma_sem_tributos?: number;
  preco_sem_tributo?: number;
  markup_sem_tributo?: number;
  valores_projetados?: boolean;
  cbs_ibs_sobre_preco_novo?: number;
}

export const REGIMES = [
  { value: "lucro_presumido", label: "Lucro Presumido" },
  { value: "lucro_real", label: "Lucro Real" },
  { value: "simples_nacional", label: "Simples Nacional" },
  { value: "mei", label: "MEI" },
];

export const UFS = [
  "AC","AL","AM","AP","BA","CE","DF","ES","GO","MA",
  "MG","MS","MT","PA","PB","PE","PI","PR","RJ","RN",
  "RO","RR","RS","SC","SE","SP","TO",
];

export const API = "/api/py";
