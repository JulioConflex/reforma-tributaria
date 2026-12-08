"""Rotas do módulo Contador: contabilização do IBS e da CBS (modelos sugeridos, a homologar)."""
from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..engine import contabil

router = APIRouter(prefix="/api/py/contador", tags=["contador"])


def _executar(fn, req=None):
    try:
        return fn(req) if req is not None else fn()
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


# ── Catálogo e alíquotas ─────────────────────────────────────────────────────

@router.get("/catalogo")
async def catalogo():
    return contabil.catalogo()


class AliquotasRequest(BaseModel):
    setor_id: str
    ano: int = Field(2027, ge=2026, le=2033)
    cenario: Optional[str] = None
    config_overrides: Optional[dict] = None


@router.post("/aliquotas")
async def aliquotas(req: AliquotasRequest):
    return _executar(lambda: contabil.aliquotas_motor(req.setor_id, req.ano, req.cenario, req.config_overrides))


# ── Lançamentos por operação ─────────────────────────────────────────────────

class Aliquotas(BaseModel):
    ibs_estadual: float = Field(0, ge=0, le=100)
    ibs_municipal: float = Field(0, ge=0, le=100)
    cbs: float = Field(0, ge=0, le=100)


class Valores(BaseModel):
    ibs_estadual: float = Field(0, ge=0)
    ibs_municipal: float = Field(0, ge=0)
    cbs: float = Field(0, ge=0)


Operacao = Literal[
    "venda", "compra", "imobilizado", "devolucao_compra", "adiantamento",
    "multa_juros_pagos", "multa_juros_recebidos",
    "apropriacao_credito", "compensacao", "recolhimento", "pedido_ressarcimento", "recebimento_ressarcimento",
]


class LancamentoRequest(BaseModel):
    operacao: Operacao
    fase: Literal["regular", "teste_2026"] = "regular"
    # como o usuário informa o tributo: pelas alíquotas (sobre o valor sem tributo) ou pelos valores destacados na nota
    modo: Literal["aliquotas", "valores"] = "aliquotas"
    valor: float = Field(0, ge=0)
    valor_total_documento: float = Field(0, ge=0)
    aliquotas: Aliquotas = Field(default_factory=Aliquotas)
    valores: Valores = Field(default_factory=Valores)
    # venda
    modelo_receita: Literal["por_fora", "com_deducao"] = "por_fora"
    # compra
    conta_debito: Literal["despesa", "estoque", "custo_assistencial"] = "despesa"
    gera_credito: bool = True
    # devolução e adiantamento
    conta_ativo: Literal["estoque", "despesa", "custo_assistencial", "imobilizado"] = "estoque"
    estado_credito: Literal["a_apropriar", "apropriado", "utilizado"] = "a_apropriar"
    percentual_antecipado: float = Field(30, ge=0, le=100)
    # multa e juros
    valor_original: float = Field(0, ge=0)
    multa_pct: float = Field(2, ge=0, le=100)
    juros_am_pct: float = Field(1, ge=0, le=100)
    meses_atraso: Optional[float] = Field(None, ge=0, le=600)
    vencimento: Optional[date] = None
    pagamento: Optional[date] = None
    total_multa_juros: Optional[float] = Field(None, ge=0)
    contrapartida_credito: Literal["reduz_despesa", "conta_redutora"] = "reduz_despesa"
    origem_custo_assistencial: bool = False


@router.post("/lancamentos")
async def lancamentos(req: LancamentoRequest):
    return _executar(contabil.gerar_lancamentos, req)


# ── Fechamento de 2026 ───────────────────────────────────────────────────────

class FechamentoRequest(BaseModel):
    perfil: Literal["geral", "ans"] = "geral"
    regime: Literal["regular", "simples"] = "regular"
    razao_social: str = Field("", max_length=200)
    cnpj: str = Field("", max_length=30)
    responsavel: str = Field("", max_length=200)
    data_fechamento: str = Field("31/12/2026", max_length=20)
    cumpre_acessorias: Literal["sim", "parcial", "nao"] = "sim"
    risco_descumprimento: Literal["baixo", "medio", "alto"] = "baixo"
    politica: Optional[Literal["reconhecer", "nao_reconhecer"]] = None
    debitos_ibs: float = Field(0, ge=0)
    debitos_cbs: float = Field(0, ge=0)
    creditos_ibs_a_apropriar: float = Field(0, ge=0)
    creditos_ibs_apropriado: float = Field(0, ge=0)
    creditos_cbs_a_apropriar: float = Field(0, ge=0)
    creditos_cbs_apropriado: float = Field(0, ge=0)


@router.post("/fechamento-2026")
async def fechamento_2026(req: FechamentoRequest):
    return _executar(contabil.montar_fechamento, req)


# ── Planos de saúde (regime de caixa) ────────────────────────────────────────

class MesSaude(BaseModel):
    rotulo: str = Field("", max_length=40)
    contraprestacoes_recebidas: float = Field(0, ge=0)
    receitas_financeiras_liquidadas: float = Field(0, ge=0)
    eventos_pagos: float = Field(0, ge=0)
    cancelamentos_restituicoes: float = Field(0, ge=0)
    intermediacao_paga: float = Field(0, ge=0)
    taxa_administracao_paga: float = Field(0, ge=0)
    # opcionais: servem só para o painel de comparação entre competência e caixa
    contraprestacoes_emitidas: Optional[float] = Field(None, ge=0)
    eventos_competencia: Optional[float] = Field(None, ge=0)


class SaudeRequest(BaseModel):
    ano: int = Field(2027, ge=2026, le=2033)
    carteira: Literal["medico_hospitalar", "odontologica"] = "medico_hospitalar"
    cbs_pct: Optional[float] = Field(None, ge=0, le=100)
    ibs_pct: Optional[float] = Field(None, ge=0, le=100)
    extrair_imposto_da_base: bool = True
    base_negativa_inicial: float = Field(0, ge=0)
    meses: list[MesSaude] = Field(min_length=1, max_length=36)
    config_overrides: Optional[dict] = None


@router.post("/saude/apuracao")
async def saude_apuracao(req: SaudeRequest):
    return _executar(contabil.apurar_saude, req)


# ── Crédito sobre juros de empréstimo (Art. 194) ─────────────────────────────

class ParcelaFinanceira(BaseModel):
    rotulo: str = Field("", max_length=40)
    valor_parcela: float = Field(0, ge=0)
    principal: float = Field(0, ge=0)
    selic_sobre_principal: float = Field(0, ge=0)


class CreditoFinanceiroRequest(BaseModel):
    ano: int = Field(2027, ge=2026, le=2040)
    aliquota_pct: Optional[float] = Field(None, ge=0, le=100)
    parcelas: list[ParcelaFinanceira] = Field(min_length=1, max_length=120)
    config_overrides: Optional[dict] = None


@router.post("/credito-financeiro")
async def credito_financeiro(req: CreditoFinanceiroRequest):
    return _executar(contabil.credito_financeiro, req)


# ── Razão auxiliar de créditos e conciliação ─────────────────────────────────

class RazaoTributoRequest(BaseModel):
    a_apropriar_inicial: float = Field(0, ge=0)
    entradas: float = Field(0, ge=0)
    estornos_a_apropriar: float = Field(0, ge=0)
    apropriado_no_periodo: float = Field(0, ge=0)
    apropriado_inicial: float = Field(0, ge=0)
    estornos_apropriado: float = Field(0, ge=0)
    utilizado_compensacao: float = Field(0, ge=0)
    pedido_ressarcimento: float = Field(0, ge=0)
    debitos_periodo: float = Field(0, ge=0)
    # resultado do mês na apuração assistida (positivo devedor, negativo credor)
    resultado_apuracao_assistida: Optional[float] = None


class RazaoRequest(BaseModel):
    periodo: str = Field("", max_length=40)
    ibs: RazaoTributoRequest = Field(default_factory=RazaoTributoRequest)
    cbs: RazaoTributoRequest = Field(default_factory=RazaoTributoRequest)


@router.post("/creditos/razao")
async def creditos_razao(req: RazaoRequest):
    return _executar(contabil.razao_creditos, req)
