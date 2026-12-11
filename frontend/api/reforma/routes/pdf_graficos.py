"""Gráficos vetoriais do PDF do estudo tributário (reportlab.graphics).

Cada função `grafico_*` devolve um `Drawing` com a largura útil da página (ou `None`
quando não há o que desenhar). Os números vêm do mesmo motor de cálculo das tabelas do
PDF (`calcular_sistema_atual` e `calcular_sistema_novo`), então gráfico e tabela sempre
batem. Nada aqui chama a API nem lê o banco.

Só Helvetica (fonte padrão do PDF): evitar caracteres fora do Latin-1.
"""
from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Decimal

from reportlab.graphics.shapes import Circle, Drawing, Line, PolyLine, Rect, String
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.pdfbase.pdfmetrics import stringWidth

from ..engine.calculadora import calcular_sistema_atual, calcular_sistema_novo
from ..engine.regras import get_cronograma
from .recomendacao import _CREDITO_POR_REGIME

# ─── Paleta (a mesma do pdf_estudo.py) ───────────────────────────────────────
BRAND = colors.HexColor("#0070F3")
NAVY = colors.HexColor("#0D2340")
EMERALD = colors.HexColor("#10B981")
AMBER = colors.HexColor("#F59E0B")
RED = colors.HexColor("#EF4444")
INK_900 = colors.HexColor("#111827")
INK_700 = colors.HexColor("#374151")
INK_600 = colors.HexColor("#4B5563")
INK_400 = colors.HexColor("#9CA3AF")
INK_200 = colors.HexColor("#E5E7EB")
INK_100 = colors.HexColor("#F3F4F6")
INK_50 = colors.HexColor("#F9FAFB")
WHITE = colors.white
FAIXA = colors.HexColor("#DBEAFE")      # faixa do ano de referência

LARGURA = float(16.4 * cm)              # largura útil da página
_F, _FB = "Helvetica", "Helvetica-Bold"
_ALT_LEG = 12.0                         # altura de cada linha de legenda

# Um grupo por tributo, na ordem em que aparece nas barras empilhadas: os tributos que a
# reforma substitui à esquerda, os novos (CBS e IBS) no meio e o IRPJ/CSLL no fim.
_GRUPOS = [
    ("pis_cofins", "PIS/COFINS", colors.HexColor("#FCD34D")),
    ("icms", "ICMS", colors.HexColor("#EA580C")),
    ("iss", "ISS", colors.HexColor("#FB923C")),
    ("das", "DAS (Simples)", colors.HexColor("#14B8A6")),
    ("is", "Imposto Seletivo", RED),
    ("cbs", "CBS", BRAND),
    ("ibs", "IBS", NAVY),
    ("irpj", "IRPJ/CSLL", INK_400),
    ("outros", "Outros", colors.HexColor("#D1D5DB")),
]
_NOME_GRUPO = {k: n for k, n, _ in _GRUPOS}
_COR_GRUPO = {k: c for k, _, c in _GRUPOS}


# ─── Formatação (pt-BR) ──────────────────────────────────────────────────────
def _arred(v: float, dec: int) -> Decimal:
    """Arredonda com o meio indo para cima (24,25 vira 24,3), como a pessoa espera ler.
    O `round` do Python arredonda o meio para o par e mostrava 24,2 num lugar e 24,3 em
    outro para o mesmo número."""
    q = Decimal(1).scaleb(-dec)
    v = float(v)
    if not math.isfinite(v):
        v = 0.0
    return Decimal(repr(round(v, 6))).quantize(q, rounding=ROUND_HALF_UP)


def num_br(v: float, dec: int = 1) -> str:
    r = _arred(v, dec)
    s = f"{abs(r):,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"-{s}" if r < 0 else s


def arredonda_pct(v: float, dec: int = 1) -> float:
    """Percentual como aparece nos gráficos: primeiro 2 casas (como as tabelas do PDF,
    ex. 24.25%), depois `dec`."""
    return float(_arred(round(float(v), 2) if dec < 2 else v, dec))


def pct_br(v: float, dec: int = 1) -> str:
    """Percentual em pt-BR. Com menos de 2 casas, arredonda antes para 2, como as tabelas,
    para o rótulo do gráfico nunca divergir do número que o leitor vê na tabela."""
    return f"{num_br(round(float(v), 2) if dec < 2 else v, dec)}%"


def brl_curto(v: float, sinal: bool = False) -> str:
    """R$ 7.512, R$ 67,9 mil, R$ 1,25 mi (com sinal opcional para os positivos)."""
    a = abs(v)
    if a < 0.5:
        return "R$ 0"
    # de 999.950 em diante o "mil" arredondaria para 1.000,0 mil: já vai para milhões
    if a >= 1_000_000 or _arred(a / 1_000, 1) >= 1_000:
        t = f"R$ {num_br(a / 1_000_000, 2)} mi"
    elif a >= 10_000:
        t = f"R$ {num_br(a / 1_000, 1)} mil"
    else:
        t = f"R$ {num_br(a, 0)}"
    if v < 0:
        return "-" + t
    return "+" + t if sinal else t


def _casas(x: float, maximo: int) -> int:
    """Menor número de casas decimais (até `maximo`) que mostra `x` sem perder dígito."""
    dec = 0
    while dec < maximo and abs(x * 10 ** dec - round(x * 10 ** dec)) > 1e-6:
        dec += 1
    return dec


def _brl_eixo(v: float) -> str:
    """Rótulo de eixo: R$ 0, R$ 800, R$ 20 mil, R$ 12,5 mil, R$ 1,25 mil, R$ 1,5 mi.
    Com passo de 2,5 (250, 2.500, 250 mil) os ticks são 1,25 mil e 1,75 mil: duas casas."""
    a = abs(v)
    if a >= 1_000_000:
        x = a / 1_000_000
        return f"R$ {num_br(x, _casas(x, 2))} mi"
    if a >= 1_000:
        x = a / 1_000
        return f"R$ {num_br(x, _casas(x, 2))} mil"
    return f"R$ {num_br(a, 0)}"


def _lista(itens: list[str]) -> str:
    if not itens:
        return ""
    if len(itens) == 1:
        return itens[0]
    return ", ".join(itens[:-1]) + " e " + itens[-1]


# ─── Primitivas de desenho ───────────────────────────────────────────────────
def _t(d: Drawing, x: float, y: float, texto: str, tam: float = 7.5, cor=INK_600,
       negrito: bool = False, ancora: str = "start") -> None:
    d.add(String(x, y, texto, fontName=_FB if negrito else _F, fontSize=tam,
                 fillColor=cor, textAnchor=ancora))


def _larg(texto: str, tam: float, negrito: bool = False) -> float:
    return stringWidth(texto, _FB if negrito else _F, tam)


def _rect(d: Drawing, x: float, y: float, w: float, h: float, cor, borda=None) -> None:
    d.add(Rect(x, y, w, h, fillColor=cor, strokeColor=borda, strokeWidth=0.4 if borda else 0))


def _cor_texto_sobre(cor):
    """Texto escuro sobre fundo claro e branco sobre fundo escuro."""
    lum = 0.299 * cor.red + 0.587 * cor.green + 0.114 * cor.blue
    return INK_900 if lum > 0.6 else WHITE


def _misturar(c1, c2, t: float):
    t = max(0.0, min(1.0, t))
    return colors.Color(c1.red + (c2.red - c1.red) * t,
                        c1.green + (c2.green - c1.green) * t,
                        c1.blue + (c2.blue - c1.blue) * t)


def _escala(vmax: float, max_int: int = 7) -> tuple[float, float]:
    """(passo, limite superior) com números redondos e no máximo `max_int` intervalos."""
    if vmax <= 0:
        return 1.0, 1.0
    for exp in range(-3, 9):
        mag = 10.0 ** exp
        for m in (1, 2, 2.5, 5):
            passo = m * mag
            n = math.ceil(vmax / passo - 1e-9)
            if n <= max_int:
                return passo, passo * n
    return vmax, vmax


def _fmt_pct_eixo(passo: float):
    """Rótulo de eixo em %: sem casas quando o passo é inteiro; com 1 (ou 2) quando é 2,5
    ou 0,5. Sem isso o passo 2,5 virava '3%, 8%, 13%' e enganava."""
    dec = 0
    while dec < 2 and abs(passo * 10 ** dec - round(passo * 10 ** dec)) > 1e-9:
        dec += 1
    return lambda v: pct_br(v, dec)


def _espalhar(ys: list[float], minimo: float, piso: float, teto: float) -> list[float]:
    """Afasta rótulos que ficariam um sobre o outro, sem trocar a ordem."""
    if not ys:
        return []
    ordem = sorted(range(len(ys)), key=lambda i: ys[i])
    pos = list(ys)
    for k in range(1, len(ordem)):
        i, ant = ordem[k], ordem[k - 1]
        if pos[i] < pos[ant] + minimo:
            pos[i] = pos[ant] + minimo
    excesso = pos[ordem[-1]] - teto
    if excesso > 0:
        for i in ordem:
            pos[i] -= excesso
        for k, i in enumerate(ordem):
            pos[i] = max(pos[i], piso + k * minimo)
    return pos


def _grade_y(d: Drawing, x0: float, x1: float, y0: float, y1: float,
             lim: float, passo: float, fmt) -> None:
    """Linhas horizontais de grade com os valores à esquerda."""
    n = int(round(lim / passo))
    for i in range(n + 1):
        y = y0 + (y1 - y0) * (i * passo) / lim
        d.add(Line(x0, y, x1, y, strokeColor=INK_400 if i == 0 else INK_200,
                   strokeWidth=0.6 if i == 0 else 0.4))
        _t(d, x0 - 4, y - 2.3, fmt(i * passo), 6.5, INK_400, ancora="end")


def _grade_x(d: Drawing, x0: float, x1: float, y_base: float, y_topo: float,
             lim: float, passo: float, fmt) -> None:
    """Linhas verticais de grade com os valores embaixo."""
    n = int(round(lim / passo))
    for i in range(n + 1):
        x = x0 + (x1 - x0) * (i * passo) / lim
        d.add(Line(x, y_base, x, y_topo, strokeColor=INK_400 if i == 0 else INK_200,
                   strokeWidth=0.6 if i == 0 else 0.4))
        _t(d, x, y_base - 10, fmt(i * passo), 6.5, INK_400, ancora="middle")


def _legenda_layout(itens: list[tuple], largura: float, tam: float = 7.5,
                    caixa: float = 7.0, gap: float = 14.0) -> list:
    """Quebra a legenda em linhas que cabem na largura. itens = [(cor, rótulo)]."""
    linhas, atual, larg = [], [], 0.0
    for cor, rot in itens:
        wi = caixa + 4 + _larg(rot, tam)
        extra = gap if atual else 0.0
        if atual and larg + extra + wi > largura:
            linhas.append((atual, larg))
            atual, larg, extra = [], 0.0, 0.0
        atual.append((cor, rot, wi))
        larg += extra + wi
    if atual:
        linhas.append((atual, larg))
    return linhas


def _legenda_desenhar(d: Drawing, linhas: list, y_topo: float, largura: float,
                      tam: float = 7.5, caixa: float = 7.0, gap: float = 14.0) -> None:
    y = y_topo
    for itens, lw in linhas:
        x = (largura - lw) / 2.0
        for cor, rot, wi in itens:
            _rect(d, x, y - caixa, caixa, caixa, cor)
            _t(d, x + caixa + 4, y - caixa + 1.3, rot, tam, INK_600)
            x += wi + gap
        y -= _ALT_LEG


def _tag(melhor: bool, atual: bool):
    if melhor and atual:
        return "regime atual e recomendado", EMERALD
    if melhor:
        return "recomendado", EMERALD
    if atual:
        return "regime atual", INK_400
    return None


# ─── Dados: mesmo motor das tabelas do PDF ───────────────────────────────────
def _fat_arg(regime: str, inp):
    return inp.faturamento_anual if regime in ("mei", "simples_nacional") else None


def _cred(regime: str, inp) -> float:
    return _CREDITO_POR_REGIME.get(regime, inp.credito_entrada)


def _res_atual(r, comp, inp, setor_obj, icms_uf):
    return calcular_sistema_atual(
        comp.valor_base, r.regime, setor_obj, comp.uf, _fat_arg(r.regime, inp),
        inp.folha_pagamento_mensal, _cred(r.regime, inp), _icms_uf=icms_uf,
    )


def _res_novo(r, ano: int, comp, inp, setor_obj, icms_uf):
    return calcular_sistema_novo(
        comp.valor_base, r.regime, setor_obj, comp.uf, ano, _cred(r.regime, inp),
        _fat_arg(r.regime, inp), inp.folha_pagamento_mensal, _icms_uf=icms_uf,
    )


def _pct_novo(r, ano: int, comp, inp, setor_obj, icms_uf) -> float:
    """Carga total (com IRPJ/CSLL) do novo sistema em `ano`, em % da operação."""
    res = _res_novo(r, ano, comp, inp, setor_obj, icms_uf)
    return (res.total + (r.irpj_csll_estimado or 0.0)) / comp.valor_base * 100.0


def carga_no_ano(r, ano: int, comp, inp, setor_obj, icms_uf) -> float:
    """O mesmo número dos gráficos (carga total em % da operação em `ano`), para os textos."""
    return _pct_novo(r, ano, comp, inp, setor_obj, icms_uf)


def economia_anual(r, comp, inp) -> float:
    """Economia anual da reforma no regime `r` (positivo = a carga cai, negativo = sobe), sobre
    o faturamento anual do estudo. É a conta da coluna 'Econ./Ano est.' da tabela de Variação
    e do gráfico de impacto, para os dois nunca divergirem. Sai dos totais, e não de
    `economia_anual_estimada`, que no comparador tem o sinal oposto (diferença x 12)."""
    diferenca = round((r.total_novo or 0.0) - (r.total_atual or 0.0), 2)
    if comp.valor_base > 0 and inp.faturamento_anual:
        escala = inp.faturamento_anual / comp.valor_base
    else:
        escala = 12.0
    return round(-diferenca * escala, 2)


def aliquotas_do_ano(ano: int) -> tuple[float, float]:
    """(CBS, IBS) cobradas em `ano`, em fração da operação e antes da redução do setor.
    É a mesma leitura do cronograma que o motor faz: CBS de referência menos a redução de
    transição (0,1 p.p. em 2027 e 2028, Art. 347) e IBS com o teste de 0,1% e depois a fase
    de 10% a 40%. Quando a referência da CBS mudar, basta atualizar o cronograma.json."""
    c = get_cronograma(ano)
    return (c.get("cbs_percentual", 0.0) - c.get("cbs_reducao_transicao_pp", 0.0),
            c.get("ibs_percentual", 0.0))


def aliquotas_plenas() -> tuple[float, float]:
    """(CBS, IBS) de referência do sistema pleno (2033), como no cronograma do motor."""
    c = get_cronograma(2033)
    return c.get("cbs_percentual", 0.0), c.get("ibs_percentual", 0.0)


def _grupo(nome: str) -> str:
    n = nome.strip().upper()
    if n.startswith(("PIS", "COFINS")):
        return "pis_cofins"
    if n.startswith("ICMS"):
        return "icms"
    if n.startswith("ISS"):
        return "iss"
    if n == "IS" or n.startswith(("IS,", "IS ")):
        return "is"
    if n.startswith("CBS"):
        return "cbs"
    if n.startswith("IBS"):
        return "ibs"
    if n.startswith("DAS"):
        return "das"
    return "outros"


def _componentes(res, valor_base: float, irpj: float) -> dict[str, float]:
    """Carga por tributo em % da operação, incluindo IRPJ/CSLL. Os itens informativos
    (CBS/IBS simbólicos de 2026, parcelas já contidas no DAS) ficam de fora, como no total."""
    out = {k: 0.0 for k, _, _ in _GRUPOS}
    for det in res.detalhes:
        if det.informativo or getattr(det, "separador", False):
            continue
        out[_grupo(det.nome)] += det.valor
    out["irpj"] += irpj
    return {k: (v / valor_base * 100.0 if valor_base else 0.0) for k, v in out.items()}


def _nome_texto(nome: str) -> str:
    """Nome do tributo para frases: 'DAS (Simples)' vira 'DAS', evitando parênteses duplos."""
    return nome.replace(" (Simples)", "")


def _principais(vals: dict[str, float], minimo: float = 0.05, n: int = 3) -> list[tuple[str, float]]:
    itens = sorted(((k, v) for k, v in vals.items() if v >= minimo), key=lambda t: -t[1])
    return [(_NOME_GRUPO[k], v) for k, v in itens[:n]]


# ─── 1. Comparativo entre regimes (barras agrupadas) ─────────────────────────
def grafico_comparativo(disponiveis, ano: int, melhor_key, regime_atual, comp, inp,
                        setor_obj, icms_uf):
    """Carga (% do faturamento) hoje, no ano do estudo e em 2033, por regime."""
    if not disponiveis or comp.valor_base <= 0:
        return None
    # Estudo em 2033: o ano do estudo já é o sistema pleno, então só duas barras (hoje e 2033).
    so_hoje_e_pleno = ano >= 2033
    series = [("Hoje (sistema atual)", INK_400)]
    if not so_hoje_e_pleno:
        series.append((f"{ano} (novo sistema)", NAVY))
    series.append(("2033 (sistema pleno)", NAVY if so_hoje_e_pleno else INK_700))
    cats = []
    for r in disponiveis:
        vs = [r.percentual_atual or 0.0]
        if not so_hoje_e_pleno:
            vs.append(r.percentual_novo or 0.0)
        vs.append(_pct_novo(r, 2033, comp, inp, setor_obj, icms_uf))
        cats.append((r, vs))
    n = len(series)
    destaque = 1                    # a barra do ano do estudo (em 2033, a do sistema pleno)

    W = LARGURA
    leg = _legenda_layout([(cor, nome) for nome, cor in series], W)
    leg_h = len(leg) * _ALT_LEG
    plot_h, lab_h = 118.0, 28.0
    y0 = 4.0 + leg_h + 6.0 + lab_h
    y1 = y0 + plot_h
    H = y1 + 16.0
    x0, x1 = 40.0, W - 8.0
    passo, lim = _escala(max(v for _, vs in cats for v in vs) * 1.12)

    d = Drawing(W, H)
    d.hAlign = "CENTER"
    _grade_y(d, x0, x1, y0, y1, lim, passo, _fmt_pct_eixo(passo))
    slot = (x1 - x0) / len(cats)
    grupo_w = min(slot * 0.8, n * 36.0)
    barra_w = grupo_w / n
    for i, (r, vs) in enumerate(cats):
        cx = x0 + slot * (i + 0.5)
        for j, v in enumerate(vs):
            h = v / lim * plot_h
            bx = cx - grupo_w / 2 + j * barra_w
            _rect(d, bx + 0.6, y0, barra_w - 1.2, h, series[j][1])
            _t(d, bx + barra_w / 2, y0 + h + 2.5, pct_br(v, 1), 6.3,
               INK_900 if j == destaque else INK_600, j == destaque, "middle")
        melhor = r.regime == melhor_key
        atual = bool(regime_atual) and r.regime == regime_atual
        _t(d, cx, y0 - 11, r.nome, 8, INK_900 if melhor else INK_700, melhor, "middle")
        tag = _tag(melhor, atual)
        if tag:
            _t(d, cx, y0 - 20.5, tag[0], 6.5, tag[1], True, "middle")
    _legenda_desenhar(d, leg, 4.0 + leg_h, W)
    return d


# ─── 2. Evolução da carga ano a ano (linhas) ─────────────────────────────────
_CORES_LINHA = [(INK_400, colors.HexColor("#6B7280")),
                (colors.HexColor("#60A5FA"), colors.HexColor("#2563EB")),
                (AMBER, colors.HexColor("#B45309")),
                (colors.HexColor("#34D399"), colors.HexColor("#047857"))]


def grafico_evolucao(disponiveis, ano_ref: int, melhor_key, comp, inp, setor_obj, icms_uf):
    """Carga total (% do faturamento) de 2026 a 2033, uma linha por regime."""
    if not disponiveis or comp.valor_base <= 0:
        return None
    anos = list(range(2026, 2034))
    series = [(r, [_pct_novo(r, a, comp, inp, setor_obj, icms_uf) for a in anos])
              for r in disponiveis]

    W = LARGURA
    x0, x1 = 40.0, W - 104.0
    plot_h = 124.0
    y0 = 22.0
    y1 = y0 + plot_h
    H = y1 + 16.0
    passo, lim = _escala(max(v for _, pts in series for v in pts) * 1.12)

    d = Drawing(W, H)
    d.hAlign = "CENTER"
    slot = (x1 - x0) / len(anos)
    if ano_ref in anos:
        _rect(d, x0 + slot * anos.index(ano_ref), y0, slot, plot_h, FAIXA)
    _grade_y(d, x0, x1, y0, y1, lim, passo, _fmt_pct_eixo(passo))
    for i, a in enumerate(anos):
        ref = a == ano_ref
        _t(d, x0 + slot * (i + 0.5), y0 - 11, str(a), 7.5, INK_900 if ref else INK_600, ref, "middle")

    def ponto(i: int, v: float) -> tuple[float, float]:
        return x0 + slot * (i + 0.5), y0 + v / lim * plot_h

    # as linhas dos outros regimes primeiro, a do recomendado por cima
    ordem = sorted(range(len(series)), key=lambda k: series[k][0].regime == melhor_key)
    cores, k_cor = {}, 0
    for k in ordem:
        r, pts = series[k]
        if r.regime == melhor_key:
            cores[k] = (NAVY, NAVY)
        else:
            cores[k] = _CORES_LINHA[k_cor % len(_CORES_LINHA)]
            k_cor += 1
    for k in ordem:
        r, pts = series[k]
        melhor = r.regime == melhor_key
        cor = cores[k][0]
        xy = []
        for i, v in enumerate(pts):
            xy.extend(ponto(i, v))
        d.add(PolyLine(xy, strokeColor=cor, strokeWidth=2.2 if melhor else 1.4))
        for i, v in enumerate(pts):
            px, py = ponto(i, v)
            d.add(Circle(px, py, 2.4 if melhor else 1.8, fillColor=cor, strokeColor=WHITE, strokeWidth=0.5))
        if melhor:
            # valor do ponto no primeiro ano e no ano do estudo; o do último ano já aparece
            # no nome da linha, à direita (repeti-lo encostava no nome)
            marcados = {0}
            if ano_ref in anos and anos.index(ano_ref) < len(anos) - 1:
                marcados.add(anos.index(ano_ref))
            for i in sorted(marcados):
                px, py = ponto(i, pts[i])
                # o valor vai acima do ponto; só vai abaixo se outra linha passa logo ali em
                # cima e ainda sobra espaço antes do rótulo do ano
                outras = [ponto(i, p2[i])[1] for r2, p2 in series if r2.regime != melhor_key]
                ocupado = any(0 < oy - py < 13 for oy in outras)
                abaixo = ocupado and py - 10 >= y0 + 1.5
                _t(d, px, py + (-10 if abaixo else 5), pct_br(pts[i], 1), 6.5, NAVY, True, "middle")

    # nomes no fim das linhas (rótulo direto no lugar de legenda)
    fim = [ponto(len(anos) - 1, pts[-1])[1] - 2.5 for _, pts in series]
    fim = _espalhar(fim, 9.0, y0 - 2, y1 + 8)
    x_lab = x0 + slot * (len(anos) - 0.5) + 8
    for k, (r, pts) in enumerate(series):
        melhor = r.regime == melhor_key
        _t(d, x_lab, fim[k], f"{r.nome} {pct_br(pts[-1], 1)}", 7, cores[k][1], melhor)
    return d


# ─── 3. Composição da carga por tributo (barras empilhadas horizontais) ──────
def grafico_composicao_regimes(disponiveis, ano: int, melhor_key, regime_atual, comp, inp,
                               setor_obj, icms_uf):
    """Para cada regime, duas barras (hoje e no ano do estudo) divididas por tributo.
    Devolve (desenho, texto da leitura) ou None."""
    if not disponiveis or comp.valor_base <= 0:
        return None
    vb = comp.valor_base
    linhas = []
    for r in disponiveis:
        irpj = r.irpj_csll_estimado or 0.0
        hoje = _componentes(_res_atual(r, comp, inp, setor_obj, icms_uf), vb, irpj)
        novo = _componentes(_res_novo(r, ano, comp, inp, setor_obj, icms_uf), vb, irpj)
        linhas.append((r, hoje, novo))
    usados = [g for g in _GRUPOS
              if any(h[g[0]] > 0.005 or n[g[0]] > 0.005 for _, h, n in linhas)]
    if not usados:
        return None

    W = LARGURA
    leg = _legenda_layout([(cor, nome) for _, nome, cor in usados], W)
    leg_h = len(leg) * _ALT_LEG
    BAR_H, GAP_IN, GAP_GRP, TOP, AX_H = 11.0, 2.0, 10.0, 6.0, 16.0
    n = len(linhas)
    grp_h = 2 * BAR_H + GAP_IN
    plot_h = n * grp_h + (n - 1) * GAP_GRP
    H = TOP + plot_h + AX_H + 6.0 + leg_h + 4.0
    x_per, x0, x1 = 134.0, 140.0, W - 46.0
    y_top = H - TOP
    y_bot = y_top - plot_h

    totais = [sum(h.values()) for _, h, _ in linhas] + [sum(nv.values()) for _, _, nv in linhas]
    passo, lim = _escala(max(totais) * 1.06 if totais else 1.0, 6)
    esc = (x1 - x0) / lim

    d = Drawing(W, H)
    d.hAlign = "CENTER"
    _grade_x(d, x0, x1, y_bot - 3, y_top + 2, lim, passo,
             _fmt_pct_eixo(passo))
    chaves = [g[0] for g in usados]
    for i, (r, hoje, novo) in enumerate(linhas):
        yg = y_top - i * (grp_h + GAP_GRP)
        melhor = r.regime == melhor_key
        atual = bool(regime_atual) and r.regime == regime_atual
        yc = yg - grp_h / 2
        tag = _tag(melhor, atual)
        _t(d, 0, yc + (2.5 if tag else -3), r.nome, 8.5, INK_900 if melhor else INK_700, True)
        if tag:
            _t(d, 0, yc - 7, tag[0], 6.5, tag[1], True)
        for j, (rot, vals) in enumerate((("Hoje", hoje), (str(ano), novo))):
            y = yg - BAR_H - j * (BAR_H + GAP_IN)
            _t(d, x_per, y + 3, rot, 7, INK_600, False, "end")
            x = x0
            for chave in chaves:
                v = vals[chave]
                if v <= 0.005:
                    continue
                w = v * esc
                _rect(d, x, y, w, BAR_H, _COR_GRUPO[chave], WHITE)
                txt = pct_br(v, 1)
                if w >= _larg(txt, 6.3) + 5:
                    _t(d, x + w / 2, y + 3.4, txt, 6.3, _cor_texto_sobre(_COR_GRUPO[chave]), False, "middle")
                x += w
            _t(d, x + 4, y + 3, pct_br(sum(vals.values()), 1), 7.5, INK_900, True)
    _legenda_desenhar(d, leg, 4.0 + leg_h, W)

    # leitura: composição do regime recomendado
    r, hoje, novo = next((l for l in linhas if l[0].regime == melhor_key), linhas[0])
    top_h = _principais(hoje)
    top_n = _principais(novo)
    tot_h, tot_n = sum(hoje.values()), sum(novo.values())

    def _lst(top):
        return _lista([f"{_nome_texto(nm)} ({pct_br(v)})" for nm, v in top])

    if not top_h or not top_n:
        texto = (f"No {r.nome}, a carga é de {pct_br(tot_h)} da operação hoje e de "
                 f"{pct_br(tot_n)} em {ano}.")
    elif len(top_h) == 1 and len(top_n) == 1 and top_h[0][0] == top_n[0][0]:
        unico = _nome_texto(top_h[0][0])
        if abs(tot_n - tot_h) < 0.05:
            texto = (f"No {r.nome}, a carga de {pct_br(tot_h)} da operação é paga toda em "
                     f"{unico} e fica igual em {ano}.")
        else:
            texto = (f"No {r.nome}, a carga é paga toda em {unico} e passa de {pct_br(tot_h)} "
                     f"da operação para {pct_br(tot_n)} em {ano}.")
    else:
        texto = (
            f"No {r.nome}, a carga de hoje ({pct_br(tot_h)} da operação) vem de {_lst(top_h)}. "
            f"Em {ano}, passa a {pct_br(tot_n)}, formada por {_lst(top_n)}."
        )
    return d, texto


# ─── Colunas empilhadas (usadas na composição anual e no Split Payment) ──────
def _colunas_empilhadas(cats: list[str], valores: list[list[float]], series: list[tuple],
                        fmt_total, fmt_seg, tipo_eixo: str, destaque: int | None = None,
                        altura: float = 120.0) -> Drawing:
    """valores[i][j] = valor da série j na categoria i; as séries sobem na ordem dada."""
    W = LARGURA
    totais = [sum(v) for v in valores]
    vmax = (max(totais) if totais else 0.0) * 1.12
    passo, lim = _escala(vmax if vmax > 0 else 1.0)
    leg = _legenda_layout([(cor, nome) for nome, cor in series], W)
    leg_h = len(leg) * _ALT_LEG
    x0, x1 = 44.0, W - 8.0
    y0 = 4.0 + leg_h + 6.0 + 16.0
    y1 = y0 + altura
    H = y1 + 16.0
    d = Drawing(W, H)
    d.hAlign = "CENTER"
    slot = (x1 - x0) / len(cats)
    if destaque is not None:
        _rect(d, x0 + slot * destaque, y0, slot, altura, FAIXA)
    if tipo_eixo == "pct":
        fmt_eixo = _fmt_pct_eixo(passo)
    else:
        fmt_eixo = _brl_eixo
    _grade_y(d, x0, x1, y0, y1, lim, passo, fmt_eixo)
    larg_col = min(slot * 0.62, 38.0)
    for i, cat in enumerate(cats):
        cx = x0 + slot * (i + 0.5)
        y = y0
        for j, (nome, cor) in enumerate(series):
            v = valores[i][j]
            h = v / lim * altura
            if h <= 0.05:
                continue
            _rect(d, cx - larg_col / 2, y, larg_col, h, cor, WHITE)
            txt = fmt_seg(v)
            if h >= 9.0 and _larg(txt, 6.3) + 3 <= larg_col:
                _t(d, cx, y + h / 2 - 2.2, txt, 6.3, _cor_texto_sobre(cor), False, "middle")
            y += h
        _t(d, cx, y + 3, fmt_total(totais[i]), 7, INK_900, True, "middle")
        ref = destaque == i
        _t(d, cx, y0 - 11, cat, 7.5, INK_900 if ref else INK_600, ref, "middle")
    _legenda_desenhar(d, leg, 4.0 + leg_h, W)
    return d


# ─── 4. Evolução da composição do regime recomendado ─────────────────────────
def grafico_composicao_anual(r, ano_ref: int, comp, inp, setor_obj, icms_uf):
    """Colunas empilhadas de 2026 a 2033 para um regime. Devolve (desenho, leitura) ou None."""
    if r is None or comp.valor_base <= 0:
        return None
    vb = comp.valor_base
    irpj = r.irpj_csll_estimado or 0.0
    anos = list(range(2026, 2034))
    comps = [_componentes(_res_novo(r, a, comp, inp, setor_obj, icms_uf), vb, irpj) for a in anos]
    usados = [g for g in _GRUPOS if any(c[g[0]] > 0.005 for c in comps)]
    if not usados:
        return None
    valores = [[c[k] for k, _, _ in usados] for c in comps]
    d = _colunas_empilhadas(
        [str(a) for a in anos], valores, [(nome, cor) for _, nome, cor in usados],
        lambda v: pct_br(v, 1), lambda v: pct_br(v, 1), "pct",
        destaque=anos.index(ano_ref) if ano_ref in anos else None,
    )

    c26, c33 = comps[0], comps[-1]
    antigos = [k for k in ("pis_cofins", "icms", "iss") if any(c[k] > 0.005 for c in comps)]
    novos26, novos33 = c26["cbs"] + c26["ibs"], c33["cbs"] + c33["ibs"]
    if antigos:
        nomes = _lista([_NOME_GRUPO[k] for k in antigos])
        a26 = sum(c26[k] for k in antigos)
        a33 = sum(c33[k] for k in antigos)
        fim_antigos = (f"e {pct_br(a33)} em 2033" if a33 >= 0.05
                       else "e deixam de existir em 2033")
        if novos33 < 0.05:
            ini_novos = "CBS e IBS ficam zerados para este setor"
        elif novos26 >= 0.05:
            ini_novos = f"CBS e IBS vão de {pct_br(novos26)} em 2026 para {pct_br(novos33)} em 2033"
        else:
            ini_novos = f"CBS e IBS (simbólicos em 2026) chegam a {pct_br(novos33)} em 2033"
        texto = (
            f"No {r.nome}, os tributos que a reforma substitui ({nomes}) somam {pct_br(a26)} da "
            f"operação em 2026 {fim_antigos}, enquanto {ini_novos}."
        )
    else:
        t26, t33 = sum(c26.values()), sum(c33.values())
        if abs(t33 - t26) < 0.05:
            texto = (f"De 2026 a 2033, a carga do {r.nome} não muda: segue em {pct_br(t26)} "
                     f"da operação.")
        else:
            texto = (f"De 2026 a 2033, a carga do {r.nome} vai de {pct_br(t26)} para "
                     f"{pct_br(t33)} da operação.")
    if c33["irpj"] > 0.005:
        texto += f" O IRPJ/CSLL ({pct_br(c33['irpj'])}) não muda com a reforma."
    return d, texto


# ─── Barras divergentes (impacto da reforma e economia ao mudar de regime) ───
def _barras_divergentes(itens: list[tuple], rot_pos: str, rot_neg: str) -> Drawing:
    """itens = [(nome, valor, subtítulo ou None, destaque)]. Valor positivo vai para a
    direita (verde, economia) e negativo para a esquerda (vermelho, custo a mais)."""
    W = LARGURA
    n = len(itens)
    ROW_H, BAR_H, TOP = 24.0, 12.0, 6.0
    leg = _legenda_layout([(EMERALD, rot_pos), (RED, rot_neg)], W)
    leg_h = len(leg) * _ALT_LEG
    H = TOP + n * ROW_H + 8.0 + leg_h + 4.0
    nome_w, marg = 124.0, 66.0
    xa, xb = nome_w + marg, W - marg
    pos_max = max([v for _, v, _, _ in itens if v > 0], default=0.0)
    neg_max = max([-v for _, v, _, _ in itens if v < 0], default=0.0)
    total = pos_max + neg_max
    esc = (xb - xa) / total if total > 0 else 0.0
    x_zero = xa + neg_max * esc if total > 0 else (xa + xb) / 2

    d = Drawing(W, H)
    d.hAlign = "CENTER"
    y_top = H - TOP
    d.add(Line(x_zero, y_top + 2, x_zero, y_top - n * ROW_H + 2, strokeColor=INK_400, strokeWidth=0.8))
    for i, (nome, v, sub, dest) in enumerate(itens):
        yc = y_top - i * ROW_H - ROW_H / 2
        _t(d, 0, yc + (3 if sub else -2.5), nome, 8, INK_900 if dest else INK_700, dest)
        if sub:
            _t(d, 0, yc - 7, sub, 6.5, INK_400)
        w = abs(v) * esc
        if v >= 0.5:
            _rect(d, x_zero, yc - BAR_H / 2, w, BAR_H, EMERALD)
            _t(d, x_zero + w + 4, yc - 2.5, brl_curto(v, True), 7.5, INK_900, True)
        elif v <= -0.5:
            _rect(d, x_zero - w, yc - BAR_H / 2, w, BAR_H, RED)
            _t(d, x_zero - w - 4, yc - 2.5, brl_curto(v), 7.5, INK_900, True, "end")
        else:
            _t(d, x_zero + 4, yc - 2.5, "R$ 0", 7.5, INK_600, True)
    _legenda_desenhar(d, leg, 4.0 + leg_h, W)
    return d


def grafico_impacto_reforma(disponiveis, regime_atual, comp, inp):
    """Economia (ou custo a mais) anual da reforma em cada regime: sistema atual x novo.
    Usa `economia_anual`, a mesma conta da coluna 'Econ./Ano est.' da tabela de Variação."""
    if not disponiveis or comp.valor_base <= 0 or not inp.faturamento_anual:
        return None
    itens = []
    for r in disponiveis:
        eco = economia_anual(r, comp, inp)
        dp = r.diferenca_percentual
        sub = None
        if dp is not None:
            sub = f"{'+' if dp > 0 else ''}{pct_br(dp, 1)} na carga"
        atual = bool(regime_atual) and r.regime == regime_atual
        itens.append((r.nome + (" (atual)" if atual else ""), eco, sub, atual))
    return _barras_divergentes(itens, "Redução de carga com a reforma", "Aumento de carga com a reforma")


def grafico_economia_migracao(disponiveis, regime_atual, comp, inp):
    """Quanto cada regime economiza (ou custa a mais) por ano em relação ao regime atual,
    no novo sistema. Sem regime atual disponível, compara com o de maior carga.
    Devolve (desenho, nome do regime de referência, referência é o regime atual) ou None."""
    if len(disponiveis) < 2 or comp.valor_base <= 0 or not inp.faturamento_anual:
        return None
    base = next((r for r in disponiveis if r.regime == regime_atual), None)
    base_e_atual = base is not None
    if base is None:
        base = max(disponiveis, key=lambda r: r.total_novo or 0.0)
    esc = inp.faturamento_anual / comp.valor_base
    itens = []
    for r in disponiveis:
        eco = ((base.total_novo or 0.0) - (r.total_novo or 0.0)) * esc
        if r is base:
            sub = "regime atual" if base_e_atual else "maior carga"
            itens.append((r.nome, 0.0, sub, False))
        else:
            itens.append((r.nome, eco, None, False))
    itens.sort(key=lambda t: -t[1])
    d = _barras_divergentes(itens, f"Economia em relação ao {base.nome}", f"Custo a mais em relação ao {base.nome}")
    return d, base.nome, base_e_atual


# ─── DRE: para onde vai a receita (barras 100%) ──────────────────────────────
def grafico_dre(receita: float, trib_atual: float, trib_novo: float, cbs_ibs: float,
                custos, irpj: float, ano: int):
    """Duas barras (sistema atual e novo sistema), cada uma com 100% da receita bruta."""
    if receita <= 0:
        return None
    rot_res = "Resultado líquido" if custos is not None else "Resultado antes das despesas"
    cor_res = EMERALD
    c_custos = colors.HexColor("#CBD5E1")
    c_irpj = colors.HexColor("#64748B")
    custos_v = custos or 0.0

    def segmentos(trib: float, extra: float):
        res = receita - trib - extra - custos_v - irpj
        segs = [("Tributos sobre a receita (por dentro)", trib, AMBER)]
        if extra > 0.005:
            segs.append(("CBS e IBS (por fora)", extra, BRAND))
        if custos_v > 0.005:            # despesas informadas como zero não viram trecho vazio
            segs.append(("Custos e despesas", custos_v, c_custos))
        if irpj > 0.005:
            segs.append(("IRPJ e CSLL", irpj, c_irpj))
        if res > 0.005:
            segs.append((rot_res, res, cor_res))
        return segs, res

    barras = [("Sistema atual", *segmentos(trib_atual, 0.0)),
              (f"Novo sistema ({ano})", *segmentos(trib_novo, cbs_ibs))]
    legenda = []
    for _, segs, _ in barras:
        for nome, _, cor in segs:
            if nome not in [x[1] for x in legenda]:
                legenda.append((cor, nome))

    W = LARGURA
    leg = _legenda_layout(legenda, W)
    leg_h = len(leg) * _ALT_LEG
    # escala única para as duas barras; passa de 100% da receita só quando há prejuízo
    base = max([receita] + [sum(v for _, v, _ in segs) for _, segs, _ in barras])
    acima_100 = base > receita * 1.001
    BAR_H, GAP = 22.0, 18.0
    # com prejuízo entra o rótulo "100% da receita" no alto, acima dos valores das barras
    TOP = 24.0 if acima_100 else 14.0
    H = TOP + 2 * BAR_H + GAP + 8.0 + leg_h + 4.0
    x0, bw = 104.0, W - 104.0 - 6.0
    d = Drawing(W, H)
    d.hAlign = "CENTER"
    y_top = H - TOP
    for i, (nome, segs, res) in enumerate(barras):
        y = y_top - BAR_H - i * (BAR_H + GAP)
        _t(d, 0, y + 12, nome, 8, INK_900, True)
        if custos is not None:
            _t(d, 0, y + 2, f"Resultado: {brl_curto(res)}", 6.5, INK_400 if res >= 0 else RED)
        x = x0
        livre = -1e9        # fim do último rótulo colocado acima da barra
        for rot, v, cor in segs:
            w = v / base * bw
            _rect(d, x, y, w, BAR_H, cor, WHITE)
            txt = pct_br(v / receita * 100.0, 1)
            if w >= _larg(txt, 6.5, True) + 5:
                _t(d, x + w / 2, y + BAR_H / 2 - 2.3, txt, 6.5, _cor_texto_sobre(cor), True, "middle")
            else:
                # trecho estreito: o valor vai acima da barra, na cor do trecho
                lw = _larg(txt, 6.5, True)
                cx = max(x + w / 2, livre + lw / 2 + 2)
                _t(d, cx, y + BAR_H + 3, txt, 6.5, _misturar(cor, INK_900, 0.45), True, "middle")
                livre = cx + lw / 2
            x += w
    if acima_100:
        x100 = x0 + receita / base * bw
        d.add(Line(x100, y_top - 2 * BAR_H - GAP - 3, x100, H - 9, strokeColor=INK_600,
                   strokeWidth=0.6, strokeDashArray=[2, 2]))
        rot100 = "100% da receita"
        # o rótulo não passa da borda direita quando a marca fica perto do fim da barra
        cx100 = min(x100, W - _larg(rot100, 6.5, True) / 2 - 1)
        _t(d, cx100, H - 7, rot100, 6.5, INK_600, True, "middle")
    _legenda_desenhar(d, leg, 4.0 + leg_h, W)
    return d


# ─── Cronograma: vigência de cada tributo na transição (mapa de calor) ───────
def grafico_vigencia(tipo_setor):
    """Quanto da alíquota de cada tributo está em vigor em cada ano de 2026 a 2033."""
    anos = list(range(2026, 2034))
    cr = {a: get_cronograma(a) for a in anos}

    def vig_cbs(a: int) -> float:
        # 2026 é só teste (fração da referência do primeiro ano pleno); de 2027 em diante a
        # CBS vigora por inteiro, seja qual for a referência que o Senado fixar
        if a >= 2027:
            return 100.0
        ref = cr[2027].get("cbs_percentual") or 0.0
        return min(100.0, cr[a].get("cbs_percentual", 0.0) / ref * 100.0) if ref > 0 else 0.0

    def vig_ibs(a: int) -> float:
        # a fase de 10% a 40% (e 100% em 2033) é o fator do cronograma; antes dela só há o
        # IBS de teste de 0,1%, medido contra a referência plena
        c = cr[a]
        if (c.get("ibs_fator") or 0.0) > 0:
            return min(100.0, c["ibs_fator"] * 100.0)
        ref = cr[2033].get("ibs_percentual") or 0.0
        return min(100.0, c.get("ibs_percentual", 0.0) / ref * 100.0) if ref > 0 else 0.0

    H_ = colors.HexColor
    linhas = [("PIS e COFINS (federais)",
               [100.0 if cr[a].get("pis_cofins_ativo") else 0.0 for a in anos], H_("#FEF3C7"), H_("#F59E0B"))]
    if tipo_setor != "servico":
        linhas.append(("ICMS (estadual)", [cr[a].get("icms_fator", 0.0) * 100.0 for a in anos],
                       H_("#FFEDD5"), H_("#EA580C")))
    if tipo_setor != "produto":
        linhas.append(("ISS (municipal)", [cr[a].get("iss_fator", 0.0) * 100.0 for a in anos],
                       H_("#FFEDD5"), H_("#EA580C")))
    linhas.append(("CBS (federal)", [vig_cbs(a) for a in anos], H_("#DBEAFE"), BRAND))
    linhas.append(("IBS (estadual e municipal)", [vig_ibs(a) for a in anos], H_("#E0E7FF"), NAVY))

    W = LARGURA
    ROW_H, HEAD, TOP = 20.0, 16.0, 4.0
    H = TOP + HEAD + len(linhas) * ROW_H + 4.0
    x0 = 124.0
    cw = (W - x0 - 4.0) / len(anos)
    d = Drawing(W, H)
    d.hAlign = "CENTER"
    y_top = H - TOP
    for i, a in enumerate(anos):
        _t(d, x0 + cw * (i + 0.5), y_top - 11, str(a), 8, INK_900, True, "middle")
    for k, (nome, vals, c_claro, c_forte) in enumerate(linhas):
        y = y_top - HEAD - (k + 1) * ROW_H
        _t(d, 0, y + ROW_H / 2 - 2.8, nome, 8, INK_700, True)
        for i, v in enumerate(vals):
            fundo = INK_50 if v <= 0.005 else _misturar(c_claro, c_forte, v / 100.0)
            _rect(d, x0 + cw * i, y, cw, ROW_H, fundo, WHITE)
            if v <= 0.005:
                txt = "0%"
            elif v >= 99.5:
                txt = "100%"
            else:
                txt = pct_br(v, 1 if v < 10 else 0)
            _t(d, x0 + cw * (i + 0.5), y + ROW_H / 2 - 2.4, txt, 7,
               INK_400 if v <= 0.005 else _cor_texto_sobre(fundo), v > 0.005, "middle")
    return d


# ─── Direito a crédito: CBS e IBS bruto, crédito e líquido por ano ───────────
def grafico_split(fat_mensal: float, cred_pct: float, reducao: float):
    """CBS+IBS mensal de 2027 a 2033: o que é compensado por crédito e o que é recolhido.
    As alíquotas de cada ano vêm do cronograma do motor (`aliquotas_do_ano`), as mesmas da
    tabela 'Progressão do Crédito' da seção."""
    if fat_mensal <= 0:
        return None
    anos = list(range(2027, 2034))
    valores = []
    for a in anos:
        cbs, ibs = aliquotas_do_ano(a)
        bruto = fat_mensal * (cbs + ibs) * (1 - reducao)
        cred = bruto * cred_pct
        valores.append([bruto - cred, cred])
    return _colunas_empilhadas(
        [str(a) for a in anos], valores,
        [("CBS e IBS a recolher (líquido)", NAVY), ("Compensado por crédito de entrada", EMERALD)],
        lambda v: brl_curto(v), lambda v: brl_curto(v), "brl", destaque=None,
    )


# ─── Simples e MEI: crédito que o comprador PJ recupera ──────────────────────
def grafico_credito_b2b(itens: list[tuple]):
    """itens = [(rótulo, valor mensal em R$, cor)]; barras horizontais com o valor no fim."""
    if not itens:
        return None
    W = LARGURA
    ROW_H, BAR_H, TOP = 22.0, 12.0, 6.0
    H = TOP + len(itens) * ROW_H + 6.0
    nome_w, marg = 176.0, 70.0
    x0, x1 = nome_w, W - marg
    vmax = max(v for _, v, _ in itens)
    esc = (x1 - x0) / vmax if vmax > 0 else 0.0
    d = Drawing(W, H)
    d.hAlign = "CENTER"
    y_top = H - TOP
    d.add(Line(x0, y_top + 2, x0, y_top - len(itens) * ROW_H + 2, strokeColor=INK_400, strokeWidth=0.8))
    for i, (rot, v, cor) in enumerate(itens):
        yc = y_top - i * ROW_H - ROW_H / 2
        _t(d, 0, yc - 2.8, rot, 8, INK_700, True)
        w = v * esc
        _rect(d, x0, yc - BAR_H / 2, w, BAR_H, cor)
        _t(d, x0 + w + 4, yc - 2.5, brl_curto(v), 7.5, INK_900, True)
    return d
