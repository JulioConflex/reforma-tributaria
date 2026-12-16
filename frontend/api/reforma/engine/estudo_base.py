"""
Primitivas visuais e de formatação do estudo em HTML (A4), compartilhadas por todas as páginas.

A numeração de páginas e de seções é automática: cada página sai com marcadores (@@PG@@, @@SEC@@ e
comentários) e `numerar()` os resolve na montagem, na ordem final. Assim, incluir ou omitir uma página
não obriga a renumerar nada, e o sumário é gerado a partir do que realmente existe no documento.
"""
from __future__ import annotations

import re
from html import escape as _esc
from pathlib import Path

from .regras import get_cronograma

# ─── Logo (WebP real, base64) ──────────────────────────────────────────────
_B64_FILE = Path(__file__).parent.parent / "assets" / "conflex-logo-b64.txt"
_LOGO_B64 = _B64_FILE.read_text(encoding="ascii").strip()
_LOGO_SRC = f"data:image/webp;base64,{_LOGO_B64}"

_C_B64_FILE = Path(__file__).parent.parent / "assets" / "conflex-c-b64.txt"
_C_B64 = _C_B64_FILE.read_text(encoding="ascii").strip()
_C_SRC = f"data:image/png;base64,{_C_B64}"

# ─── Formatters ────────────────────────────────────────────────────────────

def _sufixo_cenario(mc) -> str:
    """Indica no estudo o cenário de enquadramento simulado, quando difere do padrão do setor."""
    rotulo = getattr(mc, "cenario_reducao", None)
    return f" (cenário: {_esc(rotulo)})" if rotulo else ""


_MENOS = "\u2212"   # sinal de menos real (U+2212), o mesmo de _sinal_br e _pp


def _br(x: float) -> str:
    """Valor em reais no padrão brasileiro; negativo sai como −R$ 0,98 (e nunca como "R$ -0,98" ou "-0,00")."""
    neg = round(x, 2) < 0
    s = f"{abs(x):,.2f}".replace(",", "§").replace(".", ",").replace("§", ".")
    return f"{_MENOS if neg else ''}R$ {s}"


def _n(x: float, dec: int = 2) -> str:
    """Número no padrão brasileiro (milhar com ponto, decimal com vírgula); negativo com sinal de menos real."""
    neg = round(x, dec) < 0
    s = f"{abs(x):,.{dec}f}".replace(",", "§").replace(".", ",").replace("§", ".")
    return (_MENOS if neg else "") + s


def _pct(x: float) -> str:
    """Percentual com vírgula decimal (padrão brasileiro): 9,02%."""
    return f"{x:.2f}".replace(".", ",") + "%"


def _pct1(x: float) -> str:
    """Percentual com uma casa: 9,0%."""
    return f"{x:.1f}".replace(".", ",") + "%"


def _pp(x: float) -> str:
    """Pontos percentuais com sinal: +10 p.p. / −10 p.p. / base."""
    if round(x) == 0:
        return "base"
    sinal = "+" if x > 0 else "−"
    return f"{sinal}{abs(x):.0f} p.p."


def _sinal_br(x: float) -> str:
    """Valor em reais com sinal explícito (+R$ 1.000,00 / −R$ 1.000,00)."""
    if abs(x) < 0.005:
        return _br(0.0)
    return ("+" if x > 0 else "−") + _br(abs(x))


def _fmt_ref_pct(frac: float) -> str:
    """Fração (0..1) como percentual inteiro: 0,4 -> 40%."""
    return f"{frac * 100:.0f}%".replace(".", ",")


_RE_RS_MILHAR_EN = re.compile(r"(R\$\s?)(\d{1,3}(?:,\d{3})+)(?![\d,])")    # R$ 62,100 -> R$ 62.100
_RE_RS_DECIMAL_PONTO = re.compile(r"(R\$\s?)(\d+)\.(\d{2})(?![\d.])")       # R$ 81.05 -> R$ 81,05
_RE_PCT_DECIMAL_PONTO = re.compile(r"(?<![\w.,])(\d+)\.(\d+)(?=\s?(?:%|p\.p\.))")  # 10.5% -> 10,5%; 0.1 p.p. -> 0,1 p.p.


def _ptbr(texto) -> str:
    """
    Normaliza para o padrão brasileiro os números das frases que vêm do motor de cálculo
    (que mistura vírgula e ponto decimal): "0.65%" -> "0,65%", "0.1 p.p." -> "0,1 p.p.", "R$ 62,100" -> "R$ 62.100".
    Só deve ser aplicado a textos do motor; os valores já formatados em pt-BR passam sem alteração.
    """
    if not texto:
        return "" if texto is None else str(texto)
    t = str(texto)
    t = _RE_RS_MILHAR_EN.sub(lambda m: m.group(1) + m.group(2).replace(",", "."), t)
    t = _RE_RS_DECIMAL_PONTO.sub(lambda m: f"{m.group(1)}{m.group(2)},{m.group(3)}", t)
    t = _RE_PCT_DECIMAL_PONTO.sub(lambda m: f"{m.group(1)},{m.group(2)}", t)
    return t


def _ref_plena() -> tuple[float, float]:
    """CBS e IBS de referência plena (2033), em %, lidos do cronograma.json."""
    c = get_cronograma(2033)
    return c["cbs_percentual"] * 100, c["ibs_percentual"] * 100


def _pct_ref(x: float) -> str:
    """
    Alíquota de referência em %, SEM arredondar: até quatro casas e sem zeros sobrando, vírgula decimal
    (10,5 -> 10,5%; 1,75 -> 1,75%; 3,675 -> 3,675%). A quarta casa só absorve o ruído do ponto flutuante.
    """
    return f"{x:.4f}".rstrip("0").rstrip(".").replace(".", ",") + "%"


def _ref_txt(x: float) -> str:
    return _pct_ref(x)


REGIME_LABEL = {
    "lucro_real": "Lucro Real",
    "lucro_presumido": "Lucro Presumido",
    "simples_nacional": "Simples Nacional",
    "mei": "MEI",
}

REGIME_COLOR = {
    "lucro_real": "#0A2540",
    "lucro_presumido": "#E8A838",
    "simples_nacional": "#17A589",
    "mei": "#9BA8C2",
}

# ─── Logo / Watermark ──────────────────────────────────────────────────────

# Logo em fundo escuro (capa): imagem direta, texto branco visível
LOGO_LIGHT = f'<img src="{_LOGO_SRC}" style="height:32px;display:block">'

# Logo em fundo branco (cabeçalhos): C ciano + texto navy separados, sem filtro
LOGO_DARK = (
    f'<span style="display:inline-flex;align-items:center;gap:5px;flex-shrink:0">'
    f'<img src="{_C_SRC}" style="height:20px;width:auto;display:block">'
    f'<span style="font-size:12px;font-weight:700;color:#0A2540;letter-spacing:-0.01em">conflex</span>'
    f'</span>'
)

# Marca d'água centralizada na página
WM = (
    f'<img src="{_LOGO_SRC}" style="width:320px;position:absolute;top:50%;left:50%;'
    f'transform:translate(-50%,-50%) rotate(-15deg);opacity:0.04;'
    f'pointer-events:none;z-index:0;filter:grayscale(100%)">'
)

# ─── Layout helpers ────────────────────────────────────────────────────────

TOK_PG = "@@PG@@"
TOK_SEC = "@@SEC@@"
_RE_SEC = re.compile(r"<!--SEC\|([^|]*)\|([^>]*?)-->")
_CONT = "<!--CONT-->"


def _hdr(empresa: str) -> str:
    return (
        f'<div style="height:48px;padding:0 56px;display:flex;align-items:center;'
        f'justify-content:space-between;border-bottom:1px solid #DCE3EF;flex-shrink:0;background:white;position:relative;z-index:1">'
        f'<span style="font-size:10px;color:#9BA8C2">Estudo tributário · {_esc(empresa)}</span>'
        f'{LOGO_DARK}</div>'
    )


def _ftr(n) -> str:
    return (
        f'<div style="height:36px;padding:0 56px;display:flex;align-items:center;'
        f'justify-content:space-between;border-top:1px solid #DCE3EF;flex-shrink:0;position:relative;z-index:1">'
        f'<span style="font-size:9px;color:#C4CCE0">Rua XV de Novembro, 1155, 10º andar · Centro · Curitiba/PR · (41) 3277-1313 · conflex.com.br</span>'
        f'<span style="font-size:9px;color:#9BA8C2;font-weight:600">{n}</span></div>'
    )


def _wrap(body: str, empresa: str) -> str:
    """Moldura da página A4. O número da página é resolvido por `numerar()`."""
    return (
        f'<div class="page" style="position:relative">'
        f'{_hdr(empresa)}'
        f'<div class="pb" style="flex:1;overflow:hidden;padding:24px 56px 20px;display:flex;flex-direction:column;gap:16px;position:relative;z-index:1">{body}</div>'
        f'{_ftr(TOK_PG)}</div>'
    )


def _sec(key: str, title: str, sub: str = "", cont: bool = False) -> str:
    """
    Cabeçalho de seção. `key` identifica a seção no sumário. Com `cont=True` marca a continuação da
    seção anterior (mesmo número, sem entrar de novo no sumário).
    """
    sub_h = f'<div style="font-size:11px;color:#9BA8C2;margin-top:6px">{_esc(sub)}</div>' if sub else ""
    marcador = _CONT if cont else f"<!--SEC|{key}|{title}-->"
    rotulo = f"Seção {TOK_SEC}" + (" · continuação" if cont else "")
    return (
        f'{marcador}<div>'
        f'<div style="font-size:9px;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:#9BA8C2;margin-bottom:4px">{rotulo}</div>'
        f'<h2 style="font-size:20px;font-weight:800;color:#0A2540;letter-spacing:-.02em">{_esc(title)}</h2>'
        f'<div style="width:40px;height:3px;background:#E8A838;border-radius:2px;margin-top:8px"></div>'
        f'{sub_h}</div>'
    )


def _titulo_simples(title: str) -> str:
    """Cabeçalho sem número de seção (usado no sumário)."""
    return (
        f'<div>'
        f'<h2 style="font-size:20px;font-weight:800;color:#0A2540;letter-spacing:-.02em">{_esc(title)}</h2>'
        f'<div style="width:40px;height:3px;background:#E8A838;border-radius:2px;margin-top:8px"></div>'
        f'</div>'
    )


_RE_REF = re.compile(r"@@(SEC|PAG):([a-z_]+)@@")


def numerar(paginas: list) -> tuple[list, list]:
    """
    Resolve os marcadores de página e de seção na ordem final do documento.

    Retorna (páginas numeradas, seções), com seções = [(número, chave, título, página inicial)].
    A capa é a página 1 e não tem seção. Referências cruzadas no texto: @@SEC:chave@@ vira o número da seção
    e @@PAG:chave@@ a página onde ela começa (vazio se a seção não existir no documento).
    """
    secoes: list = []
    atual = 0
    saida: list = []
    for pg, html in enumerate(paginas, start=1):
        m = _RE_SEC.search(html)
        if m:
            atual += 1
            secoes.append((atual, m.group(1), m.group(2), pg))
        html = html.replace(TOK_SEC, str(atual)).replace(TOK_PG, str(pg))
        saida.append(html)

    ref = {chave: (str(num), str(pg)) for num, chave, _, pg in secoes}

    def _troca(m) -> str:
        num_pg = ref.get(m.group(2))
        if not num_pg:
            return ""
        return num_pg[0] if m.group(1) == "SEC" else num_pg[1]

    saida = [_RE_REF.sub(_troca, h) for h in saida]
    return saida, secoes
