from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional
from ..engine.regras import get_setor, validar_mei, validar_simples, get_cronograma, get_icms_uf
from ..engine.calculadora import (
    calcular_sistema_atual, calcular_sistema_novo, _irpj_csll_por_operacao,
)
from ..engine.operadoras import eventos_do_setor, cooperativa_do_setor
from ..models.schemas import ConfigOverrides

router = APIRouter(prefix="/api/py", tags=["recomendacao"])

# Crédito de entrada estimado por regime (consistente com o Simulador)
_CREDITO_POR_REGIME: dict[str, float] = {
    "mei": 0.0,
    "simples_nacional": 0.0,
    "lucro_presumido": 0.3,
    "lucro_real": 0.5,
}

# Limite de faturamento anual por regime, acima disso o regime fica VEDADO no comparativo.
_LIMITE_FATURAMENTO: dict[str, tuple[float, str]] = {
    "lucro_presumido": (78_000_000.0, "Faturamento anual acima do limite do Lucro Presumido (R$ 78 milhões/ano), obrigatório Lucro Real."),
}


class ComparadorInput(BaseModel):
    faturamento_anual: float = Field(..., ge=0, description="Faturamento anual em R$ (0 = zerado)")
    setor_id: str
    uf: str = Field(default="SP", min_length=2, max_length=2)
    ano: int = Field(default=2027, ge=2026, le=2033)
    percentual_credito_entrada: float = Field(default=0.4, ge=0.0, le=1.0)
    credito_manual: bool = Field(
        default=False,
        description=(
            "True: usa percentual_credito_entrada em Lucro Presumido e Lucro Real "
            "(mesmo direito a crédito de CBS/IBS). False: usa os padrões por regime."
        ),
    )
    valor: float = Field(default=10000.0, ge=0, description="Valor de operação base para comparação")
    folha_pagamento_mensal: Optional[float] = Field(
        default=None, gt=0,
        description=(
            "Folha de pagamento média mensal em R$ (últimos 12 meses). "
            "Necessário para calcular o Fator R em serviços intelectuais/técnicos."
        )
    )
    despesas_mensais: Optional[float] = Field(
        default=None, gt=0,
        description=(
            "Despesas dedutíveis médias mensais em R$. Usada no Lucro Real para "
            "estimar o IRPJ/CSLL (carga total) sobre o lucro real (receita − despesas)."
        )
    )
    aliquota_iss: Optional[float] = Field(
        default=None, ge=0.0, le=0.05,
        description="Alíquota municipal do ISS (0 a 5%). Quando informada, substitui o padrão do setor.",
    )
    presuncao_lp: Optional[str] = Field(
        default=None,
        description=(
            "Presunção do Lucro Presumido escolhida: '1_6_12', '8_12', '16_12' ou '32_32' (IRPJ e CSLL, em %). "
            "Vazio: a presunção padrão do setor."
        ),
    )
    config_overrides: Optional[ConfigOverrides] = None
    cenario_reducao: Optional[str] = Field(
        default=None,
        description="ID do cenário de enquadramento do setor (ver cenarios_reducao em /setores). Vazio: padrão.",
    )
    eventos_pagos_mensais: Optional[float] = Field(
        default=None, ge=0,
        description=(
            "Operadoras de planos de saúde: eventos pagos no mês (R$), deduzidos da base do IBS e da CBS (Art. 235, II, a). "
            "Só vale para setores com base por margem."
        ),
    )
    cooperativa: bool = Field(
        default=False,
        description="Operadora cooperativa (Arts. 271 e 272): aplica os dois regimes específicos e o Simples Nacional fica indisponível.",
    )


@router.post("/comparar-regimes")
def comparar_regimes(inp: ComparadorInput):
    _ov = inp.config_overrides
    ov_cron: dict = _ov.cronograma if _ov else {}
    ov_set: dict  = _ov.setores  if _ov else {}
    ov_est: dict  = _ov.estados  if _ov else {}
    icms_uf_resolved = get_icms_uf(inp.uf, ov_est or None)

    try:
        setor = get_setor(inp.setor_id, ov_set or None, inp.cenario_reducao, inp.presuncao_lp)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    eventos = eventos_do_setor(setor, inp.eventos_pagos_mensais)
    cooperativa = cooperativa_do_setor(setor, inp.cooperativa)

    regimes = [
        ("mei", "MEI", "Autônomo/MEI, faturamento até R$ 81 mil/ano"),
        ("simples_nacional", "Simples Nacional", "Pequenas empresas, faturamento até R$ 4,8 milhões/ano"),
        ("lucro_presumido", "Lucro Presumido", "Empresas até R$ 78 milhões/ano, tributação simplificada"),
        ("lucro_real", "Lucro Real", "Qualquer porte, imposto sobre lucro efetivo"),
    ]

    resultados = []
    for regime_key, regime_nome, descricao in regimes:
        # ── Validação MEI ────────────────────────────────────────────────────
        if regime_key == "mei":
            mei_ok, motivo = validar_mei(setor, inp.faturamento_anual)
            if not mei_ok:
                resultados.append({
                    "regime": regime_key,
                    "nome": regime_nome,
                    "descricao": descricao,
                    "disponivel": False,
                    "motivo_indisponivel": motivo,
                    "total_atual": None,
                    "percentual_atual": None,
                    "total_novo": None,
                    "percentual_novo": None,
                    "diferenca": None,
                    "diferenca_percentual": None,
                    "economia_anual_estimada": None,
                    "irpj_csll_estimado": None,
                })
                continue

        # ── Vedação por limite de faturamento ou por atividade (Simples / Lucro Presumido) ─────
        lim = _LIMITE_FATURAMENTO.get(regime_key)
        motivo_vedado = None
        if regime_key == "simples_nacional":
            simples_ok, simples_motivo = validar_simples(setor, inp.faturamento_anual, cooperativa)
            if not simples_ok:
                motivo_vedado = simples_motivo
        elif lim and inp.faturamento_anual > lim[0]:
            motivo_vedado = lim[1]
        if motivo_vedado:
            resultados.append({
                "regime": regime_key,
                "nome": regime_nome,
                "descricao": descricao,
                "disponivel": False,
                "motivo_indisponivel": motivo_vedado,
                "total_atual": None,
                "percentual_atual": None,
                "total_novo": None,
                "percentual_novo": None,
                "diferenca": None,
                "diferenca_percentual": None,
                "economia_anual_estimada": None,
                "irpj_csll_estimado": None,
            })
            continue

        fat = inp.faturamento_anual if regime_key in ("simples_nacional", "mei") else None
        # Usa crédito automático por regime, Simples/MEI sem crédito, LP 30%, LR 50%
        if inp.credito_manual and regime_key in ("lucro_presumido", "lucro_real"):
            credito = inp.percentual_credito_entrada
        else:
            credito = _CREDITO_POR_REGIME.get(regime_key, inp.percentual_credito_entrada)
        folha = inp.folha_pagamento_mensal if regime_key == "simples_nacional" else None

        cron_comp = get_cronograma(inp.ano, ov_cron or None)
        atual = calcular_sistema_atual(inp.valor, regime_key, setor, inp.uf, fat, folha,
                                       percentual_credito=credito,
                                       aliquota_iss=inp.aliquota_iss,
                                       _icms_uf=icms_uf_resolved)
        novo = calcular_sistema_novo(
            inp.valor, regime_key, setor, inp.uf, inp.ano,
            credito, fat, folha,
            aliquota_iss=inp.aliquota_iss,
            _cron=cron_comp,
            _icms_uf=icms_uf_resolved,
            eventos_pagos=eventos,
        )
        # Carga TOTAL: soma o IRPJ/CSLL atribuível à operação (Simples/MEI já no DAS → 0).
        # No Lucro Real o lucro é o resultado antes do IRPJ/CSLL da DRE de cada período: receita − despesas − os tributos
        # sobre a receita do próprio sistema (líquidos do crédito). Por isso muda de "hoje" para o ano simulado.
        lr = regime_key == "lucro_real"
        ic_op = _irpj_csll_por_operacao(
            regime_key, setor, inp.valor, inp.faturamento_anual, inp.despesas_mensais, inp.ano,
            aliquota_iss=inp.aliquota_iss, tributos_liquidos_op=novo.total if lr else None,
        )
        # "Hoje" usa as regras de 2026: no Lucro Presumido a presunção acima de R$ 5 mi tem acréscimo de 10% (LC 224/2025; na CSLL
        # só a partir de abril), que sobe para 20% em 2027 (LC 239/2026; na CSLL a partir de março); no Lucro Real, os tributos de
        # hoje (sistema atual).
        ic_atual = _irpj_csll_por_operacao(
            regime_key, setor, inp.valor, inp.faturamento_anual, inp.despesas_mensais, min(inp.ano, 2026),
            aliquota_iss=inp.aliquota_iss, tributos_liquidos_op=atual.total if lr else None,
        )
        total_atual = round(atual.total + ic_atual, 2)
        total_novo = round(novo.total + ic_op, 2)
        diff = total_novo - total_atual
        resultados.append({
            "regime": regime_key,
            "nome": regime_nome,
            "descricao": descricao,
            "disponivel": True,
            "motivo_indisponivel": None,
            "total_atual": total_atual,
            "percentual_atual": round(total_atual / inp.valor * 100, 2) if inp.valor > 0 else 0.0,
            "total_novo": total_novo,
            "percentual_novo": round(total_novo / inp.valor * 100, 2) if inp.valor > 0 else 0.0,
            "diferenca": round(diff, 2),
            "diferenca_percentual": round(diff / total_atual * 100, 2) if total_atual > 0 else 0.0,
            "economia_anual_estimada": round(diff * 12, 2),
            "irpj_csll_estimado": ic_op,
            "credito_aplicado": round(credito * 100, 1),
        })

    # Ordenar: disponíveis primeiro (por total_novo), depois indisponíveis
    disponiveis = [r for r in resultados if r["disponivel"]]
    indisponiveis = [r for r in resultados if not r["disponivel"]]
    disponiveis.sort(key=lambda x: x["total_novo"])

    ordenados = disponiveis + indisponiveis
    melhor = disponiveis[0] if disponiveis else None

    cron = get_cronograma(inp.ano, ov_cron or None)
    valores_projetados = cron.get("aliquotas_provisorias", False) or bool(setor.get("is_aplicavel"))

    return {
        "valor_base": inp.valor,
        "eventos_pagos_mensais": eventos,
        "cooperativa": cooperativa,
        "setor": setor["nome"],
        "uf": inp.uf.upper(),
        "ano": inp.ano,
        "comparativo": ordenados,
        "regime_mais_vantajoso": melhor["regime"] if melhor else None,
        "regime_mais_vantajoso_nome": melhor["nome"] if melhor else None,
        "obs": "Análise informativa. Consulte seu contador para decisão definitiva de regime tributário.",
        "valores_projetados": valores_projetados,
    }
