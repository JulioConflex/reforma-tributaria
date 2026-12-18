from .regras import (
    get_setor, get_cronograma, get_icms_uf,
    get_aliquota_simples, get_aliquota_simples_por_anexo,
    get_iss_padrao,
    get_mei_das_mensal, get_mei_aliquota_efetiva,
    validar_mei, validar_simples,
    get_simples_composicao, calcular_simples_hibrido,
    SUBLIMITE_SIMPLES,
    FATOR_R_THRESHOLD,
)
from .operadoras import (
    base_por_margem, eventos_do_setor, cooperativa_do_setor, alerta_margem, NOTA_COOPERATIVA,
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
    valor_bruto: float | None = None,
) -> DetalheTributo:
    return DetalheTributo(
        nome=nome,
        aliquota_aplicada=round(aliquota * 100, 4),
        valor=round(valor, 2),
        base_legal=base_legal,
        formula=formula,
        informativo=informativo,
        separador=separador,
        valor_bruto=round(valor_bruto, 2) if valor_bruto is not None else None,
    )


def _aliq_txt(frac: float) -> str:
    """
    Alíquota de referência em fração como percentual, SEM arredondar: até quatro casas e sem zeros à direita
    (0,0525 -> 5.25%; 0,03675 -> 3.675%; 0,105 -> 10.5%; 0,0005 -> 0.05%). A quarta casa só absorve o ruído do ponto flutuante.
    """
    return f"{frac * 100:.4f}".rstrip("0").rstrip(".") + "%"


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


def _cred_txt_simples(percentual_credito: float) -> str:
    return f", crédito {percentual_credito*100:.0f}%" if percentual_credito else ""


def _detalhes_fora_do_das(
    valor: float, setor: dict, uf: str, icms_uf: float, aliquota_iss: float | None,
    fator_icms: float = 1.0, fator_iss: float = 1.0,
) -> list[DetalheTributo]:
    """ICMS ou ISS recolhidos fora do DAS acima do sublimite de R$ 3,6 milhões (LC 123/2006, Art. 13-A)."""
    base_legal = "LC 123/2006, Art. 13-A: acima de R$ 3,6 milhões, ICMS e ISS são recolhidos fora do DAS"
    if setor["tipo"] == "produto":
        ef = icms_uf * fator_icms
        v = valor * ef
        return [_detalhe(
            f"ICMS ({uf}) fora do DAS, acima do sublimite", ef, v, base_legal,
            formula=f"R$ {_br(valor)} × {ef*100:.1f}% (ICMS) = R$ {_br(v)}",
        )]
    iss_rate = aliquota_iss if aliquota_iss is not None else get_iss_padrao(setor)
    ef = iss_rate * fator_iss
    v = valor * ef
    return [_detalhe(
        "ISS fora do DAS, acima do sublimite", ef, v, base_legal,
        formula=f"R$ {_br(valor)} × {ef*100:.1f}% (ISS) = R$ {_br(v)}",
    )]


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
        if faturamento_anual and faturamento_anual > SUBLIMITE_SIMPLES:
            detalhes.extend(_detalhes_fora_do_das(valor, setor, uf, icms_uf, aliquota_iss))
        total = sum(d.valor for d in detalhes)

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
    eventos_pagos: float = 0.0,
) -> ResultadoSistema:
    detalhes: list[DetalheTributo] = []
    cron = _cron if _cron is not None else get_cronograma(ano)
    tipo = setor["tipo"]
    icms_uf = _icms_uf if _icms_uf is not None else get_icms_uf(uf)
    _icms_setor = setor.get("icms_padrao")
    if _icms_setor is not None and _icms_setor < 0.17:
        icms_uf = min(icms_uf, _icms_setor)

    fator_reducao = 1.0 - setor["reducao_aliquota"]

    # O Art. 276 veda o crédito ao ADQUIRENTE de refeições de bares e restaurantes (campo
    # credito_adquirente do setor). O restaurante apropria normalmente os créditos das suas
    # compras (Art. 47), então esse campo não altera o cálculo do próprio setor.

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
                f"LC 214/2025, Art. 348, III, c e §1º, dispensado na fase-teste | {base_legal}",
                formula=f"R$ {_br(valor)} × {aliq*100:.2f}% (DAS) = R$ {_br(v)}, IBS/CBS dispensados em 2026",
            ))
            return ResultadoSistema(
                total=round(v, 2),
                percentual_sobre_valor=round(v / valor * 100, 2) if valor > 0 else 0.0,
                detalhes=detalhes,
            )
        else:
            # A partir de 2027: tabelas dos Anexos XVIII a XXIII da LC 214/2025 (partilha com CBS e IBS)
            comp = None
            if regime == "simples_nacional":
                aliq_base, base_legal, _ = get_aliquota_simples(setor, faturamento_anual, folha_pagamento_mensal, ano)
                comp = get_simples_composicao(setor, faturamento_anual, folha_pagamento_mensal, ano)
                nome_das = "DAS (Simples Nacional, com CBS e IBS na partilha)"
            else:
                aliq_base = get_mei_aliquota_efetiva(setor, faturamento_anual, ano)
                base_legal = "LC 123/2006, Art. 18-A e Anexo VII (LC 214/2025, Anexo XXIII), DAS fixo MEI"
                nome_das = "DAS-MEI (fixo, com CBS e IBS)"
            v = valor * aliq_base
            detalhes.append(_detalhe(
                nome_das, aliq_base, v,
                f"LC 214/2025, Art. 41 e Anexos XVIII a XXIII | {base_legal}",
                formula=f"R$ {_br(valor)} × {aliq_base*100:.2f}% (alíquota efetiva do DAS) = R$ {_br(v)}",
            ))
            if comp and comp["disponivel"]:
                for rotulo, chave in (("CBS", "cbs"), ("IBS", "ibs")):
                    parte = comp[chave]
                    if parte > 0:
                        detalhes.append(_detalhe(
                            f"{rotulo} já incluída no DAS ({parte*100:.2f}% da receita)",
                            parte, valor * parte,
                            "LC 123/2006, partilha dos Anexos (LC 214/2025, Anexos XVIII a XXII)",
                            formula=f"R$ {_br(valor)} × {parte*100:.2f}% = R$ {_br(valor * parte)} (parcela do DAS, não somada de novo)",
                            informativo=True,
                        ))
                if comp["fora_do_das"]:
                    detalhes.extend(_detalhes_fora_do_das(
                        valor, setor, uf, icms_uf, aliquota_iss,
                        cron.get("icms_fator", 1.0), cron.get("iss_fator", 1.0),
                    ))
                    if "IBS" in comp["fora_do_das"]:
                        ibs_ef = cron.get("ibs_percentual", 0.0) * fator_reducao * (1.0 - percentual_credito)
                        v_ibs = valor * ibs_ef
                        detalhes.append(_detalhe(
                            "IBS regular fora do DAS, acima do sublimite", ibs_ef, v_ibs,
                            "LC 123/2006, Art. 13-A; LC 214/2025",
                            formula=f"R$ {_br(valor)} × {_aliq_txt(ibs_ef)} (IBS ref.{_cred_txt_simples(percentual_credito)}) = R$ {_br(v_ibs)}",
                        ))
            total_s = sum(d.valor for d in detalhes if not d.informativo)
            return ResultadoSistema(
                total=round(total_s, 2),
                percentual_sobre_valor=round(total_s / valor * 100, 2) if valor > 0 else 0.0,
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
    #    Planos de saúde (Art. 235): a base é a margem, então os eventos pagos também saem dela.
    eventos = eventos_do_setor(setor, eventos_pagos)
    base_bruta = valor - eventos - (pis + cofins + icms_valor + iss_valor)
    base_consumo = max(0.0, base_bruta)
    base_fmt = _br(base_consumo)
    # Em 2026, CBS/IBS de teste são simbólicos (compensados com PIS/COFINS) → informativos, fora do total.
    simbolico = (ano == 2026)
    nota_simb = ", simbólico em 2026 (compensado), não somado à carga" if simbolico else ""

    # Ordem lógica: deduções da base primeiro, para que o cliente veja como a base foi formada
    # antes de ver os tributos que incidem sobre ela.
    detalhes.extend(det_antigos)
    if det_antigos or eventos > 0:
        deducoes = []
        if eventos > 0:
            deducoes.append(f"R$ {_br(eventos)} (eventos pagos, Art. 235, II)")
        deducoes.extend(f"R$ {_br(d.valor)}" for d in det_antigos)
        resultado_base = f"R$ {base_fmt}"
        if base_bruta < 0:
            resultado_base += " (os eventos superam a receita do mês: base negativa, sem CBS/IBS no mês; o saldo é compensável em até 5 anos, Art. 301)"
        if eventos > 0:
            base_legal_base = (
                "LC 214/2025, Art. 235 (base dos planos de saúde: recebimentos menos eventos pagos) e Art. 12, §2º "
                "(IBS/CBS por fora; ICMS, ISS, PIS e COFINS ficam fora da base de 2026 a 2032)"
            )
        else:
            base_legal_base = "LC 214/2025, Art. 12, §2º, I e V: IBS/CBS por fora; ICMS, ISS, PIS e COFINS ficam fora da base de 2026 a 2032"
        detalhes.append(_detalhe(
            "Base de cálculo CBS/IBS",
            0.0,
            base_consumo,
            base_legal_base,
            formula=f"R$ {_br(valor)} (operação) − {' − '.join(deducoes)} = {resultado_base}",
            informativo=True,
            separador=True,
        ))

    # 3) Imposto Seletivo, calculado ANTES do CBS/IBS porque IS compõe a base deles.
    # Código oficial RFB (calculadora-rtc-regime-regular): vIS calculado entra na base de CBS/IBS.
    # MP 1.399/2026, vigência 02/02/2027. LC 214/2025, Art. 409.
    is_valor = 0.0
    if setor.get("is_aplicavel") and ano >= 2027:
        is_rate = setor.get("is_estimado", 0.0)
        is_base_fator = setor.get("is_base_fator", 1.0)
        is_valor = round(base_consumo * is_base_fator * is_rate, 2)
        aviso_is = " (estimativa)" if setor.get("aviso_estimativa") else ""
        fonte_is = (
            "MP 1.399/2026" if ano == 2027
            else "premissa: alíquota de 2027 mantida, a lei de 2028 ainda não existe (MP 1.399/2026, Art. 15)"
        )
        base_legal_is = "LC 214/2025, Art. 409, MP 1.399/2026, vigência 02/02/2027"
        if is_base_fator != 1.0:
            formula_is = (
                f"R$ {base_fmt} (base) × {is_base_fator*100:.0f}% (valor de referência) × {is_rate*100:.1f}% (IS) = R$ {_br(is_valor)}"
            )
            base_legal_is += " | parcela específica (R$ 3,50 por vintena) não considerada"
        else:
            formula_is = f"R$ {base_fmt} (base) × {is_rate*100:.1f}% (IS) = R$ {_br(is_valor)}"
        detalhes.append(_detalhe(
            f"IS, Imposto Seletivo ({is_rate*is_base_fator*100:.1f}% da base{aviso_is}, {fonte_is})",
            is_rate * is_base_fator, is_valor,
            base_legal_is,
            formula=formula_is,
        ))

    # IS compõe a base de CBS/IBS: não consta das exclusões do Art. 12, §2º (LC 214/2025)
    base_cbs_ibs = base_consumo + is_valor
    base_cbs_ibs_fmt = _br(base_cbs_ibs)
    nota_is = (" líquida dos eventos pagos" if eventos > 0 else "") + (" incl. IS" if is_valor > 0 else "")

    # 4) CBS e IBS, calculados sobre a base "por fora" que inclui IS quando aplicável.
    cbs_pp = cron.get("cbs_reducao_transicao_pp", 0.0)
    nota_cbs_pp = f" − {_aliq_txt(cbs_pp)[:-1]} p.p. (IBS-teste, Art. 347)" if cbs_pp else ""
    if cron["cbs_percentual"] > 0:
        cbs_bruto = (cron["cbs_percentual"] - cbs_pp) * fator_reducao
        cbs_efetivo = cbs_bruto * (1 - percentual_credito)
        cbs_valor = base_cbs_ibs * cbs_efetivo
        nome_cbs = ("CBS (simbólica em 2026, compensada)" if simbolico
                    else f"CBS (alíquota-ref. {_aliq_txt(cbs_bruto)}, crédito {percentual_credito*100:.0f}%)")
        detalhes.append(_detalhe(
            nome_cbs, cbs_efetivo, cbs_valor,
            "LC 214/2025, Art. 12, §2º, I (CBS por fora); créditos: Arts. 47 a 57",
            formula=f"R$ {base_cbs_ibs_fmt} (base por fora{nota_is}) × {_aliq_txt(cron['cbs_percentual'])}{nota_cbs_pp} (CBS ref.){red_txt}{cred_txt} = R$ {_br(cbs_valor)}{nota_simb}",
            informativo=simbolico,
            valor_bruto=base_cbs_ibs * cbs_bruto,
        ))

    if cron["ibs_percentual"] > 0:
        ibs_bruto = cron["ibs_percentual"] * fator_reducao
        ibs_efetivo = ibs_bruto * (1 - percentual_credito)
        ibs_valor = base_cbs_ibs * ibs_efetivo
        ibs_fator = cron.get("ibs_fator", 0.0)
        if simbolico:
            nome_ibs = "IBS (simbólico em 2026, compensado)"
            formula_ibs = f"R$ {base_cbs_ibs_fmt} (base por fora{nota_is}) × {_aliq_txt(cron['ibs_percentual'])} (IBS ref.){red_txt}{cred_txt} = R$ {_br(ibs_valor)}{nota_simb}"
        elif ibs_fator > 0 and ibs_fator < 1:
            ibs_ref_full = cron["ibs_percentual"] / ibs_fator
            nome_ibs = f"IBS, {int(ibs_fator*100)}% em vigência (ref. plena {_aliq_txt(ibs_ref_full)})"
            formula_ibs = (
                f"R$ {base_cbs_ibs_fmt} (base por fora{nota_is}) × {_aliq_txt(ibs_ref_full)} (IBS ref. plena){red_txt}"
                f" × {int(ibs_fator*100)}% (fase-in 2029-2032){cred_txt} = R$ {_br(ibs_valor)}"
            )
        else:
            nome_ibs = f"IBS (alíquota-ref. {_aliq_txt(ibs_bruto)}, crédito {percentual_credito*100:.0f}%)"
            formula_ibs = f"R$ {base_cbs_ibs_fmt} (base por fora{nota_is}) × {_aliq_txt(cron['ibs_percentual'])} (IBS ref.){red_txt}{cred_txt} = R$ {_br(ibs_valor)}"
        detalhes.append(_detalhe(
            nome_ibs, ibs_efetivo, ibs_valor,
            "LC 214/2025, Art. 12, §2º, I (IBS por fora); CF, Art. 156-A; créditos: Arts. 47 a 57",
            formula=formula_ibs,
            informativo=simbolico,
            valor_bruto=base_cbs_ibs * ibs_bruto,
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
    aliq_iii, desc_iii = get_aliquota_simples_por_anexo(fat, "III", ano)
    aliq_v, desc_v = get_aliquota_simples_por_anexo(fat, "V", ano)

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


def _aliquota_referencia_total_pct() -> float:
    """Soma CBS + IBS de referência plena (2033) segundo o cronograma carregado, em %."""
    c = get_cronograma(2033)
    return (c["cbs_percentual"] + c["ibs_percentual"]) * 100


# Nanoempreendedor: pessoa física com receita bruta inferior a 50% do limite do MEI (R$ 81 mil)
_LIMITE_NANOEMPREENDEDOR = 40_500.0


def gerar_recomendacoes(
    regime: str,
    setor: dict,
    economia_ou_acrescimo: float,
    economia_percentual: float,
    ano: int,
    mei_incompativel: bool = False,
    fator_r_info: "FatorRInfo | None" = None,
    faturamento_anual: float | None = None,
) -> list[RecomendacaoItem]:
    recs: list[RecomendacaoItem] = []
    reducao = setor.get("reducao_aliquota", 0) * 100
    eh_simples = regime in ("simples_nacional", "mei")

    # Art. 26, IV: nanoempreendedor não é contribuinte do IBS e da CBS
    if regime == "mei" and not mei_incompativel and faturamento_anual and faturamento_anual < _LIMITE_NANOEMPREENDEDOR:
        recs.append(RecomendacaoItem(
            titulo="Nanoempreendedor: pode não ser contribuinte de IBS e CBS",
            texto=(
                "A pessoa física com receita bruta anual inferior a R$ 40.500 (50% do limite do MEI) "
                "que não aderir ao MEI é nanoempreendedora e não contribui para IBS e CBS (Art. 26, IV, "
                "LC 214/2025), podendo optar pelo regime regular (Art. 26, §1º, II). "
                "Confirme com seu contador qual enquadramento compensa."
            ),
            icone="🔵",
            prioridade="media",
        ))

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
                "Se o benefício for alíquota zero, os créditos das suas compras são mantidos (Art. 52) "
                "e o saldo pode ser compensado ou ressarcido (Art. 39); se for isenção ou imunidade, "
                "esses créditos são anulados (Art. 51). "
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
                f"Em vez de pagar {_aliq_txt(_aliquota_referencia_total_pct() / 100)}, você paga "
                f"{_aliq_txt(_aliquota_referencia_total_pct() / 100 * (1 - reducao / 100))}. "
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
                "O IPI passa a ter alíquota zero a partir de 2027, exceto para produtos com industrialização "
                "incentivada na Zona Franca de Manaus (ADCT, art. 126, III, \"a\"; LC 214/2025, Arts. 454 e 455). "
                "Bens de tecnologia da informação e comunicação continuam com IPI (Art. 454, §2º). "
                "Revise sua precificação e o custo dos insumos."
            ),
            icone="🟢",
            prioridade="media",
        ))

    if regime in ("lucro_presumido", "lucro_real") and ano >= 2027:
        recs.append(RecomendacaoItem(
            titulo="Prepare seu capital de giro para o Split Payment",
            texto=(
                "O split payment será implantado de forma gradual, em datas definidas por ato conjunto "
                "do Comitê Gestor do IBS e da RFB (LC 214/2025, Arts. 31 a 35). "
                "Quando valer para a sua operação, ao receber de um cliente o prestador de serviço de "
                "pagamento separa o CBS e o IBS destacados na nota e repassa ao governo; você recebe só o preço. "
                "O imposto deixa de passar pelo seu caixa, então planeje o capital de giro sem essa folga."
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


def _acrescimos_trimestrais(tributo: str, ano: int) -> tuple[float, float, float, float]:
    """
    Acréscimo (em fração, 0,10 = 10%) aplicado ao percentual de presunção em cada trimestre do ano, por tributo.

    A LC 224/2025 (art. 4º, §§ 4º e 5º), a LC 239/2026 e a IN RFB 2.305/2025 tratam o IRPJ e a CSLL em datas diferentes,
    porque a CSLL está sujeita à noventena (primeiro dia do quarto mês depois da publicação):
      - IRPJ: 10% desde 1/1/2026 e 20% desde 1/1/2027;
      - CSLL: 10% só desde 1/4/2026 (o 1º trimestre de 2026 não tem acréscimo) e 20% só desde 1/3/2027. O 1º trimestre de 2027 mistura
        dois percentuais e a lei não diz como fracionar: aqui, proporcional aos meses (janeiro e fevereiro a 10%, março a 20%).
    Antes de 2026 vale a regra de 2026 (o sistema não simula anos anteriores).
    """
    if ano <= 2026:
        return (0.0, 0.10, 0.10, 0.10) if tributo == "csll" else (0.10, 0.10, 0.10, 0.10)
    if ano == 2027 and tributo == "csll":
        return ((2 * 0.10 + 0.20) / 3, 0.20, 0.20, 0.20)
    return (0.20, 0.20, 0.20, 0.20)


def _acrescimo_presuncao(tributo: str, ano: int) -> float:
    """
    Acréscimo anual equivalente: a média dos quatro trimestres. Com receita igual em todos os trimestres, aplicar essa média sobre a
    parcela anual acima de R$ 5 milhões dá o mesmo resultado que o cálculo trimestre a trimestre (limite de R$ 1,25 milhão por trimestre).
    IRPJ: 10% em 2026 e 20% depois. CSLL: 7,5% em 2026, 18,33% em 2027 e 20% depois.
    """
    return sum(_acrescimos_trimestrais(tributo, ano)) / 4.0


def _pp_txt(frac: float) -> str:
    """Fração como percentual em português, até duas casas e sem zeros sobrando: 0.075 -> '7,5%', 0.2 -> '20%'."""
    return f"{frac * 100:.2f}".rstrip("0").rstrip(".").replace(".", ",") + "%"


def nota_acrescimo_presuncao(ano: int) -> str:
    """Frase (em minúsculas, sem ponto final) que explica o acréscimo da presunção no ano, com as datas do IRPJ e da CSLL."""
    ac_csll = _pp_txt(_acrescimo_presuncao("csll", ano))
    if ano <= 2026:
        return (
            "acréscimo de 10% no IRPJ (desde 1º de janeiro de 2026) e de 10% na CSLL, que só o aplica a partir de 1º de abril de 2026 "
            f"(do 2º trimestre em diante), o que equivale a {ac_csll} no ano de 2026 (LC 224/2025)"
        )
    if ano == 2027:
        return (
            "acréscimo de 20% no IRPJ (desde 1º de janeiro de 2027) e de 20% na CSLL, que só o aplica a partir de 1º de março de 2027; "
            "o 1º trimestre de 2027 mistura 10% (janeiro e fevereiro) e 20% (março), fracionado pelos meses porque a lei não diz como, "
            f"o que equivale a {ac_csll} no ano de 2027 (LC 239/2026)"
        )
    return "acréscimo de 20% no IRPJ e na CSLL (LC 239/2026)"


def _presuncao_lp_ponderada(
    faturamento_anual: float | None,
    pres_base: float,
    ano: int,
    tributo: str = "irpj",
) -> float:
    """
    Percentual de presunção do Lucro Presumido ponderado pelo limiar de R$ 5M (R$ 1,25 milhão por trimestre).
    - Até R$ 5M: pres_base sem acréscimo (Lei 9.249/95, Art. 15 e 20)
    - Parcela acima de R$ 5M: pres_base acrescido do percentual do tributo no ano (`_acrescimo_presuncao`:
      IRPJ 10% em 2026 e 20% depois; CSLL 7,5% em 2026 e 18,33% em 2027 por causa das datas de início, 20% depois).
    Retorna a média ponderada entre as duas parcelas.
    """
    if not faturamento_anual or faturamento_anual <= _LIMITE_FAIXA_LP:
        return pres_base
    acrescimo = _acrescimo_presuncao(tributo, ano)
    peso_base = _LIMITE_FAIXA_LP / faturamento_anual
    return pres_base * (1.0 + acrescimo * (1.0 - peso_base))


def _aliquotas_dedutiveis_lucro_real(
    setor: dict,
    aliquota_iss: float | None = None,
    pis_cofins_regime: str | None = None,
) -> float:
    """
    Soma das alíquotas dos tributos sobre a receita que se deduzem para chegar ao lucro real (PIS + COFINS + ISS).
    O ISS é o informado pelo usuário; sem ele, o padrão do setor. Setores de produto não têm ISS (o ICMS não entra aqui).
    """
    pis_r, _, cof_r, _ = _get_pis_cofins(setor, "lucro_real", pis_cofins_regime)
    iss_r = 0.0
    if setor.get("tipo", "servico") == "servico":
        iss_r = aliquota_iss if aliquota_iss is not None else get_iss_padrao(setor)
    return pis_r + cof_r + iss_r


def _tributos_dedutiveis_lucro_real(
    setor: dict,
    base: float,
    valor: float,
    tributos_liquidos_op: float | None,
    aliquota_iss: float | None,
    pis_cofins_regime: str | None,
) -> float:
    """
    Tributos sobre a receita que reduzem o lucro real, em R$, para uma `base` de receita (mês ou ano).

    Com `tributos_liquidos_op` (tributos da operação de `valor` no sistema do período, já líquidos do crédito de entrada, que é
    o que a DRE do estudo mostra), a proporção da operação vale para toda a receita: o lucro real passa a ser o "resultado
    antes do IRPJ/CSLL" da DRE e muda de um período para outro (hoje, ano de referência, 2033), como as despesas são brutas
    e o crédito reduz o tributo. Sem ele, cai na regra antiga: PIS + COFINS + ISS à alíquota cheia, igual em todos os anos.
    """
    if tributos_liquidos_op is not None and valor > 0:
        return base * (tributos_liquidos_op / valor)
    return base * _aliquotas_dedutiveis_lucro_real(setor, aliquota_iss, pis_cofins_regime)


def _calcular_irpj_csll_info(
    regime: str,
    setor: dict,
    valor: float,
    faturamento_anual: float | None,
    faturamento_mensal: float | None = None,
    despesas_mensais: float | None = None,
    ano: int = 2026,
    aliquota_iss: float | None = None,
    pis_cofins_regime: str | None = None,
    tributos_liquidos_op: float | None = None,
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
            tributos_receita = _tributos_dedutiveis_lucro_real(
                setor, faturamento_mensal, valor, tributos_liquidos_op, aliquota_iss, pis_cofins_regime,
            )
            lucro_mensal = faturamento_mensal - despesas_mensais - tributos_receita
            if lucro_mensal <= 0:
                return IrpjCsllInfo(
                    estimavel=True,
                    irpj_estimado=0.0, csll_estimado=0.0,
                    irpj_percentual=0.0, csll_percentual=0.0,
                    adicional_irpj_possivel=False,
                    mensagem_leigo=(
                        f"Com receita de R$ {_br(faturamento_mensal)}/mês, despesas de "
                        f"R$ {_br(despesas_mensais)}/mês e tributos sobre a receita (líquidos do crédito) de "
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
                lucro_real_mensal=round(lucro_mensal, 2),
                tributos_dedutiveis_mensal=round(tributos_receita, 2),
                mensagem_leigo=(
                    f"Lucro real ≈ R$ {_br(lucro_mensal)}/mês (receita R$ {_br(faturamento_mensal)} "
                    f"− despesas R$ {_br(despesas_mensais)} − tributos s/ receita, líquidos do crédito, R$ {_br(tributos_receita)}). "
                    f"IRPJ = 15% × lucro{adic_txt} = R$ {_br(irpj_total)}/mês; "
                    f"CSLL = 9% × lucro = R$ {_br(csll)}/mês. "
                    f"Total IRPJ+CSLL ≈ R$ {_br(irpj_total + csll)}/mês. "
                    f"Estimativa, confirme com seu contador. (A reforma não muda as alíquotas de IRPJ/CSLL, mas os tributos sobre a receita mudam o lucro.)"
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
    base_irpj  = setor.get("presuncao_irpj", _def_irpj)
    base_csll  = setor.get("presuncao_csll", _def_csll)
    acima_5mi  = bool(faturamento_anual and faturamento_anual > _LIMITE_FAIXA_LP)
    pres_irpj  = _presuncao_lp_ponderada(faturamento_anual, base_irpj, ano, "irpj")
    pres_csll  = _presuncao_lp_ponderada(faturamento_anual, base_csll, ano, "csll")
    acresc_pres = _acrescimo_presuncao("irpj", ano) if acima_5mi else 0.0
    acresc_csll = _acrescimo_presuncao("csll", ano) if acima_5mi else 0.0
    # O rótulo vem da presunção legal da atividade (a média com o acréscimo não muda de categoria)
    if base_irpj <= 0.08:
        tipo_label = "comércio/indústria/serv. hospitalares/transp. cargas"
    elif base_irpj <= 0.16:
        tipo_label = "transporte de passageiros"
    else:
        tipo_label = "serviços em geral"

    # Adicional de 10% do IRPJ sobre o lucro presumido acima de R$ 240 mil/ano: entra no IRPJ estimado, como no Comparador e no estudo.
    # Sem o faturamento anual não dá para saber se incide, e o valor fica só com os 15%.
    adicional_pct = 0.0
    if faturamento_anual and faturamento_anual > 0:
        adicional_pct = max(0.0, faturamento_anual * pres_irpj - 240_000.0) * 0.10 / faturamento_anual
    adicional = adicional_pct > 0
    irpj_pct  = pres_irpj * 0.15 + adicional_pct    # 15% da base presumida + adicional
    csll_pct  = pres_csll * 0.09                    # alíquota CSLL 9%
    irpj_val  = round(valor * irpj_pct, 2)
    csll_val  = round(valor * csll_pct, 2)
    total_pct = (irpj_pct + csll_pct) * 100

    def _p2(x: float) -> str:
        return f"{x:.2f}".replace(".", ",")

    adic_txt = (
        f" O IRPJ já inclui o adicional de 10% sobre a parte do lucro presumido acima de R$ 240.000 por ano "
        f"(R$ 20.000 por mês), que soma {_p2(adicional_pct * 100)}% da receita." if adicional else ""
    )
    medias_txt = f"{_pp_txt(pres_irpj)} (IRPJ) e {_pp_txt(pres_csll)} (CSLL)"
    acresc_txt = (
        f" Como o faturamento anual passa de R$ 5 milhões, a parcela acima desse valor tem a presunção acrescida: "
        f"{nota_acrescimo_presuncao(ano)}. A presunção média fica em {medias_txt}."
        if acima_5mi else ""
    )

    return IrpjCsllInfo(
        estimavel=True,
        irpj_estimado=irpj_val,
        csll_estimado=csll_val,
        irpj_percentual=round(irpj_pct * 100, 2),
        csll_percentual=round(csll_pct * 100, 2),
        adicional_irpj_possivel=adicional,
        presuncao_irpj_base=base_irpj,
        presuncao_csll_base=base_csll,
        presuncao_irpj_efetiva=pres_irpj,
        presuncao_csll_efetiva=pres_csll,
        acrescimo_presuncao=acresc_pres,
        acrescimo_presuncao_csll=acresc_csll,
        mensagem_leigo=(
            f"Estimativa para Lucro Presumido ({tipo_label}): IRPJ ≈ {_p2(irpj_pct * 100)}% "
            f"+ CSLL ≈ {_p2(csll_pct * 100)}% = ≈ {_p2(total_pct)}% sobre a receita da operação. "
            f"Base: presunção de {_pp_txt(base_irpj)} (IRPJ) e {_pp_txt(base_csll)} (CSLL) "
            f"conforme RIR/1999 e IN RFB 1.700/2017.{acresc_txt}{adic_txt}"
        ),
    )


def _irpj_csll_detalhe(
    regime: str,
    setor: dict,
    valor: float,
    faturamento_anual: float | None,
    despesas_mensais: float | None,
    ano: int = 2026,
    aliquota_iss: float | None = None,
    pis_cofins_regime: str | None = None,
    tributos_liquidos_op: float | None = None,
) -> dict | None:
    """
    IRPJ e CSLL atribuíveis a uma operação de 'valor', com o passo a passo (bases, percentuais e adicional).
    O total anual é rateado para a operação pela fração (valor / faturamento_anual).
    Retorna None quando não há o que calcular (Simples/MEI, que têm IRPJ/CSLL no DAS; sem faturamento;
    Lucro Real sem despesas informadas).
    `tributos_liquidos_op`: só no Lucro Real, tributos sobre a receita da operação (R$, líquidos do crédito) no sistema do período
    calculado (atual, regime regular de um ano); o lucro real fica igual ao resultado antes do IRPJ/CSLL da DRE.
    Chaves comuns: regime, fracao, irpj, adicional_irpj (já incluído em irpj), csll, total.
    Lucro Presumido: base_irpj, base_csll, pres_irpj, pres_csll (efetivas), pres_irpj_base, pres_csll_base, acrescimo (IRPJ, nominal:
    10% em 2026 e 20% depois), acrescimo_csll (anual equivalente: 7,5% em 2026, 18,33% em 2027, 20% depois; a CSLL começa em abril de
    2026 e em março de 2027) e nota_acrescimo (a frase pronta com as datas). Os três ficam em zero com faturamento até R$ 5 mi.
    Lucro Real: lucro, despesas, tributos_dedutiveis.
    """
    if regime in ("simples_nacional", "mei"):
        return None
    if not faturamento_anual or faturamento_anual <= 0:
        return None

    tipo = setor.get("tipo", "servico")
    fracao = valor / faturamento_anual
    det: dict = {"regime": regime, "fracao": fracao}
    if regime == "lucro_presumido":
        base_irpj = setor.get("presuncao_irpj", 0.08 if tipo == "produto" else 0.32)
        base_csll = setor.get("presuncao_csll", 0.12 if tipo == "produto" else 0.32)
        pres_irpj = _presuncao_lp_ponderada(faturamento_anual, base_irpj, ano, "irpj")
        pres_csll = _presuncao_lp_ponderada(faturamento_anual, base_csll, ano, "csll")
        lucro_irpj = faturamento_anual * pres_irpj
        lucro_csll = faturamento_anual * pres_csll
        adicional_anual = max(0.0, lucro_irpj - 240_000.0) * 0.10
        irpj_anual = lucro_irpj * 0.15 + adicional_anual
        csll_anual = lucro_csll * 0.09
        acima_5mi = faturamento_anual > _LIMITE_FAIXA_LP
        det.update(
            base_irpj=lucro_irpj * fracao, base_csll=lucro_csll * fracao,
            pres_irpj=pres_irpj, pres_csll=pres_csll,
            pres_irpj_base=base_irpj, pres_csll_base=base_csll,
            acrescimo=_acrescimo_presuncao("irpj", ano) if acima_5mi else 0.0,
            acrescimo_csll=_acrescimo_presuncao("csll", ano) if acima_5mi else 0.0,
            nota_acrescimo=nota_acrescimo_presuncao(ano) if acima_5mi else "",
        )
    elif regime == "lucro_real":
        if despesas_mensais is None:
            return None
        tributos_receita_anual = _tributos_dedutiveis_lucro_real(
            setor, faturamento_anual, valor, tributos_liquidos_op, aliquota_iss, pis_cofins_regime,
        )
        lucro_anual = faturamento_anual - despesas_mensais * 12.0 - tributos_receita_anual
        det.update(
            lucro=lucro_anual * fracao, despesas=despesas_mensais * 12.0 * fracao,
            tributos_dedutiveis=tributos_receita_anual * fracao,
        )
        if lucro_anual <= 0:
            adicional_anual = irpj_anual = csll_anual = 0.0
        else:
            adicional_anual = max(0.0, lucro_anual - 240_000.0) * 0.10
            irpj_anual = lucro_anual * 0.15 + adicional_anual
            csll_anual = lucro_anual * 0.09
    else:
        return None

    total = round((irpj_anual + csll_anual) * fracao, 2)
    irpj = round(irpj_anual * fracao, 2)
    det.update(
        irpj=irpj, csll=round(total - irpj, 2), total=total,
        adicional_irpj=round(adicional_anual * fracao, 2),
    )
    return det


def _irpj_csll_por_operacao(
    regime: str,
    setor: dict,
    valor: float,
    faturamento_anual: float | None,
    despesas_mensais: float | None,
    ano: int = 2026,
    aliquota_iss: float | None = None,
    pis_cofins_regime: str | None = None,
    tributos_liquidos_op: float | None = None,
) -> float:
    """
    IRPJ + CSLL atribuível a uma operação de 'valor', para comparar a CARGA TOTAL
    entre regimes (Comparador). O total anual é rateado para a operação pela fração
    (valor / faturamento_anual).

    - Simples/MEI: IRPJ/CSLL já estão no DAS → retorna 0 (não soma de novo).
    - Lucro Presumido: presunção legal (8%/12% produto; 32%/32% serviço) + adicional.
                       Sobre a parcela do faturamento anual acima de R$ 5 mi, a presunção sobe 10% (2026) ou 20% (2027 em diante); na CSLL
                       o acréscimo só começa em abril de 2026 e em março de 2027 (`_acrescimo_presuncao`).
    - Lucro Real: sobre o lucro real (faturamento − despesas − tributos sobre a receita) + adicional 10% > R$ 240k/ano.
                  Com `tributos_liquidos_op` (o que o motor calcula para o sistema do período, líquido do crédito) o lucro real
                  é o resultado antes do IRPJ/CSLL da DRE e acompanha cada período; sem ele, PIS/COFINS/ISS à alíquota cheia
                  (o ISS é o informado ou o padrão do setor). Sem despesas informadas → retorna 0 (não estimável).
    """
    det = _irpj_csll_detalhe(
        regime, setor, valor, faturamento_anual, despesas_mensais, ano, aliquota_iss, pis_cofins_regime,
        tributos_liquidos_op,
    )
    return det["total"] if det else 0.0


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
    Comparativo DAS comum x opção pelo regime regular de IBS e CBS (Simples Híbrido).

    Pela LC 123, Art. 13, §9º (LC 214/2025, Art. 517), quem opta pelo regime regular apura IBS e CBS
    nesse regime e a parcela correspondente sai do DAS (partilha dos Anexos XVIII a XXII). O adquirente
    do regime regular se credita, na compra do optante que não aderiu, de montante equivalente à parcela
    de CBS/IBS do DAS (LC 214/2025, Art. 47, §9º, II) e, na compra de quem aderiu, do IBS e da CBS destacados.
    """
    cron = get_cronograma(ano)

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

    h = calcular_simples_hibrido(valor, setor, cron, ano, faturamento_anual, folha_pagamento_mensal, percentual_credito)
    comp = h["composicao"]
    aliq = comp["aliquota_efetiva"]
    parte_cbs_ibs = comp["cbs_ibs"]
    fator_reducao = 1.0 - setor.get("reducao_aliquota", 0.0)
    detalhes: list[DetalheTributo] = []
    cred_txt = f" × (1 − {int(percentual_credito*100)}% créd.)" if percentual_credito else ""
    red_txt = f" × (1 − {setor['reducao_aliquota']*100:.0f}% red. setorial)" if setor.get("reducao_aliquota") else ""

    v_das = round(h["das_hibrido"], 2)
    detalhes.append(_detalhe(
        "DAS sem a parcela de CBS e IBS",
        aliq - parte_cbs_ibs, v_das,
        "LC 123/2006, Art. 13, §9º; LC 214/2025, Anexos XVIII a XXII (partilha)",
        formula=f"R$ {_br(valor)} × ({aliq*100:.2f}% − {parte_cbs_ibs*100:.2f}% de CBS e IBS) = R$ {_br(v_das)}",
    ))

    cbs_ref = cron.get("cbs_percentual", 0.0) - cron.get("cbs_reducao_transicao_pp", 0.0)
    if cbs_ref > 0:
        cbs_val = round(h["cbs_regular"], 2)
        detalhes.append(_detalhe(
            f"CBS, regime regular ({_aliq_txt(cbs_ref)} ref.)",
            cbs_ref * fator_reducao * (1 - percentual_credito), cbs_val,
            "LC 214/2025, Art. 41, §3º, opção pelo regime regular",
            formula=f"R$ {_br(valor)} × {_aliq_txt(cbs_ref)} (CBS ref.){red_txt}{cred_txt} = R$ {_br(cbs_val)}",
        ))

    ibs_pct = cron.get("ibs_percentual", 0.0)
    if ibs_pct > 0:
        ibs_val = round(h["ibs_regular"], 2)
        detalhes.append(_detalhe(
            f"IBS, regime regular ({_aliq_txt(ibs_pct)} em {ano})",
            ibs_pct * fator_reducao * (1 - percentual_credito), ibs_val,
            "LC 214/2025, Art. 41, §3º, opção pelo regime regular",
            formula=f"R$ {_br(valor)} × {_aliq_txt(ibs_pct)} (IBS ref. do ano){red_txt}{cred_txt} = R$ {_br(ibs_val)}",
        ))

    # ICMS/ISS recolhidos fora do DAS acima do sublimite valem nas duas opções
    extra_fora = total_normal - h["total_normal"]
    if abs(extra_fora) < 0.01:
        extra_fora = 0.0
    total_normal_r = round(total_normal, 2)
    total_por_fora = round(h["total_hibrido"] + extra_fora, 2)
    resultado_pf = ResultadoSistema(
        total=total_por_fora,
        percentual_sobre_valor=round(total_por_fora / valor * 100, 2) if valor > 0 else 0.0,
        detalhes=detalhes,
    )

    return SimplesNacionalComparativo(
        sistema_novo_por_fora=resultado_pf,
        total_normal=total_normal_r,
        total_por_fora=total_por_fora,
        diferenca_custo=round(total_por_fora - total_normal_r, 2),
        credito_cliente_normal=round(h["credito_normal"], 2),
        credito_cliente_por_fora=round(h["credito_hibrido"], 2),
        aviso=(
            "Estimativa: as alíquotas de referência de CBS e IBS são provisórias (Resolução do Senado, Art. 349). "
            "Pela LC 123, Art. 13, §9º, quem opta pelo regime regular tem a parcela de CBS e IBS excluída do DAS "
            "(partilha dos Anexos XVIII a XXII da LC 214/2025) e passa a apurar esses tributos com crédito. "
            "A opção vale por semestre, é irretratável e é feita em setembro ou março (LC 123, Art. 13, §10)."
        ),
        quando_b2c=(
            "O DAS comum costuma ser mais vantajoso nas vendas ao consumidor final (B2C): "
            "o cliente não aproveita crédito de IBS/CBS, então não há ganho competitivo em destacar os tributos."
        ),
        quando_b2b=(
            "A opção pelo regime regular pode compensar nas vendas para empresas (B2B): o comprador do regime "
            "regular se credita do IBS e da CBS destacados, e não apenas do montante equivalente à parcela do DAS "
            "(Art. 47, §9º). O custo adicional pode ser compensado em preço ou volume."
        ),
    )


def _cenario_nao_padrao(setor: dict) -> dict | None:
    """Cenário de enquadramento escolhido pelo usuário quando ele difere do padrão do setor."""
    c = setor.get("cenario_reducao")
    return c if c and not c.get("padrao") else None


def _obs_cenario(setor: dict) -> list[str]:
    c = _cenario_nao_padrao(setor)
    if not c:
        return []
    return [f"Cenário de enquadramento simulado: {c['rotulo']}. {c.get('descricao', '')}".strip()]


def simular(inp: SimulacaoInput) -> SimulacaoComProjecaoOutput:
    _ov = inp.config_overrides
    ov_cron: dict = _ov.cronograma if _ov else {}
    ov_set: dict  = _ov.setores  if _ov else {}
    ov_est: dict  = _ov.estados  if _ov else {}
    icms_uf_resolved = get_icms_uf(inp.uf, ov_est or None)
    setor = get_setor(inp.setor_id, ov_set or None, inp.cenario_reducao, inp.presuncao_lp)
    cron = get_cronograma(inp.ano, ov_cron or None)

    # ── Validação MEI ─────────────────────────────────────────────────────────
    mei_incompativel = False
    mei_motivo: str | None = None

    if inp.regime == "mei":
        ok, motivo = validar_mei(setor, inp.faturamento_anual)
        if not ok:
            mei_incompativel = True
            mei_motivo = motivo

    # Operadoras de planos de saúde: eventos pagos (base por margem, Art. 235) e marca de cooperativa (Arts. 271 e 272)
    eventos = eventos_do_setor(setor, inp.eventos_pagos_mensais)
    cooperativa = cooperativa_do_setor(setor, inp.cooperativa)

    simples_ok, simples_motivo = (True, None)
    if inp.regime == "simples_nacional":
        simples_ok, simples_motivo = validar_simples(setor, inp.faturamento_anual, cooperativa)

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
        eventos_pagos=eventos,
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
    regime_esp = setor.get("regime_especifico") or {}
    if mei_incompativel:
        alerta = f"⛔ MEI não permitido: {mei_motivo}"
    elif not simples_ok:
        alerta = f"⛔ Simples Nacional não permitido: {simples_motivo}"
    elif regime_esp.get("bloquear_simulacao"):
        alerta = (
            f"⛔ {regime_esp.get('nome', 'Regime específico')} ({regime_esp.get('artigos', 'LC 214/2025')}): "
            f"os valores abaixo NÃO representam a carga real. {regime_esp.get('aviso', '')}".strip()
        )
    elif inp.regime in ("simples_nacional", "mei") and inp.ano == 2026:
        alerta = (
            "Em 2026, Simples Nacional e MEI não recolhem IBS/CBS (LC 214/2025, Art. 348, III, c). "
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
    elif regime_esp and not regime_esp.get("modelado", True):
        if base_por_margem(setor):
            alerta = alerta_margem(
                regime_esp.get("nome", "Regime específico"), regime_esp.get("artigos", "LC 214/2025"),
                regime_esp.get("aviso", ""), eventos, cooperativa,
            )
        else:
            alerta = (
                f"⚠️ {regime_esp.get('nome', 'Regime específico')} ({regime_esp.get('artigos', 'LC 214/2025')}): "
                f"o simulador não reproduz todas as regras deste regime. {regime_esp.get('aviso', '')}".strip()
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
            eventos_pagos=eventos,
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
        faturamento_anual=inp.faturamento_anual,
    )

    irpj_csll_info = _calcular_irpj_csll_info(
        inp.regime, setor, inp.valor, inp.faturamento_anual,
        inp.faturamento_mensal, inp.despesas_mensais, inp.ano,
        aliquota_iss=inp.aliquota_iss, pis_cofins_regime=inp.pis_cofins_regime,
        tributos_liquidos_op=novo.total,
    )

    # ── Memória de cálculo (premissas + passos de IRPJ/CSLL) ──────────────────
    iss_setor_aliq = (inp.aliquota_iss if inp.aliquota_iss is not None else get_iss_padrao(setor)) if setor.get("tipo") == "servico" else 0.0
    passos_irpj: list[PassoMemoria] = []
    if (inp.regime == "lucro_real" and irpj_csll_info and irpj_csll_info.estimavel
            and inp.faturamento_mensal and inp.despesas_mensais is not None):
        tributos_m = irpj_csll_info.tributos_dedutiveis_mensal or 0.0   # os mesmos tributos líquidos que a DRE mostra
        lucro = irpj_csll_info.lucro_real_mensal if irpj_csll_info.lucro_real_mensal is not None else (
            inp.faturamento_mensal - inp.despesas_mensais - tributos_m)
        passos_irpj.append(PassoMemoria(
            rotulo="Lucro real mensal",
            formula=(
                f"R$ {_br(inp.faturamento_mensal)} (receita) "
                f"− R$ {_br(inp.despesas_mensais)} (despesas) "
                f"− R$ {_br(tributos_m)} (tributos sobre a receita, líquidos do crédito de entrada) "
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
        cenario_reducao=(_cenario_nao_padrao(setor) or {}).get("rotulo"),
        aliquota_icms_uf=icms_uf_resolved,
        iss_setor=iss_setor_aliq,
        cbs_percentual=cron["cbs_percentual"],
        ibs_percentual=cron["ibs_percentual"],
        icms_fator=cron["icms_fator"],
        iss_fator=cron["iss_fator"],
        pis_cofins_ativo=cron.get("pis_cofins_ativo", False),
        passos_irpj_csll=passos_irpj,
        eventos_pagos_mensais=eventos if base_por_margem(setor) else None,
        cooperativa=cooperativa,
        observacoes=_obs_cenario(setor) + ([
            "Planos de assistência à saúde (Arts. 234 a 243): o IBS e a CBS incidem sobre a margem apurada em base de caixa, isto é, "
            "os recebimentos menos os eventos pagos (Art. 235, II, a). Aqui a base é o valor informado menos os eventos pagos; "
            "PIS, COFINS, ISS e IRPJ/CSLL seguem sobre o valor informado."
        ] if base_por_margem(setor) and eventos > 0 else []) + ([NOTA_COOPERATIVA] if cooperativa else []) + [
            "IBS e CBS são calculados “por fora” (Art. 12, §2º, I): somados ao preço, sobre uma base que exclui ICMS, ISS, PIS e COFINS de 2026 a 2032 (Art. 12, §2º, V). No sistema atual, esses tributos são “por dentro” (embutidos no preço).",
            "Crédito (Arts. 47 a 57): compras e serviços usados na atividade geram crédito de IBS/CBS quando o débito do fornecedor é extinto e há documento fiscal eletrônico. Uso e consumo pessoal não gera (Art. 57); operações com alíquota zero, isenção ou imunidade não geram crédito ao adquirente (Art. 49); fornecedor do Simples gera crédito limitado ao que ele devia no Simples (Art. 47, §9º); quem compra refeições de bares e restaurantes não toma crédito (Art. 276).",
            "Em 2026 (Arts. 343 e 346), CBS de 0,9% e IBS de 0,1% são simbólicos: o recolhimento é dispensado a quem cumprir as obrigações acessórias (Art. 348, §1º) e, quando devido, é compensado com PIS/COFINS (Art. 348, I). Não aumentam a carga real.",
            "IRPJ e CSLL incidem sobre o lucro (mensal/anual) e NÃO entram no comparativo da reforma, ela não altera esses tributos.",
            f"Alíquotas de referência de IBS/CBS são provisórias: CBS {_aliq_txt(get_cronograma(2033)['cbs_percentual'])} + IBS {_aliq_txt(get_cronograma(2033)['ibs_percentual'])} = {_aliq_txt(_aliquota_referencia_total_pct() / 100)} (fixadas por Resolução do Senado, Arts. 18 e 349; a CBS de 2027 foi fixada em 10,5% em 9/12/2026 (PRS 76/2026), abaixo dos 11,3% calculados pelo TCU, e as demais são projeções).",
        ] + ([
            "Zona Franca de Manaus e Áreas de Livre Comércio (LC 214/2025, Arts. 439 a 470): os benefícios (por exemplo "
            "alíquota zero na venda a contribuinte habilitado, Art. 445, crédito presumido de IBS e IPI zero, Art. 454) "
            "não são simulados, pois dependem de habilitação na Suframa e do tipo de operação."
        ] if inp.uf.upper() == "AM" else []),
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
    setor = get_setor(inp.setor_id, ov_set or None, inp.cenario_reducao)
    cron_markup = get_cronograma(inp.ano, ov_cron or None)

    # Os tributos são arredondados a centavos; sobre R$ 1,00 isso distorceria a carga em até 0,5 ponto
    # percentual. Calcula-se sobre uma referência grande e divide-se por ela para obter a fração do preço.
    ref = 100_000.0

    # Carga tributária atual
    atual = calcular_sistema_atual(
        ref, inp.regime, setor, inp.uf, inp.faturamento_anual,
        folha_pagamento_mensal=inp.folha_pagamento_mensal,
        percentual_credito=inp.percentual_credito_entrada,
        aliquota_iss=inp.aliquota_iss,
        pis_cofins_regime=inp.pis_cofins_regime,
        _icms_uf=icms_uf_resolved,
    )
    carga_atual = atual.total / ref

    # Carga tributária nova
    novo = calcular_sistema_novo(
        ref, inp.regime, setor, inp.uf, inp.ano,
        inp.percentual_credito_entrada, inp.faturamento_anual,
        folha_pagamento_mensal=inp.folha_pagamento_mensal,
        aliquota_iss=inp.aliquota_iss,
        pis_cofins_regime=inp.pis_cofins_regime,
        _cron=cron_markup,
        _icms_uf=icms_uf_resolved,
    )
    carga_nova = novo.total / ref

    # CBS e IBS são "por fora" (LC 214/2025, Art. 12, §2º, I): não entram no divisor do markup.
    # O vendedor forma o preço sem incluí-los; o comprador os paga separadamente via Split Payment.
    cbs_ibs_total = sum(
        d.valor for d in novo.detalhes
        if not d.informativo and (d.nome.startswith("CBS") or d.nome.startswith("IBS"))
    ) / ref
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
        "⚠️ Split Payment: no novo sistema, o prestador de serviço de pagamento separa o IBS/CBS "
        "destacado na nota e o recolhe ao governo no momento da liquidação financeira (Arts. 31 a 35). "
        "O imposto deixa de passar pelo seu caixa até o vencimento, o que reduz o capital de giro. "
        "Considere esse efeito no planejamento de caixa."
    )

    # Escala detalhes (calculados sobre 1.0) para o PV real
    def _escalar(detalhes, pv):
        scaled = []
        for d in detalhes:
            scaled.append(DetalheTributo(
                nome=d.nome,
                aliquota_aplicada=d.aliquota_aplicada,
                valor=round(d.valor / ref * pv, 2),
                base_legal=d.base_legal,
                formula=d.formula,
                valor_bruto=round(d.valor_bruto / ref * pv, 2) if d.valor_bruto is not None else None,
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
