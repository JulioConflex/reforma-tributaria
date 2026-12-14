"""
Seção "Cenários de crédito de entrada" do estudo em HTML.

Ninguém sabe ao certo quanto do CBS/IBS das vendas a empresa vai compensar com créditos das compras. Esta seção
refaz a comparação de regimes com créditos próximos ao informado e mostra quando a recomendação muda.
"""
from __future__ import annotations

from .estudo_base import _esc, _br, _pct, _wrap, _sec, REGIME_LABEL, REGIME_COLOR, _fmt_ref_pct
from .estudo_dados import ANO_PLENO
from .estudo_graficos import svg_curva_credito, rs_inteiro
from .estudo_textos import _txt_credito, definicao_credito, AVISO_PRELIMINAR

COR_OK = "#1A6B3C"
FUNDO_OK = "#E7F5EE"
FUNDO_BASE = "#EDF5FF"


def _lbl(rg: str) -> str:
    return REGIME_LABEL.get(rg, rg)


def _delta_txt(d: int) -> str:
    if d == 0:
        return "Crédito base"
    return f"{'+' if d > 0 else '−'}{abs(d)} p.p."


def _pct0(frac: float) -> str:
    return _fmt_ref_pct(frac)


def _cartao(titulo: str, corpo: str, cor_borda: str = "#DCE3EF", fundo: str = "#F5F7FC", cor_titulo: str = "#334E6E") -> str:
    return (
        f'<div style="background:{fundo};border:1px solid {cor_borda};border-radius:10px;padding:12px 16px">'
        f'<div style="font-size:9px;font-weight:700;letter-spacing:.09em;text-transform:uppercase;color:{cor_titulo};margin-bottom:5px">{_esc(titulo)}</div>'
        f'<div style="font-size:10.5px;color:#3D4559;line-height:1.7">{corpo}</div></div>'
    )


# ─── Tabela de cenários ──────────────────────────────────────────────────

def _tabela(dados, sens, chave: str) -> str:
    """chave: 'ref' (ano de referência) ou 'pleno' (2033)."""
    regs = list(dados.regimes.keys())
    valor = dados.valor or 1.0
    ano = dados.ano if chave == "ref" else ANO_PLENO
    base_best = sens.melhor_base_ref if chave == "ref" else sens.melhor_base_pleno

    th = "font-size:9px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:#9BA8C2;padding:7px 6px;border-bottom:2px solid #DCE3EF;"
    cab = f'<th style="{th}text-align:left;width:88px">Cenário</th>'
    for rg in regs:
        cab += f'<th style="{th}text-align:center;color:{REGIME_COLOR.get(rg, "#334E6E")}">{_esc(_lbl(rg))}</th>'
    cab += f'<th style="{th}text-align:center;width:108px">Menor carga</th>'

    linhas = ""
    for d in sens.deltas_tabela:
        p = sens.pontos[d]
        valores = p.ref if chave == "ref" else p.pleno
        melhor = p.melhor_ref if chave == "ref" else p.melhor_pleno
        eh_base = d == 0
        fundo_linha = f"background:{FUNDO_BASE};" if eh_base else ""
        cel = (
            f'<td style="padding:6px 6px;border-bottom:1px solid #F0F3F8;{fundo_linha}">'
            f'<div style="font-size:10.5px;font-weight:{800 if eh_base else 600};color:#0A2540">{_esc(_delta_txt(d))}</div>'
            + (f'<div style="font-size:8.5px;color:#6B7592">usado no estudo</div>' if eh_base else "")
            + '</td>'
        )
        for rg in regs:
            v = valores[rg]
            melhor_cel = rg == melhor
            sens_reg = rg in sens.sensiveis
            seg = (f"crédito {_pct0(p.credito[rg])}" if sens_reg else "sem crédito")
            fundo = f"background:{FUNDO_OK};" if melhor_cel else fundo_linha
            cor = COR_OK if melhor_cel else "#0A2540"
            cel += (
                f'<td style="text-align:center;padding:6px 4px;border-bottom:1px solid #F0F3F8;{fundo}">'
                f'<div style="font-size:11px;font-weight:{800 if melhor_cel else 600};color:{cor};font-variant-numeric:tabular-nums">{_esc(rs_inteiro(v))}</div>'
                f'<div style="font-size:8.5px;color:#6B7592;font-variant-numeric:tabular-nums">{_pct(v / valor * 100)} · {_esc(seg)}</div></td>'
            )
        mudou = melhor != base_best
        cel += (
            f'<td style="text-align:center;padding:6px 4px;border-bottom:1px solid #F0F3F8;{"background:#FFF4E5;" if mudou else fundo_linha}">'
            f'<div style="font-size:10px;font-weight:700;color:{REGIME_COLOR.get(melhor, "#0A2540") if melhor != "mei" else "#334E6E"}">{_esc(_lbl(melhor))}</div>'
            + (f'<div style="font-size:8.5px;font-weight:700;color:#9A3412">muda a recomendação</div>' if mudou else "")
            + '</td>'
        )
        linhas += f'<tr>{cel}</tr>'

    return (
        f'<div>'
        f'<div style="font-size:11px;font-weight:700;color:#0A2540;margin-bottom:2px">Carga total no {"ano de referência" if chave == "ref" else "sistema pleno"} ({ano})</div>'
        f'<div style="font-size:9px;color:#9BA8C2;margin-bottom:6px">R$ por mês sobre a base de {_esc(_br(valor))}, com o percentual da receita abaixo. '
        f'Verde: menor carga de cada cenário</div>'
        f'<table style="width:100%;border-collapse:collapse;table-layout:fixed"><thead><tr>{cab}</tr></thead><tbody>{linhas}</tbody></table>'
        f'</div>'
    )


# ─── Textos de leitura ───────────────────────────────────────────────────

def _virada_txt(v) -> str:
    sentido = "a menos" if v.delta < 0 else "a mais"
    return f"com {abs(v.delta)} p.p. {sentido} de crédito o <strong>{_esc(_lbl(v.para))}</strong> passa a ter a menor carga"


def _leitura_cenario(dados, sens, chave: str) -> str:
    ano = dados.ano if chave == "ref" else ANO_PLENO
    base_best = sens.melhor_base_ref if chave == "ref" else sens.melhor_base_pleno
    estavel = sens.estavel_ref if chave == "ref" else sens.estavel_pleno
    virs = sens.viradas_ref if chave == "ref" else sens.viradas_pleno
    lo, hi = min(sens.deltas_tabela), max(sens.deltas_tabela)
    nome = _esc(_lbl(base_best))
    if chave == "ref" and sens.sem_efeito_ref:
        return (
            f'Em {ano}, o CBS e o IBS ainda são simbólicos (compensados com PIS/COFINS) e o crédito de entrada não altera a carga. '
            f'O efeito aparece a partir de 2027.'
        )
    if estavel:
        txt = (
            f'Em {ano}, o <strong>{nome}</strong> tem a menor carga em todos os cenários da tabela '
            f'({_delta_txt(lo)} a {_delta_txt(hi)} em torno do crédito base), então a recomendação não depende de acertar o crédito com precisão.'
        )
        extras = [_virada_txt(v) for v in (virs.get("baixo"), virs.get("cima")) if v is not None]
        if extras:
            txt += " Só mudaria se o crédito fosse bem diferente: " + " e ".join(extras) + "."
        return txt
    partes = [_virada_txt(v) for v in (virs.get("baixo"), virs.get("cima")) if v is not None]
    return (
        f'Em {ano}, a escolha depende do crédito aproveitado: com o crédito base o menor é o <strong>{nome}</strong>, '
        f'mas ' + " e ".join(partes) + '. Vale confirmar o crédito real da empresa antes de decidir.'
    )


# ─── Página 1 ────────────────────────────────────────────────────────────

def _pagina_tabelas(empresa: str, dados, sens) -> str:
    ano = dados.ano
    base_credito = next(iter(sens.sensiveis))
    exemplo = dados.regimes[base_credito].credito
    intro = _cartao(
        "O que é o crédito de entrada e por que ele muda o resultado",
        definicao_credito(exemplo if exemplo > 0 else 0.4) +
        f'<div style="margin-top:6px"><strong>Neste estudo:</strong> {_esc(_txt_credito(dados))}. '
        f'Como o crédito real só será conhecido na prática, as tabelas abaixo refazem a comparação com créditos '
        f'<strong>acima e abaixo do informado</strong>.</div>'
        + (f'<div style="margin-top:6px;color:#92400E"><strong>Atenção:</strong> {_esc(AVISO_PRELIMINAR)}</div>' if dados.preliminar else ""),
    )
    blocos = [
        _tabela(dados, sens, "ref"),
        _cartao("Leitura", _leitura_cenario(dados, sens, "ref"), "#B6E0C8", "#F3FAF6", "#1A6B3C"),
        _tabela(dados, sens, "pleno"),
        _cartao("Leitura", _leitura_cenario(dados, sens, "pleno"), "#B6E0C8", "#F3FAF6", "#1A6B3C"),
    ]
    sub = "E se a empresa aproveitar mais ou menos crédito do que o estimado?"
    return _wrap(_sec("cenarios", "Cenários de Crédito de Entrada", sub) + intro + "".join(blocos), empresa)


# ─── Página 2: curvas e equilíbrio ───────────────────────────────────────

def _series_curva(dados, sens, chave: str) -> list:
    valor = dados.valor or 1.0
    series = []
    for rg in dados.regimes:
        vals = []
        for d in sens.deltas:
            p = sens.pontos[d]
            v = (p.ref if chave == "ref" else p.pleno)[rg]
            vals.append(v / valor * 100)
        series.append({
            "rotulo": _lbl(rg), "cor": REGIME_COLOR.get(rg, "#334E6E"),
            "valores": vals, "principal": rg == dados.principal,
        })
    return series


def _grafico_curva(dados, sens, chave: str) -> str:
    ano = dados.ano if chave == "ref" else ANO_PLENO
    virs = sens.viradas_ref if chave == "ref" else sens.viradas_pleno
    marcas = []
    for v in (virs.get("baixo"), virs.get("cima")):
        if v is not None:
            marcas.append((v.delta, f"→ {_lbl(v.para)}"))
    svg = svg_curva_credito(
        sens.deltas, _series_curva(dados, sens, chave), viradas=marcas, h=232,
        deltas_tabela=sens.deltas_tabela,
    )
    return (
        f'<div style="border:1px solid #E6EBF4;border-radius:10px;padding:11px 14px 8px">'
        f'<div style="font-size:11.5px;font-weight:700;color:#0A2540">Carga total conforme o crédito aproveitado: {ano}</div>'
        f'<div style="font-size:9px;color:#9BA8C2;margin:2px 0 6px">Percentual da receita. A linha tracejada é o crédito informado; '
        f'os pontos são os cenários da tabela</div>{svg}</div>'
    )


def _tabela_equilibrio(dados, sens) -> str:
    ano = dados.ano
    th = "font-size:9px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:#9BA8C2;padding:7px 8px;border-bottom:2px solid #DCE3EF;text-align:left;"
    cab = (
        f'<th style="{th}">Regime</th>'
        f'<th style="{th}text-align:center;width:78px">Crédito base</th>'
        f'<th style="{th}text-align:center">Crédito de equilíbrio em {ano}</th>'
        f'<th style="{th}text-align:center">Crédito de equilíbrio em {ANO_PLENO}</th>'
        f'<th style="{th}text-align:right">Cada +10 p.p. de crédito, em {ano}</th>'
    )

    def _eq(e) -> str:
        if e.status == "cruza":
            return f'<strong>{_pct0(e.credito)}</strong>'
        if e.status == "sempre_menor":
            return '<span style="color:#1A6B3C">a reforma já reduz a carga</span>'
        return '<span style="color:#C0392B">nem com 100% a carga deixa de subir</span>'

    linhas = ""
    for rg in sens.sensiveis:
        por_pp = sens.reais_por_pp_ref.get(rg)
        efeito = (
            f'<strong>{_esc(rs_inteiro(abs(por_pp) * 10))}</strong> por mês a {"menos" if por_pp < 0 else "mais"}'
            if por_pp is not None and abs(por_pp) * 10 >= 0.5 else "sem efeito"
        )
        linhas += (
            f'<tr><td style="padding:8px;border-bottom:1px solid #F0F3F8;font-size:10.5px;font-weight:700;color:{REGIME_COLOR.get(rg, "#334E6E")}">{_esc(_lbl(rg))}</td>'
            f'<td style="padding:8px;border-bottom:1px solid #F0F3F8;text-align:center;font-size:10.5px">{_pct0(sens.base[rg])}</td>'
            f'<td style="padding:8px;border-bottom:1px solid #F0F3F8;text-align:center;font-size:10px">{_eq(sens.equilibrio_ref[rg])}</td>'
            f'<td style="padding:8px;border-bottom:1px solid #F0F3F8;text-align:center;font-size:10px">{_eq(sens.equilibrio_pleno[rg])}</td>'
            f'<td style="padding:8px;border-bottom:1px solid #F0F3F8;text-align:right;font-size:10px">{efeito}</td></tr>'
        )
    return (
        f'<div>'
        f'<div style="font-size:11px;font-weight:700;color:#0A2540;margin-bottom:2px">Quanto vale cada ponto de crédito</div>'
        f'<div style="font-size:9px;color:#9BA8C2;margin-bottom:6px">O crédito de equilíbrio é o percentual a partir do qual a reforma deixa de aumentar a carga '
        f'sobre a receita do regime (comparando o sistema novo com o atual, com o mesmo crédito)</div>'
        f'<table style="width:100%;border-collapse:collapse"><thead><tr>{cab}</tr></thead><tbody>{linhas}</tbody></table></div>'
    )


def _pagina_curvas(empresa: str, dados, sens) -> str:
    anual = ""
    principal = dados.principal
    if principal in sens.sensiveis and principal in sens.reais_por_pp_ref:
        por_pp = abs(sens.reais_por_pp_ref[principal]) * 10
        if por_pp >= 0.5:
            anual = (
                f' No {_esc(_lbl(principal))}, cada 10 pontos percentuais de crédito valem cerca de '
                f'<strong>{_esc(rs_inteiro(por_pp))} por mês</strong> ({_esc(rs_inteiro(dados.anualiza(por_pp)))} por ano) no ano de referência.'
            )
    como_usar = _cartao(
        "Como usar estes cenários",
        'O crédito depende do que a empresa compra e de quem vende para ela: compras com nota fiscal de fornecedores do regime regular '
        'tendem a gerar crédito integral; fornecedores do Simples Nacional geram crédito limitado ao que recolheram; uso e consumo pessoal '
        'e itens sem documento fiscal eletrônico não geram crédito; a folha de pagamento também não gera crédito. '
        'Levante com o cliente a parcela das compras que se enquadra em cada caso, estime o percentual e consulte a linha correspondente da tabela.'
        + anual,
        "#FDE68A", "#FFFBEB", "#92400E",
    )
    corpo = (
        _sec("cenarios", "Cenários de Crédito de Entrada", cont=True) +
        _grafico_curva(dados, sens, "ref") +
        _grafico_curva(dados, sens, "pleno") +
        _tabela_equilibrio(dados, sens) +
        como_usar
    )
    return _wrap(corpo, empresa)


def p_cenarios_credito(empresa: str, dados) -> list:
    """Duas páginas de cenários. Sem sensibilidade calculada (ver garantir_sensibilidade), a seção é omitida."""
    sens = dados.sensibilidade
    if sens is None:
        return []
    return [_pagina_tabelas(empresa, dados, sens), _pagina_curvas(empresa, dados, sens)]
