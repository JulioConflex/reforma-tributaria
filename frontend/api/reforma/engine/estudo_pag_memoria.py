"""
Seção "Memória de Cálculo" do estudo em HTML.

Objetivo: o cliente (e o contador dele) conseguir refazer cada valor do estudo. Mostra as premissas, os
parâmetros legais do ano, o passo a passo de cada tributo (com o CBS/IBS bruto, o crédito e o valor a pagar),
o IRPJ/CSLL, a tabela "de cada R$ 100 faturados", as observações legais e um glossário.
"""
from __future__ import annotations

from .estudo_base import (
    _esc, _br, _n, _pct, _pct_ref, _wrap, _sec, _ptbr, _ref_plena, _fmt_ref_pct, REGIME_LABEL, REGIME_COLOR,
)
from .estudo_dados import (
    ANO_PLENO, FAMILIA_LABEL, FAMILIAS_ORDEM, composicao_pct, familia,
)
from .estudo_textos import _txt_credito

_TH = ("font-size:8.5px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:#9BA8C2;"
       "padding:6px 8px;border-bottom:2px solid #DCE3EF;text-align:left;")
_TD = "font-size:10px;color:#3D4559;padding:7px 8px;border-bottom:1px solid #F0F3F8;vertical-align:top;line-height:1.5;"


def _lbl(rg: str) -> str:
    return REGIME_LABEL.get(rg, rg)


def _rs(v: float) -> str:
    return _br(v)


def _titulo_bloco(texto: str, sub: str = "") -> str:
    sub_h = f'<div style="font-size:9px;color:#9BA8C2;margin-top:2px">{sub}</div>' if sub else ""
    return (
        f'<div style="margin-bottom:6px"><div style="font-size:11px;font-weight:700;color:#0A2540">{_esc(texto)}</div>{sub_h}</div>'
    )


def _cartao(titulo: str, corpo: str, borda: str = "#DCE3EF", fundo: str = "#F5F7FC", cor: str = "#334E6E") -> str:
    return (
        f'<div style="background:{fundo};border:1px solid {borda};border-radius:10px;padding:11px 15px">'
        f'<div style="font-size:9px;font-weight:700;letter-spacing:.09em;text-transform:uppercase;color:{cor};margin-bottom:4px">{_esc(titulo)}</div>'
        f'<div style="font-size:10px;color:#3D4559;line-height:1.7">{corpo}</div></div>'
    )


def _pct_frac(frac: float, casas: int = 2) -> str:
    return _pct(frac * 100) if casas == 2 else (f"{frac * 100:.{casas}f}".replace(".", ",") + "%")


# ─── Página 1: premissas e parâmetros ────────────────────────────────────

def _itens_premissas(dados) -> list:
    """Pares (rótulo, valor) dos dados informados, em ordem de leitura."""
    rp = dados.regimes[dados.principal]
    ent, res = rp.entrada, rp.res
    mc = res.memoria_calculo
    itens = [
        ("Regime simulado", _lbl(dados.principal)),
        ("Setor de atividade", res.setor_nome),
        ("UF", f"{res.uf}" + (f" (ICMS {_pct_frac(mc.aliquota_icms_uf, 1)})" if mc and mc.aliquota_icms_uf else "")),
        ("Ano de referência", str(dados.ano)),
        ("Base da operação, por mês", _rs(dados.valor)),
    ]
    if dados.faturamento_anual:
        itens.append(("Faturamento anual", _rs(dados.faturamento_anual)))
    if mc and mc.eventos_pagos_mensais:
        itens.append(("Eventos pagos, por mês", _rs(mc.eventos_pagos_mensais)))
    if mc and mc.cooperativa:
        itens.append(("Operadora cooperativa", "sim (Arts. 271 e 272)"))
    itens.append(("Despesas mensais", _rs(ent.despesas_mensais) if ent.despesas_mensais else "não informadas"))
    if ent.folha_pagamento_mensal:
        itens.append(("Folha de pagamento mensal", _rs(ent.folha_pagamento_mensal)))
    if ent.aliquota_iss:
        itens.append(("ISS informado", _pct_frac(ent.aliquota_iss, 2)))
    elif mc and mc.iss_setor:
        itens.append(("ISS padrão do setor", _pct_frac(mc.iss_setor, 2)))
    lp = dados.regimes.get("lucro_presumido")
    det_lp = lp.ic_detalhe() if lp is not None else None
    if det_lp:
        origem = "informada" if lp.setor.get("presuncao_lp_escolhida") else "padrão do setor"
        itens.append((
            "Presunção do Lucro Presumido",
            f"{_pct_exato(det_lp['pres_irpj_base'])} (IRPJ) e {_pct_exato(det_lp['pres_csll_base'])} (CSLL), {origem}",
        ))
    if mc:
        red = _pct_frac(mc.reducao_setor, 2)
        if mc.cenario_reducao:
            red += f" ({mc.cenario_reducao})"
        itens.append(("Redução setorial de CBS/IBS", red))
    return itens


def _grade_premissas(dados) -> str:
    cel_estilo = "border:1px solid #E6EBF4;border-radius:8px;padding:7px 10px;min-width:0"
    rot_estilo = "font-size:8px;font-weight:600;letter-spacing:.07em;text-transform:uppercase;color:#9BA8C2"
    val_estilo = "font-size:10.5px;font-weight:700;color:#0A2540;margin-top:2px;line-height:1.35"
    celulas = "".join(
        f'<div style="{cel_estilo}"><div style="{rot_estilo}">{_esc(r)}</div><div style="{val_estilo}">{_esc(v)}</div></div>'
        for r, v in _itens_premissas(dados)
    )
    credito = (
        f'<div style="{cel_estilo};grid-column:1 / -1;background:#F3FAFF;border-color:#B6D0EE">'
        f'<div style="{rot_estilo}">Crédito de entrada</div>'
        f'<div style="{val_estilo}">{_esc(_txt_credito(dados))}</div>'
        f'<div style="font-size:9px;color:#6B7592;margin-top:2px">Parte do CBS/IBS devido nas vendas que é abatida pelos créditos das compras.</div></div>'
    )
    nota = (
        '<div style="font-size:9px;color:#9BA8C2;line-height:1.6;margin-top:6px">'
        'Faturamento anual: enquadramento e adicional de IRPJ · Despesas: IRPJ/CSLL do Lucro Real · Folha: Fator R do Simples · UF: ICMS.</div>'
    )
    return f'<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:7px">{celulas}{credito}</div>{nota}'


def _linhas_parametros(dados) -> list:
    rp = dados.regimes[dados.principal]
    mc = rp.res.memoria_calculo
    if not mc:
        return []
    ano = dados.ano
    cbs_pl, ibs_pl = _ref_plena()
    fase = (mc.ibs_percentual * 100 / ibs_pl) if ibs_pl else 0.0
    linhas = [
        ("CBS (referência)", _pct_ref(mc.cbs_percentual * 100), "Contribuição federal que substitui PIS e COFINS (alíquota provisória)"),
        ("IBS no ano", _pct_ref(mc.ibs_percentual * 100),
         (f"{_fmt_ref_pct(fase)} da alíquota plena de {_pct_ref(ibs_pl)}; entra aos poucos de 2029 a 2033 (provisória)" if ano >= 2029
          else f"Alíquota de teste até 2028; a alíquota plena de {_pct_ref(ibs_pl)} é atingida em 2033 (provisória)")),
        ("ISS ainda vigente", _fmt_ref_pct(mc.iss_fator), "Parcela do ISS atual cobrada no ano; reduz até ser extinto em 2033"),
        ("ICMS ainda vigente", _fmt_ref_pct(mc.icms_fator), "Parcela do ICMS atual cobrada no ano; mesma transição do ISS"),
        ("PIS/COFINS", "ainda vigentes" if mc.pis_cofins_ativo else "substituídos pela CBS",
         "A CBS substitui PIS e COFINS a partir de 2027"),
    ]
    return linhas


def _tabela_simples(linhas: list, cols: tuple) -> str:
    cab = "".join(f'<th style="{_TH}">{_esc(c)}</th>' for c in cols)
    compacto = "padding:5px 8px;"
    corpo = ""
    for l in linhas:
        corpo += (
            f'<tr><td style="{_TD}{compacto}font-weight:600;color:#0A2540;width:132px">{_esc(l[0])}</td>'
            f'<td style="{_TD}{compacto}font-weight:600;width:108px">{_esc(l[1])}</td>'
            f'<td style="{_TD}{compacto}color:#6B7592;font-size:9.5px">{_esc(l[2])}</td></tr>'
        )
    return f'<table style="width:100%;border-collapse:collapse;table-layout:fixed"><thead><tr>{cab}</tr></thead><tbody>{corpo}</tbody></table>'


def _roteiro(dados) -> str:
    """Resumo em linhas: do valor da operação à carga total, para o regime simulado."""
    rp = dados.regimes[dados.principal]
    res = rp.res
    v = dados.valor

    def _lista(sistema) -> str:
        itens = [d for d in sistema.detalhes if not d.informativo and not d.separador]
        if len(itens) == 1:
            return _ptbr(itens[0].nome).split(',')[0].split(' (')[0]
        return " + ".join(f"{_ptbr(d.nome).split(',')[0].split(' (')[0]} {_rs(d.valor)}" for d in itens) or "sem tributos sobre a receita"

    passos = [
        ("1", "Base", f"Receita da operação: <strong>{_esc(_rs(v))}</strong> por mês."),
        ("2", "Sistema atual", f"{_esc(_lista(res.sistema_atual))} = <strong>{_esc(_rs(res.sistema_atual.total))}</strong> ({_esc(_pct(res.sistema_atual.percentual_sobre_valor))})."),
        ("3", f"Regime regular do IBS e CBS ({dados.ano})", f"{_esc(_lista(res.sistema_novo))} = <strong>{_esc(_rs(res.sistema_novo.total))}</strong> ({_esc(_pct(res.sistema_novo.percentual_sobre_valor))})."),
        ("4", "IRPJ e CSLL", (
            (f"<strong>{_esc(_rs(rp.ic_op))}</strong> ({_esc(_pct(rp.pct(rp.ic_op)))}), os mesmos nos dois sistemas."
             if abs(rp.ic_op - rp.ic_hoje) < 0.005 else
             f"Hoje <strong>{_esc(_rs(rp.ic_hoje))}</strong> ({_esc(_pct(rp.pct(rp.ic_hoje)))}); em {dados.ano} <strong>{_esc(_rs(rp.ic_op))}</strong> "
             f"({_esc(_pct(rp.pct(rp.ic_op)))}), " + (
                 "porque o lucro real acompanha os tributos sobre a receita de cada sistema (receita, menos despesas, menos esses tributos)."
                 if dados.principal == "lucro_real" else
                 "pelo acréscimo da presunção acima de R$ 5 milhões (LC 224/2025 e LC 239/2026).")) if rp.ic_op > 0.004 else
            "Já incluídos no DAS." if dados.principal in ("simples_nacional", "mei") else
            "Não estimados (despesas não informadas)."
        )),
        ("5", "Carga total", f"Hoje <strong>{_esc(_rs(rp.carga_atual))}</strong> ({_esc(_pct(rp.pct(rp.carga_atual)))}); "
                             f"em {dados.ano} <strong>{_esc(_rs(rp.carga_novo))}</strong> ({_esc(_pct(rp.pct(rp.carga_novo)))})."),
    ]
    linhas = ""
    for n, rot, txt in passos:
        linhas += (
            f'<div style="display:flex;gap:10px;align-items:flex-start;padding:5px 0;border-bottom:1px solid #F0F3F8">'
            f'<div style="min-width:20px;height:20px;border-radius:50%;background:#0A2540;color:white;font-size:9px;font-weight:700;display:flex;align-items:center;justify-content:center">{n}</div>'
            f'<div style="width:104px;font-size:10px;font-weight:700;color:#0A2540;padding-top:2px">{_esc(rot)}</div>'
            f'<div style="flex:1;font-size:10px;color:#3D4559;line-height:1.55;padding-top:2px">{txt}</div></div>'
        )
    return linhas


def _pagina_premissas(empresa: str, dados) -> str:
    intro = _cartao(
        "Como ler esta seção",
        "Todo valor deste estudo pode ser refeito a partir do que está aqui. O estudo compara o <strong>sistema atual</strong> "
        "(tributos vigentes hoje) com o <strong>regime regular do IBS e CBS</strong> (regras da LC 214/2025 no ano de referência; no Simples e no MEI, o IBS e a CBS ficam dentro do DAS), sempre sobre a mesma "
        "base da operação. Para cada tributo há a fórmula, a base legal e o valor; no CBS e no IBS aparecem o débito bruto, o crédito de entrada "
        "e o valor a pagar.",
    )
    param = _linhas_parametros(dados)
    param_h = (
        _titulo_bloco(f"Parâmetros legais em {dados.ano}", "Alíquotas de referência provisórias, sujeitas a alteração (Resolução do Senado Federal)") +
        _tabela_simples(param, ("Parâmetro", "Valor", "O que significa"))
    ) if param else ""
    corpo = (
        _sec("memoria", "Memória de Cálculo", "Premissas, fórmulas e passo a passo de cada valor") +
        intro +
        _titulo_bloco("Dados informados e premissas") +
        _grade_premissas(dados) +
        param_h +
        _titulo_bloco(f"O cálculo em cinco passos: {_lbl(dados.principal)}", "Resumo do regime simulado; os detalhes estão nas próximas páginas") +
        f'<div>{_roteiro(dados)}</div>'
    )
    return _wrap(corpo, empresa)


# ─── Páginas de regime: passo a passo ────────────────────────────────────

def _celula_valor(d, valor_op: float) -> str:
    pct = _pct(d.valor / valor_op * 100) if valor_op else ""
    if d.separador:
        return (f'<td style="{_TD}text-align:right;white-space:nowrap;color:#6B7592"><div>{_esc(_n(d.valor))}</div>'
                f'<div style="font-size:8.5px;color:#9BA8C2">base de cálculo</div></td>')
    if d.informativo:
        return (f'<td style="{_TD}text-align:right;white-space:nowrap;color:#9BA8C2"><div>({_esc(_n(d.valor))})</div>'
                f'<div style="font-size:8.5px">não soma ao total</div></td>')
    return (f'<td style="{_TD}text-align:right;white-space:nowrap"><div style="font-weight:700;color:#0A2540">{_esc(_n(d.valor))}</div>'
            f'<div style="font-size:8.5px;color:#9BA8C2">{pct} da base</div></td>')


def _linhas_tributos(sistema, valor_op: float, credito: float, cor: str) -> str:
    saida = ""
    for d in sistema.detalhes:
        estilo = "color:#9BA8C2;font-style:italic;" if d.informativo else ("background:#F9FAFB;" if d.separador else "")
        rot = _esc(_ptbr(d.nome))
        if d.separador:
            rot = f'<span style="color:#6B7592">{rot}</span>'
        saida += (
            f'<tr style="{estilo}">'
            f'<td style="{_TD}font-weight:600;color:{"#9BA8C2" if d.informativo else "#0A2540"};width:118px">{rot}</td>'
            f'<td style="{_TD}{estilo}">{_esc(_ptbr(d.formula or ""))}</td>'
            f'<td style="{_TD}font-size:8.5px;color:#9BA8C2;width:132px">{_esc(_ptbr(d.base_legal or ""))}</td>'
            f'{_celula_valor(d, valor_op)}</tr>'
        )
        if d.valor_bruto is not None and not d.informativo and credito >= 0:
            cred_rs = d.valor_bruto - d.valor
            saida += (
                f'<tr><td style="{_TD}border-bottom:1px solid #F0F3F8;padding:0 8px 7px"></td>'
                f'<td colspan="3" style="{_TD}padding:4px 8px 7px;background:#F3FAFF;border-radius:0 0 6px 6px;font-size:9.5px;color:#334E6E">'
                f'Débito bruto <strong>{_esc(_rs(d.valor_bruto))}</strong> &nbsp;−&nbsp; crédito de entrada ({_esc(_fmt_ref_pct(credito))}) '
                f'<strong>{_esc(_rs(cred_rs))}</strong> &nbsp;=&nbsp; a pagar <strong>{_esc(_rs(d.valor))}</strong></td></tr>'
            )
    return saida


def _tabela_sistema(titulo: str, sub: str, sistema, valor_op: float, credito: float, cor: str) -> str:
    cab = (
        f'<th style="{_TH}">Tributo</th><th style="{_TH}">Como foi calculado</th>'
        f'<th style="{_TH}">Base legal</th><th style="{_TH}text-align:right">R$</th>'
    )
    total = (
        f'<tr style="background:#F5F7FC"><td style="{_TD}font-weight:700;color:#0A2540" colspan="3">Total ({_esc(titulo.lower())})</td>'
        f'<td style="{_TD}text-align:right;font-weight:800;color:{cor};white-space:nowrap">{_esc(_n(sistema.total))}'
        f'<div style="font-size:8.5px;font-weight:600;color:#9BA8C2">{_esc(_pct(sistema.percentual_sobre_valor))} da base</div></td></tr>'
    )
    return (
        _titulo_bloco(titulo, sub) +
        f'<table style="width:100%;border-collapse:collapse;table-layout:fixed"><thead><tr>{cab}</tr></thead>'
        f'<tbody>{_linhas_tributos(sistema, valor_op, credito, cor)}{total}</tbody></table>'
    )


def _bloco_fator_r(res) -> str:
    fr = res.fator_r_info
    if not fr or not fr.aplicavel:
        return ""
    return _cartao(
        "Fator R (Simples Nacional)",
        _esc(_ptbr(fr.mensagem)) +
        (f' Anexo aplicado: <strong>{_esc(fr.anexo_usado)}</strong>.' if fr.anexo_usado else ""),
        "#B6D0EE", "#EEF5FF", "#1A4F9C",
    )


def _bloco_simples_por_fora(res) -> str:
    sp = res.simples_por_fora
    if not sp:
        return ""
    return _cartao(
        "Simples Nacional: recolher CBS e IBS por fora do DAS",
        f'No modelo híbrido, a empresa pode optar por recolher CBS e IBS no regime regular, fora do DAS, o que gera crédito integral ao comprador B2B. '
        f'Custo estimado: <strong>{_esc(_rs(sp.total_normal))}</strong> dentro do DAS contra <strong>{_esc(_rs(sp.total_por_fora))}</strong> por fora '
        f'(diferença de {_esc(_rs(abs(sp.diferenca_custo)))}). Crédito aproveitado pelo cliente B2B: {_esc(_rs(sp.credito_cliente_normal))} '
        f'contra {_esc(_rs(sp.credito_cliente_por_fora))}. {_esc(_ptbr(sp.aviso))}',
        "#FDE68A", "#FFFBEB", "#92400E",
    )


def _pagina_regime(empresa: str, dados, rg: str, papel: str, cont: bool) -> str:
    rgd = dados.regimes[rg]
    res = rgd.res
    cor = REGIME_COLOR.get(rg, "#334E6E")
    cab = _sec("memoria", "Memória de Cálculo", cont=True)
    titulo = (
        f'<div style="display:flex;align-items:center;gap:10px">'
        f'<div style="font-size:15px;font-weight:800;color:{cor}">{_esc(_lbl(rg))}</div>'
        f'<div style="font-size:9px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:#6B7592;'
        f'background:#F0F3F8;border-radius:4px;padding:2px 7px">{_esc(papel)}</div>'
        f'<div style="flex:1"></div>'
        f'<div style="font-size:9.5px;color:#9BA8C2">Base {_esc(_rs(dados.valor))} por mês'
        + (f' · crédito {_esc(_fmt_ref_pct(rgd.credito))}' if rg in ("lucro_presumido", "lucro_real") else '')
        + '</div></div>'
    )
    corpo = (
        cab + titulo +
        _tabela_sistema("Sistema atual", "Tributos vigentes hoje sobre a receita", res.sistema_atual, dados.valor, rgd.credito, cor) +
        _tabela_sistema(f"Regime regular do IBS e CBS em {dados.ano}", "Regras da LC 214/2025 aplicadas ao ano de referência", res.sistema_novo, dados.valor, rgd.credito, cor) +
        _bloco_fator_r(res) +
        _bloco_simples_por_fora(res)
    )
    return _wrap(corpo, empresa)


# ─── Página: IRPJ/CSLL e cada R$ 100 ─────────────────────────────────────

def _pct_exato(frac: float) -> str:
    """Fração como percentual sem zeros à direita: 0,08 -> 8%; 0,0948 -> 9,48%."""
    return (f"{frac * 100:.2f}".rstrip("0").rstrip(".")).replace(".", ",") + "%"


def _passos_irpj(dados, rg: str) -> str:
    rgd = dados.regimes[rg]
    res = rgd.res
    cor = REGIME_COLOR.get(rg, "#334E6E")
    cab = f'<div style="font-size:10.5px;font-weight:700;color:{cor};margin-bottom:5px">{_esc(_lbl(rg))}</div>'
    if rg in ("simples_nacional", "mei"):
        return cab + '<div style="font-size:10px;color:#6B7592;line-height:1.6">O IRPJ e a CSLL já estão dentro do DAS. A empresa não os paga separadamente.</div>'
    ii = res.irpj_csll_info
    mc = res.memoria_calculo
    linhas = ""
    if rg == "lucro_real" and mc and mc.passos_irpj_csll:
        for p in mc.passos_irpj_csll:
            linhas += (
                f'<tr><td style="{_TD}font-weight:600;color:#0A2540;width:110px">{_esc(_ptbr(p.rotulo))}</td>'
                f'<td style="{_TD}">{_esc(_ptbr(p.formula))}</td>'
                f'<td style="{_TD}text-align:right;font-weight:700;white-space:nowrap">{_esc(_n(p.valor))}</td></tr>'
            )
        det_h, det_r, det_p = rgd.ic_detalhe(periodo="hoje"), rgd.ic_detalhe(periodo="ref"), rgd.ic_detalhe(periodo=ANO_PLENO)
        por_periodo = ""
        if det_h and det_r and det_p:
            por_periodo = (
                f' Por período: hoje, lucro de {_esc(_rs(det_h["lucro"]))} e IRPJ/CSLL de <strong>{_esc(_rs(det_h["total"]))}</strong>; '
                f'em {dados.ano}, lucro de {_esc(_rs(det_r["lucro"]))} e IRPJ/CSLL de <strong>{_esc(_rs(det_r["total"]))}</strong>; '
                f'em {ANO_PLENO}, lucro de {_esc(_rs(det_p["lucro"]))} e IRPJ/CSLL de <strong>{_esc(_rs(det_p["total"]))}</strong>.'
            )
        extra = ('<div style="font-size:9px;color:#6B7592;line-height:1.55;margin-top:5px">O lucro real é a receita menos as despesas menos os tributos '
                 'sobre a receita do período, líquidos do crédito de entrada (as despesas informadas são tratadas como brutas, com os tributos das '
                 'compras embutidos). Como esses tributos mudam com a reforma, o lucro e o IRPJ/CSLL mudam junto.' + por_periodo +
                 ' O lucro real definitivo depende da escrituração contábil da empresa.</div>')
    elif rg == "lucro_real":
        linhas = ""
        extra = ('<div style="font-size:10px;color:#9A3412;line-height:1.6">As despesas mensais não foram informadas, então o IRPJ/CSLL do Lucro Real '
                 'não foi estimado. Informe as despesas no simulador para completar a comparação.</div>')
    else:
        # Lucro Presumido: base presumida, IRPJ, adicional e CSLL (valores exatos, os mesmos da comparação)
        extra = ""
        det = rgd.ic_detalhe()
        if det:
            irpj_15 = det["irpj"] - det["adicional_irpj"]
            fat = rgd.faturamento_anual or 0.0
            ponderacao = ""
            if det["acrescimo"] > 0 and fat > 0:
                pb_i, pb_c = det["pres_irpj_base"], det["pres_csll_base"]
                ac_i, ac_c = det["acrescimo"], det["acrescimo_csll"]
                ponderacao = (
                    f'<br><span style="color:#6B7592">Os percentuais legais da atividade são {_pct_exato(pb_i)} (IRPJ) e {_pct_exato(pb_c)} (CSLL) '
                    f'até R$ 5 milhões de receita no ano (R$ 1,25 milhão por trimestre). Sobre a parcela acima disso (R$ {_n(fat - 5_000_000.0, 0)} de um '
                    f'faturamento de R$ {_n(fat, 0)}) a presunção passa a {_pct_exato(pb_i * (1 + ac_i))} no IRPJ e, em média no ano, {_pct_exato(pb_c * (1 + ac_c))} na CSLL: '
                    f'{_esc(det["nota_acrescimo"])}. '
                    f'A média ponderada pela receita é a presunção usada acima.</span>'
                )
            limite_adic = 240_000.0 * det["fracao"]
            linhas = (
                f'<tr><td style="{_TD}font-weight:600;color:#0A2540;width:110px">Presunção</td>'
                f'<td style="{_TD}">A receita de {_esc(_rs(dados.valor))} é tratada como lucro na proporção de {_esc(_pct_exato(det["pres_irpj"]))} (IRPJ) '
                f'e {_esc(_pct_exato(det["pres_csll"]))} (CSLL), independentemente do resultado real.{ponderacao}</td>'
                f'<td style="{_TD}text-align:right">&nbsp;</td></tr>'
                f'<tr><td style="{_TD}font-weight:600;color:#0A2540">IRPJ (15%)</td>'
                f'<td style="{_TD}">15% × {_esc(_rs(det["base_irpj"]))} (base presumida do IRPJ)</td>'
                f'<td style="{_TD}text-align:right;font-weight:700;white-space:nowrap">{_esc(_n(irpj_15))}</td></tr>'
                f'<tr><td style="{_TD}font-weight:600;color:#0A2540">Adicional de IRPJ (10%)</td>'
                f'<td style="{_TD}">10% × ({_esc(_rs(det["base_irpj"]))} − {_esc(_rs(limite_adic))} de limite do adicional por mês)'
                f'{"" if det["adicional_irpj"] > 0 else " (não incide neste caso)"}</td>'
                f'<td style="{_TD}text-align:right;font-weight:700;white-space:nowrap">{_esc(_n(det["adicional_irpj"]))}</td></tr>'
                f'<tr><td style="{_TD}font-weight:600;color:#0A2540">CSLL (9%)</td>'
                f'<td style="{_TD}">9% × {_esc(_rs(det["base_csll"]))} (base presumida da CSLL)</td>'
                f'<td style="{_TD}text-align:right;font-weight:700;white-space:nowrap">{_esc(_n(det["csll"]))}</td></tr>'
            )
    total = ""
    if rgd.ic_estimavel and rgd.ic_op > 0.004:
        total = (
            f'<tr style="background:#F5F7FC"><td style="{_TD}font-weight:700;color:#0A2540" colspan="2">Total de IRPJ e CSLL por mês '
            f'({_esc(_pct(rgd.pct(rgd.ic_op)))} da base)</td>'
            f'<td style="{_TD}text-align:right;font-weight:800;color:{cor};white-space:nowrap">{_esc(_n(rgd.ic_op))}</td></tr>'
        )
    tabela = (
        f'<table style="width:100%;border-collapse:collapse;table-layout:fixed"><tbody>{linhas}{total}</tbody></table>'
        if linhas else ""
    )
    return cab + tabela + extra


def _tabela_cem(dados, rg: str) -> str:
    """De cada R$ 100 da operação, quanto vai para cada tributo, hoje, no ano de referência e em 2033."""
    rgd = dados.regimes[rg]
    cor = REGIME_COLOR.get(rg, "#334E6E")
    periodos = (("hoje", "Hoje"), ("ref", str(dados.ano)), ("pleno", str(ANO_PLENO)))
    comps = {k: dict(composicao_pct(rgd, k)) for k, _ in periodos}
    fams = [f for f in list(FAMILIAS_ORDEM) + ["outros"] if any(comps[k].get(f, 0.0) > 0.0049 for k, _ in periodos)]
    cab = f'<th style="{_TH}">Tributo</th>' + "".join(f'<th style="{_TH}text-align:right">{_esc(r)}</th>' for _, r in periodos)
    linhas = ""
    for f in fams:
        linhas += f'<tr><td style="{_TD}">{_esc(FAMILIA_LABEL.get(f, "Outros"))}</td>'
        for k, _ in periodos:
            v = comps[k].get(f, 0.0)
            linhas += f'<td style="{_TD}text-align:right;font-variant-numeric:tabular-nums">{"" if v <= 0.0049 else _esc("R$ " + _n(v))}</td>'
        linhas += '</tr>'
    tot = {k: sum(v for v in comps[k].values()) for k, _ in periodos}
    linhas += (
        f'<tr style="background:#F5F7FC"><td style="{_TD}font-weight:700;color:#0A2540">Carga total</td>'
        + "".join(f'<td style="{_TD}text-align:right;font-weight:800;color:{cor};font-variant-numeric:tabular-nums">R$ {_esc(_n(tot[k]))}</td>' for k, _ in periodos)
        + '</tr>'
    )
    ent = rgd.entrada
    if dados.despesas_informadas and ent.despesas_mensais and dados.valor:
        desp = ent.despesas_mensais / dados.valor * 100
        linhas += f'<tr><td style="{_TD}color:#6B7592">Despesas informadas</td>' + "".join(
            f'<td style="{_TD}text-align:right;color:#6B7592;font-variant-numeric:tabular-nums">R$ {_esc(_n(desp))}</td>' for _ in periodos) + '</tr>'
        def _cor_sobra(k: str) -> str:
            # sobra negativa (tributos e despesas maiores que o faturamento) em vermelho, nunca em verde
            return "#C0392B" if 100 - tot[k] - desp < 0 else "#1A6B3C"
        linhas += (
            f'<tr><td style="{_TD}font-weight:700;color:#1A6B3C">Sobra para a empresa</td>'
            + "".join(f'<td style="{_TD}text-align:right;font-weight:700;color:{_cor_sobra(k)};font-variant-numeric:tabular-nums">{_esc(_br(100 - tot[k] - desp))}</td>' for k, _ in periodos)
            + '</tr>'
        )
    return (
        f'<div style="flex:1;min-width:0"><div style="font-size:10.5px;font-weight:700;color:{cor};margin-bottom:5px">{_esc(_lbl(rg))}</div>'
        f'<table style="width:100%;border-collapse:collapse"><thead><tr>{cab}</tr></thead><tbody>{linhas}</tbody></table></div>'
    )


def _pagina_irpj_cem(empresa: str, dados) -> str:
    principal, melhor = dados.principal, dados.melhor()
    regs = [principal] + ([melhor] if melhor != principal else [])
    # IRPJ/CSLL: mostra os regimes que têm base de cálculo própria (LP e LR) e o simulado
    regs_ic = [r for r in ("lucro_presumido", "lucro_real") if r in dados.regimes]
    if principal in ("simples_nacional", "mei") and principal not in regs_ic:
        regs_ic = [principal] + regs_ic
    blocos_ic = "".join(f'<div>{_passos_irpj(dados, r)}</div>' for r in regs_ic)
    intro_ic = _cartao(
        "A reforma não altera as alíquotas do IRPJ e da CSLL",
        "Os dois incidem sobre o lucro e continuam com as mesmas alíquotas. No estudo eles são somados aos tributos sobre a receita para comparar a "
        "<strong>carga total</strong> de cada regime. O valor pode mudar entre o sistema atual e o regime regular do IBS e CBS: no Lucro Presumido, pelo "
        "acréscimo da presunção sobre a receita acima de R$ 5 milhões (10% em 2026, 20% em 2027; na CSLL ele só começa em abril de 2026 e em março de 2027); "
        "no Lucro Real, porque a base é o lucro, que acompanha "
        "os tributos sobre a receita de cada período.",
    )
    corpo = (
        _sec("memoria", "Memória de Cálculo", cont=True) +
        _titulo_bloco("IRPJ e CSLL, passo a passo") +
        intro_ic + blocos_ic +
        _titulo_bloco("De cada R$ 100 da operação, para onde vai", "Valores em reais para cada R$ 100 de receita; o CBS e o IBS já estão líquidos do crédito de entrada") +
        f'<div style="display:flex;gap:16px;align-items:flex-start">{"".join(_tabela_cem(dados, r) for r in regs)}</div>'
    )
    return _wrap(corpo, empresa)


# ─── Página: observações legais e glossário ──────────────────────────────

_GLOSSARIO = (
    ("CBS", "Contribuição sobre Bens e Serviços. Tributo federal que substitui o PIS e a COFINS."),
    ("IBS", "Imposto sobre Bens e Serviços. Tributo de estados e municípios que substitui o ICMS e o ISS, introduzido aos poucos de 2029 a 2033."),
    ("Imposto Seletivo (IS)", "Imposto sobre bens e serviços prejudiciais à saúde ou ao meio ambiente. Incide só em alguns setores."),
    ("Por fora", "Forma de cálculo do CBS e do IBS: são somados ao preço, sobre uma base que não inclui os próprios tributos. Os tributos atuais (ICMS, ISS, PIS e COFINS) são calculados por dentro, embutidos no preço."),
    ("Crédito de entrada", "Parte do CBS/IBS devido nas vendas que é abatida pelos créditos das compras de insumos, bens e serviços usados na atividade."),
    ("Débito bruto", "CBS ou IBS calculado sobre as vendas, antes de abater os créditos. É o valor que o Split Payment separa no pagamento."),
    ("Split Payment", "Mecanismo em que o CBS/IBS devido é separado no momento do pagamento do cliente e enviado ao fisco."),
    ("Carga total", "Tributos sobre a receita (PIS/COFINS, ISS/ICMS, CBS, IBS ou DAS) somados ao IRPJ e à CSLL."),
    ("Presunção", "No Lucro Presumido, percentual da receita tratado como lucro para calcular IRPJ e CSLL, independentemente do resultado real."),
    ("Adicional de IRPJ", "Acréscimo de 10% sobre a parcela do lucro que passa de R$ 20.000 por mês (R$ 60.000 por trimestre)."),
    ("DAS", "Documento de Arrecadação do Simples Nacional: guia única que reúne os tributos do regime."),
    ("Fator R", "Relação entre a folha de pagamento e a receita dos últimos 12 meses. Com 28% ou mais, atividades de serviços podem usar o Anexo III do Simples (alíquotas menores); abaixo disso, o Anexo V."),
    ("Ponto percentual (p.p.)", "Diferença simples entre dois percentuais. De 40% para 50% de crédito são 10 pontos percentuais (e não 10%: em termos relativos, o aumento seria de 25%)."),
)


def _pagina_notas(empresa: str, dados) -> str:
    rp = dados.regimes[dados.principal]
    mc = rp.res.memoria_calculo
    obs = ""
    if mc and mc.observacoes:
        def _obs(o: str) -> str:
            if o.startswith("IRPJ e CSLL incidem"):
                return ("IRPJ e CSLL incidem sobre o lucro e não são alterados pela reforma. Neste estudo eles são somados aos tributos "
                        "sobre a receita para comparar a carga total dos regimes.")
            return _ptbr(o)

        itens = "".join(
            f'<div style="display:flex;gap:8px;margin-bottom:6px"><div style="color:#E8A838;font-weight:800">•</div>'
            f'<div style="font-size:9.5px;color:#3D4559;line-height:1.6">{_esc(_obs(o))}</div></div>'
            for o in mc.observacoes
        )
        obs = _titulo_bloco("Observações legais do cálculo") + f'<div>{itens}</div>'
    gloss = "".join(
        f'<div style="padding:6px 0;border-bottom:1px solid #F0F3F8"><span style="font-size:10px;font-weight:700;color:#0A2540">{_esc(t)}: </span>'
        f'<span style="font-size:9.5px;color:#3D4559;line-height:1.6">{_esc(d)}</span></div>'
        for t, d in _GLOSSARIO
    )
    limites = _cartao(
        "Limites deste estudo",
        "As alíquotas de CBS e IBS são provisórias. O IRPJ e a CSLL são estimados para uma operação mensal típica; a reforma (LC 214/2025) não os altera, "
        "mas no Lucro Presumido a presunção acima de R$ 5 milhões por ano tem acréscimo de 10% em 2026 e de 20% a partir de 2027 (na CSLL, desde abril de 2026 e "
        "março de 2027), e o estudo aplica cada regra ao seu ano. "
        "O crédito de entrada é uma estimativa (veja a seção de cenários). O estudo não substitui a análise do contador responsável "
        "nem considera benefícios fiscais específicos da empresa.",
        "#FDE68A", "#FFFBEB", "#92400E",
    )
    corpo = (
        _sec("memoria", "Memória de Cálculo", cont=True) +
        obs +
        _titulo_bloco("Glossário") + f'<div>{gloss}</div>' +
        limites
    )
    return _wrap(corpo, empresa)


def p_memoria(empresa: str, dados) -> list:
    principal, melhor = dados.principal, dados.melhor()
    paginas = [
        _pagina_premissas(empresa, dados),
        _pagina_regime(empresa, dados, principal, "regime simulado", True),
    ]
    if melhor != principal:
        paginas.append(_pagina_regime(empresa, dados, melhor, "regime recomendado", True))
    paginas.append(_pagina_irpj_cem(empresa, dados))
    paginas.append(_pagina_notas(empresa, dados))
    return paginas
