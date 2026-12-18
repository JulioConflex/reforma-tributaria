"""
Seção de gráficos do estudo em HTML: carga por regime, evolução, composição por tributo,
cascata do sistema atual ao novo, impacto anual em reais e destino de cada R$ 100 faturados.

Todos os números vêm de `EstudoDados` (os mesmos da tela "Regime ideal"); os textos "Como ler"
são gerados a partir dos próprios dados.
"""
from __future__ import annotations

from .estudo_base import _esc, _br, _pct, _wrap, _sec, REGIME_LABEL, REGIME_COLOR
from .estudo_dados import (
    FAMILIA_COR, FAMILIA_LABEL, FAMILIAS_ORDEM, composicao_pct, ponte, trechos_melhor,
)
from .estudo_graficos import (
    svg_barras_regimes, svg_evolucao, svg_composicao, svg_ponte, svg_impacto_anual,
    rs_inteiro,
)

ANO_PLENO = 2033
COR_HOJE = "#B8C4DA"
COR_REF = "#0A2540"
COR_PLENO = "#01D1FF"


def _lbl(rg: str) -> str:
    return REGIME_LABEL.get(rg, rg)


def _bloco(titulo: str, sub: str, svg: str, leitura: str = "", extra: str = "") -> str:
    """Cartão de gráfico: título, subtítulo, figura, o texto 'Como ler' e, opcionalmente, um bloco extra (tabela da conta)."""
    sub_h = (
        f'<div style="font-size:9px;color:#9BA8C2;margin:2px 0 8px">{sub}</div>' if sub
        else '<div style="height:8px"></div>'
    )
    leit_h = (
        f'<div style="font-size:10px;color:#3D4559;line-height:1.65;margin-top:8px;padding-top:8px;border-top:1px dashed #DCE3EF">'
        f'<strong style="color:#334E6E">Como ler:</strong> {leitura}</div>' if leitura else ""
    )
    return (
        f'<div style="border:1px solid #E6EBF4;border-radius:10px;padding:12px 14px 11px">'
        f'<div style="font-size:11.5px;font-weight:700;color:#0A2540">{_esc(titulo)}</div>'
        f'{sub_h}{svg}{leit_h}{extra}</div>'
    )


def _nota(texto: str) -> str:
    return (
        f'<div style="background:#F5F7FC;border:1px solid #DCE3EF;border-radius:8px;padding:10px 14px;'
        f'font-size:10px;color:#6B7592;line-height:1.65">{texto}</div>'
    )


def _anos(dados) -> list:
    return [p.ano for p in dados.resultado.projecao_2026_2033]


# ─── Gráfico 1: carga total por regime ───────────────────────────────────

def _grafico_regimes(dados) -> str:
    principal, ano = dados.principal, dados.ano
    melhor = dados.melhor()
    grupos = []
    for rg, rgd in dados.regimes.items():
        grupos.append({
            "rotulo": _lbl(rg),
            "sub": "regime simulado" if rg == principal else "",
            "destaque": rg == melhor,
            "barras": [
                {"base": rgd.pct(rgd.res.sistema_atual.total), "ic": rgd.pct(rgd.ic_hoje)},
                {"base": rgd.pct(rgd.res.sistema_novo.total), "ic": rgd.pct(rgd.ic_op)},
                {"base": rgd.pct(rgd.res_pleno.sistema_novo.total), "ic": rgd.pct(rgd.ic_pleno)},
            ],
        })
    svg = svg_barras_regimes(
        grupos, [("Hoje", COR_HOJE), (f"Ano de referência ({ano})", COR_REF), (f"Sistema pleno ({ANO_PLENO})", COR_PLENO)],
        uid="g1", h=225,
    )

    # Leitura
    ordem = sorted(dados.regimes, key=lambda k: round(dados.regimes[k].carga_novo, 2))
    m1 = ordem[0]
    r1 = dados.regimes[m1]
    frases = [
        f'No ano de referência ({ano}), o regime de menor carga total é o <strong>{_esc(_lbl(m1))}</strong>, '
        f'com {_pct(r1.pct(r1.carga_novo))} da receita ({_esc(rs_inteiro(r1.carga_novo))} por mês).'
    ]
    if len(ordem) > 1:
        outros = ", ".join(
            f'{_esc(_lbl(k))} {_pct(dados.regimes[k].pct(dados.regimes[k].carga_novo))}' for k in ordem[1:]
        )
        frases.append(f'Os demais ficam em: {outros}.')
    cargas_pleno = {k: v.carga_pleno for k, v in dados.regimes.items()}
    m33 = dados.melhor(cargas_pleno)
    r33 = dados.regimes[m33]
    if m33 != m1:
        frases.append(
            f'Com a reforma completa ({ANO_PLENO}) a ordem muda: o menor passa a ser o <strong>{_esc(_lbl(m33))}</strong> '
            f'({_pct(r33.pct(r33.carga_pleno))}).'
        )
    else:
        frases.append(
            f'Em {ANO_PLENO}, com a reforma completa, o {_esc(_lbl(m33))} continua com a menor carga '
            f'({_pct(r33.pct(r33.carga_pleno))}).'
        )
    frases.append(
        'A parte hachurada das barras é o IRPJ/CSLL, cujas alíquotas a reforma não altera; '
        'no Simples Nacional e no MEI ele já está dentro do DAS.'
    )
    return _bloco(
        "Carga total por regime: hoje, ano de referência e sistema pleno",
        "Percentual da receita. Carga total = tributos sobre a receita + IRPJ/CSLL",
        svg, " ".join(frases), extra=_tabela_conta(dados),
    )


def _tabela_conta(dados) -> str:
    """
    A conta por trás de cada barra: tributos sobre a receita + IRPJ/CSLL = carga total, em % da receita, para cada regime
    e período. O detalhe de cada tributo (fórmula, base legal) está na memória de cálculo, e a do IRPJ/CSLL nas DRE.
    """
    ano = dados.ano
    periodos = (("hoje", "Hoje"), ("ref", str(ano)), ("pleno", str(ANO_PLENO)))
    th = "font-size:8px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:#9BA8C2;padding:4px 6px;border-bottom:1.5px solid #DCE3EF;"
    td = "font-size:9px;padding:3px 6px;border-bottom:1px solid #F0F3F8;font-variant-numeric:tabular-nums;white-space:nowrap;"
    cab = f'<th style="{th}text-align:left">Regime</th>' + "".join(f'<th style="{th}text-align:right">{_esc(r)}</th>' for _, r in periodos)
    linhas = ""
    for rg, rgd in dados.regimes.items():
        cor = REGIME_COLOR.get(rg, "#334E6E")
        celulas = ""
        for k, _ in periodos:
            sistema = rgd.res.sistema_atual if k == "hoje" else rgd.res_pleno.sistema_novo if k == "pleno" else rgd.res.sistema_novo
            ic = rgd.ic_hoje if k == "hoje" else rgd.ic_pleno if k == "pleno" else rgd.ic_op
            trib = rgd.pct(sistema.total)
            if rg in ("simples_nacional", "mei"):
                txt = f'<strong style="color:#0A2540">{_pct(trib)}</strong> <span style="color:#9BA8C2">(DAS, com IRPJ/CSLL)</span>'
            elif rg == "lucro_real" and not rgd.ic_estimavel:
                txt = f'{_pct(trib)} + <span style="color:#9BA8C2">IRPJ/CSLL não estimado</span>'
            else:
                txt = f'{_pct(trib)} + {_pct(rgd.pct(ic))} = <strong style="color:#0A2540">{_pct(rgd.pct(sistema.total + ic))}</strong>'
            celulas += f'<td style="{td}text-align:right">{txt}</td>'
        linhas += f'<tr><td style="{td}font-weight:700;color:{cor}">{_esc(_lbl(rg))}</td>{celulas}</tr>'
    return (
        f'<div style="margin-top:9px;padding-top:8px;border-top:1px dashed #DCE3EF">'
        f'<div style="font-size:9px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:#334E6E;margin-bottom:4px">'
        f'Como chegamos a cada percentual</div>'
        f'<table style="width:100%;border-collapse:collapse"><thead><tr>{cab}</tr></thead><tbody>{linhas}</tbody></table>'
        f'<div style="font-size:8.5px;color:#6B7592;line-height:1.55;margin-top:4px">'
        f'Em cada célula: tributos sobre a receita + IRPJ/CSLL = carga total, em % da receita (a soma pode diferir 0,01 ponto por arredondamento). '
        f'O detalhe de cada tributo, com a fórmula e a base legal, está na seção @@SEC:memoria@@ (Memória de Cálculo, '
        f'página @@PAG:memoria@@), e o IRPJ/CSLL, com a base de cada período, nas DRE da seção @@SEC:dre@@ (página @@PAG:dre@@).</div></div>'
    )


# ─── Gráfico 2: evolução ano a ano ───────────────────────────────────────

def _grafico_evolucao(dados) -> str:
    principal, ano = dados.principal, dados.ano
    anos = _anos(dados)
    series = []
    for rg, rgd in dados.regimes.items():
        series.append({
            "rotulo": _lbl(rg), "cor": REGIME_COLOR.get(rg, "#334E6E"),
            "valores": [rgd.pct(rgd.carga_ano(a)) for a in anos], "principal": rg == principal,
        })
    rp = dados.regimes[principal]
    hoje = rp.pct(rp.carga_atual)
    svg = svg_evolucao(series, anos, ano, (hoje, f"hoje no {_lbl(principal)}: {_pct(hoje)}"), h=235)

    p_ref = rp.pct(rp.carga_ano(ano)) if ano in anos else rp.pct(rp.carga_novo)
    p_fim = rp.pct(rp.carga_ano(anos[-1]))
    melhor_por_ano = dados.melhor_por_ano(anos)
    trechos = trechos_melhor(melhor_por_ano)
    frases = [
        f'A linha mais grossa é o regime simulado (<strong>{_esc(_lbl(principal))}</strong>): '
        f'{_pct(hoje)} da receita hoje, {_pct(p_ref)} em {ano} e {_pct(p_fim)} em {anos[-1]}. '
        f'A linha tracejada marca a carga de hoje e a faixa azul, o ano de referência.'
    ]
    if len(trechos) > 1:
        partes = []
        for rg, ini, fim in trechos:
            partes.append(f'{_esc(_lbl(rg))} {"em " + str(ini) if ini == fim else "de " + str(ini) + " a " + str(fim)}')
        frases.append('O regime de menor carga muda ao longo da transição: ' + ", ".join(partes) + '.')
    else:
        frases.append(
            f'O {_esc(_lbl(trechos[0][0]))} tem a menor carga em todos os anos da transição.'
        )
    return _bloco(
        "Evolução da carga total, 2026 a 2033",
        "Percentual da receita em cada ano da transição, por regime",
        svg, " ".join(frases),
    )


# ─── Gráfico 3: composição por tributo ───────────────────────────────────

def _grafico_composicao(dados, rg: str, uid: str, titulo_extra: str = "") -> str:
    rgd = dados.regimes[rg]
    ano = dados.ano
    familias = {f: (FAMILIA_LABEL[f], FAMILIA_COR[f], f == "irpj_csll") for f in FAMILIAS_ORDEM}
    familias["outros"] = ("Outros", "#C4CCE0", False)
    linhas = []
    resumo = {}
    for chave, rot in (("hoje", "Hoje"), ("ref", str(ano)), ("pleno", f"{ANO_PLENO}")):
        comp = composicao_pct(rgd, chave)
        linhas.append({"rotulo": rot, "segmentos": comp})
        resumo[chave] = comp
    svg = svg_composicao(linhas, familias, uid=uid)

    def _top(comp: list) -> str:
        itens = [(f, v) for f, v in comp if v > 0.0049 and f != "irpj_csll"]
        itens.sort(key=lambda t: -t[1])
        return ", ".join(f'{FAMILIA_LABEL.get(f, "Outros")} {_pct(v)}' for f, v in itens) or "nenhum tributo sobre a receita"

    ic_pct = rgd.pct(rgd.ic_op)
    ic_hoje_pct = rgd.pct(rgd.ic_hoje)
    frases = [
        f'<strong>Hoje:</strong> {_esc(_top(resumo["hoje"]))}.',
        f'<strong>{ano}:</strong> {_esc(_top(resumo["ref"]))}.',
        f'<strong>{ANO_PLENO}:</strong> {_esc(_top(resumo["pleno"]))}.',
    ]
    if ic_pct > 0.005 and abs(ic_pct - ic_hoje_pct) < 0.005:
        frases.append(f'O IRPJ/CSLL ({_pct(ic_pct)} da receita) é o mesmo nos três períodos.')
    elif ic_pct > 0.005 and rg == "lucro_real":
        frases.append(
            f'O IRPJ/CSLL passa de {_pct(ic_hoje_pct)} da receita hoje para {_pct(ic_pct)} em {ano} e {_pct(rgd.pct(rgd.ic_pleno))} em {ANO_PLENO}: '
            f'no Lucro Real a base é o lucro (receita menos despesas e menos os tributos sobre a receita), e esses tributos mudam a cada período.'
        )
    elif ic_pct > 0.005:
        frases.append(
            f'O IRPJ/CSLL passa de {_pct(ic_hoje_pct)} da receita hoje para {_pct(ic_pct)} em {ano}: a presunção do Lucro Presumido sobre a receita '
            f'acima de R$ 5 milhões por ano tem acréscimo de 10% em 2026 e de 20% a partir de 2027 (LC 224/2025 e LC 239/2026); na CSLL o acréscimo '
            f'só começa em abril de 2026 e em março de 2027.'
        )
    elif rg in ("simples_nacional", "mei"):
        frases.append('No Simples Nacional e no MEI o IRPJ/CSLL já está dentro do DAS.')
    return _bloco(
        f"De que é feita a carga: {_lbl(rg)}{titulo_extra}",
        "Cada tributo em percentual da receita; o CBS e o IBS já estão líquidos do crédito de entrada",
        svg, " ".join(frases),
    )


# ─── Gráfico 4: cascata ──────────────────────────────────────────────────

def _grafico_ponte(dados) -> str:
    rgd = dados.regimes[dados.principal]
    passos = ponte(rgd.res)
    if len(passos) <= 2:
        motivo = (
            f"No {_lbl(dados.principal)} a reforma não muda o valor do DAS: CBS e IBS passam a fazer parte da partilha "
            "interna do Simples Nacional, sem aumentar o que a empresa recolhe."
            if dados.principal in ("simples_nacional", "mei") else
            f"Em {dados.ano} os tributos novos ainda estão em fase de testes (CBS 0,9% e IBS 0,1%, compensados com "
            "PIS/COFINS), por isso a carga sobre a receita é a mesma do sistema atual."
        )
        return _bloco(
            f"Do sistema atual ao regime regular do IBS e CBS ({dados.ano}): {_lbl(dados.principal)}", "",
            _nota(_esc(motivo)),
        )
    svg = svg_ponte(passos, h=290)
    saem = sum(-p["valor"] for p in passos[1:-1] if p["valor"] < 0 and p.get("familia") != "credito")
    entram = sum(p["valor"] for p in passos[1:-1] if p["valor"] > 0 and p.get("familia") in ("cbs", "ibs"))
    cred = sum(-p["valor"] for p in passos[1:-1] if p.get("familia") == "credito")
    liq = passos[-1]["valor"] - passos[0]["valor"]
    frases = []
    if saem > 0.5:
        frases.append(f'Saem {_esc(rs_inteiro(saem))} por mês de tributos do sistema atual (PIS/COFINS e a redução de ISS/ICMS).')
    if entram > 0.5:
        frases.append(f'Entram {_esc(rs_inteiro(entram))} de CBS e IBS brutos, calculados sobre as vendas.')
    if cred > 0.5:
        frases.append(
            f'Os créditos de entrada ({_esc(f"{rgd.credito * 100:.0f}".replace(".", ","))}% do CBS/IBS devido) abatem {_esc(rs_inteiro(cred))}.'
        )
    frases.append(
        f'Resultado: a carga sobre a receita {"sobe" if liq > 0 else "cai"} {_esc(rs_inteiro(abs(liq)))} por mês '
        f'frente ao sistema atual (sem contar o IRPJ/CSLL).'
    )
    return _bloco(
        f"Do sistema atual ao regime regular do IBS e CBS ({dados.ano}): {_lbl(dados.principal)}",
        "Valores em R$ por mês sobre a base da operação. Vermelho: a carga sobe. Verde: a carga cai",
        svg, " ".join(frases),
    )


# ─── Gráfico 5: impacto anual em reais ───────────────────────────────────

def _grafico_impacto(dados) -> str:
    principal, ano = dados.principal, dados.ano
    melhor = dados.melhor()
    anos = _anos(dados)
    rp = dados.regimes[principal]
    series = [{
        "rotulo": f"Ficando no {_lbl(principal)}", "cor": REGIME_COLOR.get(principal, COR_REF),
        "valores": [dados.anualiza(rp.carga_ano(a) - rp.carga_atual) for a in anos],
    }]
    if melhor != principal:
        rm = dados.regimes[melhor]
        series.append({
            "rotulo": f"Migrando para o {_lbl(melhor)}", "cor": REGIME_COLOR.get(melhor, COR_PLENO),
            "valores": [dados.anualiza(rm.carga_ano(a) - rp.carga_atual) for a in anos],
        })
    svg = svg_impacto_anual(series, anos, ano, h=270)

    fat = dados.faturamento_anual or dados.valor * 12
    def _val(s, a):
        return s["valores"][anos.index(a)] if a in anos else 0.0
    frases = [
        f'Cada barra é a diferença anual entre a carga total do ano e o que a empresa paga hoje, '
        f'projetada sobre o faturamento anual de {_esc(_br(fat))}.'
    ]
    for s in series:
        v_ref, v_fim = _val(s, ano), s["valores"][-1]
        frases.append(
            f'<strong>{_esc(s["rotulo"])}:</strong> {_esc(rs_inteiro(v_ref, sinal=True))} por ano em {ano} '
            f'e {_esc(rs_inteiro(v_fim, sinal=True))} em {anos[-1]}.'
        )
    if melhor != principal:
        frases.append('A troca de regime só vale a partir do início de um ano-calendário, e a opção do Lucro Presumido ou do Lucro Real é feita no primeiro recolhimento do ano.')
    return _bloco(
        "Impacto anual estimado em relação ao que a empresa paga hoje",
        "R$ por ano. Acima de zero: a carga sobe. Abaixo de zero: a carga cai",
        svg, " ".join(frases),
    )


# ─── Gráfico 6: destino de cada R$ 100 ───────────────────────────────────

def _grafico_cem_reais(dados) -> str:
    """De cada R$ 100 faturados: tributos, IRPJ/CSLL, despesas e o que sobra. Só com despesas informadas."""
    ent = dados.regimes[dados.principal].entrada
    if not dados.despesas_informadas or not ent.despesas_mensais or not dados.valor:
        return ""
    valor = dados.valor
    desp = ent.despesas_mensais / valor * 100
    melhor = dados.melhor()
    regs = [dados.principal] + ([melhor] if melhor != dados.principal else [])
    familias = {
        "trib": ("Tributos sobre a receita", "#E8A838", False),
        "ic": ("IRPJ/CSLL", "#7C8BA8", True),
        "desp": ("Despesas", "#C4CCE0", False),
        "sobra": ("Sobra para a empresa", "#1A6B3C", False),
    }
    linhas = []
    sobra_info = {}
    for rg in regs:
        rgd = dados.regimes[rg]
        for chave, rot, trib in (
            ("hoje", f"{_lbl(rg)} hoje", rgd.res.sistema_atual.total),
            ("ref", f"{_lbl(rg)} {dados.ano}", rgd.res.sistema_novo.total),
        ):
            t = trib / valor * 100
            ic = rgd.pct(rgd.ic_hoje if chave == "hoje" else rgd.ic_op)
            sobra = 100 - t - ic - desp
            sobra_info[(rg, chave)] = sobra
            linhas.append({
                "rotulo": rot,
                "segmentos": [("trib", t), ("ic", ic), ("desp", desp), ("sobra", max(sobra, 0.0))],
            })
    svg = svg_composicao(
        linhas, familias, uid="g6", fmt=_br, margem_esq=150.0,
    )
    rp = dados.principal
    frases = [
        f'No {_esc(_lbl(rp))}, de cada R$ 100 faturados sobram {_br(sobra_info[(rp, "hoje")])}'
        + f' hoje e {_br(sobra_info[(rp, "ref")])}' + f' em {dados.ano}, depois de tributos e despesas.'
    ]
    if melhor != rp:
        frases.append(
            f'No {_esc(_lbl(melhor))}, em {dados.ano}, sobrariam {_br(sobra_info[(melhor, "ref")])}'
            + ' de cada R$ 100.'
        )
    if any(v < 0 for v in sobra_info.values()):
        frases.append('Quando a barra passa de R$ 100, as despesas e os tributos superam a receita (prejuízo no período).')
    frases.append('Despesas conforme informado no simulador, iguais em todos os cenários.')
    return _bloco(
        "De cada R$ 100 faturados, para onde vai o dinheiro",
        "Tributos sobre a receita, IRPJ/CSLL, despesas e o que sobra para a empresa",
        svg, " ".join(frases),
    )


# ─── Páginas ─────────────────────────────────────────────────────────────

def p_graficos(empresa: str, dados) -> list:
    """Seção de gráficos (3 páginas)."""
    sub = f"Carga total em % da receita · base mensal {_br(dados.valor)} · ano de referência {dados.ano}"
    pag1 = _wrap(
        _sec("graficos", "Gráficos da Carga Tributária", sub) +
        _grafico_regimes(dados) +
        _grafico_evolucao(dados),
        empresa,
    )

    melhor = dados.melhor()
    comp_regimes = [dados.principal] + ([melhor] if melhor != dados.principal else [])
    blocos2 = "".join(
        _grafico_composicao(dados, rg, uid=f"g3{i}", titulo_extra=" (simulado)" if rg == dados.principal else " (recomendado)")
        for i, rg in enumerate(comp_regimes)
    ) if len(comp_regimes) > 1 else _grafico_composicao(dados, dados.principal, uid="g30")
    pag2 = _wrap(
        _sec("graficos", "Gráficos da Carga Tributária", cont=True) +
        blocos2 +
        _grafico_ponte(dados),
        empresa,
    )

    cem = _grafico_cem_reais(dados)
    pag3 = _wrap(
        _sec("graficos", "Gráficos da Carga Tributária", cont=True) +
        _grafico_impacto(dados) +
        cem,
        empresa,
    )
    return [pag1, pag2, pag3]
