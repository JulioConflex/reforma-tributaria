"""
Gráficos SVG do estudo em HTML (sem dependências externas, imprimem em vetor).

Cada função recebe dados já prontos e devolve uma string <svg>. Convenções:
  * largura fixa de 682 px (área útil da página A4), altura por parâmetro;
  * números no padrão brasileiro (vírgula decimal), sinal negativo "−" (U+2212);
  * rótulos de eixo arredondados em passos "bonitos", sem repetir valores;
  * cada gráfico usa ids de padrão únicos (o documento tem vários SVGs na mesma página HTML).
"""
from __future__ import annotations

import math
from html import escape as _esc

LARGURA = 682
FONTE = "Inter,sans-serif"

COR_GRADE = "#E6EBF4"
COR_EIXO = "#9BA8C2"
COR_TEXTO = "#334E6E"
COR_SUAVE = "#6B7592"
COR_NAVY = "#0A2540"
COR_CIANO = "#01D1FF"
COR_ALTA = "#C0392B"      # carga sobe
COR_BAIXA = "#1A6B3C"     # carga cai
COR_DESTAQUE = "#F1F9F4"


# ─── Formatação ───────────────────────────────────────────────────────────

def _num1(x: float) -> str:
    """Até uma casa decimal, sem ',0' sobrando: 12,5 / 12."""
    s = f"{x:.1f}".replace(".", ",")
    return s[:-2] if s.endswith(",0") else s


def fmt_pct_eixo(v: float) -> str:
    return _num1(v) + "%"


def fmt_pct(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",") + "%"


def fmt_milhar(v: float) -> str:
    """Inteiro com ponto de milhar: 12.373."""
    return f"{round(v):,}".replace(",", ".")


def rs_curto(v: float, sinal: bool = False) -> str:
    """
    Valor em reais abreviado para rótulos: R$ 950, R$ 12,5 mil, R$ 1,2 mi.
    Arredonda antes de escolher a unidade (999,96 mil vira 1 mi, não "1000 mil").
    """
    a = abs(v)
    if sinal:
        pref = "+" if v > 0.5 else ("−" if v < -0.5 else "")
    else:
        pref = "−" if v < -0.5 else ""
    if round(a) < 1000:
        return f"{pref}R$ {round(a)}"
    mil = a / 1000.0
    mil_arred = round(mil) if mil >= 100 else round(mil, 1)
    if mil_arred < 1000:
        return f"{pref}R$ {_num1(mil_arred) if mil_arred < 100 else str(int(mil_arred))} mil"
    mi = a / 1_000_000.0
    mi_arred = round(mi) if mi >= 100 else round(mi, 1)
    return f"{pref}R$ {_num1(mi_arred) if mi_arred < 100 else str(int(mi_arred))} mi"


def rs_inteiro(v: float, sinal: bool = False) -> str:
    """R$ 12.373 (sem centavos), com sinal opcional."""
    pref = ""
    if sinal:
        pref = "+" if v > 0.5 else ("−" if v < -0.5 else "")
    elif v < -0.5:
        pref = "−"
    return f"{pref}R$ {fmt_milhar(abs(v))}"


# ─── Escalas ──────────────────────────────────────────────────────────────

def _passo_bonito(intervalo: float, max_intervalos: int = 7) -> float:
    """Menor passo 'bonito' (1, 2, 2,5, 5 x 10^k) que cobre o intervalo em no máximo `max_intervalos` partes."""
    if intervalo <= 0:
        return 1.0
    exp = math.floor(math.log10(intervalo / max_intervalos))
    for e in (exp, exp + 1, exp + 2):
        for m in (1, 2, 2.5, 5):
            passo = m * (10 ** e)
            if intervalo / passo <= max_intervalos + 1e-9:
                return passo
    return 10 ** (exp + 3)


def eixo(vmin: float, vmax: float, alvo: int = 5) -> tuple[float, float, list]:
    """Escala 'bonita' que contém [vmin, vmax]: (limite inferior, limite superior, marcas)."""
    if vmax <= vmin:
        vmax = vmin + 1.0
    passo = _passo_bonito(vmax - vmin, alvo + 2)
    lo = math.floor(vmin / passo + 1e-9) * passo
    hi = math.ceil(vmax / passo - 1e-9) * passo
    n = int(round((hi - lo) / passo))
    marcas = [round(lo + i * passo, 10) for i in range(n + 1)]
    return lo, hi, marcas


def _quebra(texto: str, max_chars: int) -> list:
    """Quebra um rótulo em até 3 linhas por palavra."""
    palavras = texto.split()
    linhas: list = []
    atual = ""
    for p in palavras:
        if atual and len(atual) + 1 + len(p) > max_chars:
            linhas.append(atual)
            atual = p
        else:
            atual = f"{atual} {p}".strip()
    if atual:
        linhas.append(atual)
    return linhas[:3]


def _t(x: float, y: float, texto: str, tam: float = 9, cor: str = COR_SUAVE, anc: str = "start",
       peso: int = 400, extra: str = "") -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{tam}" fill="{cor}" text-anchor="{anc}" '
        f'font-weight="{peso}" font-family="{FONTE}"{extra}>{_esc(texto)}</text>'
    )


def _separa_rotulos(ys: list, minimo: float, lo: float, hi: float) -> list:
    """Afasta rótulos que ficariam um sobre o outro (ys = posições desejadas, devolve na mesma ordem)."""
    ordem = sorted(range(len(ys)), key=lambda i: ys[i])
    pos = [ys[i] for i in ordem]
    for k in range(1, len(pos)):
        if pos[k] - pos[k - 1] < minimo:
            pos[k] = pos[k - 1] + minimo
    # se passou do limite inferior, empurra o conjunto para cima
    if pos and pos[-1] > hi:
        desloc = pos[-1] - hi
        pos = [p - desloc for p in pos]
        for k in range(len(pos) - 2, -1, -1):
            if pos[k + 1] - pos[k] < minimo:
                pos[k] = pos[k + 1] - minimo
    if pos and pos[0] < lo:
        desloc = lo - pos[0]
        pos = [p + desloc for p in pos]
    saida = [0.0] * len(ys)
    for k, i in enumerate(ordem):
        saida[i] = pos[k]
    return saida


def _abre(h: float) -> str:
    return (
        f'<svg viewBox="0 0 {LARGURA} {h:.0f}" width="{LARGURA}" height="{h:.0f}" '
        f'style="width:100%;height:auto;display:block" xmlns="http://www.w3.org/2000/svg" '
        f'font-family="{FONTE}">'
    )


def _grade_y(ml: float, mt: float, pw: float, ph: float, lo: float, hi: float, marcas: list, fmt) -> str:
    saida = []
    for m in marcas:
        yy = mt + ph - (m - lo) / (hi - lo) * ph
        forte = abs(m) < 1e-9
        saida.append(
            f'<line x1="{ml:.1f}" y1="{yy:.1f}" x2="{ml + pw:.1f}" y2="{yy:.1f}" '
            f'stroke="{COR_EIXO if forte else COR_GRADE}" stroke-width="{1 if forte else 0.8}"/>'
        )
        saida.append(_t(ml - 6, yy + 3, fmt(m), 8, COR_EIXO, "end"))
    return "".join(saida)


def _legenda(itens: list, x: float, y: float, largura_max: float) -> tuple[str, float]:
    """
    Legenda em linha(s): itens = [(texto, cor, 'solido'|'hachura', id_padrao|None)].
    Devolve (svg, altura usada).
    """
    saida = []
    cx, cy = x, y
    for texto, cor, tipo, pid in itens:
        larg = 14 + len(texto) * 4.9 + 14
        if cx + larg > x + largura_max and cx > x:
            cx = x
            cy += 14
        fill = f"url(#{pid})" if (tipo == "hachura" and pid) else cor
        saida.append(f'<rect x="{cx:.1f}" y="{cy - 8:.1f}" width="9" height="9" rx="2" fill="{fill}" stroke="{cor}" stroke-width="0.6"/>')
        saida.append(_t(cx + 13, cy, texto, 8.5, COR_TEXTO))
        cx += larg
    return "".join(saida), (cy - y) + 14


def _padrao_hachura(pid: str, cor: str) -> str:
    return (
        f'<pattern id="{pid}" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        f'<rect width="4" height="4" fill="{cor}" fill-opacity=".18"/>'
        f'<line x1="0" y1="0" x2="0" y2="4" stroke="{cor}" stroke-width="1.7"/></pattern>'
    )


# ─── 1. Carga total por regime: hoje, ano de referência e 2033 ────────────

def svg_barras_regimes(grupos: list, periodos: list, uid: str = "g1", h: float = 270,
                       nota_hachura: bool = True) -> str:
    """
    Barras agrupadas e empilhadas.
      grupos   = [{"rotulo", "sub" (opcional), "destaque": bool, "barras": [{"base": %, "ic": %}, ...]}]
      periodos = [(rótulo, cor), ...]   (na mesma ordem das barras)
    Segmento sólido = tributos sobre a receita; segmento hachurado = IRPJ/CSLL.
    """
    ml, mr, mt, mb = 40.0, 10.0, 30.0, 58.0
    pw, ph = LARGURA - ml - mr, h - mt - mb
    totais = [b["base"] + b["ic"] for g in grupos for b in g["barras"]]
    lo, hi, marcas = eixo(0, max(totais + [1.0]) * 1.10)
    def y(v: float) -> float:
        return mt + ph - (v - lo) / (hi - lo) * ph

    nb = len(periodos)
    gw = pw / max(len(grupos), 1)
    bw = min(36.0, gw / (nb + 1.3))
    gap = 4.0
    ocupa = nb * bw + (nb - 1) * gap
    tem_ic = any(b["ic"] > 0.005 for g in grupos for b in g["barras"])

    partes = [_abre(h), "<defs>"]
    for k, (_, cor) in enumerate(periodos):
        partes.append(_padrao_hachura(f"{uid}h{k}", cor))
    partes.append("</defs>")
    partes.append(_grade_y(ml, mt, pw, ph, lo, hi, marcas, fmt_pct_eixo))

    for i, g in enumerate(grupos):
        gx = ml + gw * i
        if g.get("destaque"):
            partes.append(f'<rect x="{gx + 3:.1f}" y="{mt - 22:.1f}" width="{gw - 6:.1f}" height="{ph + 22:.1f}" rx="7" fill="{COR_DESTAQUE}"/>')
            partes.append(_t(gx + gw / 2, mt - 10, "★ menor carga no ano de referência", 7.5, COR_BAIXA, "middle", 700))
        x0 = gx + (gw - ocupa) / 2
        for k, b in enumerate(g["barras"]):
            cor = periodos[k][1]
            bx = x0 + k * (bw + gap)
            base, ic = b["base"], b["ic"]
            y_base = y(base)
            alt_base = max(0.0, y(0) - y_base)
            if alt_base > 0.3:
                partes.append(f'<rect x="{bx:.1f}" y="{y_base:.1f}" width="{bw:.1f}" height="{alt_base:.1f}" fill="{cor}" rx="2"/>')
            if ic > 0.005:
                y_top = y(base + ic)
                alt_ic = max(0.0, y_base - y_top)
                partes.append(f'<rect x="{bx:.1f}" y="{y_top:.1f}" width="{bw:.1f}" height="{alt_ic:.1f}" fill="url(#{uid}h{k})" stroke="{cor}" stroke-width="0.7" rx="2"/>')
            partes.append(_t(bx + bw / 2, y(base + ic) - 4, fmt_pct(base + ic), 8.5, COR_NAVY, "middle", 700))
        partes.append(_t(gx + gw / 2, mt + ph + 16, g["rotulo"], 10, COR_NAVY, "middle", 700))
        if g.get("sub"):
            partes.append(_t(gx + gw / 2, mt + ph + 28, g["sub"], 8, COR_EIXO, "middle"))

    itens = [(rot, cor, "solido", None) for rot, cor in periodos]
    leg, _ = _legenda(itens, ml, h - 18, pw)
    partes.append(leg)
    if tem_ic and nota_hachura:
        partes.append(_t(LARGURA - mr, h - 18, "sólido: tributos sobre a receita · hachurado: IRPJ/CSLL", 8, COR_SUAVE, "end"))
    partes.append("</svg>")
    return "".join(partes)


# ─── 2. Evolução da carga total, ano a ano ────────────────────────────────

def svg_evolucao(series: list, anos: list, ano_ref: int, linha_hoje: tuple | None = None,
                 h: float = 270) -> str:
    """
    Linhas por regime. series = [{"rotulo", "cor", "valores": [%...], "principal": bool}].
    linha_hoje = (valor %, rótulo) desenha a referência tracejada do sistema atual.
    """
    ml, mr, mt, mb = 40.0, 124.0, 22.0, 30.0
    pw, ph = LARGURA - ml - mr, h - mt - mb
    todos = [v for s in series for v in s["valores"]] + ([linha_hoje[0]] if linha_hoje else [])
    vmin, vmax = min(todos), max(todos)
    pad = max((vmax - vmin) * 0.12, 1.0)
    lo, hi, marcas = eixo(max(0.0, vmin - pad), vmax + pad)
    def y(v: float) -> float:
        return mt + ph - (v - lo) / (hi - lo) * ph
    n = len(anos)
    passo = pw / (n - 1) if n > 1 else pw
    def x(i: int) -> float:
        return ml + i * passo

    partes = [_abre(h)]
    # faixa do ano de referência
    if ano_ref in anos:
        ir = anos.index(ano_ref)
        bx0, bx1 = max(ml, x(ir) - passo / 2), min(ml + pw, x(ir) + passo / 2)
        partes.append(f'<rect x="{bx0:.1f}" y="{mt - 6:.1f}" width="{bx1 - bx0:.1f}" height="{ph + 6:.1f}" fill="#EDF5FF" rx="5"/>')
        partes.append(_t(x(ir), mt - 10, "ano de referência", 7.5, "#1A4F9C", "middle", 700))
    partes.append(_grade_y(ml, mt, pw, ph, lo, hi, marcas, fmt_pct_eixo))
    for i, a in enumerate(anos):
        partes.append(_t(x(i), mt + ph + 16, str(a), 8.5, COR_NAVY if a == ano_ref else COR_EIXO, "middle", 700 if a == ano_ref else 400))

    if linha_hoje:
        yh = y(linha_hoje[0])
        partes.append(f'<line x1="{ml:.1f}" y1="{yh:.1f}" x2="{ml + pw:.1f}" y2="{yh:.1f}" stroke="{COR_SUAVE}" stroke-width="1" stroke-dasharray="5,4"/>')
        partes.append(_t(ml + pw - 4, yh + 11, linha_hoje[1], 8, COR_SUAVE, "end", 600))

    # principal por último, para ficar na frente
    for s in sorted(series, key=lambda s: 1 if s.get("principal") else 0):
        pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(s["valores"]))
        larg = 3.0 if s.get("principal") else 2.0
        partes.append(f'<polyline points="{pts}" fill="none" stroke="{s["cor"]}" stroke-width="{larg}" stroke-linejoin="round" stroke-linecap="round"/>')
        for i, v in enumerate(s["valores"]):
            ref = anos[i] == ano_ref
            partes.append(f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="{4 if ref else 2.4}" fill="{s["cor"] if ref else "white"}" stroke="{s["cor"]}" stroke-width="1.6"/>')

    # valores no ano de referência (acima da série mais alta, abaixo das demais)
    if ano_ref in anos:
        ir = anos.index(ano_ref)
        ordenadas = sorted(series, key=lambda s: -s["valores"][ir])
        for k, s in enumerate(ordenadas):
            v = s["valores"][ir]
            acima = (k == 0) or (len(ordenadas) == 1)
            partes.append(_t(x(ir), y(v) + (-9 if acima else 15), fmt_pct(v), 8.5, s["cor"], "middle", 700))

    # rótulos finais (nome e valor de 2033), sem sobreposição
    ult = n - 1
    desejado = [y(s["valores"][ult]) + 3 for s in series]
    fixados = _separa_rotulos(desejado, 12.5, mt + 4, mt + ph + 4)
    for s, yy in zip(series, fixados):
        partes.append(_t(ml + pw + 9, yy, f'{s["rotulo"]} {fmt_pct(s["valores"][ult])}', 8.5, s["cor"], "start", 700))
    partes.append("</svg>")
    return "".join(partes)


# ─── 3. Composição da carga por tributo ──────────────────────────────────

def svg_composicao(linhas: list, familias: dict, uid: str = "g3", fmt=None, margem_esq: float = 84.0) -> str:
    """
    Barras horizontais empilhadas (uma por período).
      linhas   = [{"rotulo", "segmentos": [(chave, valor %)]}]
      familias = {chave: (rótulo, cor, hachura:bool)} na ordem da legenda
      fmt      = formatador dos rótulos (padrão: percentual com vírgula)
    """
    fmt = fmt or fmt_pct
    ml, mr, mt = margem_esq, 62.0, 8.0
    esp, alt, gap_leg = 26.0, 24.0, 30.0
    usadas = [k for k in familias if any(any(c == k and v > 0.0049 for c, v in l["segmentos"]) for l in linhas)]
    leg_itens = [(familias[k][0], familias[k][1], "hachura" if familias[k][2] else "solido", f"{uid}p{k}") for k in usadas]
    leg_svg, leg_h = _legenda(leg_itens, ml, 0, LARGURA - ml - 10)
    h = mt + len(linhas) * esp + gap_leg + leg_h
    pw = LARGURA - ml - mr
    vmax = max(sum(v for _, v in l["segmentos"]) for l in linhas) or 1.0

    partes = [_abre(h), "<defs>"]
    for k in usadas:
        if familias[k][2]:
            partes.append(_padrao_hachura(f"{uid}p{k}", familias[k][1]))
    partes.append("</defs>")
    for i, l in enumerate(linhas):
        yy = mt + i * esp
        partes.append(_t(ml - 8, yy + alt / 2 + 3, l["rotulo"], 9, COR_NAVY, "end", 700))
        xx = ml
        total = 0.0
        for chave, v in l["segmentos"]:
            if v <= 0.0049:
                continue
            w = v / vmax * pw
            rot, cor, hach = familias[chave]
            fill = f"url(#{uid}p{chave})" if hach else cor
            partes.append(f'<rect x="{xx:.1f}" y="{yy:.1f}" width="{w:.1f}" height="{alt:.1f}" fill="{fill}" stroke="white" stroke-width="1"/>')
            if w >= 36:
                cor_txt = COR_NAVY if (hach or chave in ("cbs", "pis_cofins")) else "white"
                partes.append(_t(xx + w / 2, yy + alt / 2 + 3, fmt(v), 8, cor_txt, "middle", 700))
            xx += w
            total += v
        partes.append(_t(xx + 6, yy + alt / 2 + 3, fmt(total), 9, COR_NAVY, "start", 700))
    partes.append(f'<g transform="translate(0,{mt + len(linhas) * esp + 14:.1f})">{leg_svg}</g>')
    partes.append("</svg>")
    return "".join(partes)


# ─── 4. Cascata: do sistema atual ao novo ────────────────────────────────

def svg_ponte(passos: list, h: float = 280) -> str:
    """
    Cascata. passos = [{"rotulo", "valor", "tipo": "total"|"delta"}]; o primeiro e o último são totais.
    Delta positivo (a carga sobe) em vermelho, negativo (a carga cai) em verde.
    """
    ml, mr, mt, mb = 52.0, 12.0, 26.0, 56.0
    pw, ph = LARGURA - ml - mr, h - mt - mb
    niveis = []      # (início, fim) de cada barra
    acum = 0.0
    for p in passos:
        if p["tipo"] == "total":
            niveis.append((0.0, p["valor"]))
            acum = p["valor"]
        else:
            niveis.append((acum, acum + p["valor"]))
            acum += p["valor"]
    topo = max(max(a, b) for a, b in niveis)
    lo, hi, marcas = eixo(0, topo * 1.12)
    def y(v: float) -> float:
        return mt + ph - (v - lo) / (hi - lo) * ph
    n = len(passos)
    gw = pw / n
    bw = min(58.0, gw * 0.66)

    partes = [_abre(h), _grade_y(ml, mt, pw, ph, lo, hi, marcas, lambda v: rs_curto(v))]
    for i, (p, (a, b)) in enumerate(zip(passos, niveis)):
        cx = ml + gw * i + gw / 2
        topo_barra, base_barra = y(max(a, b)), y(min(a, b))
        if p["tipo"] == "total":
            cor = p.get("cor") or (COR_NAVY if i else "#334E6E")
        else:
            cor = COR_ALTA if p["valor"] > 0 else COR_BAIXA
        partes.append(f'<rect x="{cx - bw / 2:.1f}" y="{topo_barra:.1f}" width="{bw:.1f}" height="{max(base_barra - topo_barra, 1.2):.1f}" fill="{cor}" rx="2"/>')
        rot_val = rs_inteiro(p["valor"], sinal=(p["tipo"] == "delta"))
        partes.append(_t(cx, topo_barra - 5, rot_val, 8.5, cor, "middle", 700))
        if i < n - 1:
            partes.append(f'<line x1="{cx + bw / 2:.1f}" y1="{y(b):.1f}" x2="{cx + gw - bw / 2:.1f}" y2="{y(b):.1f}" stroke="{COR_EIXO}" stroke-width="0.8" stroke-dasharray="2,2"/>')
        for j, linha in enumerate(_quebra(p["rotulo"], 15)):
            partes.append(_t(cx, mt + ph + 15 + j * 10.5, linha, 8.5, COR_TEXTO, "middle", 600 if p["tipo"] == "total" else 400))
    partes.append("</svg>")
    return "".join(partes)


# ─── 5. Impacto anual em R$ ──────────────────────────────────────────────

def svg_impacto_anual(series: list, anos: list, ano_ref: int, h: float = 250) -> str:
    """
    Barras por ano, acima do zero (a carga sobe) ou abaixo (cai), em R$ por ano.
    series = [{"rotulo", "cor", "valores": [R$ por ano...]}]
    """
    ml, mr, mt, mb = 56.0, 10.0, 28.0, 52.0
    pw, ph = LARGURA - ml - mr, h - mt - mb
    todos = [v for s in series for v in s["valores"]] + [0.0]
    vmin, vmax = min(todos), max(todos)
    folga = max(vmax - vmin, 1.0) * 0.14
    lo, hi, marcas = eixo(vmin - (folga if vmin < 0 else 0), vmax + (folga if vmax > 0 else 0))
    def y(v: float) -> float:
        return mt + ph - (v - lo) / (hi - lo) * ph
    n = len(anos)
    gw = pw / n
    ns = len(series)
    bw = min(30.0, gw / (ns + 0.9))
    ocupa = ns * bw + (ns - 1) * 3
    partes = [_abre(h), _grade_y(ml, mt, pw, ph, lo, hi, marcas, lambda v: rs_curto(v))]
    for i, a in enumerate(anos):
        gx = ml + gw * i
        if a == ano_ref:
            partes.append(f'<rect x="{gx + 2:.1f}" y="{mt - 14:.1f}" width="{gw - 4:.1f}" height="{ph + 14:.1f}" fill="#EDF5FF" rx="5"/>')
            partes.append(_t(gx + gw / 2, mt - 5, "ano de referência", 7.5, "#1A4F9C", "middle", 700))
    partes.append(f'<line x1="{ml:.1f}" y1="{y(0):.1f}" x2="{ml + pw:.1f}" y2="{y(0):.1f}" stroke="{COR_EIXO}" stroke-width="1"/>')
    for i, a in enumerate(anos):
        gx = ml + gw * i
        x0 = gx + (gw - ocupa) / 2
        for k, s in enumerate(series):
            v = s["valores"][i]
            bx = x0 + k * (bw + 3)
            y0, y1 = y(0), y(v)
            alt = abs(y1 - y0)
            if alt > 0.4:
                partes.append(f'<rect x="{bx:.1f}" y="{min(y0, y1):.1f}" width="{bw:.1f}" height="{alt:.1f}" fill="{s["cor"]}" rx="2"/>')
            ypos = (y1 - 4) if v >= 0 else (y1 + 11)
            partes.append(_t(bx + bw / 2, ypos, rs_curto(v, sinal=True), 7.5 if ns > 1 else 8.5, s["cor"], "middle", 700))
        partes.append(_t(gx + gw / 2, mt + ph + 16, str(a), 9, COR_NAVY if a == ano_ref else COR_TEXTO, "middle", 700 if a == ano_ref else 400))
    itens = [(s["rotulo"], s["cor"], "solido", None) for s in series]
    leg, _ = _legenda(itens, ml, h - 16, pw)
    partes.append(leg)
    partes.append("</svg>")
    return "".join(partes)


# ─── 6. Curva do crédito de entrada ──────────────────────────────────────

def svg_curva_credito(deltas: list, series: list, viradas: list | None = None, h: float = 250,
                      deltas_tabela: list | None = None, titulo: str = "") -> str:
    """
    Carga total (%) de cada regime conforme o crédito de entrada varia (em p.p. em torno do informado).
      series  = [{"rotulo", "cor", "valores": [%...], "principal": bool}]  (alinhado a `deltas`)
      viradas = [(delta, texto)] marcações de troca do regime de menor carga
    """
    ml, mr, mt, mb = 40.0, 124.0, 26.0, 36.0
    pw, ph = LARGURA - ml - mr, h - mt - mb
    todos = [v for s in series for v in s["valores"]]
    vmin, vmax = min(todos), max(todos)
    pad = max((vmax - vmin) * 0.10, 0.5)
    lo, hi, marcas = eixo(max(0.0, vmin - pad), vmax + pad)
    d0, d1 = min(deltas), max(deltas)
    def y(v: float) -> float:
        return mt + ph - (v - lo) / (hi - lo) * ph
    def x(d: float) -> float:
        return ml + (d - d0) / (d1 - d0) * pw if d1 > d0 else ml

    partes = [_abre(h)]
    if titulo:
        partes.append(_t(ml, 12, titulo, 9, COR_NAVY, "start", 700))
    partes.append(_grade_y(ml, mt, pw, ph, lo, hi, marcas, fmt_pct_eixo))
    # marcas do eixo x a cada 10 p.p. (e a base)
    passo_x = 10
    d = math.ceil(d0 / passo_x) * passo_x
    while d <= d1 + 1e-9:
        partes.append(f'<line x1="{x(d):.1f}" y1="{mt + ph:.1f}" x2="{x(d):.1f}" y2="{mt + ph + 4:.1f}" stroke="{COR_EIXO}" stroke-width="0.8"/>')
        rot = "base" if d == 0 else (f"+{d:.0f} p.p." if d > 0 else f"−{abs(d):.0f} p.p.")
        partes.append(_t(x(d), mt + ph + 15, rot, 8.5, COR_NAVY if d == 0 else COR_SUAVE, "middle", 700 if d == 0 else 400))
        d += passo_x
    partes.append(_t(ml + pw / 2, mt + ph + 29, "variação do crédito de entrada em relação ao informado, em pontos percentuais (p.p.)", 8, COR_EIXO, "middle"))
    # base (delta 0)
    if d0 <= 0 <= d1:
        partes.append(f'<line x1="{x(0):.1f}" y1="{mt - 4:.1f}" x2="{x(0):.1f}" y2="{mt + ph:.1f}" stroke="{COR_NAVY}" stroke-width="1" stroke-dasharray="4,3"/>')
    # viradas do regime mais barato
    for dv, texto in (viradas or []):
        if d0 <= dv <= d1:
            partes.append(f'<line x1="{x(dv):.1f}" y1="{mt - 4:.1f}" x2="{x(dv):.1f}" y2="{mt + ph:.1f}" stroke="{COR_BAIXA}" stroke-width="1" stroke-dasharray="1.5,2.5"/>')
            ancora = "end" if x(dv) > ml + pw * 0.7 else "start"
            dx = -4 if ancora == "end" else 4
            partes.append(_t(x(dv) + dx, mt + 8, texto, 7.5, COR_BAIXA, ancora, 700))
    for s in sorted(series, key=lambda s: 1 if s.get("principal") else 0):
        pts = " ".join(f"{x(dd):.1f},{y(v):.1f}" for dd, v in zip(deltas, s["valores"]))
        partes.append(f'<polyline points="{pts}" fill="none" stroke="{s["cor"]}" stroke-width="{3 if s.get("principal") else 2}" stroke-linejoin="round" stroke-linecap="round"/>')
        for dd, v in zip(deltas, s["valores"]):
            if deltas_tabela is None or dd in deltas_tabela:
                partes.append(f'<circle cx="{x(dd):.1f}" cy="{y(v):.1f}" r="{3.6 if dd == 0 else 2.6}" fill="{s["cor"] if dd == 0 else "white"}" stroke="{s["cor"]}" stroke-width="1.5"/>')
    desejado = [y(s["valores"][-1]) + 3 for s in series]
    fixados = _separa_rotulos(desejado, 12.5, mt + 4, mt + ph + 4)
    for s, yy in zip(series, fixados):
        partes.append(_t(ml + pw + 9, yy, f'{s["rotulo"]} {fmt_pct(s["valores"][-1])}', 8.5, s["cor"], "start", 700))
    partes.append("</svg>")
    return "".join(partes)
