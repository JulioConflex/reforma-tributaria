from .regras import (
    get_setor, get_cronograma, get_icms_uf,
    get_aliquota_simples, get_aliquota_simples_por_anexo,
    get_iss_padrao,
    get_mei_das_mensal, get_mei_aliquota_efetiva,
    validar_mei,
    FATOR_R_THRESHOLD,
)
from ..models.schemas import (
    DetalheTributo, ResultadoSistema,
    SimulacaoInput, SimulacaoOutput,
    SimulacaoComProjecaoOutput, ProjecaoAnual,
    MarkupInput, MarkupOutput, RecomendacaoItem,
    FatorRInfo, CenarioFatorR,
    IrpjCsllInfo, MemoriaCalculo, PassoMemoria,
    SimplesNacionalComparativo,
)


def _br(x: float) -> str:
    """Formata número no padrão brasileiro: 1.234,56."""
    s = f"{x:,.2f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def _detalhe(
    nome: str, aliquota: float, valor: float, base_legal: str,
    formula: str | None = None, informativo: bool = False, separador: bool = False,
) -> DetalheTributo:
    return DetalheTributo(
        nome=nome,
        aliquota_aplicada=round(aliquota * 100, 4),
        valor=round(valor, 2),
        base_legal=base_legal,
        formula=formula,
        informativo=informativo,
        separador=separador,
    )


def _get_pis_cofins(setor: dict, regime: str, pis_cofins_regime: str | None = None) -> tuple[float, str, float, str]:
    """
    Retorna (pis_rate, pis_base_legal, cofins_rate, cofins_base_legal).

    Prioridade: pis_aliquota_especial no setor > pis_cofins_regime do usuário > regime fiscal.
    Entidades financeiras no Lucro Real devem passar pis_cofins_regime='cumulativo'
    (Lei 9.718/98, Art. 14, excluídas do regime não-cumulativo).
    """
    if "pis_aliquota_especial" in setor:
        return (
            setor["pis_aliquota_especial"],
            "Lei 9.715/1998, regime cumulativo obrigatório",
            setor["cofins_aliquota_especial"],
            "Lei 9.718/1998, COFINS 4% específica para operadoras ANS",
        )
    efetivo = pis_cofins_regime if pis_cofins_regime in ("cumulativo", "nao_cumulativo") else None
    if efetivo is None:
        efetivo = "cumulativo" if regime == "lucro_presumido" else "nao_cumulativo"
    if efetivo == "cumulativo":
        return 0.0065, "Lei 9.715/1998", 0.030, "Lei 9.718/1998"
    return 0.0165, "Lei 10.637/2002", 0.076, "Lei 10.833/2003"


def calcular_sistema_atual(
    valor: float,
    regime: str,
    setor: dict,
    uf: str,
    faturamento_anual: float | None,
    folha_pagamento_mensal: float | None = None,
    percentual_credito: float = 0.0,
    aliquota_iss: float | None = None,
    pis_cofins_regime: str | None = None,
    _icms_uf: float | None = None,
) -> ResultadoSistema:
    detalhes: list[DetalheTributo] = []
    total = 0.0
    tipo = setor["tipo"]
    icms_uf = _icms_uf if _icms_uf is not None else get_icms_uf(uf)
    _icms_setor = setor.get("icms_padrao")
    if _icms_setor is not None and _icms_setor < 0.17:
        icms_uf = min(icms_uf, _icms_setor)

    if regime == "mei":
        # MEI paga DAS fixo mensal (não é percentual da receita)
        das_mensal = get_mei_das_mensal(setor)
        aliq_efetiva = get_mei_aliquota_efetiva(setor, faturamento_anual)
        # Para a simulação de uma operação específica, projetamos o DAS sobre a alíquota efetiva
        v = valor * aliq_efetiva
        das_anual = das_mensal * 12
        fat_ref = faturamento_anual or (das_mensal * 12 / aliq_efetiva)
        detalhes.append(_detalhe(
            f"DAS-MEI (fixo R$ {das_mensal:.2f}/mês, alíq. efetiva {aliq_efetiva*100:.2f}% s/ fat. anual)",
            aliq_efetiva, v,
            f"LC 123/2006, Art. 18-A, DAS anual R$ {das_anual:.2f} / fatur. R$ {fat_ref:,.0f}",
            formula=f"DAS-MEI fixo de R$ {_br(das_mensal)}/mês → alíq. efetiva {aliq_efetiva*100:.2f}% × R$ {_br(valor)} = R$ {_br(v)}",
        ))
        total = v

    elif regime == "simples_nacional":
        aliq, base_legal, aviso = get_aliquota_simples(setor, faturamento_anual, folha_pagamento_mensal)
        v = valor * aliq
        nome_das = "DAS (Simples Nacional)"
        if aviso and "Anexo IV" in aviso:
            nome_das = "DAS, Anexo IV (Construção/Limpeza/Vigilância)"
        detalhes.append(_detalhe(
            nome_das, aliq, v, base_legal,
            formula=f"R$ {_br(valor)} × {aliq*100:.2f}% (alíquota efetiva do Simples) = R$ {_br(v)}",
        ))
        total = v

    elif regime == "lucro_presumido":
        pis_r, pis_bl, cof_r, cof_bl = _get_pis_cofins(setor, "lucro_presumido", pis_cofins_regime)
        pis    = valor * pis_r
        cofins = valor * cof_r
        detalhes.append(_detalhe(
            "PIS", pis_r, pis, pis_bl,
            formula=f"R$ {_br(valor)} × {pis_r*100:.2f}% = R$ {_br(pis)} (cumulativo, sem crédito)",
        ))
        detalhes.append(_detalhe(
            "COFINS", cof_r, cofins, cof_bl,
            formula=f"R$ {_br(valor)} × {cof_r*100:.2f}% = R$ {_br(cofins)} (cumulativo, sem crédito)",
        ))
        if tipo == "produto":
            icms = valor * icms_uf
            detalhes.append(_detalhe(
                f"ICMS ({uf})", icms_uf, icms, "RICMS estadual (por dentro)",
                formula=f"R$ {_br(valor)} × {icms_uf*100:.1f}% (ICMS {uf}) = R$ {_br(icms)}",
            ))
        else:
            iss_rate = aliquota_iss if aliquota_iss is not None else get_iss_padrao(setor)
            iss = valor * iss_rate
            detalhes.append(_detalhe(
                "ISS", iss_rate, iss, "LC 116/2003",
                formula=f"R$ {_br(valor)} × {iss_rate*100:.1f}% (ISS) = R$ {_br(iss)}",
            ))
        total = sum(d.valor for d in detalhes)

    elif regime == "lucro_real":
        pis_r, pis_bl, cof_r, cof_bl = _get_pis_cofins(setor, "lucro_real", pis_cofins_regime)
        _cumulativo_esp = "pis_aliquota_especial" in setor
        _cumulativo = _cumulativo_esp or (pis_cofins_regime == "cumulativo")
        cred = 0.0 if _cumulativo else percentual_credito
        pis    = valor * pis_r * (1 - cred)
        cofins = valor * cof_r * (1 - cred)
        if _cumulativo_esp:
            nome_pis, nome_cofins = "PIS", "COFINS"
        elif _cumulativo:
            nome_pis, nome_cofins = "PIS (cumulativo)", "COFINS (cumulativo)"
        else:
            nome_pis, nome_cofins = "PIS (não-cumulativo)", "COFINS (não-cumulativo)"
        cred_txt = "" if _cumulativo else f" × (1 − {cred*100:.0f}% créd.)"
        detalhes.append(_detalhe(
            nome_pis, pis_r, pis, pis_bl,
            formula=f"R$ {_br(valor)} × {pis_r*100:.2f}%{cred_txt} = R$ {_br(pis)}",
        ))
        detalhes.append(_detalhe(
            nome_cofins, cof_r, cofins, cof_bl,
            formula=f"R$ {_br(valor)} × {cof_r*100:.2f}%{cred_txt} = R$ {_br(cofins)}",
        ))
        if tipo == "produto":
            icms = valor * icms_uf
            detalhes.append(_detalhe(
                f"ICMS ({uf})", icms_uf, icms, "RICMS estadual",
                formula=f"R$ {_br(valor)} × {icms_uf*100:.1f}% (ICMS {uf}) = R$ {_br(icms)}",
            ))
        else:
            iss_rate = aliquota_iss if aliquota_iss is not None else get_iss_padrao(setor)
            iss = valor * iss_rate
            detalhes.append(_detalhe(
                "ISS", iss_rate, iss, "LC 116/2003",
                formula=f"R$ {_br(valor)} × {iss_rate*100:.1f}% (ISS) = R$ {_br(iss)}",
            ))
        total = sum(d.valor for d in detalhes)

    return ResultadoSistema(
        total=round(total, 2),
        percentual_sobre_valor=round(total / valor * 100, 2) if valor > 0 else 0.0,
        detalhes=detalhes,
    )


def calcular_sistema_novo(
    valor: float,
    regime: str,
    setor: dict,
    uf: str,
    ano: int,
    percentual_credito: float,
    faturamento_anual: float | None,
    folha_pagamento_mensal: float | None = None,
    aliquota_iss: float | None = None,
    pis_cofins_regime: str | None = None,
    _cron: dict | None = None,
    _icms_uf: float | None = None,
) -> ResultadoSistema:
    detalhes: list[DetalheTributo] = []
    cron = _cron if _cron is not None else get_cronograma(ano)
    tipo = setor["tipo"]
    icms_uf = _icms_uf if _icms_uf is not None else get_icms_uf(uf)
    _icms_setor = setor.get("icms_padrao")
    if _icms_setor is not None and _icms_setor < 0.17:
        icms_uf = min(icms_uf, _icms_setor)

    fator_reducao = 1.0 - setor["reducao_aliquota"]

    # Regime cumulativo específico (ex.: bares e restaurantes, LC 214/2025, Art. 276):
    # é vedada a apropriação de créditos sobre insumos, então o crédito é zerado.
    if setor.get("credito_vedado"):
        percentual_credito = 0.0

    # ── Simples / MEI: diferente ──────────────────────────────────────────────
    if regime in ("simples_nacional", "mei"):
        if ano == 2026:
            if regime == "simples_nacional":
                aliq, base_legal, _ = get_aliquota_simples(setor, faturamento_anual, folha_pagamento_mensal)
            else:
                aliq = get_mei_aliquota_efetiva(setor, faturamento_anual)
                base_legal = "LC 123/2006, Art. 18-A, DAS fixo MEI"
            v = valor * aliq
            detalhes.append(_detalhe(
                "DAS (sem IBS/CBS em 2026)",
                aliq, v,
                f"LC 214/2025, Art. 350, dispensado fase-teste | {base_legal}",
                formula=f"R$ {_br(valor)} × {aliq*100:.2f}% (DAS) = R$ {_br(v)}, IBS/CBS dispensados em 2026",
            ))
            return ResultadoSistema(
                total=round(v, 2),
                percentual_sobre_valor=round(v / valor * 100, 2) if valor > 0 else 0.0,
                detalhes=detalhes,
            )
        else:
            # A partir de 2027: estimativa do regime híbrido
            if regime == "simples_nacional":
                aliq_base, base_legal, _ = get_aliquota_simples(setor, faturamento_anual, folha_pagamento_mensal)
            else:
                aliq_base = get_mei_aliquota_efetiva(setor, faturamento_anual)
                base_legal = "LC 123/2006, Art. 18-A, DAS fixo MEI"
            v = valor * aliq_base
            detalhes.append(_detalhe(
                "DAS (aliquota base, CBS/IBS incorporados pelo CGSN, coeficiente pendente)",
                aliq_base, v,
                f"LC 214/2025, Arts. 350-351; CGSN Res. 190/2026, coeficiente de reducao ainda nao publicado | {base_legal}",
                formula=f"R$ {_br(valor)} × {aliq_base*100:.2f}% (DAS base) = R$ {_br(v)}, CBS incluida no DAS a partir de 2027 com reducao proporcional definida pelo CGSN",
            ))
            return ResultadoSistema(
                total=round(v, 2),
                percentual_sobre_valor=round(v / valor * 100, 2) if valor > 0 else 0.0,
                detalhes=detalhes,
            )

    # ── Lucro Presumido / Lucro Real ──────────────────────────────────────────
    total = 0.0

    red_txt = f" × (1 − {setor['reducao_aliquota']*100:.0f}% red. setorial)" if setor.get("reducao_aliquota") else ""
    cred_txt = f" × (1 − {percentual_credito*100:.0f}% créd.)"

    # 1) Tributos do sistema ATUAL que ainda coexistem neste ano. Eles SAEM da base
    #    do IBS/CBS, cálculo "por fora" (IBS/CBS não incidem sobre outros tributos).
    pis = cofins = icms_valor = iss_valor = 0.0
    det_antigos: list[DetalheTributo] = []

    if cron["pis_cofins_ativo"]:
        pis_r, _, cof_r, _ = _get_pis_cofins(setor, regime, pis_cofins_regime)
        # LP é cumulativo: sem crédito. LR não-cumulativo: aplica percentual_credito.
        _pis_cum = ("pis_aliquota_especial" in setor) or (regime == "lucro_presumido") or (pis_cofins_regime == "cumulativo")
        _pis_cred = 0.0 if _pis_cum else percentual_credito
        pis    = valor * pis_r * (1 - _pis_cred)
        cofins = valor * cof_r * (1 - _pis_cred)
        _cred_txt_pis = "" if _pis_cum else f" × (1 − {_pis_cred*100:.0f}% créd.)"
        det_antigos.append(_detalhe("PIS (em coexistência 2026)",    pis_r, pis,    "Vigente até extinção em 2027",
            formula=f"R$ {_br(valor)} × {pis_r*100:.2f}%{_cred_txt_pis} = R$ {_br(pis)}"))
        det_antigos.append(_detalhe("COFINS (em coexistência 2026)", cof_r, cofins, "Vigente até extinção em 2027",
            formula=f"R$ {_br(valor)} × {cof_r*100:.2f}%{_cred_txt_pis} = R$ {_br(cofins)}"))

    if cron["icms_fator"] > 0 and tipo == "produto":
        icms_efetivo = icms_uf * cron["icms_fator"]
        icms_valor = valor * icms_efetivo
        det_antigos.append(_detalhe(
            f"ICMS ({uf}), {int(cron['icms_fator']*100)}% vigente",
            icms_efetivo, icms_valor,
            f"RICMS {uf}, redução conforme cronograma LC 214/2025",
            formula=f"R$ {_br(valor)} × {icms_uf*100:.1f}% (ICMS {uf}) × {int(cron['icms_fator']*100)}% (transição) = R$ {_br(icms_valor)}",
        ))

    if cron["iss_fator"] > 0 and tipo == "servico":
        iss_rate = aliquota_iss if aliquota_iss is not None else get_iss_padrao(setor)
        iss_efetivo = iss_rate * cron["iss_fator"]
        iss_valor = valor * iss_efetivo
        det_antigos.append(_detalhe(
            f"ISS, {int(cron['iss_fator']*100)}% vigente",
            iss_efetivo, iss_valor,
            "LC 116/2003, redução conforme cronograma LC 214/2025",
            formula=f"R$ {_br(valor)} × {iss_rate*100:.1f}% (ISS) × {int(cron['iss_fator']*100)}% (transição) = R$ {_br(iss_valor)}",
        ))

    # 2) Base "por fora" do IBS/CBS = valor da operação − tributos que saem da base.
    base_consumo = max(0.0, valor - (pis + cofins + icms_valor + iss_valor))
    base_fmt = _br(base_consumo)
    # Em 2026, CBS/IBS de teste são simbólicos (compensados com PIS/COFINS) → informativos, fora do total.
    simbolico = (ano == 2026)
    nota_simb = ", simbólico em 2026 (compensado), não somado à carga" if simbolico else ""

    # Ordem lógica: deduções da base primeiro, para que o cliente veja como a base foi formada
    # antes de ver os tributos que incidem sobre ela.
    detalhes.extend(det_antigos)
    if det_antigos:
        partes = " − ".join(f"R$ {_br(d.valor)}" for d in det_antigos)
        detalhes.append(_detalhe(
            "Base de cálculo CBS/IBS",
            0.0,
            base_consumo,
            "LC 214/2025, Art. 9.º, base por fora = valor da operação menos tributos que saem da base",
            formula=f"R$ {_br(valor)} (operação) − {partes} = R$ {base_fmt}",
            informativo=True,
            separador=True,
        ))

    # 3) Imposto Seletivo, calculado ANTES do CBS/IBS porque IS compõe a base deles.
    # Código oficial RFB (calculadora-rtc-regime-regular): vIS calculado entra na base de CBS/IBS.
    # MP 1.399/2026, vigência 02/02/2027. LC 214/2025, Art. 409.
    is_valor = 0.0
    if setor.get("is_aplicavel") and cron["cbs_percentual"] >= 0.08:
        is_rate = setor.get("is_estimado", 0.0)
        is_valor = round(base_consumo * is_rate, 2)
        aviso_is = " (estimativa)" if setor.get("aviso_estimativa") else ""
        detalhes.append(_detalhe(
            f"IS, Imposto Seletivo ({is_rate*100:.1f}%{aviso_is}, MP 1.399/2026)",
            is_rate, is_valor,
            "LC 214/2025, Art. 409, MP 1.399/2026, vigência 02/02/2027",
            formula=f"R$ {base_fmt} (base) × {is_rate*100:.1f}% (IS) = R$ {_br(is_valor)}",
        ))

    # IS compõe a base de CBS/IBS (Art. 11 LC 214/2025 / código oficial RFB GitHub)
    base_cbs_ibs = base_consumo + is_valor
    base_cbs_ibs_fmt = _br(base_cbs_ibs)
    nota_is = " incl. IS" if is_valor > 0 else ""

    # 4) CBS e IBS, calculados sobre a base "por fora" que inclui IS quando aplicável.
    if cron["cbs_percentual"] > 0:
        cbs_bruto = cron["cbs_percentual"] * fator_reducao
        cbs_efetivo = cbs_bruto * (1 - percentual_credito)
        cbs_valor = base_cbs_ibs * cbs_efetivo
        nome_cbs = ("CBS (simbólica em 2026, compensada)" if simbolico
                    else f"CBS (alíquota-ref. {cbs_bruto*100:.1f}%, crédito {percentual_credito*100:.0f}%)")
        detalhes.append(_detalhe(
            nome_cbs, cbs_efetivo, cbs_valor,
            "LC 214/2025, Art. 9º, CBS (cálculo por fora)",
            formula=f"R$ {base_cbs_ibs_fmt} (base por fora{nota_is}) × {cron['cbs_percentual']*100:.1f}% (CBS ref.){red_txt}{cred_txt} = R$ {_br(cbs_valor)}{nota_simb}",
            informativo=simbolico,
        ))

    if cron["ibs_percentual"] > 0:
        ibs_bruto = cron["ibs_percentual"] * fator_reducao
        ibs_efetivo = ibs_bruto * (1 - percentual_credito)
        ibs_valor = base_cbs_ibs * ibs_efetivo
        ibs_fator = cron.get("ibs_fator", 0.0)
        if simbolico:
            nome_ibs = "IBS (simbólico em 2026, compensado)"
            formula_ibs = f"R$ {base_cbs_ibs_fmt} (base por fora) × {cron['ibs_percentual']*100:.1f}% (IBS ref.){red_txt}{cred_txt} = R$ {_br(ibs_valor)}{nota_simb}"
        elif ibs_fator > 0 and ibs_fator < 1:
            ibs_ref_full = cron["ibs_percentual"] / ibs_fator
            nome_ibs = f"IBS, {int(ibs_fator*100)}% em vigência (ref. plena {ibs_ref_full*100:.1f}%)"
            formula_ibs = (
                f"R$ {base_cbs_ibs_fmt} (base por fora{nota_is}) × {ibs_ref_full*100:.1f}% (IBS ref. plena){red_txt}"
                f" × {int(ibs_fator*100)}% (fase-in 2029-2032){cred_txt} = R$ {_br(ibs_valor)}"
            )
        else:
            nome_ibs = f"IBS (alíquota-ref. {ibs_bruto*100:.1f}%, crédito {percentual_credito*100:.0f}%)"
            formula_ibs = f"R$ {base_cbs_ibs_fmt} (base por fora{nota_is}) × {cron['ibs_percentual']*100:.1f}% (IBS ref.){red_txt}{cred_txt} = R$ {_br(ibs_valor)}"
        detalhes.append(_detalhe(
            nome_ibs, ibs_efetivo, ibs_valor,
            "LC 214/2025, Art. 156-A CF, IBS (cálculo por fora)",
            formula=formula_ibs,
            informativo=simbolico,
        ))

    total = sum(d.valor for d in detalhes if not d.informativo)
    return ResultadoSistema(
        total=round(total, 2),
        percentual_sobre_valor=round(total / valor * 100, 2) if valor > 0 else 0.0,
        detalhes=detalhes,
    )


def _calcular_fator_r_info(
    valor: float,
    setor: dict,
    uf: str,
    ano: int,
    percentual_credito: float,
    faturamento_anual: float | None,
    folha_pagamento_mensal: float | None,
) -> FatorRInfo | None:
    """
    Gera o bloco FatorRInfo quando o setor usa FATOR_R no Simples Nacional.
    Mostra ambos os cenários (Anexo III e Anexo V) lado a lado.
    """
    if setor.get("anexo_simples") != "FATOR_R":
        return None

    fat = faturamento_anual or 360_000.0
    folha_min_mensal = round(fat * FATOR_R_THRESHOLD / 12, 2)

    # Calcula ambos os cenários
    aliq_iii, desc_iii = get_aliquota_simples_por_anexo(fat, "III")
    aliq_v, desc_v = get_aliquota_simples_por_anexo(fat, "V")

    total_iii = round(valor * aliq_iii, 2)
    total_v = round(valor * aliq_v, 2)

    cenario_iii = CenarioFatorR(
        anexo="III",
        aliquota_efetiva=round(aliq_iii * 100, 2),
        total=total_iii,
        percentual_sobre_valor=round(aliq_iii * 100, 2),
    )
    cenario_v = CenarioFatorR(
        anexo="V",
        aliquota_efetiva=round(aliq_v * 100, 2),
        total=total_v,
        percentual_sobre_valor=round(aliq_v * 100, 2),
    )

    if folha_pagamento_mensal is not None:
        folha_12m = folha_pagamento_mensal * 12
        fr = round(folha_12m / fat, 4) if fat > 0 else 0.0
        if fr >= FATOR_R_THRESHOLD:
            anexo_usado = "III"
            mensagem = (
                f"Fator R calculado: {fr*100:.1f}% (folha R$ {folha_pagamento_mensal:,.0f}/mês × 12 "
                f"÷ faturamento R$ {fat:,.0f}). Fator R ≥ 28% → Anexo III aplicável "
                f"(alíquota efetiva {aliq_iii*100:.2f}%)."
            )
        else:
            anexo_usado = "V"
            mensagem = (
                f"Fator R calculado: {fr*100:.1f}% (folha R$ {folha_pagamento_mensal:,.0f}/mês × 12 "
                f"÷ faturamento R$ {fat:,.0f}). Fator R < 28% → Anexo V aplicável "
                f"(alíquota efetiva {aliq_v*100:.2f}%). "
                f"Para atingir Fator R ≥ 28%, a folha mensal precisaria ser ≥ R$ {folha_min_mensal:,.0f}."
            )
        return FatorRInfo(
            aplicavel=True,
            fator_r_calculado=fr,
            anexo_usado=anexo_usado,
            cenario_iii=cenario_iii,
            cenario_v=cenario_v,
            folha_minima_para_iii=folha_min_mensal,
            mensagem=mensagem,
        )
    else:
        mensagem = (
            f"Sua atividade é sujeita ao Fator R (LC 123/2006, Art. 18, § 5º-J). "
            f"Informe a folha de pagamento mensal para determinar o Anexo correto. "
            f"Enquanto isso, exibimos ambos os cenários: "
            f"Cenário A, Fator R ≥ 28% (Anexo III, {aliq_iii*100:.2f}%); "
            f"Cenário B, Fator R < 28% (Anexo V, {aliq_v*100:.2f}%). "
            f"A diferença é de R$ {abs(total_v - total_iii):,.2f} por operação. "
            f"Folha mensal mínima para Fator R ≥ 28%: R$ {folha_min_mensal:,.0f}."
        )
        return FatorRInfo(
            aplicavel=True,
            fator_r_calculado=None,
            anexo_usado="V (conservador, folha não informada)",
            cenario_iii=cenario_iii,
            cenario_v=cenario_v,
            folha_minima_para_iii=folha_min_mensal,
            mensagem=mensagem,
        )


_REGIME_LABELS = {
    "simples_nacional": "Simples Nacional",
    "lucro_presumido": "Lucro Presumido",
    "lucro_real": "Lucro Real",
    "mei": "MEI",
}


def gerar_narrativa(
    setor_nome: str,
    regime: str,
    valor: float,
    economia_ou_acrescimo: float,
    economia_percentual: float,
    reducao_setor: float,
    ano: int,
) -> str:
    label = _REGIME_LABELS.get(regime, regime)
    val_abs = abs(economia_ou_acrescimo)
    pct_abs = abs(economia_percentual)

    if ano == 2026:
        return (
            f"Em 2026, sua empresa ainda está na fase de testes da reforma tributária. "
            f"Os novos impostos (CBS e IBS) ainda não vigoram em alíquota plena. "
            f"Aproveite este período para se preparar para as mudanças que começam em 2027."
        )

    if reducao_setor >= 100 and regime not in ("simples_nacional", "mei"):
        return (
            f"Ótima notícia! O setor '{setor_nome}' tem alíquota zero no novo sistema "
            f"(LC 214/2025). Sua empresa não pagará IBS nem CBS, economia de 100% "
            f"nesses novos tributos."
        )

    if economia_ou_acrescimo < -0.01:
        beneficio = (
            f" O desconto especial de {reducao_setor:.0f}% do seu setor contribui para esse resultado."
            if reducao_setor > 0 else ""
        )
        if pct_abs >= 5:
            return (
                f"Boas notícias! Com a reforma tributária, sua empresa '{setor_nome}' ({label}) "
                f"vai pagar R$ {val_abs:,.2f} a menos por cada R$ {valor:,.0f} em operações, "
                f"uma economia de {pct_abs:.1f}%.{beneficio}"
            )
        return (
            f"Para sua empresa '{setor_nome}' ({label}), a reforma traz uma pequena economia "
            f"de R$ {val_abs:,.2f} por operação ({pct_abs:.1f}%). Impacto modesto, mas positivo."
        )

    if economia_ou_acrescimo > 0.01:
        if pct_abs >= 5:
            return (
                f"Atenção: para sua empresa '{setor_nome}' ({label}), a reforma tributária "
                f"vai aumentar a carga de impostos em R$ {val_abs:,.2f} por cada R$ {valor:,.0f} "
                f"vendidos ({pct_abs:.1f}% de acréscimo). "
                f"É importante revisar sua precificação e planejar o impacto no fluxo de caixa."
            )
        return (
            f"Para sua empresa '{setor_nome}' ({label}), a reforma representa um aumento de "
            f"R$ {val_abs:,.2f} por operação ({pct_abs:.1f}%). "
            f"O impacto é pequeno, mas vale monitorar conforme a transição avança até 2033."
        )

    return (
        f"Para sua empresa '{setor_nome}' ({label}), a reforma tributária terá impacto "
        f"praticamente neutro, diferença inferior a R$ 0,01 por operação. "
        f"Monitore as mudanças no cronograma até 2033."
    )


def gerar_recomendacoes(
    regime: str,
    setor: dict,
    economia_ou_acrescimo: float,
    economia_percentual: float,
    ano: int,
    mei_incompativel: bool = False,
    fator_r_info: "FatorRInfo | None" = None,
) -> list[RecomendacaoItem]:
    recs: list[RecomendacaoItem] = []
    reducao = setor.get("reducao_aliquota", 0) * 100
    eh_simples = regime in ("simples_nacional", "mei")

    # Alerta MEI incompatível
    if mei_incompativel and regime == "mei":
        recs.append(RecomendacaoItem(
            titulo="⛔ MEI não permitido para esta atividade",
            texto=(
                "Esta atividade não pode optar pelo MEI. Considere Simples Nacional "
                "ou outro regime adequado. Consulte seu contador."
            ),
            icone="🔴",
            prioridade="alta",
        ))

    # Alerta Fator R sem folha informada
    if fator_r_info and fator_r_info.aplicavel and fator_r_info.fator_r_calculado is None:
        recs.append(RecomendacaoItem(
            titulo="Informe a folha de pagamento para cálculo exato",
            texto=(
                "Sua atividade usa o Fator R para definir o Anexo do Simples Nacional. "
                f"Se a folha mensal for ≥ R$ {fator_r_info.folha_minima_para_iii:,.0f}, "
                f"o Anexo III se aplica ({fator_r_info.cenario_iii.aliquota_efetiva:.2f}%). "
                f"Caso contrário, Anexo V ({fator_r_info.cenario_v.aliquota_efetiva:.2f}%). "
                "A diferença pode ser significativa, calcule com precisão."
            ),
            icone="🟡",
            prioridade="alta",
        ))

    if reducao >= 100 and not eh_simples:
        recs.append(RecomendacaoItem(
            titulo="Alíquota zero: máximo benefício",
            texto=(
                "Seu setor tem alíquota zero na LC 214/2025 e não pagará IBS nem CBS. "
                "Comunique isso aos seus clientes como diferencial competitivo e revise "
                "seus preços para refletir a economia."
            ),
            icone="🟢",
            prioridade="alta",
        ))
    elif reducao >= 60 and not eh_simples:
        recs.append(RecomendacaoItem(
            titulo=f"Redução especial de {reducao:.0f}% no seu setor",
            texto=(
                f"Seu setor tem desconto de {reducao:.0f}% nas alíquotas do IBS e CBS. "
                f"Em vez de pagar ~28%, você paga ~{28.0*(1-reducao/100):.1f}%. "
                f"Use isso a seu favor na formação de preços."
            ),
            icone="🟢",
            prioridade="alta",
        ))
    elif reducao >= 30 and not eh_simples:
        recs.append(RecomendacaoItem(
            titulo=f"Redução de {reducao:.0f}% no seu setor",
            texto=(
                f"Seu setor tem desconto de {reducao:.0f}% nas alíquotas do IBS e CBS. "
                f"Confirme com seu contador se sua atividade se enquadra corretamente "
                f"nessa categoria para garantir o benefício."
            ),
            icone="🟡",
            prioridade="media",
        ))

    if setor.get("is_aplicavel"):
        is_rate_rec = setor.get("is_estimado", 0.0)
        aviso_rec = " (estimativa)" if setor.get("aviso_estimativa") else ""
        recs.append(RecomendacaoItem(
            titulo="Imposto Seletivo (IS) incide sobre seu produto",
            texto=(
                f"Seu setor está sujeito ao IS de {is_rate_rec*100:.1f}%{aviso_rec}, MP 1.399/2026, "
                f"vigência 02/02/2027. O IS é calculado sobre a base da operação e ainda "
                f"compõe a base de CBS/IBS, ampliando a carga. Revise sua precificação."
            ),
            icone="🔴",
            prioridade="alta",
        ))

    if economia_ou_acrescimo > 0 and abs(economia_percentual) >= 3:
        recs.append(RecomendacaoItem(
            titulo="Revise seus preços antes de 2027",
            texto=(
                f"Sua carga tributária vai aumentar {abs(economia_percentual):.1f}% com a reforma. "
                f"Para manter a mesma margem de lucro, você precisará reajustar os preços. "
                f"Use a calculadora de markup para calcular o novo preço ideal."
            ),
            icone="🟡",
            prioridade="alta" if abs(economia_percentual) >= 5 else "media",
        ))

    if abs(economia_percentual) >= 10 and regime in ("simples_nacional", "lucro_presumido"):
        recs.append(RecomendacaoItem(
            titulo="Vale a pena mudar de regime tributário?",
            texto=(
                f"Com uma diferença de {abs(economia_percentual):.1f}% na carga tributária, "
                f"pode ser vantajoso avaliar a migração para outro regime. Consulte seu contador "
                f"sobre o regime híbrido (Simples + IBS/CBS pelo regime regular)."
            ),
            icone="🟡",
            prioridade="media",
        ))

    if setor.get("id") == "industria_geral" and ano >= 2027:
        recs.append(RecomendacaoItem(
            titulo="IPI zerado a partir de 2027, revise seus custos",
            texto=(
                "O IPI tem aliquota zero a partir de 2027 para a maioria dos produtos (LC 214/2025, Art. 410). "
                "Excecoes: produtos com vantagem de Zona Franca de Manaus (motocicletas, TVs, ar-condicionado "
                "acima do limiar ZFM de 6,5%) e bens de TIC. Revise sua precificacao e custo de insumos."
            ),
            icone="🟢",
            prioridade="media",
        ))

    if regime in ("lucro_presumido", "lucro_real") and ano >= 2027:
        recs.append(RecomendacaoItem(
            titulo="Prepare seu capital de giro para o Split Payment",
            texto=(
                "A partir de 2028 (obrigatorio, 2027 e fase de adesao voluntaria B2B), "
                "quando um cliente te pagar, o banco vai separar automaticamente o valor "
                "do imposto (CBS e IBS) antes de depositar na sua conta. "
                "Voce sempre vai receber menos que o valor da nota. "
                "Planeje seu fluxo de caixa com essa nova realidade."
            ),
            icone="🔵",
            prioridade="media",
        ))

    if eh_simples and ano == 2026:
        recs.append(RecomendacaoItem(
            titulo="Use 2026 para se preparar",
            texto=(
                "Em 2026, você ainda está isento dos novos impostos (CBS/IBS). "
                "Use este período para entender como seu negócio será afetado a partir de 2027 "
                "e tome decisões antecipadas de precificação e regime tributário."
            ),
            icone="🔵",
            prioridade="alta",
        ))

    return recs[:4]


# Limiar anual para o acréscimo nos percentuais de presunção do LP
# Lei 9.249/95 (base) + LC 224/2025 (+10%) + LCP 239/2026 (+20% a partir de 2027)
_LIMITE_FAIXA_LP = 5_000_000.0


def _presuncao_lp_ponderada(
    faturamento_anual: float | None,
    pres_base: float,
    ano: int,
) -> float:
    """
    Percentual de presunção do Lucro Presumido ponderado pelo limiar de R$ 5M.
    - Até R$ 5M: pres_base sem acréscimo (Lei 9.249/95, Art. 15 e 20)
    - Parcela acima de R$ 5M:
        * 2026 e antes: +10%  (LC 224/2025)
        * 2027 e após:  +20%  (LCP 239/2026, IRPJ 01/01/2027, CSLL 01/03/2027)
    Retorna a média ponderada entre as duas parcelas.
    """
    if not faturamento_anual or faturamento_anual <= _LIMITE_FAIXA_LP:
        return pres_base
    acrescimo = 0.20 if ano >= 2027 else 0.10
    pres_excedente = pres_base * (1.0 + acrescimo)
    peso_base = _LIMITE_FAIXA_LP / faturamento_anual
    return pres_base * peso_base + pres_excedente * (1.0 - peso_base)


def _calcular_irpj_csll_info(
    regime: str,
    setor: dict,
    valor: float,
    faturamento_anual: float | None,
    faturamento_mensal: float | None = None,
    despesas_mensais: float | None = None,
    ano: int = 2026,
) -> IrpjCsllInfo:
    """
    Gera informação sobre IRPJ/CSLL para exibição ao usuário.
    - Simples/MEI: já incluídos no DAS.
    - Lucro Presumido: estimativa possível com base na presunção de lucro.
    - Lucro Real: não estimável sem dados contábeis.
    """
    if regime in ("simples_nacional", "mei"):
        return IrpjCsllInfo(
            incluido_no_das=True,
            mensagem_leigo=(
                "No Simples Nacional e no MEI, o IRPJ e a CSLL já fazem parte do DAS "
                "(Documento de Arrecadação do Simples). Você não os paga separadamente."
            ),
        )

    if regime == "lucro_real":
        # Estimável quando o usuário informa faturamento e despesas médias mensais.
        if faturamento_mensal and despesas_mensais is not None:
            pis_r, _, cof_r, _ = _get_pis_cofins(setor, "lucro_real")
            tipo = setor.get("tipo", "servico")
            iss_r = get_iss_padrao(setor) if tipo == "servico" else 0.0
            tributos_receita = faturamento_mensal * (pis_r + cof_r + iss_r)
            lucro_mensal = faturamento_mensal - despesas_mensais - tributos_receita
            if lucro_mensal <= 0:
                return IrpjCsllInfo(
                    estimavel=True,
                    irpj_estimado=0.0, csll_estimado=0.0,
                    irpj_percentual=0.0, csll_percentual=0.0,
                    adicional_irpj_possivel=False,
                    mensagem_leigo=(
                        f"Com receita de R$ {_br(faturamento_mensal)}/mês, despesas de "
                        f"R$ {_br(despesas_mensais)}/mês e tributos sobre a receita de "
                        f"R$ {_br(tributos_receita)}/mês, o lucro real é zero ou negativo, "
                        f"sem IRPJ/CSLL a recolher no período. (Estimativa; confirme com seu contador.)"
                    ),
                )
            irpj_base = lucro_mensal * 0.15
            adicional = max(0.0, lucro_mensal - 20_000.0) * 0.10
            irpj_total = irpj_base + adicional
            csll = lucro_mensal * 0.09
            adic_txt = (
                f" + 10% sobre R$ {_br(lucro_mensal - 20_000.0)} (excedente de R$ 20.000/mês)"
                if adicional > 0 else ""
            )
            return IrpjCsllInfo(
                estimavel=True,
                irpj_estimado=round(irpj_total, 2),
                csll_estimado=round(csll, 2),
                irpj_percentual=round(irpj_total / faturamento_mensal * 100, 2),
                csll_percentual=round(csll / faturamento_mensal * 100, 2),
                adicional_irpj_possivel=adicional > 0,
                mensagem_leigo=(
                    f"Lucro real ≈ R$ {_br(lucro_mensal)}/mês (receita R$ {_br(faturamento_mensal)} "
                    f"− despesas R$ {_br(despesas_mensais)} − tributos s/ receita R$ {_br(tributos_receita)}). "
                    f"IRPJ = 15% × lucro{adic_txt} = R$ {_br(irpj_total)}/mês; "
                    f"CSLL = 9% × lucro = R$ {_br(csll)}/mês. "
                    f"Total IRPJ+CSLL ≈ R$ {_br(irpj_total + csll)}/mês. "
                    f"Estimativa, confirme com seu contador. (A reforma não altera IRPJ/CSLL.)"
                ),
            )
        return IrpjCsllInfo(
            estimavel=False,
            mensagem_leigo=(
                "No Lucro Real, IRPJ (15% + adicional de 10% sobre lucro > R$ 20.000/mês) "
                "e CSLL (9%) incidem sobre o lucro contábil apurado. Informe o faturamento e as "
                "despesas médias mensais para estimar, ou consulte seu contador."
            ),
        )

    # Lucro Presumido: presunção legal por tipo/setor (Lei 9.249/1995, Art. 15 e 20)
    # Acréscimo para faturamento > R$ 5M: +10% até 2026, +20% a partir de 2027 (LCP 239/2026)
    tipo = setor.get("tipo", "servico")
    _def_irpj  = 0.08 if tipo == "produto" else 0.32
    _def_csll  = 0.12 if tipo == "produto" else 0.32
    pres_irpj  = _presuncao_lp_ponderada(faturamento_anual, setor.get("presuncao_irpj", _def_irpj), ano)
    pres_csll  = _presuncao_lp_ponderada(faturamento_anual, setor.get("presuncao_csll", _def_csll), ano)
    if pres_irpj <= 0.08:
        tipo_label = "comércio/indústria/serv. hospitalares/transp. cargas"
    elif pres_irpj <= 0.16:
        tipo_label = "transporte de passageiros"
    else:
        tipo_label = "serviços em geral"

    irpj_pct  = pres_irpj * 0.15            # alíquota IRPJ 15%
    csll_pct  = pres_csll * 0.09            # alíquota CSLL 9%
    irpj_val  = round(valor * irpj_pct, 2)
    csll_val  = round(valor * csll_pct, 2)
    total_pct = (irpj_pct + csll_pct) * 100

    # Risco de adicional IRPJ 10%, lucro presumido anual > R$ 240k
    adicional = False
    if faturamento_anual and (faturamento_anual * pres_irpj) > 240_000:
        adicional = True
    adic_txt = (
        " Atenção: pode incidir adicional de 10% de IRPJ sobre o lucro acima de "
        "R$ 20.000/mês (R$ 240.000/ano)." if adicional else ""
    )

    return IrpjCsllInfo(
        estimavel=True,
        irpj_estimado=irpj_val,
        csll_estimado=csll_val,
        irpj_percentual=round(irpj_pct * 100, 2),
        csll_percentual=round(csll_pct * 100, 2),
        adicional_irpj_possivel=adicional,
        mensagem_leigo=(
            f"Estimativa para Lucro Presumido ({tipo_label}): IRPJ ≈ {irpj_pct*100:.2f}% "
            f"+ CSLL ≈ {csll_pct*100:.2f}% = ≈ {total_pct:.2f}% sobre a receita da operação. "
            f"Base: presunção de {int(pres_irpj*100)}% (IRPJ) e {int(pres_csll*100)}% (CSLL) "
            f"conforme RIR/1999 e IN RFB 1.700/2017.{adic_txt}"
        ),
    )


def _irpj_csll_por_operacao(
    regime: str,
    setor: dict,
    valor: float,
    faturamento_anual: float | None,
    despesas_mensais: float | None,
    ano: int = 2026,
) -> float:
    """
    IRPJ + CSLL atribuível a uma operação de 'valor', para comparar a CARGA TOTAL
    entre regimes (Comparador). O total anual é rateado para a operação pela fração
    (valor / faturamento_anual).

    - Simples/MEI: IRPJ/CSLL já estão no DAS → retorna 0 (não soma de novo).
    - Lucro Presumido: presunção legal (8%/12% produto; 32%/32% serviço) + adicional.
    - Lucro Real: sobre o lucro real (faturamento − despesas) + adicional 10% > R$ 240k/ano.
                  Sem despesas informadas → retorna 0 (não estimável).
    """
    if regime in ("simples_nacional", "mei"):
        return 0.0
    if not faturamento_anual or faturamento_anual <= 0:
        return 0.0

    tipo = setor.get("tipo", "servico")
    if regime == "lucro_presumido":
        pres_irpj = _presuncao_lp_ponderada(faturamento_anual, setor.get("presuncao_irpj", 0.08 if tipo == "produto" else 0.32), ano)
        pres_csll  = _presuncao_lp_ponderada(faturamento_anual, setor.get("presuncao_csll", 0.12 if tipo == "produto" else 0.32), ano)
        lucro_irpj = faturamento_anual * pres_irpj
        lucro_csll = faturamento_anual * pres_csll
        irpj_anual = lucro_irpj * 0.15 + max(0.0, lucro_irpj - 240_000.0) * 0.10
        csll_anual = lucro_csll * 0.09
    elif regime == "lucro_real":
        if despesas_mensais is None:
            return 0.0
        pis_r, _, cof_r, _ = _get_pis_cofins(setor, "lucro_real")
        tipo = setor.get("tipo", "servico")
        iss_r = get_iss_padrao(setor) if tipo == "servico" else 0.0
        tributos_receita_anual = faturamento_anual * (pis_r + cof_r + iss_r)
        lucro_anual = faturamento_anual - despesas_mensais * 12.0 - tributos_receita_anual
        if lucro_anual <= 0:
            return 0.0
        irpj_anual = lucro_anual * 0.15 + max(0.0, lucro_anual - 240_000.0) * 0.10
        csll_anual = lucro_anual * 0.09
    else:
        return 0.0

    total_anual = irpj_anual + csll_anual
    return round(total_anual * (valor / faturamento_anual), 2)


def _calcular_simples_por_fora(
    valor: float,
    setor: dict,
    ano: int,
    percentual_credito: float,
    faturamento_anual: float | None,
    folha_pagamento_mensal: float | None,
    total_normal: float,
) -> SimplesNacionalComparativo:
    """
    Calcula o comparativo Simples Normal vs Por Fora para o ano dado.
    Por fora: DAS (conservador) + CBS + IBS à alíquota de referência, com crédito de entrada.
    O DAS é mantido integral como estimativa máxima, na prática será reduzido pelo componente
    IBS/CBS após regulamentação do Comitê Gestor do IBS (CG-IBS).
    """
    cron = get_cronograma(ano)
    aliq_das, base_legal, _ = get_aliquota_simples(setor, faturamento_anual, folha_pagamento_mensal)
    fator_reducao = 1.0 - setor.get("reducao_aliquota", 0.0)
    detalhes: list[DetalheTributo] = []

    if ano == 2026:
        resultado_pf = ResultadoSistema(
            total=round(total_normal, 2),
            percentual_sobre_valor=round(total_normal / valor * 100, 2) if valor > 0 else 0.0,
            detalhes=[],
        )
        return SimplesNacionalComparativo(
            sistema_novo_por_fora=resultado_pf,
            total_normal=round(total_normal, 2),
            total_por_fora=round(total_normal, 2),
            diferenca_custo=0.0,
            credito_cliente_normal=0.0,
            credito_cliente_por_fora=0.0,
            aviso="Em 2026, Simples Nacional está dispensado de IBS/CBS, não há diferença entre as duas opções.",
            quando_b2c="Ambas as opções são equivalentes em 2026.",
            quando_b2b="Ambas as opções são equivalentes em 2026.",
        )

    # DAS (mantido integral, estimativa conservadora)
    v_das = round(valor * aliq_das, 2)
    detalhes.append(_detalhe(
        "DAS, estimativa conservadora (integral)",
        aliq_das, v_das,
        f"LC 214/2025, Art. 351; LC 123/2006 | {base_legal}",
        formula=f"R$ {_br(valor)} × {aliq_das*100:.2f}% (DAS integral, será reduzido após reg. CG-IBS) = R$ {_br(v_das)}",
    ))

    # CBS à alíquota de referência (por fora, sobre o valor bruto)
    cbs_bruto_val = 0.0
    cbs_val = 0.0
    if cron["cbs_percentual"] > 0:
        cbs_bruto = cron["cbs_percentual"] * fator_reducao
        cbs_efetivo = cbs_bruto * (1 - percentual_credito)
        cbs_val = round(valor * cbs_efetivo, 2)
        cbs_bruto_val = round(valor * cbs_bruto, 2)
        cred_txt = f" × (1 − {int(percentual_credito*100)}% créd.)" if percentual_credito else ""
        detalhes.append(_detalhe(
            f"CBS, Federal ({cron['cbs_percentual']*100:.1f}% ref., por fora)",
            cbs_efetivo, cbs_val,
            "LC 214/2025, Art. 9º, opção de recolhimento pelo regime geral",
            formula=f"R$ {_br(valor)} × {cbs_bruto*100:.1f}% (CBS ref.){cred_txt} = R$ {_br(cbs_val)}",
        ))

    # IBS à alíquota de referência × fase-in (por fora, sobre o valor bruto)
    ibs_bruto_val = 0.0
    ibs_val = 0.0
    ibs_fator = cron.get("ibs_fator", 0.0)
    if cron["ibs_percentual"] > 0:
        ibs_bruto = cron["ibs_percentual"] * fator_reducao
        ibs_efetivo = ibs_bruto * (1 - percentual_credito)
        ibs_val = round(valor * ibs_efetivo, 2)
        ibs_bruto_val = round(valor * ibs_bruto, 2)
        cred_txt = f" × (1 − {int(percentual_credito*100)}% créd.)" if percentual_credito else ""
        if ibs_fator > 0 and ibs_fator < 1:
            ibs_ref_full = cron["ibs_percentual"] / ibs_fator
            nome_ibs = f"IBS, Estadual/Municipal ({int(ibs_fator*100)}% de {ibs_ref_full*100:.1f}% ref., por fora)"
            formula_ibs = (
                f"R$ {_br(valor)} × {ibs_ref_full*100:.1f}% (IBS ref. plena)"
                f" × {int(ibs_fator*100)}% (fase-in){cred_txt} = R$ {_br(ibs_val)}"
            )
        else:
            nome_ibs = f"IBS, Estadual/Municipal ({cron['ibs_percentual']*100:.1f}% ref., por fora)"
            formula_ibs = f"R$ {_br(valor)} × {cron['ibs_percentual']*100:.1f}% (IBS ref.){cred_txt} = R$ {_br(ibs_val)}"
        detalhes.append(_detalhe(
            nome_ibs, ibs_efetivo, ibs_val,
            "LC 214/2025, Art. 156-A CF, opção de recolhimento pelo regime geral",
            formula=formula_ibs,
        ))

    total_por_fora = round(v_das + cbs_val + ibs_val, 2)
    resultado_pf = ResultadoSistema(
        total=total_por_fora,
        percentual_sobre_valor=round(total_por_fora / valor * 100, 2) if valor > 0 else 0.0,
        detalhes=detalhes,
    )

    # Crédito que o comprador B2B pode aproveitar:
    # Normal: ZERO, no regime simplificado o IBS/CBS está embutido no DAS sem identificação
    # separada; o comprador não pode tomar crédito (LC 214/2025, Art. 47 §9, crédito limitado ao devido no Simples; exige
    # recolhimento pelo regime geral).
    credito_normal = 0.0
    # Por fora: crédito bruto de CBS + IBS (o que a empresa cobrou antes de seus créditos de entrada)
    credito_por_fora = round(cbs_bruto_val + ibs_bruto_val, 2)

    return SimplesNacionalComparativo(
        sistema_novo_por_fora=resultado_pf,
        total_normal=round(total_normal, 2),
        total_por_fora=total_por_fora,
        diferenca_custo=round(total_por_fora - total_normal, 2),
        credito_cliente_normal=credito_normal,
        credito_cliente_por_fora=credito_por_fora,
        aviso=(
            "⚠️ Estimativa com dupla incerteza: (1) as alíquotas de referência de CBS (8,8%) e IBS (19,2%) "
            "são provisórias, sujeitas à Resolução do Senado Federal; (2) o mecanismo exato de como o Simples "
            "Nacional funcionará com IBS/CBS ('por fora') ainda aguarda regulamentação do Comitê Gestor do IBS "
            "(CG-IBS). O DAS é mantido integral nesta estimativa, na prática será reduzido pelo componente "
            "IBS/CBS após regulamentação. Os valores reais poderão ser significativamente diferentes."
        ),
        quando_b2c=(
            "Simples Normal costuma ser mais vantajoso para vendas ao consumidor final (B2C), "
            "o cliente não aproveita crédito de IBS/CBS, então a menor carga não precisa ser repassada."
        ),
        quando_b2b=(
            "Simples por fora pode compensar se você vende principalmente para empresas (B2B): "
            "seus clientes recebem crédito integral de IBS/CBS e você ganha competitividade. "
            "O custo adicional pode ser compensado em preço ou volume."
        ),
    )


def simular(inp: SimulacaoInput) -> SimulacaoComProjecaoOutput:
    _ov = inp.config_overrides
    ov_cron: dict = _ov.cronograma if _ov else {}
    ov_set: dict  = _ov.setores  if _ov else {}
    ov_est: dict  = _ov.estados  if _ov else {}
    icms_uf_resolved = get_icms_uf(inp.uf, ov_est or None)
    setor = get_setor(inp.setor_id, ov_set or None)
    cron = get_cronograma(inp.ano, ov_cron or None)

    # ── Validação MEI ─────────────────────────────────────────────────────────
    mei_incompativel = False
    mei_motivo: str | None = None

    if inp.regime == "mei":
        ok, motivo = validar_mei(setor, inp.faturamento_anual)
        if not ok:
            mei_incompativel = True
            mei_motivo = motivo

    # ── Cálculo principal ─────────────────────────────────────────────────────
    atual = calcular_sistema_atual(
        inp.valor, inp.regime, setor, inp.uf,
        inp.faturamento_anual, inp.folha_pagamento_mensal,
        inp.percentual_credito_entrada,
        aliquota_iss=inp.aliquota_iss,
        pis_cofins_regime=inp.pis_cofins_regime,
        _icms_uf=icms_uf_resolved,
    )
    novo = calcular_sistema_novo(
        inp.valor, inp.regime, setor, inp.uf, inp.ano,
        inp.percentual_credito_entrada, inp.faturamento_anual,
        inp.folha_pagamento_mensal,
        aliquota_iss=inp.aliquota_iss,
        pis_cofins_regime=inp.pis_cofins_regime,
        _cron=cron,
        _icms_uf=icms_uf_resolved,
    )

    diferenca = novo.total - atual.total
    diferenca_pct = (diferenca / atual.total * 100) if atual.total > 0 else 0.0

    # ── Comparativo Simples Normal vs Por Fora ────────────────────────────────
    simples_comparativo: SimplesNacionalComparativo | None = None
    if inp.regime == "simples_nacional":
        simples_comparativo = _calcular_simples_por_fora(
            inp.valor, setor, inp.ano,
            inp.percentual_credito_entrada,
            inp.faturamento_anual, inp.folha_pagamento_mensal,
            novo.total,
        )

    # ── Fator R ───────────────────────────────────────────────────────────────
    fator_r_info: FatorRInfo | None = None
    if inp.regime == "simples_nacional":
        fator_r_info = _calcular_fator_r_info(
            inp.valor, setor, inp.uf, inp.ano,
            inp.percentual_credito_entrada,
            inp.faturamento_anual, inp.folha_pagamento_mensal
        )

    # ── Alerta ────────────────────────────────────────────────────────────────
    alerta: str | None = None
    if mei_incompativel:
        alerta = f"⛔ MEI não permitido: {mei_motivo}"
    elif inp.regime in ("simples_nacional", "mei") and inp.ano == 2026:
        alerta = (
            "Simples Nacional e MEI estão dispensados de apurar IBS/CBS até 2026. "
            "O sistema novo só impacta a partir de 2027."
        )
    elif inp.regime in ("simples_nacional", "mei") and inp.ano >= 2027:
        alerta = (
            "⚠️ Estimativa: para Simples Nacional a partir de 2027, este simulador usa uma projeção "
            "do impacto provável do regime híbrido (CBS/IBS incorporados ao DAS). "
            "A regulamentação definitiva ainda não foi publicada, os valores reais podem ser diferentes. "
            "Consulte seu contador para decisões estratégicas."
        )
    elif setor.get("reducao_aliquota") == 1.0:
        alerta = (
            "Setor com alíquota zero no novo sistema (cesta básica, hortícolas, medicamentos essenciais ou transporte coletivo isento). "
            "Não haverá IBS nem CBS sobre estas operações."
        )
    elif setor.get("is_aplicavel"):
        aviso_est = " (estimativa, alíquota sujeita a regulamentação complementar)" if setor.get("aviso_estimativa") else ""
        alerta = (
            f"⚠️ Atenção: este setor está sujeito ao Imposto Seletivo (IS), MP 1.399/2026, "
            f"vigência 02/02/2027.{aviso_est} O IS entra na base de cálculo do CBS e IBS."
        )

    if fator_r_info and fator_r_info.fator_r_calculado is None and not alerta:
        alerta = (
            "⚠️ Fator R não calculado: folha de pagamento não informada. "
            "Os resultados usam Anexo V (conservador). Informe a folha mensal para cálculo exato."
        )

    # Sinaliza quando os resultados dependem de alíquotas ainda não confirmadas
    valores_projetados: bool = (
        cron.get("aliquotas_provisorias", False)
        or bool(setor.get("is_aplicavel"))
    )

    # ── Projeção 2026-2033 ────────────────────────────────────────────────────
    projecao = []
    for ano in range(2026, 2034):
        cron_ano = get_cronograma(ano, ov_cron or None)
        novo_ano = calcular_sistema_novo(
            inp.valor, inp.regime, setor, inp.uf, ano,
            inp.percentual_credito_entrada, inp.faturamento_anual,
            inp.folha_pagamento_mensal,
            aliquota_iss=inp.aliquota_iss,
            pis_cofins_regime=inp.pis_cofins_regime,
            _cron=cron_ano,
            _icms_uf=icms_uf_resolved,
        )
        projecao.append(ProjecaoAnual(
            ano=ano,
            descricao=cron_ano["descricao"],
            total_sistema_novo=novo_ano.total,
            percentual_sobre_valor=novo_ano.percentual_sobre_valor,
            total_sistema_atual=atual.total,
            diferenca=round(novo_ano.total - atual.total, 2),
        ))

    narrativa = gerar_narrativa(
        setor["nome"], inp.regime, inp.valor,
        round(diferenca, 2), round(diferenca_pct, 2),
        setor["reducao_aliquota"] * 100, inp.ano,
    )
    recomendacoes = gerar_recomendacoes(
        inp.regime, setor, round(diferenca, 2), round(diferenca_pct, 2), inp.ano,
        mei_incompativel=mei_incompativel,
        fator_r_info=fator_r_info,
    )

    irpj_csll_info = _calcular_irpj_csll_info(
        inp.regime, setor, inp.valor, inp.faturamento_anual,
        inp.faturamento_mensal, inp.despesas_mensais, inp.ano,
    )

    # ── Memória de cálculo (premissas + passos de IRPJ/CSLL) ──────────────────
    iss_setor_aliq = (inp.aliquota_iss if inp.aliquota_iss is not None else get_iss_padrao(setor)) if setor.get("tipo") == "servico" else 0.0
    passos_irpj: list[PassoMemoria] = []
    if (inp.regime == "lucro_real" and irpj_csll_info and irpj_csll_info.estimavel
            and inp.faturamento_mensal and inp.despesas_mensais is not None):
        pis_r_m, _, cof_r_m, _ = _get_pis_cofins(setor, "lucro_real", getattr(inp, "pis_cofins_regime", None))
        tipo_m = setor.get("tipo", "servico")
        iss_r_m = iss_setor_aliq if tipo_m == "servico" else 0.0
        tributos_m = inp.faturamento_mensal * (pis_r_m + cof_r_m + iss_r_m)
        lucro = inp.faturamento_mensal - inp.despesas_mensais - tributos_m
        passos_irpj.append(PassoMemoria(
            rotulo="Lucro real mensal",
            formula=(
                f"R$ {_br(inp.faturamento_mensal)} (receita) "
                f"− R$ {_br(inp.despesas_mensais)} (despesas) "
                f"− R$ {_br(tributos_m)} (PIS/COFINS/ISS dedutíveis) "
                f"= R$ {_br(lucro)}"
            ),
            valor=round(lucro, 2),
        ))
        if lucro > 0:
            passos_irpj.append(PassoMemoria(
                rotulo="IRPJ (15% + adic. 10%)",
                formula=("15% × R$ " + _br(lucro)
                         + (f" + 10% × R$ {_br(lucro - 20_000.0)}" if lucro > 20_000.0 else "")
                         + f" = R$ {_br(irpj_csll_info.irpj_estimado or 0.0)}/mês"),
                valor=irpj_csll_info.irpj_estimado or 0.0,
            ))
            passos_irpj.append(PassoMemoria(
                rotulo="CSLL (9%)",
                formula=f"9% × R$ {_br(lucro)} = R$ {_br(irpj_csll_info.csll_estimado or 0.0)}/mês",
                valor=irpj_csll_info.csll_estimado or 0.0,
            ))

    memoria = MemoriaCalculo(
        valor_operacao=inp.valor,
        regime=inp.regime,
        setor_nome=setor["nome"],
        uf=inp.uf.upper(),
        ano=inp.ano,
        percentual_credito_entrada=inp.percentual_credito_entrada,
        faturamento_mensal=inp.faturamento_mensal,
        despesas_mensais=inp.despesas_mensais,
        reducao_setor=setor.get("reducao_aliquota", 0.0),
        aliquota_icms_uf=icms_uf_resolved,
        iss_setor=iss_setor_aliq,
        cbs_percentual=cron["cbs_percentual"],
        ibs_percentual=cron["ibs_percentual"],
        icms_fator=cron["icms_fator"],
        iss_fator=cron["iss_fator"],
        pis_cofins_ativo=cron.get("pis_cofins_ativo", False),
        passos_irpj_csll=passos_irpj,
        observacoes=[
            "IBS e CBS são calculados “por fora”: somados ao preço, sobre uma base que exclui os demais tributos (ICMS, ISS, PIS/COFINS). No sistema atual, esses tributos são “por dentro” (embutidos no preço).",
            "Crédito: compras e insumos usados na atividade geram crédito de IBS/CBS (abatem o imposto). Uso/consumo pessoal não gera; bares e restaurantes têm crédito vedado.",
            "Em 2026, CBS (0,9%) e IBS (0,1%) são simbólicos, compensados com PIS/COFINS, não aumentam a carga real.",
            "IRPJ e CSLL incidem sobre o lucro (mensal/anual) e NÃO entram no comparativo da reforma, ela não altera esses tributos.",
            "Alíquotas de referência de IBS/CBS são provisórias: CBS 8,8% + IBS 19,2% = 28% (sujeitas a Resolução do Senado; TCU calculou CBS 11,3% para 2027, prazo deliberação 22/12/2026).",
        ],
    )

    return SimulacaoComProjecaoOutput(
        valor_operacao=inp.valor,
        regime=inp.regime,
        setor_nome=setor["nome"],
        ano=inp.ano,
        uf=inp.uf.upper(),
        sistema_atual=atual,
        sistema_novo=novo,
        economia_ou_acrescimo=round(diferenca, 2),
        economia_percentual=round(diferenca_pct, 2),
        reducao_setor_aplicada=setor["reducao_aliquota"] * 100,
        is_aplicavel=setor.get("is_aplicavel", False),
        descricao_ano=cron["descricao"],
        alerta=alerta,
        narrativa=narrativa,
        recomendacoes=recomendacoes,
        fator_r_info=fator_r_info,
        mei_incompativel=mei_incompativel,
        mei_motivo=mei_motivo,
        irpj_csll_info=irpj_csll_info,
        projecao_2026_2033=projecao,
        memoria_calculo=memoria,
        simples_por_fora=simples_comparativo,
        valores_projetados=valores_projetados,
    )


def calcular_markup(inp: MarkupInput) -> MarkupOutput:
    _ov = inp.config_overrides
    ov_cron: dict = _ov.cronograma if _ov else {}
    ov_set: dict  = _ov.setores  if _ov else {}
    ov_est: dict  = _ov.estados  if _ov else {}
    icms_uf_resolved = get_icms_uf(inp.uf, ov_est or None)
    setor = get_setor(inp.setor_id, ov_set or None)
    cron_markup = get_cronograma(inp.ano, ov_cron or None)

    # Carga tributária atual
    atual = calcular_sistema_atual(
        1.0, inp.regime, setor, inp.uf, inp.faturamento_anual,
        folha_pagamento_mensal=inp.folha_pagamento_mensal,
        percentual_credito=inp.percentual_credito_entrada,
        aliquota_iss=inp.aliquota_iss,
        pis_cofins_regime=inp.pis_cofins_regime,
        _icms_uf=icms_uf_resolved,
    )
    carga_atual = atual.total  # já é percentual (calculado sobre 1.0)

    # Carga tributária nova
    novo = calcular_sistema_novo(
        1.0, inp.regime, setor, inp.uf, inp.ano,
        inp.percentual_credito_entrada, inp.faturamento_anual,
        folha_pagamento_mensal=inp.folha_pagamento_mensal,
        aliquota_iss=inp.aliquota_iss,
        pis_cofins_regime=inp.pis_cofins_regime,
        _cron=cron_markup,
        _icms_uf=icms_uf_resolved,
    )
    carga_nova = novo.total

    # CBS e IBS são "por fora" (LC 214/2025, Art. 9.º): não entram no divisor do markup.
    # O vendedor forma o preço sem incluí-los; o comprador os paga separadamente via Split Payment.
    cbs_ibs_total = sum(
        d.valor for d in novo.detalhes
        if not d.informativo and (d.nome.startswith("CBS") or d.nome.startswith("IBS"))
    )
    carga_nova_por_dentro = carga_nova - cbs_ibs_total

    # Markup divisor (formação de preço):
    #   PV = Custo ÷ (1 − Margem% − Despesas% − Tributos_por_dentro%)
    # "Despesas variáveis" = taxa maquininha, comissão, etc. NÃO inclui aluguel/salários.
    soma_sem_tributos = inp.margem_desejada + inp.despesas_fixas_percentual
    divisor_sem_tributo = 1.0 - soma_sem_tributos
    divisor_atual = 1.0 - soma_sem_tributos - carga_atual
    divisor_novo  = 1.0 - soma_sem_tributos - carga_nova_por_dentro
    aviso_impossivel = divisor_atual <= 0 or divisor_novo <= 0

    pv_sem_tributo = inp.custo / divisor_sem_tributo if divisor_sem_tributo > 0 else 0.0
    pv_atual = inp.custo / divisor_atual if divisor_atual > 0 else 0.0
    pv_novo  = inp.custo / divisor_novo  if divisor_novo  > 0 else 0.0
    # CBS/IBS escalam linearmente com pv_novo (demonstração matemática no plano)
    cbs_ibs_sobre_pv_novo = round(cbs_ibs_total * pv_novo, 2)

    markup_sem_tributo = pv_sem_tributo / inp.custo if inp.custo > 0 and pv_sem_tributo > 0 else 0.0
    markup_atual = pv_atual / inp.custo if inp.custo > 0 and pv_atual > 0 else 0.0
    markup_novo  = pv_novo  / inp.custo if inp.custo > 0 and pv_novo  > 0 else 0.0

    obs = (
        "⚠️ Split Payment: no novo sistema, o fisco debita IBS/CBS diretamente na conta bancária "
        "no momento do recebimento. Isso impacta o capital de giro, o valor líquido disponível "
        "é automaticamente reduzido. Considere esse efeito no planejamento de caixa."
    )

    # Escala detalhes (calculados sobre 1.0) para o PV real
    def _escalar(detalhes, pv):
        scaled = []
        for d in detalhes:
            scaled.append(DetalheTributo(
                nome=d.nome,
                aliquota_aplicada=d.aliquota_aplicada,
                valor=round(d.valor * pv, 2),
                base_legal=d.base_legal,
                formula=d.formula,
            ))
        return scaled

    valores_projetados = cron_markup.get("aliquotas_provisorias", False) or bool(setor.get("is_aplicavel"))

    return MarkupOutput(
        custo=inp.custo,
        margem_desejada=round(inp.margem_desejada * 100, 2),
        despesas_fixas_percentual=round(inp.despesas_fixas_percentual * 100, 2),
        preco_venda_sistema_atual=round(pv_atual, 2),
        preco_venda_sistema_novo=round(pv_novo, 2),
        diferenca_preco=round(pv_novo - pv_atual, 2),
        markup_atual=round(markup_atual, 4),
        markup_novo=round(markup_novo, 4),
        carga_tributaria_atual_percentual=round(carga_atual * 100, 2),
        carga_tributaria_nova_percentual=round(carga_nova * 100, 2),
        aliquota_efetiva_nova=round(carga_nova * 100, 2),
        obs_split_payment=obs,
        detalhes_atual=_escalar(atual.detalhes, pv_atual),
        detalhes_novo=_escalar(novo.detalhes, pv_novo),
        aviso_impossivel=aviso_impossivel,
        soma_sem_tributos=round(soma_sem_tributos * 100, 1),
        preco_sem_tributo=round(pv_sem_tributo, 2),
        markup_sem_tributo=round(markup_sem_tributo, 4),
        valores_projetados=valores_projetados,
        cbs_ibs_sobre_preco_novo=cbs_ibs_sobre_pv_novo,
    )
