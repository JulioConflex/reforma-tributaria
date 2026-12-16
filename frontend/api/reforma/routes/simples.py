"""
Módulo Simples Nacional na LC 214/2025: DAS comum x opção pelo regime regular de IBS e CBS (Simples
Híbrido), Fator R, ponto de equilíbrio B2B e calendário de decisão.

Base legal (conferida no texto vigente da lei):
  - LC 123/2006, Art. 13, §§ 9º a 11, e Art. 23, §§ 1º-A e 2º (redação da LC 214/2025, Art. 517, e da LC 227/2026)
  - LC 214/2025: Art. 41, § 3º (opção pelo regime regular), Art. 47, § 9º (crédito do adquirente),
    Art. 348, III, c (2026: sem IBS/CBS de teste para optantes) e Anexos XVIII a XXII (tabelas e partilha
    do DAS com CBS e IBS), transcritos em dados/simples_lc123.json
  - Calculadora RTC Simples Nacional (RFB), apenas como referência conceitual:
    github.com/ReceitaFederal/calculadora-rtc-simples-nacional

Modelo:
  - DAS comum: a parcela de CBS e IBS fica dentro do DAS e o adquirente do regime regular se credita em
    montante equivalente a ela (Art. 47, § 9º, II).
  - Híbrido: sai do DAS a parcela de CBS e IBS (LC 123, Art. 13, § 9º) e o contribuinte apura CBS e IBS
    pelo regime regular, com crédito de entrada; o adquirente se credita do que foi destacado.
"""

from __future__ import annotations
from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from ..engine.regras import (
    get_setor, get_cronograma, get_aliquota_simples, get_aliquota_simples_por_anexo,
    get_simples_composicao, calcular_simples_hibrido, validar_simples,
    calcular_fator_r, FATOR_R_THRESHOLD, SUBLIMITE_SIMPLES,
)
from ..engine.calculadora import _aliq_txt   # alíquota de referência sem arredondar

router = APIRouter(prefix="/api/py", tags=["simples"])


# ─── Schemas ──────────────────────────────────────────────────────────────────

class SimplesAnaliseInput(BaseModel):
    setor_id: str
    faturamento_anual: float = Field(default=360_000.0, ge=0)
    folha_pagamento_mensal: Optional[float] = Field(default=None, ge=0)
    percentual_b2b: float = Field(default=0.5, ge=0, le=1)
    percentual_credito_entrada: float = Field(default=0.3, ge=0, le=1)
    ano: int = Field(default=2027, ge=2026, le=2033)
    cenario_reducao: Optional[str] = None   # cenário de enquadramento do setor (ver /setores)


class FatorRDetalhe(BaseModel):
    valor: float
    threshold: float
    anexo_atual: str           # "III" ou "V"
    folha_minima_iii: float    # folha mensal minima para atingir Fator R >= 28%
    muda_com_folha: bool       # se informar folha minima_iii, muda para Anexo III
    aliq_efetiva_iii: float
    aliq_efetiva_v: float
    economia_mensal_iii: float # economia mensal se mudar para Anexo III (pode ser negativa)


class SimplesOpcao(BaseModel):
    nome: str
    custo_por_operacao: float   # sobre R$1.000 de venda
    aliq_efetiva_pct: float
    componentes: list[dict]     # [{nome, aliq, valor}]
    credito_comprador_b2b: float  # credito que o comprador B2B pode abater
    custo_efetivo_comprador_b2b: float  # custo - credito (para o comprador)


class MarcoTimeline(BaseModel):
    ano: int
    mes: Optional[str]
    evento: str
    tipo: str   # "decisao" | "obrigacao" | "vigencia" | "oportunidade"
    destaque: bool


class SimplesAnaliseOutput(BaseModel):
    # Fator R
    fator_r: Optional[FatorRDetalhe]
    eh_fator_r: bool

    # DAS
    das_aliquota_pct: float
    das_mensal: float           # DAS sobre faturamento mensal
    anexo_nome: str
    aviso_fator_r: Optional[str]

    # Comparativo (base: R$1.000 de venda)
    normal: SimplesOpcao
    hibrido: SimplesOpcao
    diferenca_custo: float      # hibrido - normal (negativo = hibrido mais barato)
    break_even_b2b_pct: Optional[float]  # % B2B onde hibrido se iguala ao normal
    percentual_b2b_atual: float

    # Com o percentual B2B informado, qual vale mais?
    recomendacao_tipo: str      # "normal" | "hibrido" | "indiferente" | "dispensado"
    recomendacao: str

    # Linha do tempo
    marcos: list[MarcoTimeline]

    # Metadados
    setor_nome: str
    ano: int
    cbs_ref_pct: float
    ibs_ref_pct: float

    # Composição oficial do DAS (partilha da LC 214/2025); zeros em 2026
    faixa: int = 1
    das_cbs_pct: float = 0.0           # CBS dentro do DAS, em % da receita
    das_ibs_pct: float = 0.0           # IBS dentro do DAS, em % da receita
    das_cbs_ibs_valor: float = 0.0     # CBS + IBS dentro do DAS, em R$ por R$1.000 de venda
    fora_do_das: list[str] = []        # tributos recolhidos fora do DAS (acima do sublimite)
    avisos: list[str] = []


# ─── Engine ───────────────────────────────────────────────────────────────────

_BASE_VENDA = 1_000.0  # base de calculo para o comparativo


def _calcular_analise(inp: SimplesAnaliseInput) -> SimplesAnaliseOutput:
    setor = get_setor(inp.setor_id, None, inp.cenario_reducao)
    cron = get_cronograma(inp.ano)

    fat = max(inp.faturamento_anual, 1.0)
    fat_mensal = fat / 12.0
    anexo_id = setor.get("anexo_simples", "III")
    eh_fator_r = (anexo_id == "FATOR_R")

    permitido, motivo = validar_simples(setor, fat)
    if not permitido:
        raise ValueError(motivo)

    # ── Aliquota DAS e composição oficial ─────────────────────────────────────
    aliq_das, base_legal, aviso_fator_r = get_aliquota_simples(
        setor, fat, inp.folha_pagamento_mensal, inp.ano
    )
    comp = get_simples_composicao(setor, fat, inp.folha_pagamento_mensal, inp.ano)
    anexo_nome = comp["anexo"]

    # ── Fator R (apenas se aplicavel) ─────────────────────────────────────────
    fator_r_detalhe: Optional[FatorRDetalhe] = None
    if eh_fator_r:
        folha_12m = (inp.folha_pagamento_mensal or 0.0) * 12
        fr_val = calcular_fator_r(folha_12m, fat)
        folha_min_iii = fat * FATOR_R_THRESHOLD / 12  # folha mensal para atingir 28%
        aliq_iii, _ = get_aliquota_simples_por_anexo(fat, "III", inp.ano)
        aliq_v, _ = get_aliquota_simples_por_anexo(fat, "V", inp.ano)
        fator_r_detalhe = FatorRDetalhe(
            valor=round(fr_val * 100, 2),
            threshold=FATOR_R_THRESHOLD * 100,
            anexo_atual=anexo_nome,
            folha_minima_iii=round(folha_min_iii, 2),
            muda_com_folha=(anexo_nome == "V"),
            aliq_efetiva_iii=round(aliq_iii * 100, 4),
            aliq_efetiva_v=round(aliq_v * 100, 4),
            economia_mensal_iii=round(fat_mensal * (aliq_v - aliq_iii), 2),
        )

    cbs_ref = cron.get("cbs_percentual", 0.0)
    ibs_ref = cron.get("ibs_percentual", 0.0)
    ano_dispensado = (inp.ano == 2026)

    B = _BASE_VENDA
    h = calcular_simples_hibrido(
        B, setor, cron, inp.ano, fat, inp.folha_pagamento_mensal, inp.percentual_credito_entrada
    )
    das_val = round(h["das"], 2)
    cbs_ibs_das = round(h["cbs_ibs_no_das"], 2)
    total_normal = round(h["total_normal"], 2)
    total_hibrido = round(h["total_hibrido"], 2)
    credito_normal = round(h["credito_normal"], 2)
    credito_hibrido = round(h["credito_hibrido"], 2)

    # ── Opcao Normal (DAS comum) ──────────────────────────────────────────────
    comp_normal = [
        {"nome": f"DAS, alíquota efetiva do Anexo {anexo_nome}", "aliq_pct": round(aliq_das * 100, 4), "valor": das_val},
    ]
    if h["ibs_fora_do_das"] > 0:
        comp_normal.append({
            "nome": "IBS recolhido fora do DAS (acima do sublimite)",
            "aliq_pct": round(ibs_ref * 100, 4), "valor": round(h["ibs_fora_do_das"], 2),
        })
    normal = SimplesOpcao(
        nome="DAS Normal (regime simplificado)",
        custo_por_operacao=total_normal,
        aliq_efetiva_pct=round(total_normal / B * 100, 4),
        componentes=comp_normal,
        credito_comprador_b2b=credito_normal,
        custo_efetivo_comprador_b2b=round(B + total_normal - credito_normal, 2),
    )

    # ── Opcao Hibrido (IBS e CBS pelo regime regular) ─────────────────────────
    if ano_dispensado:
        componentes_hibrido = [
            {"nome": "DAS (dispensado de CBS/IBS em 2026)", "aliq_pct": round(aliq_das * 100, 4), "valor": das_val},
        ]
    else:
        das_h_val = round(h["das_hibrido"], 2)
        componentes_hibrido = [
            {
                "nome": "DAS sem a parcela de CBS e IBS (LC 123, Art. 13, § 9º)",
                "aliq_pct": round(das_h_val / B * 100, 4), "valor": das_h_val,
            },
        ]
        cred_txt = f" (líquido de {int(inp.percentual_credito_entrada * 100)}% de crédito)"
        fator_reducao = 1.0 - setor.get("reducao_aliquota", 0.0)
        if h["cbs_regular"] > 0:
            componentes_hibrido.append({
                "nome": f"CBS, {_aliq_txt(cbs_ref)} × {fator_reducao * 100:.0f}% de redução setorial{cred_txt}",
                "aliq_pct": round(h["cbs_regular"] / B * 100, 4), "valor": round(h["cbs_regular"], 2),
            })
        if h["ibs_regular"] > 0:
            componentes_hibrido.append({
                "nome": f"IBS, {_aliq_txt(ibs_ref)} × {fator_reducao * 100:.0f}% de redução setorial{cred_txt}",
                "aliq_pct": round(h["ibs_regular"] / B * 100, 4), "valor": round(h["ibs_regular"], 2),
            })

    hibrido = SimplesOpcao(
        nome="Simples Híbrido (IBS e CBS pelo regime regular)",
        custo_por_operacao=total_hibrido,
        aliq_efetiva_pct=round(total_hibrido / B * 100, 4),
        componentes=componentes_hibrido,
        credito_comprador_b2b=credito_hibrido,
        custo_efetivo_comprador_b2b=round(B + total_hibrido - credito_hibrido, 2),
    )

    # ── Ponto de equilibrio B2B ───────────────────────────────────────────────
    # O Hibrido vale quando o custo adicional (hibrido - normal) e menor que o beneficio
    # competitivo gerado pelo credito adicional que o comprador B2B passa a ter:
    #   beneficio = percentual_b2b x (credito_hibrido - credito_normal)
    diferenca = round(total_hibrido - total_normal, 2)
    ganho_credito = round(credito_hibrido - credito_normal, 2)
    break_even: Optional[float] = None
    if ganho_credito > 0 and diferenca > 0 and not ano_dispensado:
        break_even = round(diferenca / ganho_credito * 100, 1)  # em percentual

    # ── Recomendacao ──────────────────────────────────────────────────────────
    b2b_pct = inp.percentual_b2b * 100
    if ano_dispensado:
        rec_tipo = "dispensado"
        rec_text = (
            "Em 2026 o Simples Nacional não recolhe CBS nem IBS (LC 214/2025, Art. 348, III, c). "
            "Não há diferença entre o DAS comum e o Híbrido neste ano. Use 2026 para planejar: calcule o "
            "Fator R, mapeie sua base de clientes B2B e lembre que a opção pelo regime regular é feita por "
            "semestre, em setembro (para o semestre iniciado em janeiro) e em março (para o iniciado em julho)."
        )
    elif diferenca <= 0:
        rec_tipo = "hibrido"
        rec_text = (
            "O custo total do Híbrido é menor ou igual ao do DAS comum e seus clientes B2B "
            "ainda recuperam mais crédito de CBS/IBS."
        )
    elif break_even is None:
        rec_tipo = "normal"
        rec_text = (
            "O Híbrido custa mais e não aumenta o crédito dos seus clientes neste cenário. "
            "O DAS comum é mais vantajoso."
        )
    elif b2b_pct >= break_even:
        rec_tipo = "hibrido"
        rec_text = (
            f"Com {b2b_pct:.0f}% de clientes B2B, o regime Híbrido é vantajoso. "
            f"O custo adicional de R$ {diferenca:.2f} por R$1.000 de venda é compensado pelo "
            f"crédito extra de R$ {ganho_credito:.2f} que seus clientes B2B passam a recuperar "
            f"(R$ {credito_hibrido:.2f} no Híbrido contra R$ {credito_normal:.2f} no DAS comum), "
            f"tornando você mais competitivo frente a concorrentes do regime regular. "
            f"O ponto de equilíbrio é {break_even:.0f}% de clientes B2B, e você está acima."
        )
    elif break_even > 100:
        rec_tipo = "normal"
        rec_text = (
            f"O custo adicional do Híbrido (R$ {diferenca:.2f} por R$1.000 de venda) supera o crédito extra "
            f"que seus clientes B2B ganhariam (R$ {ganho_credito:.2f}), mesmo com 100% de clientes empresa. "
            "O DAS comum é mais vantajoso."
        )
    else:
        rec_tipo = "normal"
        rec_text = (
            f"Com {b2b_pct:.0f}% de clientes B2B, o DAS comum é mais vantajoso. "
            f"O custo adicional do Híbrido seria R$ {diferenca:.2f} por R$1.000 de venda, "
            f"maior que o benefício competitivo atual. "
            f"O ponto de equilíbrio é {break_even:.0f}% de clientes B2B, você precisaria passar "
            f"desse percentual para o Híbrido compensar."
        )

    # ── Avisos ────────────────────────────────────────────────────────────────
    avisos: list[str] = []
    if comp["acima_do_sublimite"] and not ano_dispensado:
        avisos.append(
            f"Receita acima de R$ {SUBLIMITE_SIMPLES:,.0f}: ICMS, ISS e IBS são recolhidos fora do DAS "
            "(LC 123, Art. 13-A). Os valores abaixo incluem o IBS pelo regime regular, mas não somam ICMS e ISS."
        )
    if comp["teto_iss_aplicado"]:
        avisos.append(
            "Teto de ISS aplicado: nesta faixa o ISS fica limitado a 5% da receita em 2027 e 2028, e cai a "
            "4,5%, 4%, 3,5% e 3% de 2029 a 2032, com o excedente repartido entre os demais tributos "
            "(LC 123, Art. 18, § 1º-B, e notas dos Anexos III e IV)."
        )
    if anexo_id == "II" and anexo_nome == "I":
        avisos.append(
            "A partir de 2027 a indústria optante usa o Anexo I; só a venda de mercadorias com IPI mantido "
            "(ZFM) segue no Anexo II (LC 123, Art. 18, §§ 4º e 5º)."
        )
    if anexo_nome == "IV":
        avisos.append("Anexo IV: o CPP não está no DAS e é recolhido à parte, 20% sobre a folha.")

    # ── Calendario de decisoes (LC 123, Art. 13, §§ 9º a 11) ───────────────────
    marcos = [
        MarcoTimeline(
            ano=2026, mes=None,
            evento="Optantes do Simples não recolhem CBS nem IBS de teste (LC 214/2025, Art. 348, III, c). Use o ano para calcular o Fator R e mapear clientes B2B.",
            tipo="oportunidade", destaque=True,
        ),
        MarcoTimeline(
            ano=2026, mes="set",
            evento="Janela de opção pelo regime regular de IBS e CBS para o semestre que começa em janeiro de 2027 (irretratável no semestre).",
            tipo="decisao", destaque=True,
        ),
        MarcoTimeline(
            ano=2027, mes="jan",
            evento="A CBS substitui PIS e Cofins no DAS e entram as novas tabelas e partilhas (Anexos XVIII a XXII). A indústria passa ao Anexo I.",
            tipo="vigencia", destaque=True,
        ),
        MarcoTimeline(
            ano=2027, mes="mar",
            evento="Janela de opção pelo regime regular para o semestre iniciado em julho de 2027. O mesmo vale em setembro e março de cada ano.",
            tipo="decisao", destaque=False,
        ),
        MarcoTimeline(
            ano=2028, mes=None,
            evento="Último ano com IBS de teste (0,05% estadual e 0,05% municipal, Art. 344). Parcela de IBS no DAS ainda pequena.",
            tipo="vigencia", destaque=False,
        ),
        MarcoTimeline(
            ano=2029, mes=None,
            evento="O IBS começa a substituir ICMS e ISS no DAS: de 2029 a 2032 a partilha troca 10% da parcela de ICMS/ISS por IBS a cada ano e o teto de ISS cai.",
            tipo="vigencia", destaque=True,
        ),
        MarcoTimeline(
            ano=2033, mes=None,
            evento="ICMS e ISS deixam de existir (Art. 543). O DAS passa a ter apenas CBS e IBS como tributos sobre o consumo.",
            tipo="vigencia", destaque=False,
        ),
    ]

    return SimplesAnaliseOutput(
        fator_r=fator_r_detalhe,
        eh_fator_r=eh_fator_r,
        das_aliquota_pct=round(aliq_das * 100, 4),
        das_mensal=round(fat_mensal * aliq_das, 2),
        anexo_nome=anexo_nome,
        aviso_fator_r=aviso_fator_r,
        normal=normal,
        hibrido=hibrido,
        diferenca_custo=diferenca,
        break_even_b2b_pct=break_even,
        percentual_b2b_atual=round(b2b_pct, 1),
        recomendacao_tipo=rec_tipo,
        recomendacao=rec_text,
        marcos=marcos,
        setor_nome=setor.get("nome", inp.setor_id),
        ano=inp.ano,
        cbs_ref_pct=round(cbs_ref * 100, 6),
        ibs_ref_pct=round(ibs_ref * 100, 6),
        faixa=comp["faixa"],
        das_cbs_pct=round(comp["cbs"] * 100, 4),
        das_ibs_pct=round(comp["ibs"] * 100, 4),
        das_cbs_ibs_valor=cbs_ibs_das,
        fora_do_das=comp["fora_do_das"],
        avisos=avisos,
    )


# ─── Endpoints ────────────────────────────────────────────────────────────────

@router.post("/simples/analise", response_model=SimplesAnaliseOutput)
def analise_simples(inp: SimplesAnaliseInput):
    try:
        return _calcular_analise(inp)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
