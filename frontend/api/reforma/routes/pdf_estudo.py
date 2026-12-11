from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import Optional
from io import BytesIO
import datetime
import logging
import os
import re
import unicodedata
from urllib.parse import quote

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak, KeepTogether, Image,
)
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.platypus.flowables import Flowable

from ..engine.calculadora import (
    calcular_sistema_atual, calcular_sistema_novo, _irpj_csll_por_operacao,
)
from ..engine.regras import get_setor, get_cronograma, get_icms_uf, get_iss_padrao
from .recomendacao import _CREDITO_POR_REGIME
from .pdf_graficos import (
    grafico_comparativo, grafico_evolucao, grafico_composicao_regimes,
    grafico_composicao_anual, grafico_impacto_reforma, grafico_economia_migracao,
    grafico_dre, grafico_vigencia, grafico_split, grafico_credito_b2b,
    aliquotas_do_ano, aliquotas_plenas, arredonda_pct, carga_no_ano, economia_anual, pct_br,
)

_log = logging.getLogger(__name__)


def _cred_regime(regime: str, padrao: float) -> float:
    return _CREDITO_POR_REGIME.get(regime, padrao)

router = APIRouter(prefix="/api/py", tags=["pdf"])

# ─── Palette ─────────────────────────────────────────────────────────────────
BRAND     = colors.HexColor("#0070F3")
NAVY      = colors.HexColor("#0D2340")
EMERALD   = colors.HexColor("#10B981")
AMBER     = colors.HexColor("#F59E0B")
RED_C     = colors.HexColor("#EF4444")
INK_900   = colors.HexColor("#111827")
INK_700   = colors.HexColor("#374151")
INK_600   = colors.HexColor("#4B5563")
INK_400   = colors.HexColor("#9CA3AF")
INK_100   = colors.HexColor("#F3F4F6")
INK_50    = colors.HexColor("#F9FAFB")
WHITE     = colors.white
EMRLD_50  = colors.HexColor("#ECFDF5")
EMRLD_100 = colors.HexColor("#D1FAE5")
EMRLD_200 = colors.HexColor("#A7F3D0")
AMBER_50  = colors.HexColor("#FFFBEB")
CONTENT_W = 16.4 * cm   # A4 - 2x margem util padrao


# ─── Helpers ─────────────────────────────────────────────────────────────────
def brl(value: float) -> str:
    abs_v = abs(value)
    s = f"R$ {abs_v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"-{s}" if value < 0 else s

def pct(value: float, decimals: int = 2) -> str:
    """Percentual em pt-BR (vírgula decimal), arredondado como nos gráficos."""
    return pct_br(value, decimals)

def _nota_cbs_senado() -> str:
    """Frase sobre a CBS de 2027 já fixada pelo Senado, quando o cronograma traz a referência oficial."""
    try:
        cbs = (get_cronograma(2027).get("referencia_oficial_senado") or {}).get("cbs")
    except Exception:
        cbs = None
    return f" A CBS de 2027 já foi fixada em {pct_br(cbs * 100, 1)} pelo Senado." if cbs else ""

def _styles() -> dict:
    def s(name, **kw):
        return ParagraphStyle(name, **kw)
    return {
        "title":          s("T",    fontName="Helvetica-Bold",    fontSize=26, textColor=INK_900, leading=30, spaceAfter=4),
        "subtitle":       s("ST",   fontName="Helvetica",         fontSize=13, textColor=INK_600, leading=18, spaceAfter=2),
        "title_inv":      s("TI",   fontName="Helvetica-Bold",    fontSize=22, textColor=WHITE,   leading=26, spaceAfter=4),
        "subtitle_inv":   s("STI",  fontName="Helvetica",         fontSize=11, textColor=colors.HexColor("#A8C4E0"), leading=16, spaceAfter=0),
        "h1":             s("H1",   fontName="Helvetica-Bold",    fontSize=13, textColor=INK_900, leading=18, spaceBefore=4,  spaceAfter=4),
        "h2":             s("H2",   fontName="Helvetica-Bold",    fontSize=11, textColor=INK_900, leading=15, spaceBefore=5,  spaceAfter=3),
        "h3":             s("H3",   fontName="Helvetica-Bold",    fontSize=10, textColor=INK_700, leading=14, spaceBefore=4,  spaceAfter=2),
        "label":          s("LBL",  fontName="Helvetica-Bold",    fontSize=9,  textColor=INK_600, leading=12, spaceAfter=1),
        "body":           s("BD",   fontName="Helvetica",         fontSize=10, textColor=INK_600, leading=15, spaceAfter=4),
        "body_j":         s("BDJ",  fontName="Helvetica",         fontSize=10, textColor=INK_600, leading=15, spaceAfter=4, alignment=TA_JUSTIFY),
        "small":          s("SM",   fontName="Helvetica",         fontSize=8.5,textColor=INK_400, leading=12, spaceAfter=3),
        "small_j":        s("SMJ",  fontName="Helvetica",         fontSize=8.5,textColor=INK_400, leading=12, spaceAfter=3, alignment=TA_JUSTIFY),
        "badge_ok":       s("BOK",  fontName="Helvetica",         fontSize=9,  textColor=INK_700, leading=12),
        "badge_no":       s("BNO",  fontName="Helvetica",         fontSize=9,  textColor=INK_400, leading=12),
        "disclaimer":     s("DS",   fontName="Helvetica-Oblique", fontSize=8,  textColor=INK_400, leading=12, spaceBefore=6, spaceAfter=6, alignment=TA_JUSTIFY),
        "cell_l":         s("CL_L", fontName="Helvetica",         fontSize=9.5,textColor=INK_900, leading=13),
        "cell_r":         s("CL_R", fontName="Helvetica",         fontSize=9.5,textColor=INK_900, leading=13, alignment=TA_RIGHT),
        "cell_bold":      s("CL_B", fontName="Helvetica-Bold",    fontSize=9.5,textColor=INK_900, leading=13),
        "cell_bold_r":    s("CL_BR",fontName="Helvetica-Bold",    fontSize=9.5,textColor=INK_900, leading=13, alignment=TA_RIGHT),
        "cell_green_r":   s("CL_GR",fontName="Helvetica-Bold",    fontSize=9.5,textColor=EMERALD, leading=13, alignment=TA_RIGHT),
        "cell_red_r":     s("CL_RR",fontName="Helvetica-Bold",    fontSize=9.5,textColor=RED_C,   leading=13, alignment=TA_RIGHT),
        "cell_amber_r":   s("CL_AR",fontName="Helvetica-Bold",    fontSize=9.5,textColor=AMBER,   leading=13, alignment=TA_RIGHT),
        "cell_header":    s("CH",   fontName="Helvetica-Bold",    fontSize=8.5,textColor=WHITE,   leading=12, alignment=TA_CENTER),
        "cell_header_l":  s("CHL",  fontName="Helvetica-Bold",    fontSize=8.5,textColor=WHITE,   leading=12),
        "mem_nome":       s("MN",   fontName="Helvetica-Bold",    fontSize=8.5,textColor=INK_900, leading=12),
        "mem_formula":    s("MF",   fontName="Helvetica",         fontSize=7.5,textColor=INK_600, leading=11),
        "mem_aliq":       s("MA",   fontName="Helvetica",         fontSize=8.5,textColor=INK_700, leading=12, alignment=TA_RIGHT),
        "mem_valor":      s("MV",   fontName="Helvetica-Bold",    fontSize=8.5,textColor=INK_900, leading=12, alignment=TA_RIGHT),
        "mem_total":      s("MT",   fontName="Helvetica-Bold",    fontSize=9,  textColor=INK_900, leading=13, alignment=TA_RIGHT),
        "mem_bl":         s("MBL",  fontName="Helvetica-Oblique", fontSize=7,  textColor=INK_400, leading=10),
        "mem_info":       s("MI",   fontName="Helvetica-Oblique", fontSize=8,  textColor=INK_400, leading=11),
        "metric":         s("MT",   fontName="Helvetica-Bold",    fontSize=12, textColor=BRAND,   leading=16, alignment=TA_CENTER),
        "metric_lbl":     s("ML",   fontName="Helvetica",         fontSize=8,  textColor=INK_400, leading=11, alignment=TA_CENTER),
        "toc_title":      s("TCT",  fontName="Helvetica-Bold",    fontSize=16, textColor=BRAND,   leading=22, spaceAfter=12),
        "toc0":           s("TC0",  fontName="Helvetica-Bold",    fontSize=10, textColor=INK_700, leading=14, leftIndent=0,  spaceAfter=1),
        "toc1":           s("TC1",  fontName="Helvetica",         fontSize=9,  textColor=INK_400, leading=12.5, leftIndent=14, spaceAfter=0),
    }

def _table_style(header_color=NAVY, stripe=True) -> TableStyle:
    return TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0), header_color),
        ("ROWBACKGROUNDS",(0, 1), (-1, -1), [WHITE, INK_50] if stripe else [WHITE]),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",    (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING",   (0, 0), (-1, -1), 8),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
        ("LINEBELOW",     (0, 1), (-1, -2), 0.3, INK_100),
    ])

def _mem_table_style(header_color=INK_700, sep_rows=None) -> TableStyle:
    cmds = [
        ("BACKGROUND",    (0, 0), (-1, 0), header_color),
        ("ROWBACKGROUNDS",(0, 1), (-1, -2), [WHITE, INK_50]),
        ("BACKGROUND",    (0, -1), (-1, -1), INK_100),
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING",    (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING",   (0, 0), (-1, -1), 7),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 7),
        ("LINEBELOW",     (0, 0), (-1, -2), 0.25, INK_100),
        ("LINEABOVE",     (0, -1), (-1, -1), 0.5, INK_400),
    ]
    for r in (sep_rows or []):
        cmds.extend([
            ("BACKGROUND",   (0, r), (-1, r), colors.HexColor("#DBEAFE")),
            ("FONTNAME",     (0, r), (0, r),  "Helvetica-Bold"),
            ("TEXTCOLOR",    (0, r), (-1, r), colors.HexColor("#1E40AF")),
            ("LINEABOVE",    (0, r), (-1, r), 0.5, colors.HexColor("#93C5FD")),
            ("LINEBELOW",    (0, r), (-1, r), 0.5, colors.HexColor("#93C5FD")),
        ])
    return TableStyle(cmds)

class ColorBar(Flowable):
    def __init__(self, color=BRAND, height=4, width=None):
        super().__init__()
        self._color = color; self._h = height; self._w = width
    def wrap(self, aw, ah):
        self.width = self._w or aw; self.height = self._h
        return self.width, self.height
    def draw(self):
        self.canv.setFillColor(self._color)
        self.canv.rect(0, 0, self.width, self.height, fill=1, stroke=0)

def _seguro(fn, *args, **kwargs):
    """Monta um gráfico; se der erro, registra no log e devolve None (o PDF sai sem ele)."""
    try:
        return fn(*args, **kwargs)
    except Exception:
        _log.exception("Falha ao montar o gráfico %s do estudo", getattr(fn, "__name__", fn))
        return None


def _bloco_grafico(ST: dict, titulo: str, desenho, legenda: str | None = None):
    """Título, gráfico e uma linha de explicação, sempre na mesma página."""
    itens = [Paragraph(titulo, ST["label"]), Spacer(1, 3), desenho]
    if legenda:
        itens += [Spacer(1, 2), Paragraph(legenda, ST["small"])]
    return KeepTogether(itens)


def _caixa_leitura(ST: dict, texto: str):
    """Caixa azul 'Leitura do gráfico' com a conclusão em uma ou duas frases."""
    t = Table(
        [[Paragraph(f"<b>Leitura do gráfico:</b> {texto}", ST["body"])]],
        colWidths=[CONTENT_W],
    )
    t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), colors.HexColor("#EFF6FF")),
        ("BOX",           (0, 0), (-1, -1), 0.5, colors.HexColor("#93C5FD")),
        ("TOPPADDING",    (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING",   (0, 0), (-1, -1), 10),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 10),
    ]))
    return t


# ─── Pydantic schema ──────────────────────────────────────────────────────────
class RegimeResult(BaseModel):
    regime: str
    nome: str
    descricao: str
    disponivel: bool
    motivo_indisponivel: Optional[str] = None
    total_atual: Optional[float] = None
    percentual_atual: Optional[float] = None
    total_novo: Optional[float] = None
    percentual_novo: Optional[float] = None
    diferenca: Optional[float] = None
    diferenca_percentual: Optional[float] = None
    economia_anual_estimada: Optional[float] = None
    irpj_csll_estimado: Optional[float] = None

class ComparadorData(BaseModel):
    valor_base: float
    setor: str
    uf: str
    ano: int
    comparativo: list[RegimeResult]
    regime_mais_vantajoso: Optional[str] = None
    regime_mais_vantajoso_nome: Optional[str] = None
    obs: str = ""
    valores_projetados: bool = False

class EstudoInput(BaseModel):
    razao_social: str = Field(..., min_length=1)
    cnpj: str = ""
    faturamento_anual: float = Field(..., ge=0)
    despesas_mensais: Optional[float] = None
    setor_id: str = ""
    cenario_reducao: str = ""
    credito_entrada: float = Field(default=0.0, ge=0.0, le=1.0)
    folha_pagamento_mensal: Optional[float] = None
    regime_atual: str = ""
    resultado_financeiro: str = ""
    perfil_clientes: str = ""
    objetivo_estudo: list[str] = []
    contador_nome: str = ""
    contador_crc: str = ""
    comparador: ComparadorData

# ─── Label maps ──────────────────────────────────────────────────────────────
_REGIME_LABEL = {
    "mei": "MEI",
    "simples_nacional": "Simples Nacional",
    "lucro_presumido": "Lucro Presumido",
    "lucro_real": "Lucro Real",
}
_RESULTADO_LABEL = {
    "lucrativa": "Lucrativa",
    "equilibrio": "Em equilíbrio",
    "prejuizo": "Em prejuízo",
}
_PERFIL_LABEL = {
    "pf": "Maioria Pessoa Física (B2C)",
    "pj": "Maioria Pessoa Jurídica (B2B)",
    "misto": "Misto (PF + PJ)",
}
_OBJETIVO_LABEL = {
    "comparar": "Comparar regimes disponíveis",
    "mudanca": "Planejar mudança de regime",
    "reforma": "Avaliar impacto da Reforma Tributária",
}

# ─── Helpers de seção ─────────────────────────────────────────────────────────
def _memoria_regime_tables(
    ST: dict, regime_key: str, regime_nome: str,
    setor_obj: dict, uf: str, ano: int,
    valor: float, faturamento_anual: float,
    credito_entrada: float,
    folha_pagamento_mensal: Optional[float],
    despesas_mensais: Optional[float],
    irpj_csll: float,
    cron_obj: dict,
    icms_uf: float,
    is_current: bool,
) -> list:
    """Gera os blocos de memória de cálculo para um regime."""
    elements = []

    # Título do regime
    current_badge = " (regime atual)" if is_current else ""
    elements.append(Paragraph(f"<b>{regime_nome}{current_badge}</b>", ST["h3"]))
    elements.append(Spacer(1, 4))

    fat_arg = faturamento_anual if regime_key in ("mei", "simples_nacional") else None

    # ── Sistema Atual ─────────────────────────────────────────────────────────
    try:
        res_atual = calcular_sistema_atual(
            valor, regime_key, setor_obj, uf, fat_arg,
            folha_pagamento_mensal, credito_entrada,
            _icms_uf=icms_uf,
        )
        detalhe_rows_a = [[
            Paragraph("Tributo", ST["cell_header_l"]),
            Paragraph("Alíq.", ST["cell_header"]),
            Paragraph("Fórmula de cálculo", ST["cell_header_l"]),
            Paragraph("Valor", ST["cell_header"]),
        ]]
        for d in res_atual.detalhes:
            aliq_txt = f"{d.aliquota_aplicada:.2f}%" if d.aliquota_aplicada else "-"
            formula_txt = d.formula or "-"
            row = [
                Paragraph(d.nome, ST["mem_nome"]),
                Paragraph(aliq_txt, ST["mem_aliq"]),
                Paragraph(formula_txt, ST["mem_formula"]),
                Paragraph(brl(d.valor), ST["mem_valor"]),
            ]
            detalhe_rows_a.append(row)
        # IRPJ/CSLL row
        if irpj_csll > 0:
            if regime_key == "lucro_presumido":
                tipo = setor_obj.get("tipo", "servico")
                pres = setor_obj.get("presuncao_irpj", 0.08 if tipo == "produto" else 0.32)
                pres_csll = setor_obj.get("presuncao_csll", 0.12 if tipo == "produto" else 0.32)
                irpj_formula = (
                    f"Pres. IRPJ {int(pres*100)}% × fat. × 15% "
                    f"+ Pres. CSLL {int(pres_csll*100)}% × fat. × 9%"
                )
            elif regime_key == "lucro_real":
                if despesas_mensais is not None:
                    from ..engine.calculadora import _get_pis_cofins as _gpc
                    from ..engine.regras import get_iss_padrao as _giss
                    _pr, _, _cr, _ = _gpc(setor_obj, "lucro_real")
                    _ir = _giss(setor_obj) if setor_obj.get("tipo", "servico") == "servico" else 0.0
                    _trib = faturamento_anual * (_pr + _cr + _ir)
                    lucro = faturamento_anual - despesas_mensais * 12 - _trib
                    irpj_formula = (
                        f"Receita {brl(faturamento_anual)} "
                        f"- Despesas {brl(despesas_mensais*12)} "
                        f"- Tributos s/ receita {brl(_trib)} "
                        f"= Lucro {brl(lucro)} × 15%+9%"
                    )
                else:
                    irpj_formula = "Lucro real, informar despesas para estimativa"
            else:
                irpj_formula = "Incluído no DAS"
            detalhe_rows_a.append([
                Paragraph("IRPJ + CSLL (estimado)", ST["mem_nome"]),
                Paragraph("-", ST["mem_aliq"]),
                Paragraph(irpj_formula, ST["mem_formula"]),
                Paragraph(brl(irpj_csll), ST["mem_valor"]),
            ])
        total_atual = res_atual.total + irpj_csll
        detalhe_rows_a.append([
            Paragraph("TOTAL Sistema Atual", ST["cell_bold"]),
            Paragraph("", ST["mem_aliq"]),
            Paragraph("", ST["mem_formula"]),
            Paragraph(brl(total_atual), ST["mem_total"]),
        ])
        t_a = Table(detalhe_rows_a, colWidths=[4.2*cm, 1.8*cm, 8.5*cm, 2.5*cm])
        t_a.setStyle(_mem_table_style(NAVY))
        elements.append(Paragraph("Sistema Atual", ST["label"]))
        elements.append(Spacer(1, 2))
        elements.append(t_a)
    except Exception:
        elements.append(Paragraph("Dados insuficientes para calcular sistema atual.", ST["small"]))

    elements.append(Spacer(1, 8))

    # ── Sistema Novo ──────────────────────────────────────────────────────────
    try:
        res_novo = calcular_sistema_novo(
            valor, regime_key, setor_obj, uf, ano,
            credito_entrada, fat_arg, folha_pagamento_mensal,
            _cron=cron_obj, _icms_uf=icms_uf,
        )
        detalhe_rows_n = [[
            Paragraph("Tributo", ST["cell_header_l"]),
            Paragraph("Alíq.", ST["cell_header"]),
            Paragraph("Fórmula de cálculo", ST["cell_header_l"]),
            Paragraph("Valor", ST["cell_header"]),
        ]]
        sep_rows_n: list[int] = []
        for d in res_novo.detalhes:
            row_idx = len(detalhe_rows_n)
            aliq_txt = f"{d.aliquota_aplicada:.2f}%" if d.aliquota_aplicada else "-"
            formula_txt = d.formula or "-"
            if getattr(d, "separador", False):
                sep_rows_n.append(row_idx)
                row = [
                    Paragraph(f"= {d.nome}", ST["mem_nome"]),
                    Paragraph("-", ST["mem_aliq"]),
                    Paragraph(formula_txt, ST["mem_formula"]),
                    Paragraph(brl(d.valor), ST["mem_valor"]),
                ]
            elif d.informativo:
                row = [
                    Paragraph(d.nome + " [informativo]", ST["mem_info"]),
                    Paragraph(aliq_txt, ST["mem_aliq"]),
                    Paragraph(formula_txt, ST["mem_info"]),
                    Paragraph(brl(d.valor), ST["mem_info"]),
                ]
            else:
                row = [
                    Paragraph(d.nome, ST["mem_nome"]),
                    Paragraph(aliq_txt, ST["mem_aliq"]),
                    Paragraph(formula_txt, ST["mem_formula"]),
                    Paragraph(brl(d.valor), ST["mem_valor"]),
                ]
            detalhe_rows_n.append(row)
        if irpj_csll > 0:
            detalhe_rows_n.append([
                Paragraph("IRPJ + CSLL (estimado)", ST["mem_nome"]),
                Paragraph("-", ST["mem_aliq"]),
                Paragraph("Não alterado pela reforma tributária", ST["mem_formula"]),
                Paragraph(brl(irpj_csll), ST["mem_valor"]),
            ])
        total_novo = res_novo.total + irpj_csll
        detalhe_rows_n.append([
            Paragraph(f"TOTAL Novo Sistema ({ano})", ST["cell_bold"]),
            Paragraph("", ST["mem_aliq"]),
            Paragraph("", ST["mem_formula"]),
            Paragraph(brl(total_novo), ST["mem_total"]),
        ])
        t_n = Table(detalhe_rows_n, colWidths=[4.2*cm, 1.8*cm, 8.5*cm, 2.5*cm])
        t_n.setStyle(_mem_table_style(NAVY, sep_rows=sep_rows_n))
        elements.append(Paragraph(f"Sistema Novo ({ano})", ST["label"]))
        elements.append(Spacer(1, 2))
        elements.append(t_n)

        # Variação compacta
        diff = total_novo - (res_atual.total + irpj_csll) if 'res_atual' in dir() else 0.0
        try:
            diff = total_novo - (res_atual.total + irpj_csll)
            pct_diff = diff / (res_atual.total + irpj_csll) * 100 if (res_atual.total + irpj_csll) > 0 else 0.0
            prefix = "+" if diff > 0 else ""
            diff_style = ST["cell_bold_r"]
            var_data = [[
                Paragraph("Variação (novo vs atual)", ST["cell_bold"]),
                Paragraph(f"{prefix}{brl(diff)}", diff_style),
                Paragraph(f"{prefix}{pct_diff:.1f}%", diff_style),
            ]]
            var_t = Table(var_data, colWidths=[8.0*cm, 5.0*cm, 4.0*cm])
            var_t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), INK_50),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("BOX", (0, 0), (-1, -1), 0.3, INK_400),
            ]))
            elements.append(Spacer(1, 4))
            elements.append(var_t)
        except Exception:
            pass
    except Exception:
        elements.append(Paragraph("Dados insuficientes para calcular novo sistema.", ST["small"]))

    elements.append(Spacer(1, 8))
    return elements


# ─── Insight box ─────────────────────────────────────────────────────────────
def _insight_box(ST: dict, text: str,
                 border_color=None, bg=None) -> Table:
    """Caixa de destaque com borda esquerda colorida."""
    bc = border_color or EMERALD
    bg_c = bg or colors.HexColor("#ECFDF5")
    t = Table([[Paragraph(text, ST["body_j"])]], colWidths=[None])
    t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), bg_c),
        ("LEFTPADDING",   (0, 0), (-1, -1), 14),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 12),
        ("TOPPADDING",    (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LINEBEFORE",    (0, 0), (-1, -1), 4, bc),
    ]))
    return t


# ─── Seção Base Legal ─────────────────────────────────────────────────────────
def _base_legal_section(
    ST: dict,
    sec: int,
    setor_obj: dict,
    setor_nome: str,
    regime_key: str,
    uf: str,
    icms_uf: float,
) -> list:
    """Gera a seção de Base Legal adaptada ao setor e regime."""
    elements = []
    tipo = setor_obj.get("tipo", "servico")
    redução = setor_obj.get("reducao_aliquota", 1.0)

    try:
        cron_2033 = get_cronograma(2033)
    except Exception:
        cron_2033 = {}
    cbs_ref = cron_2033.get("cbs_percentual", 0.105)
    ibs_ref = cron_2033.get("ibs_percentual", 0.175)

    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph(f"{sec}. Base Legal", ST["h1"]),
        Paragraph(
            f"Fundamentos legais dos tributos analisados neste estudo, com as alíquotas aplicáveis "
            f"ao setor <b>{setor_nome}</b> e à UF <b>{uf}</b>.",
            ST["body_j"]),
        Spacer(1, 4),
    ]))

    rows_bl = [[
        Paragraph("Tributo", ST["cell_header_l"]),
        Paragraph("Legislação", ST["cell_header_l"]),
        Paragraph("Alíquota / Observação", ST["cell_header_l"]),
    ]]

    if tipo == "servico":
        rows_bl.append([
            Paragraph("<b>ISS</b>\nImposto Sobre Servicos de Qualquer Natureza", ST["cell_l"]),
            Paragraph("LC 116/2003\nLei municipal", ST["cell_l"]),
            Paragraph(
                "Alíquota entre 2% e 5%, fixada por lei do município do prestador. "
                "Calculado por dentro (integra o preco). Substituído progressivamente pelo IBS a partir de 2029.",
                ST["cell_l"]),
        ])
    else:
        rows_bl.append([
            Paragraph("<b>ICMS</b>\nImposto sobre Circulacao de Mercadorias e Servicos", ST["cell_l"]),
            Paragraph(f"CF/1988, Art. 155\nLC 87/1996\nLeg. estadual ({uf})", ST["cell_l"]),
            Paragraph(
                f"Alíquota interna {uf}: {pct(icms_uf*100, 0)}. Operações interestaduais: 7% ou 12%. "
                "Calculado por dentro (integra o preco). Substituído progressivamente pelo IBS a partir de 2029.",
                ST["cell_l"]),
        ])

    rows_bl.append([
        Paragraph("<b>PIS / COFINS</b>\nContribuicoes sobre a Receita Bruta", ST["cell_l"]),
        Paragraph("Lei 10.637/2002\nLei 10.833/2003", ST["cell_l"]),
        Paragraph(
            "Regime cumulativo (Lucro Presumido, Simples*): PIS 0,65% + COFINS 3,00% = 3,65% sobre receita.\n"
            "Regime não cumulativo (Lucro Real): PIS 1,65% + COFINS 7,60%, com crédito de insumos.\n"
            "(*) No Simples Nacional, incluídos no DAS. Substituídos pela CBS a partir de 2027.",
            ST["cell_l"]),
    ])

    pres_irpj = setor_obj.get("presuncao_irpj", 0.08 if tipo == "produto" else 0.32)
    pres_csll = setor_obj.get("presuncao_csll", 0.12 if tipo == "produto" else 0.32)
    if regime_key in ("lucro_presumido", "lucro_real"):
        if regime_key == "lucro_presumido":
            irpj_txt = (
                f"Lucro Presumido: base presumida de {pct(pres_irpj*100, 0)} (IRPJ) e "
                f"{pct(pres_csll*100, 0)} (CSLL) da receita bruta.\n"
                "IRPJ: 15% + adicional de 10% sobre lucro > R$ 240.000/ano.\n"
                "CSLL: 9% sobre a base de cálculo presumida."
            )
        else:
            irpj_txt = (
                "Lucro Real: IRPJ 15% + adicional 10% sobre o lucro real apurado.\n"
                "CSLL: 9% sobre o lucro real. Permite compensacao de prejuízos (limite de 30% ao período).\n"
                f"Presunção de referencia para estimativas: {pct(pres_irpj*100, 0)} (IRPJ), {pct(pres_csll*100, 0)} (CSLL)."
            )
    else:
        irpj_txt = "Incluído no DAS (Simples Nacional / MEI). Nao incide separadamente sobre o faturamento."

    rows_bl.append([
        Paragraph("<b>IRPJ / CSLL</b>\nImpostos sobre o Lucro", ST["cell_l"]),
        Paragraph("Decreto 9.580/2018\n(RIR/2018)\nLei 7.689/1988", ST["cell_l"]),
        Paragraph(irpj_txt, ST["cell_l"]),
    ])

    cbs_ef_pct = round(cbs_ref * (1 - redução) * 100, 2)
    ibs_ef_pct = round(ibs_ref * (1 - redução) * 100, 2)
    red_pct = int(round(redução * 100))
    cbs_ibs_txt = (
        f"CBS substitui PIS/COFINS, vigencia plena a partir de 2027.\n"
        f"IBS substitui ISS/ICMS, transição progressiva 2029 a 2032, vigencia plena em 2033.\n"
        f"Alíquotas de referencia (plenas, 2033): CBS {round(cbs_ref*100, 1)}%, IBS {round(ibs_ref*100, 1)}%.\n"
        f"Redução setorial, {setor_nome}: {red_pct}%.\n"
        f"Alíquotas efetivas para este setor: CBS {cbs_ef_pct}%, IBS {ibs_ef_pct}%.\n"
        "Cobrados por fora (Art. 12, §2º, I, LC 214/2025): não integram o preco da operação."
    )
    rows_bl.append([
        Paragraph("<b>CBS / IBS</b>\nNovos Tributos, Reforma Tributária", ST["cell_l"]),
        Paragraph("EC 132/2023\nLC 214/2025\nArt. 12, §2º, I (por fora)", ST["cell_l"]),
        Paragraph(cbs_ibs_txt, ST["cell_l"]),
    ])

    t_bl = Table(rows_bl, colWidths=[4.2*cm, 3.8*cm, None])
    t_bl.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS",(0, 1), (-1, -1), [WHITE, INK_50]),
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING",    (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING",   (0, 0), (-1, -1), 8),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
        ("LINEBELOW",     (0, 0), (-1, -2), 0.3, INK_100),
        ("BOX",           (0, 0), (-1, -1), 0.5, INK_400),
    ]))
    elements.append(t_bl)
    return elements


# ─── DRE Simulada ────────────────────────────────────────────────────────────
def _dre_section(
    ST: dict,
    sec: int,
    regime_key: str,
    regime_nome: str,
    setor_obj: dict,
    uf: str,
    ano: int,
    valor_base: float,
    faturamento_anual: float,
    despesas_mensais: Optional[float],
    irpj_csll_estimado: float,
    credito_entrada: float,
    folha_pagamento_mensal: Optional[float],
    cron_obj: dict,
    icms_uf: float,
) -> list:
    """DRE simplificada comparando sistema atual vs novo sistema."""
    elements = []
    if valor_base <= 0 or faturamento_anual <= 0:
        return elements

    scaling = faturamento_anual / valor_base
    fat_arg = faturamento_anual if regime_key in ("mei", "simples_nacional") else None

    try:
        res_a = calcular_sistema_atual(
            valor_base, regime_key, setor_obj, uf, fat_arg,
            folha_pagamento_mensal, credito_entrada, _icms_uf=icms_uf,
        )
        res_n = calcular_sistema_novo(
            valor_base, regime_key, setor_obj, uf, ano,
            credito_entrada, fat_arg, folha_pagamento_mensal,
            _cron=cron_obj, _icms_uf=icms_uf,
        )
    except Exception:
        return elements

    # Separar CBS/IBS (por fora) do residual por dentro no novo sistema
    cbs_ibs_op = sum(
        d.valor for d in res_n.detalhes
        if not d.informativo
        and not getattr(d, "separador", False)
        and (d.nome.startswith("CBS") or d.nome.startswith("IBS"))
    )
    residual_op = res_n.total - cbs_ibs_op

    # Valores anuais
    tributos_atuais_anual = res_a.total * scaling
    cbs_ibs_anual         = cbs_ibs_op   * scaling
    residual_anual        = residual_op   * scaling
    irpj_csll_anual       = irpj_csll_estimado * scaling
    custos_anuais         = despesas_mensais * 12 if despesas_mensais is not None else None

    receita_bruta      = faturamento_anual
    receita_liq_atual  = receita_bruta - tributos_atuais_anual
    receita_liq_nova   = receita_bruta - residual_anual   # CBS/IBS sao por fora

    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph(f"{sec}. Demonstração do Resultado, Impacto da Reforma", ST["h1"]),
        Paragraph(
            f"DRE simplificada para o <b>{regime_nome}</b> com faturamento anual de "
            f"<b>{brl(faturamento_anual)}</b>. No novo sistema, CBS e IBS sao cobrados por fora "
            f"(Art. 12, §2º, I, LC 214/2025): não reduzem a Receita Líquida, mas representam "
            "uma obrigação tributária separada paga via Split Payment.",
            ST["body_j"]),
        Spacer(1, 4),
    ]))

    def _fmtv(v: float | None) -> str:
        if v is None:
            return "-"
        if v < 0:
            return f"({brl(-v)})"
        return brl(v)

    BLUE_BG = colors.HexColor("#EFF6FF")
    dre_data: list = [[
        Paragraph("Item", ST["cell_header_l"]),
        Paragraph("Sistema Atual", ST["cell_header"]),
        Paragraph(f"Novo Sistema ({ano})", ST["cell_header"]),
    ]]
    sub_rows: list[int] = []

    def _add(label: str, val_a: float | None, val_n: float | None,
             is_sub: bool = False, indent: bool = False) -> None:
        if is_sub:
            sub_rows.append(len(dre_data))
        pfx = "    " if indent else ""
        sl = ST["cell_bold"] if is_sub else ST["cell_l"]
        sv = ST["cell_bold_r"] if is_sub else ST["cell_r"]
        dre_data.append([
            Paragraph(pfx + label, sl),
            Paragraph(_fmtv(val_a), sv),
            Paragraph(_fmtv(val_n), sv),
        ])

    _add("(+) Receita Bruta de Servicos / Vendas", receita_bruta, receita_bruta)
    _add(f"(-) Tributos sobre Receita (por dentro)", tributos_atuais_anual, residual_anual)
    _add("(=) Receita Líquida", receita_liq_atual, receita_liq_nova, is_sub=True)

    if cbs_ibs_anual > 0.01:
        _add(f"(-) CBS + IBS (por fora, Split Payment)", 0.0, cbs_ibs_anual)

    if custos_anuais is not None:
        _add("(-) Custos e Despesas Operacionais (est.)", custos_anuais, custos_anuais)
        lajir_a = receita_liq_atual - custos_anuais
        lajir_n = receita_liq_nova - cbs_ibs_anual - custos_anuais
        _add("(=) LAJIR, antes de IRPJ/CSLL (est.)", lajir_a, lajir_n, is_sub=True)
        if irpj_csll_anual > 0:
            _add("(-) IRPJ + CSLL (estimado)", irpj_csll_anual, irpj_csll_anual)
        _add("(=) Resultado Líquido Estimado",
             lajir_a - irpj_csll_anual,
             lajir_n - irpj_csll_anual, is_sub=True)
    else:
        if irpj_csll_anual > 0:
            _add("(-) IRPJ + CSLL (estimado)", irpj_csll_anual, irpj_csll_anual)
        _add("(=) Resultado antes de Despesas (est.)",
             receita_liq_atual - irpj_csll_anual,
             receita_liq_nova - cbs_ibs_anual - irpj_csll_anual, is_sub=True)

    cmds = [
        ("BACKGROUND",    (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS",(0, 1), (-1, -1), [WHITE, INK_50]),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",    (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING",   (0, 0), (-1, -1), 8),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
        ("LINEBELOW",     (0, 0), (-1, -1), 0.3, INK_100),
        ("BOX",           (0, 0), (-1, -1), 0.5, INK_400),
    ]
    for r in sub_rows:
        cmds.extend([
            ("BACKGROUND", (0, r), (-1, r), INK_50),
            ("FONTNAME",   (0, r), (-1, r), "Helvetica-Bold"),
            ("LINEABOVE",  (0, r), (-1, r), 0.6, INK_400),
            ("LINEBELOW",  (0, r), (-1, r), 0.6, INK_400),
        ])

    t_dre = Table(dre_data, colWidths=[9.0*cm, 3.75*cm, 3.75*cm])
    t_dre.setStyle(TableStyle(cmds))
    elements.append(t_dre)

    _gdre = _seguro(grafico_dre, receita_bruta, tributos_atuais_anual, residual_anual,
                    cbs_ibs_anual, custos_anuais, irpj_csll_anual, ano)
    if _gdre is not None:
        elements.append(Spacer(1, 8))
        elements.append(_bloco_grafico(
            ST, "Para onde vai a receita bruta (cada barra soma 100% do faturamento)", _gdre,
            "Tributos por dentro reduzem a receita líquida; CBS e IBS são cobrados por fora, via "
            "Split Payment. Os valores são os mesmos da tabela acima."))

    elements.append(Spacer(1, 4))
    if despesas_mensais is None:
        elements.append(Paragraph(
            "Informe as despesas mensais no formulário para exibir LAJIR e Resultado Líquido.",
            ST["small"]))
    elements.append(Paragraph(
        "<b>Nota:</b> No novo sistema, CBS e IBS sao recolhidos via Split Payment, o banco debita "
        "automaticamente no recebimento e repassa ao governo. A Receita Líquida aumenta (ISS, ICMS, "
        "PIS e COFINS deixam de incidir), mas o fluxo de caixa deve considerar a obrigação de CBS+IBS. "
        "IRPJ e CSLL não sao alterados pela Reforma Tributária. Valores estimados.",
        ST["small_j"]))

    return elements


# ─── Análise por Regime ───────────────────────────────────────────────────────
def _analise_regimes_section(
    ST: dict,
    sec: int,
    comp,
    setor_obj: dict,
    inp,
) -> list:
    """Seção de análise narrativa por regime, do mais ao menos vantajoso."""
    elements = []
    tipo = setor_obj.get("tipo", "servico")
    redução = setor_obj.get("reducao_aliquota", 1.0)
    red_pct = int(round(redução * 100))
    tipo_trib = "ISS" if tipo == "servico" else "ICMS"

    try:
        c33 = get_cronograma(2033)
        cbs_ef = round(c33.get("cbs_percentual", 0.105) * (1 - redução) * 100, 2)
        ibs_ef = round(c33.get("ibs_percentual", 0.175) * (1 - redução) * 100, 2)
    except Exception:
        cbs_ef, ibs_ef = 10.5, 17.5

    disponiveis = [r for r in comp.comparativo if r.disponivel]
    melhor_key  = comp.regime_mais_vantajoso
    sorted_disp = sorted(disponiveis, key=lambda x: x.total_novo or float("inf"))

    if not sorted_disp:
        return elements

    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph(f"{sec}. Análise por Regime Tributário", ST["h1"]),
        Paragraph(
            f"Avaliação das características e do impacto da reforma para cada regime disponível "
            f"aplicado ao setor <b>{comp.setor}</b> ({comp.uf}), ordenados do mais ao menos "
            f"vantajoso no novo sistema em {comp.ano}.",
            ST["body_j"]),
        Spacer(1, 4),
    ]))

    for i, r in enumerate(sorted_disp):
        is_best = r.regime == melhor_key
        diff = r.diferenca or 0
        diff_prefix = "+" if diff > 0 else ""
        diff_sty = ST["cell_bold_r"]
        val_sty = ST["cell_bold_r"]

        kpi_rows = [
            [Paragraph("Sistema Atual", ST["label"]),
             Paragraph(f"Novo Sistema ({comp.ano})", ST["label"]),
             Paragraph("Variação", ST["label"])],
            [Paragraph(brl(r.total_atual or 0), ST["cell_bold_r"]),
             Paragraph(brl(r.total_novo  or 0), val_sty),
             Paragraph(f"{diff_prefix}{brl(diff)}", diff_sty)],
        ]
        kpi_t = Table(kpi_rows, colWidths=[5.5*cm, 5.5*cm, 5.5*cm])
        kpi_t.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, 0), INK_100),
            ("BACKGROUND",    (0, 1), (-1, 1), WHITE),
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING",    (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING",   (0, 0), (-1, -1), 8),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
            ("LINEBELOW",     (0, 0), (-1, 0), 0.3, INK_400),
            ("LINEAFTER",     (0, 0), (1, -1), 0.3, INK_100),
            ("BOX",           (0, 0), (-1, -1), 0.3, INK_400),
        ]))

        # Narrativa específica por regime
        pres_irpj = setor_obj.get("presuncao_irpj", 0.08 if tipo == "produto" else 0.32)
        cbs_ibs_total = f"CBS {cbs_ef}% + IBS {ibs_ef}%"
        red_nota = f" (redução setorial de {red_pct}% aplicada)" if red_pct > 0 else ""

        if r.regime == "lucro_presumido":
            narrativa = (
                f"No Lucro Presumido, PIS/COFINS incidem no regime cumulativo (3,65%) sem aproveitamento "
                f"de créditos, e {tipo_trib} compoe a carga atual de {pct(r.percentual_atual or 0)} sobre "
                f"a operação. IRPJ e CSLL sao estimados sobre presunção de {int(pres_irpj*100)}% da receita. "
                f"Com a reforma, {tipo_trib}, PIS e COFINS sao substituídos progressivamente por CBS e IBS. "
                f"Em 2033, a alíquota efetiva neste setor sera {cbs_ibs_total}{red_nota}, "
                "cobrados por fora via Split Payment."
            )
        elif r.regime == "lucro_real":
            narrativa = (
                f"No Lucro Real, PIS/COFINS sao não cumulativos (9,25%), com crédito integral de insumos. "
                f"IRPJ e CSLL incidem somente sobre o lucro apurado, zerados em cenário de prejuízo. "
                f"Com a reforma, o Lucro Real mantem o aproveitamento de créditos de CBS/IBS "
                f"(regime não cumulativo por natureza). Em 2033, alíquotas efetivas: {cbs_ibs_total}{red_nota}. "
                f"O crédito de entrada informado de {int(inp.credito_entrada*100)}% reduz a carga líquida de CBS/IBS."
            )
        elif r.regime == "simples_nacional":
            narrativa = (
                f"No Simples Nacional, todos os tributos sao recolhidos em DAS único, com alíquota "
                f"determinada pela faixa de faturamento ({brl(inp.faturamento_anual)}/ano). "
                "Com a reforma, as regras de CBS/IBS no Simples serao definidas pelo Comitê Gestor do IBS. "
                "O Simples Híbrido, opcional, permite destacar CBS/IBS na nota para gerar crédito a clientes PJ, "
                "ao custo de maior carga tributária."
            )
        elif r.regime == "mei":
            over_limit = inp.faturamento_anual > 81_000
            faturamento_note = (
                f"O faturamento informado ({brl(inp.faturamento_anual)}) supera o limite do MEI "
                "(R$ 81.000/ano), a migracão para Simples Nacional ou Lucro Presumido é obrigatória."
                if over_limit else
                f"O faturamento informado ({brl(inp.faturamento_anual)}) está dentro do limite do MEI (R$ 81.000/ano)."
            )
            narrativa = (
                f"O MEI recolhe tributos em valor fixo mensal (DAS-MEI). {faturamento_note} "
                "Com a reforma, as regras de CBS/IBS para o MEI ainda serao definidas pelo CG-IBS."
            )
        else:
            narrativa = (
                f"Carga atual: {pct(r.percentual_atual or 0)} | "
                f"Carga no novo sistema ({comp.ano}): {pct(r.percentual_novo or 0)}."
            )

        block = [
            Spacer(1, 8 if i > 0 else 2),
            Paragraph(f"<b>{r.nome}</b>", ST["h3"]),
        ]
        if is_best:
            block.append(Paragraph("Regime recomendado no novo sistema", ST["badge_ok"]))
        block += [Spacer(1, 3), kpi_t]
        elements.append(KeepTogether(block))
        elements.append(Spacer(1, 4))
        elements.append(Paragraph(narrativa, ST["body_j"]))

    return elements


# ─── Template customizado para TOC ───────────────────────────────────────────
class _EstudoDoc(SimpleDocTemplate):
    """SimpleDocTemplate que emite notificacoes de TOC para nossos estilos H1."""

    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph):
            sn = flowable.style.name
            if sn == "H1":
                self.notify("TOCEntry", (0, flowable.getPlainText(), self.page, None))
            elif sn in ("H2", "H3"):
                self.notify("TOCEntry", (1, flowable.getPlainText(), self.page, None))


# ─── Simples Nacional, Guia Específico ──────────────────────────────────────
def _simples_nacional_section(
    ST: dict,
    sec: int,
    setor_obj: dict | None,
    inp,
    comp,          # ComparativoRegimes, para pegar total_normal/por_fora se disponivel
) -> list:
    """Secao dedicada ao Simples Nacional: estimativas, janela de decisao,
    irretratabilidade, globalizacao de receitas e novas obrigações."""
    elements = []
    regime  = inp.regime_atual or ""
    if regime not in ("simples_nacional", "mei"):
        return elements

    fat_anual = inp.faturamento_anual
    fat_pct_limite = round((fat_anual / 4_800_000) * 100, 1)
    is_mei  = regime == "mei"
    regime_nome = "MEI" if is_mei else "Simples Nacional"

    # Percentual estimado de CBS+IBS dentro do DAS (proxy conservador)
    # Em 2027, a CBS é cheia no híbrido, mas no DAS a fatia é menor (estimativa ~1%)
    # Em 2033, proxy ~3% dentro do DAS vs CBS + IBS do cronograma no híbrido
    _cbs27, _ibs27 = aliquotas_do_ano(2027)
    _cbs33_s, _ibs33_s = aliquotas_plenas()
    _txt_27 = pct_br((_cbs27 + _ibs27) * 100, 1)
    _txt_33 = pct_br((_cbs33_s + _ibs33_s) * 100, 1)
    credito_client_normal_2027 = fat_anual / 12 * 0.01   # ~1% da aliq CBS no DAS
    credito_client_hibrido_2027 = fat_anual / 12 * (_cbs27 + _ibs27)      # CBS + IBS de 2027
    credito_client_hibrido_2033 = fat_anual / 12 * (_cbs33_s + _ibs33_s)  # CBS + IBS de 2033

    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph(f"{sec}. {regime_nome} na Reforma, Guia de Decisao", ST["h1"]),
        HRFlowable(width="100%", thickness=1.5, color=AMBER, spaceAfter=6),
    ]))

    # ── 1. AVISO ESTIMATIVA ──────────────────────────────────────────────────
    aviso = Table([[Paragraph(
        f"<b>ATENCAO: os valores calculados para 2027+ sao ESTIMATIVAS.</b> "
        f"Para o {regime_nome}, a regulamentação definitiva do CBS/IBS dentro do DAS "
        f"ainda sera publicada pelo Comite Gestor do IBS (CG-IBS). Os valores reais "
        f"poderao ser diferentes dos apresentados neste estudo. "
        f"A decisao estrategica, {regime_nome} Tradicional ou Hibrido, deve ser tomada "
        f"em <b>setembro de 2026</b>, com orientacao do contador.",
        ST["body_j"])]], colWidths=[CONTENT_W])
    aviso.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,-1), AMBER_50),
        ("LINEBEFORE",    (0,0),(0,-1),  4, AMBER),
        ("BOX",           (0,0),(-1,-1), 0.3, colors.HexColor("#FCD34D")),
        ("LEFTPADDING",   (0,0),(-1,-1), 14),
        ("RIGHTPADDING",  (0,0),(-1,-1), 12),
        ("TOPPADDING",    (0,0),(-1,-1), 9),
        ("BOTTOMPADDING", (0,0),(-1,-1), 9),
    ]))
    elements.append(aviso)
    elements.append(Spacer(1, 6))

    # ── 2. TRADICIONAL vs HIBRIDO ────────────────────────────────────────────
    elements.append(KeepTogether([
        Paragraph("Duas opcoes: Tradicional ou Hibrido", ST["h3"]),
        Spacer(1, 3),
    ]))

    comp_rows = [
        [Paragraph("", ST["cell_header"]),
         Paragraph("Tradicional (DAS normal)", ST["cell_header"]),
         Paragraph("Hibrido (CBS/IBS por fora)", ST["cell_header"])],
        [Paragraph("Carga tributária", ST["cell_l"]),
         Paragraph("Menor, alíquotas beneficiadas do Simples", ST["cell_l"]),
         Paragraph(f"Maior, alíquotas plenas do IVA ({_txt_27} em 2027; até ~{_txt_33} em 2033)", ST["cell_l"])],
        [Paragraph("Credito para cliente PJ", ST["cell_l"]),
         Paragraph("Mínimo, baseado na fatia CBS/IBS dentro do DAS (~1%)", ST["cell_l"]),
         Paragraph(f"Integral, igual ao regime regular ({_txt_27} em 2027; ~{_txt_33} em 2033)", ST["cell_l"])],
        [Paragraph("Burocracia", ST["cell_l"]),
         Paragraph("Simples, 1 guia DAS", ST["cell_l"]),
         Paragraph("Alta, apuracao mensal de credito e debito de CBS/IBS separados", ST["cell_l"])],
        [Paragraph("Quando escolher", ST["cell_l"]),
         Paragraph("Clientela B2C (PF) predominante ou fornecedores do Simples", ST["cell_l"]),
         Paragraph("Clientela B2B (PJ) predominante que precisa de credito integral", ST["cell_l"])],
        [Paragraph("Fim do credito presumido de 9,25%", ST["cell_bold"]),
         Paragraph("SIM, clientes LR não podem mais usar 9,25%; so o valor efetivo do DAS", ST["cell_l"]),
         Paragraph("Nao se aplica, credito e calculado pela alíquota plena do IVA", ST["cell_l"])],
    ]
    t_comp = Table(comp_rows, colWidths=[3.5*cm, 6.8*cm, 6.1*cm])
    t_comp.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,0),  NAVY),
        ("ROWBACKGROUNDS",(0,1),(-1,-1), [WHITE, INK_50, WHITE, INK_50, WHITE]),
        ("LINEBELOW",     (0,0),(-1,-2), 0.3, INK_100),
        ("BOX",           (0,0),(-1,-1), 0.3, INK_400),
        ("BACKGROUND",    (0,-1),(-1,-1), colors.HexColor("#FFFBEB")),
        ("LINEABOVE",     (0,-1),(-1,-1), 0.5, AMBER),
        ("TOPPADDING",    (0,0),(-1,-1), 5),
        ("BOTTOMPADDING", (0,0),(-1,-1), 5),
        ("LEFTPADDING",   (0,0),(-1,-1), 7),
        ("RIGHTPADDING",  (0,0),(-1,-1), 7),
        ("VALIGN",        (0,0),(-1,-1), "MIDDLE"),
    ]))
    elements.append(t_comp)
    elements.append(Spacer(1, 3))
    elements.append(Paragraph(
        "(*) O credito presumido de 9,25% (PIS/COFINS) era um beneficio estrutural para "
        "clientes do Lucro Real que comprassem de optantes do Simples. Com a Reforma, "
        "esse mecanismo e extinto, o credito passa a ser proporcional ao CBS/IBS "
        "efetivamente recolhido dentro do DAS, que e muito menor (LC 214/2025, Art. 47, §9).",
        ST["small_j"]))

    # ── 3. IMPACTO B2B, EXEMPLO NUMERICO ────────────────────────────────────
    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph("Impacto real no seu cliente B2B, comparativo de credito", ST["h3"]),
        Spacer(1, 3),
    ]))

    exemplo_val = fat_anual / 12  # referencia mensal
    ex_rows = [
        [Paragraph("Cenario", ST["cell_header"]),
         Paragraph("Ano", ST["cell_header"]),
         Paragraph(f"Sobre {brl(exemplo_val)}/mes", ST["cell_header"]),
         Paragraph("Credito que o comprador PJ recupera", ST["cell_header"])],
        [Paragraph("Tradicional (DAS)", ST["cell_l"]),
         Paragraph("2027", ST["cell_r"]),
         Paragraph(brl(credito_client_normal_2027), ST["cell_r"]),
         Paragraph("Muito limitado, proporcional a fatia CBS no DAS (~1%)", ST["cell_l"])],
        [Paragraph("Hibrido (CBS/IBS por fora)", ST["cell_bold"]),
         Paragraph("2027", ST["cell_r"]),
         Paragraph(brl(credito_client_hibrido_2027), ST["cell_r"]),
         Paragraph(f"Integral, igual ao regime normal (est. {_txt_27})", ST["cell_l"])],
        [Paragraph("Hibrido (CBS/IBS por fora)", ST["cell_bold"]),
         Paragraph("2033", ST["cell_r"]),
         Paragraph(brl(credito_client_hibrido_2033), ST["cell_r"]),
         Paragraph(f"Integral, sistema pleno (~{_txt_33} estimado)", ST["cell_l"])],
    ]
    t_ex = Table(ex_rows, colWidths=[3.8*cm, 1.5*cm, 3.0*cm, 8.1*cm])
    t_ex.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,0),  NAVY),
        ("ROWBACKGROUNDS",(0,1),(-1,-1), [WHITE, EMRLD_50, EMRLD_50]),
        ("LINEBELOW",     (0,0),(-1,-2), 0.3, INK_100),
        ("BOX",           (0,0),(-1,-1), 0.3, INK_400),
        ("TOPPADDING",    (0,0),(-1,-1), 5),
        ("BOTTOMPADDING", (0,0),(-1,-1), 5),
        ("LEFTPADDING",   (0,0),(-1,-1), 7),
        ("RIGHTPADDING",  (0,0),(-1,-1), 7),
        ("VALIGN",        (0,0),(-1,-1), "MIDDLE"),
    ]))
    elements.append(t_ex)
    elements.append(Spacer(1, 3))
    elements.append(Paragraph(
        "Valores ilustrativos com base no faturamento informado. "
        "Alíquotas estimadas, sujeitas a confirmacao pelo Senado Federal e CG-IBS.",
        ST["small_j"]))

    _gb2b = _seguro(grafico_credito_b2b, [
        ("Tradicional (DAS), 2027", credito_client_normal_2027, INK_400),
        ("Híbrido (CBS/IBS por fora), 2027", credito_client_hibrido_2027, BRAND),
        ("Híbrido (CBS/IBS por fora), 2033", credito_client_hibrido_2033, NAVY),
    ])
    if _gb2b is not None:
        elements.append(Spacer(1, 6))
        elements.append(_bloco_grafico(
            ST, f"Crédito mensal que o comprador PJ recupera sobre {brl(exemplo_val)} de compras", _gb2b,
            "Os mesmos valores da tabela acima: o regime Híbrido gera crédito integral ao cliente PJ."))

    # ── 4. JANELA DE DECISAO ─────────────────────────────────────────────────
    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph("Janela de Decisao, Prazo e Calendario", ST["h3"]),
        Spacer(1, 3),
    ]))

    jan_rows = [
        [Paragraph("Prazo", ST["cell_header"]),
         Paragraph("Janela", ST["cell_header"]),
         Paragraph("O que define", ST["cell_header"]),
         Paragraph("Condicao", ST["cell_header"])],
        [Paragraph("Set/2026\n(01 a 30)", ST["cell_bold"]),
         Paragraph("1a Janela", ST["cell_l"]),
         Paragraph("Opcao vigente de Jan a Jun/2027", ST["cell_l"]),
         Paragraph("Empresa sem debitos fiscais em aberto", ST["cell_l"])],
        [Paragraph("Mar/2027\n(01 a 31)", ST["cell_bold"]),
         Paragraph("2a Janela", ST["cell_l"]),
         Paragraph("Opcao vigente de Jul a Dez/2027", ST["cell_l"]),
         Paragraph("Empresa sem debitos fiscais em aberto", ST["cell_l"])],
        [Paragraph("Set e Mar\ncada ano", ST["cell_l"]),
         Paragraph("Semestral", ST["cell_l"]),
         Paragraph("Revisao da opcao a cada semestre", ST["cell_l"]),
         Paragraph("Regularidade fiscal obrigatoria", ST["cell_l"])],
    ]
    t_jan = Table(jan_rows, colWidths=[2.5*cm, 2.2*cm, 6.0*cm, 5.7*cm])
    t_jan.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,0),  NAVY),
        ("BACKGROUND",    (0,1),(0,1),   AMBER_50),
        ("ROWBACKGROUNDS",(0,1),(-1,-1), [AMBER_50, WHITE, INK_50]),
        ("LINEBELOW",     (0,0),(-1,-2), 0.3, INK_100),
        ("BOX",           (0,0),(-1,-1), 0.3, INK_400),
        ("LINEABOVE",     (0,1),(-1,1),  1.0, AMBER),
        ("TOPPADDING",    (0,0),(-1,-1), 5),
        ("BOTTOMPADDING", (0,0),(-1,-1), 5),
        ("LEFTPADDING",   (0,0),(-1,-1), 7),
        ("RIGHTPADDING",  (0,0),(-1,-1), 7),
        ("VALIGN",        (0,0),(-1,-1), "TOP"),
    ]))
    elements.append(t_jan)
    elements.append(Spacer(1, 3))
    elements.append(_insight_box(
        ST,
        "<b>Prazo crítico:</b> a primeira decisao e em <b>setembro de 2026</b>. "
        "Empresa com debito fiscal não pode exercer essa opcao. A Receita Federal "
        "antecipou notificacoes de exclusao em 2026 justamente para 'limpar' a base, "
        "mantenha a regularidade fiscal.",
        AMBER, AMBER_50))

    # ── 5. IRRETRATABILIDADE ─────────────────────────────────────────────────
    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph("Regra de Irretratabilidade, Risco a Conhecer", ST["h3"]),
        Spacer(1, 3),
    ]))
    elements.append(_insight_box(
        ST,
        "<b>Atenção, trava de ate 2 anos:</b> se a empresa optar pelo Simples Hibrido "
        "e utilizar o <b>ressarcimento em dinheiro</b> do saldo credor de CBS/IBS "
        "(ou seja, pedir que o governo devolva o saldo de credito em especie), "
        "ela fica <b>presa no regime Hibrido por ate 2 anos</b>, mesmo que a opcao "
        "deixe de ser vantajosa. Essa regra não se aplica se o credito for apenas "
        "transferido para abater outros tributos (sem saque em dinheiro). "
        "Avalie com cuidado antes de solicitar ressarcimento em especie.",
        RED_C, colors.HexColor("#FEF2F2")))

    # ── 6. GLOBALIZACAO DE RECEITAS ──────────────────────────────────────────
    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph("Globalizacao de Receitas, Novo Conceito de Receita Bruta", ST["h3"]),
        Spacer(1, 3),
    ]))
    elements.append(Paragraph(
        "A LC 214/2025 ampliou o conceito de Receita Bruta para o {regime_nome}. "
        "A Receita Federal passara a somar o faturamento de diferentes fontes para "
        "verificar o limite de R$ 4,8 milhoes (Simples) ou R$ 81.000 (MEI):".format(
            regime_nome=regime_nome),
        ST["body_j"]))
    elements.append(Spacer(1, 3))

    glob_items = [
        ("Inclui na Receita Bruta", [
            "Juros e multas de atraso no recebimento",
            "Venda de residuos e sucatas (se recorrente)",
            "Taxas adicionais cobradas de clientes (entrega, montagem, personalizacao)",
            "Receitas com franquias e licenciamento",
            "Aluguel de equipamentos ou espacos ligados a atividade",
            "Faturamento do socio como autonomo (PF) na mesma area de atuacao",
            "Faturamento de outros CNPJs nos quais o socio e administrador de fato",
        ], EMERALD, EMRLD_50),
        ("NAO inclui na Receita Bruta", [
            "Rendimentos de aplicacoes financeiras sem vinculo com a operação",
            "Dividendos recebidos de investimentos passivos",
            "Receitas de outra empresa em que o socio seja apenas minoritario passivo",
        ], RED_C, colors.HexColor("#FEF2F2")),
    ]

    for titulo, items, cor, bg in glob_items:
        _style = ParagraphStyle(f"_gi_{titulo[:4]}",
                                fontName="Helvetica", fontSize=9.5,
                                textColor=INK_700, leading=13)
        _row_data = [[Paragraph(f"  {i+1}. {item}", _style)] for i, item in enumerate(items)]
        _t = Table([[Paragraph(titulo, ST["cell_header_l"])]] + _row_data,
                   colWidths=[CONTENT_W])
        _t.setStyle(TableStyle([
            ("BACKGROUND",    (0,0),(0,0),   cor),
            ("ROWBACKGROUNDS",(0,1),(-1,-1), [WHITE, bg]),
            ("LINEBELOW",     (0,0),(-1,-2), 0.3, INK_100),
            ("BOX",           (0,0),(-1,-1), 0.3, INK_400),
            ("TOPPADDING",    (0,0),(-1,-1), 5),
            ("BOTTOMPADDING", (0,0),(-1,-1), 5),
            ("LEFTPADDING",   (0,0),(-1,-1), 8),
            ("RIGHTPADDING",  (0,0),(-1,-1), 8),
        ]))
        elements.append(_t)
        elements.append(Spacer(1, 4))

    # alerta de limite
    pct_txt = f"Faturamento atual ({brl(fat_anual)}/ano) representa {fat_pct_limite}% do limite do Simples."
    if fat_pct_limite > 70:
        elements.append(_insight_box(
            ST,
            f"<b>Atenção ao limite:</b> {pct_txt} Com a globalizacao de receitas, "
            f"o somatório pode ultrapassar R$ 4,8 milhoes e causar exclusao automatica "
            f"do Simples. Mapeie todas as fontes de receita do socio com o contador.",
            AMBER, AMBER_50))
    else:
        elements.append(Paragraph(pct_txt, ST["small_j"]))

    # ── 7. NOVAS OBRIGACOES ACESSORIAS ───────────────────────────────────────
    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph("Novas Obrigacoes Acessorias, O que Mudar na Emissao de NF", ST["h3"]),
        Spacer(1, 3),
    ]))

    obrig_rows = [
        [Paragraph("Prazo", ST["cell_header"]),
         Paragraph("Obrigação", ST["cell_header"]),
         Paragraph("Detalhe", ST["cell_header_l"])],
        [Paragraph("01/09/2026", ST["cell_bold"]),
         Paragraph("Emissor Nota Fiscal Nacional", ST["cell_l"]),
         Paragraph("ME e EPP do Simples passam a emitir NF pelo sistema nacional unificado. "
                   "Verifique com seu software de gestão.", ST["cell_l"])],
        [Paragraph("Jan/2027", ST["cell_bold"]),
         Paragraph("Destaque de CBS e IBS na NF", ST["cell_l"]),
         Paragraph("Toda NF deve destacar o valor de CBS e IBS separadamente, "
                   "mesmo no Simples Tradicional.", ST["cell_l"])],
        [Paragraph("Jan/2027", ST["cell_bold"]),
         Paragraph("NBS, Nomenclatura Brasileira de Servicos", ST["cell_l"]),
         Paragraph("Novo campo obrigatorio que classifica o tipo de servico prestado. "
                   "Erros geram inconsistencia no credito do comprador.", ST["cell_l"])],
        [Paragraph("Jan/2027", ST["cell_bold"]),
         Paragraph("cClassTrib, Codigo de Classificacao Tributária", ST["cell_l"]),
         Paragraph("'Identidade' da operação para o Fisco, define a alíquota aplicavel. "
                   "Campo obrigatorio em toda NF-e.", ST["cell_l"])],
    ]
    t_obrig = Table(obrig_rows, colWidths=[2.4*cm, 4.5*cm, 9.5*cm])
    t_obrig.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,0),  NAVY),
        ("BACKGROUND",    (0,1),(0,1),   AMBER_50),
        ("ROWBACKGROUNDS",(0,1),(-1,-1), [AMBER_50, WHITE, INK_50, WHITE]),
        ("LINEBELOW",     (0,0),(-1,-2), 0.3, INK_100),
        ("LINEABOVE",     (0,1),(-1,1),  1.0, AMBER),
        ("BOX",           (0,0),(-1,-1), 0.3, INK_400),
        ("TOPPADDING",    (0,0),(-1,-1), 5),
        ("BOTTOMPADDING", (0,0),(-1,-1), 5),
        ("LEFTPADDING",   (0,0),(-1,-1), 7),
        ("RIGHTPADDING",  (0,0),(-1,-1), 7),
        ("VALIGN",        (0,0),(-1,-1), "TOP"),
    ]))
    elements.append(t_obrig)

    # ── 8. CHECKLIST DE ACAO ─────────────────────────────────────────────────
    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph("Checklist, O que Fazer Antes de Setembro de 2026", ST["h3"]),
        Spacer(1, 3),
    ]))

    checklist = [
        "Quitar todos os debitos fiscais em aberto (condicao para exercer a opcao em Set/2026)",
        "Mapear o perfil da clientela: percentual B2B x B2C e se os clientes PJ precisam de credito",
        "Simular com o contador: Tradicional vs Hibrido, comparando carga x ganho competitivo",
        "Verificar se ha faturamento do socio como PF autonomo ou outros CNPJs a somar",
        "Atualizar o software de emissao de NF para o Emissor Nacional (prazo: 01/09/2026)",
        "Solicitar ao contador o CNAE correto e o NBS para cada servico/produto principal",
        "Revisar contratos B2B: a perda do credito presumido de 9,25% pode pressionar precos",
        "Se optar pelo Hibrido: NAO solicitar ressarcimento em dinheiro sem antes avaliar a irretratabilidade",
    ]

    _ck_style = ParagraphStyle("_ck", fontName="Helvetica", fontSize=9.5,
                               textColor=INK_700, leading=13)
    ck_rows = [[
        Paragraph(f"{'☐'}", _ck_style),
        Paragraph(item, _ck_style),
    ] for item in checklist]
    t_ck = Table(ck_rows, colWidths=[0.7*cm, CONTENT_W - 0.7*cm])
    t_ck.setStyle(TableStyle([
        ("ROWBACKGROUNDS", (0,0),(-1,-1), [WHITE, INK_50]),
        ("LINEBELOW",      (0,0),(-1,-2), 0.3, INK_100),
        ("BOX",            (0,0),(-1,-1), 0.3, INK_400),
        ("TOPPADDING",     (0,0),(-1,-1), 5),
        ("BOTTOMPADDING",  (0,0),(-1,-1), 5),
        ("LEFTPADDING",    (0,0),(-1,-1), 6),
        ("RIGHTPADDING",   (0,0),(-1,-1), 6),
        ("VALIGN",         (0,0),(-1,-1), "TOP"),
    ]))
    elements.append(t_ck)
    elements.append(Spacer(1, 3))
    elements.append(Paragraph(
        "Base legal: LC 214/2025 (Art. 41, Simples Nacional; Art. 348, III, c, para 2026), LC 227/2026, LC 123/2006.",
        ST["small_j"]))

    return elements


# ─── Direito a Credito ───────────────────────────────────────────────────────
def _direito_credito_section(
    ST: dict,
    sec: int,
    setor_obj: dict | None,
    inp,
    icms_uf: float,
) -> list:
    elements = []
    so = setor_obj or {}
    tipo     = so.get("tipo", "servico")
    redução  = so.get("reducao_aliquota", 1.0)
    setor_id = so.get("id", "")
    setor_nome = so.get("nome", inp.razao_social)
    regime   = inp.regime_atual or ""

    CBS33, IBS33 = aliquotas_plenas()     # referência plena (2033), lida do cronograma
    cbs_ef_dec = CBS33 * (1 - redução)
    ibs_ef_dec = IBS33 * (1 - redução)
    cbs_ef_pct = round(cbs_ef_dec * 100, 2)
    ibs_ef_pct = round(ibs_ef_dec * 100, 2)
    total_ef_pct = round((cbs_ef_dec + ibs_ef_dec) * 100, 2)

    fat_mensal = inp.faturamento_anual / 12
    cred_pct   = inp.credito_entrada  # 0-1

    # Situacao atual do credito por regime
    if regime == "lucro_presumido":
        sit_atual = (
            f"Atualmente, no <b>Lucro Presumido</b>, praticamente não ha creditos de PIS e COFINS, "
            f"o regime e cumulativo (0,65% + 3%), sem dedução de entradas. "
            f"Com a CBS e o IBS, passa a vigorar a <b>não cumulatividade ampla</b>: "
            f"os tributos pagos nas aquisições de bens e servicos ligados a atividade "
            f"podem ser abatidos do CBS/IBS devido nas vendas, observadas as restricoes da LC 214/2025."
        )
    elif regime == "lucro_real":
        sit_atual = (
            f"No <b>Lucro Real</b>, PIS (1,65%) e COFINS (7,6%) ja sao não cumulativos: "
            f"a empresa ja deduz o PIS/COFINS pago nas entradas. "
            f"Com a CBS e o IBS, essa logica e <b>preservada e ampliada</b>: "
            f"o creditamento se torna mais abrangente e beneficia mais categorias de despesas, "
            f"com potencial de redução da carga tributária liquida."
        )
    elif regime == "simples_nacional":
        sit_atual = (
            f"No <b>Simples Nacional</b>, PIS e COFINS estao incorporados ao DAS sem creditamento separado. "
            f"As regras de creditamento de CBS/IBS para o Simples ainda serao definidas pelo CG-IBS. "
            f"O <b>Simples Hibrido</b> (opcional) permite destacar CBS/IBS nas notas para gerar credito ao "
            f"comprador PJ, o que pode ser relevante para empresas com clientela B2B predominante."
        )
    else:
        sit_atual = (
            f"Com a CBS e o IBS, passa a vigorar a <b>não cumulatividade ampla</b>: "
            f"os tributos pagos nas aquisições de bens e servicos ligados a atividade "
            f"podem ser abatidos do CBS/IBS devido nas vendas, nos termos da LC 214/2025."
        )

    # Itens que geram credito, personalizados por setor
    _is_saude = any(k in setor_id for k in (
        "clinica", "medic", "saude", "hospital", "laboratorio", "fisio",
        "odonto", "farmac", "diagnostico", "reabilitacao",
    ))
    _is_comercio = tipo in ("produto", "comercio")

    if _is_saude:
        itens_credito = [
            "Medicamentos, insumos e materiais medico-hospitalares",
            "Equipamentos de diagnostico, procedimentos e aparelhos medicos",
            "Contratos de manutencao, calibracao e assistencia tecnica de equipamentos",
            "Energia eletrica consumida no estabelecimento de saude",
            "Aluguel do imovel utilizado na atividade",
            "Softwares de gestão, prontuario eletronico e sistemas de agendamento",
            "Servicos terceirizados (limpeza, seguranca, TI e contabilidade)",
            "Reformas e benfeitorias realizadas por empresas tributadas pelo IBS e CBS",
        ]
    elif _is_comercio:
        itens_credito = [
            "Mercadorias para revenda adquiridas de contribuintes sujeitos ao CBS/IBS",
            "Embalagens e materiais de acondicionamento",
            "Fretes e servicos de transporte quando tributados pelo IBS/CBS",
            "Energia eletrica consumida na atividade comercial",
            "Softwares de gestão (ERP, PDV, e-commerce)",
            "Servicos terceirizados (limpeza, seguranca, TI e contabilidade)",
            "Reformas e benfeitorias realizadas por empresas tributadas",
        ]
    else:
        itens_credito = [
            "Insumos e materiais diretamente utilizados na prestacao dos servicos",
            "Servicos terceirizados ligados a atividade (TI, contabilidade, limpeza, seguranca)",
            "Energia eletrica consumida no estabelecimento",
            "Aluguel do imovel utilizado na atividade",
            "Softwares de gestão e sistemas operacionais",
            "Equipamentos utilizados na operação da empresa",
            "Reformas e benfeitorias realizadas por empresas tributadas pelo IBS e CBS",
        ]

    itens_nao_credito = [
        "Despesas pessoais, beneficios de socios e diretores",
        "Aquisicoes junto ao Simples Nacional (exceto no Simples Hibrido)",
        "Operações isentas ou não tributadas pelo CBS/IBS na saida",
        "Gastos com alimentacao, vestuario e lazer pessoal",
        "Multas, juros e encargos financeiros",
    ]

    # Cabecalho da secao
    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph(f"{sec}. Direito a Credito de CBS e IBS", ST["h1"]),
        Spacer(1, 3),
        Paragraph(sit_atual, ST["body_j"]),
        Spacer(1, 6),
    ]))

    # Tabela: o que gera x não gera credito
    elements.append(KeepTogether([
        Paragraph("O que gera e o que não gera credito", ST["h3"]),
        Spacer(1, 3),
    ]))

    _col_h = ParagraphStyle("_dch", fontName="Helvetica-Bold", fontSize=9,
                            textColor=WHITE, leading=12, alignment=TA_CENTER)
    _col_ok = ParagraphStyle("_dcok", fontName="Helvetica", fontSize=9,
                             textColor=INK_700, leading=12)
    _col_no = ParagraphStyle("_dcno", fontName="Helvetica", fontSize=9,
                             textColor=colors.HexColor("#B91C1C"), leading=12)

    # Intercalar linhas das duas colunas ate o máximo
    n = max(len(itens_credito), len(itens_nao_credito))
    cred_rows = [
        [Paragraph("Gera credito de CBS/IBS", _col_h),
         Paragraph("NAO gera credito", _col_h)],
    ]
    for i in range(n):
        c_txt = f"✓  {itens_credito[i]}" if i < len(itens_credito) else ""
        n_txt = f"✗  {itens_nao_credito[i]}" if i < len(itens_nao_credito) else ""
        cred_rows.append([
            Paragraph(c_txt, _col_ok),
            Paragraph(n_txt, _col_no),
        ])

    t_cred = Table(cred_rows, colWidths=[8.4*cm, 8.0*cm])
    t_cred.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (0, 0), EMERALD),
        ("BACKGROUND",    (1, 0), (1, 0), colors.HexColor("#DC2626")),
        ("ROWBACKGROUNDS",(0, 1), (-1, -1), [WHITE, INK_50]),
        ("LINEBELOW",     (0, 0), (-1, -1), 0.3, INK_100),
        ("LINEBETWEEN",   (0, 0), (0, -1), 0.4, INK_100),
        ("BOX",           (0, 0), (-1, -1), 0.3, INK_400),
        ("TOPPADDING",    (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING",   (0, 0), (-1, -1), 7),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 7),
    ]))
    elements.append(t_cred)
    elements.append(Spacer(1, 3))
    elements.append(Paragraph(
        "Base legal: LC 214/2025, Arts. 47 a 57 (créditos de CBS e IBS, apropriados separadamente). "
        "Vedações: Art. 49 (alíquota zero, isenção e imunidade), Art. 57 (uso e consumo pessoal) "
        "e Art. 276 (refeições de bares e restaurantes).",
        ST["small_j"]))

    # Cálculo estimado do credito, so se não for Simples/MEI
    if regime not in ("simples_nacional", "mei") and cred_pct > 0:
        elements.append(KeepTogether([
            Spacer(1, 8),
            Paragraph("Estimativa de Credito Mensal (2033, sistema pleno)", ST["h3"]),
            Spacer(1, 3),
        ]))

        cbs_bruto_m  = fat_mensal * cbs_ef_dec
        ibs_bruto_m  = fat_mensal * ibs_ef_dec
        bruto_m      = cbs_bruto_m + ibs_bruto_m
        cred_m       = bruto_m * cred_pct
        liquido_m    = bruto_m - cred_m

        calc_rows = [
            [Paragraph("Faturamento mensal estimado", ST["cell_l"]),
             Paragraph(brl(fat_mensal), ST["cell_bold_r"])],
            [Paragraph(f"CBS bruto sobre vendas ({cbs_ef_pct}%)", ST["cell_l"]),
             Paragraph(brl(cbs_bruto_m), ST["cell_r"])],
            [Paragraph(f"IBS bruto sobre vendas ({ibs_ef_pct}%)", ST["cell_l"]),
             Paragraph(brl(ibs_bruto_m), ST["cell_r"])],
            [Paragraph(f"Total CBS + IBS bruto", ST["cell_l"]),
             Paragraph(brl(bruto_m), ST["cell_r"])],
            [Paragraph(f"(-) Credito de entrada estimado ({int(cred_pct*100)}% das aquisições)",
                       ST["cell_l"]),
             Paragraph(f"({brl(cred_m)})", ST["cell_green_r"])],
            [Paragraph("<b>CBS + IBS liquido a recolher (mensal)</b>", ST["cell_bold"]),
             Paragraph(f"<b>{brl(liquido_m)}</b>", ST["cell_bold_r"])],
        ]
        t_calc = Table(calc_rows, colWidths=[12.0*cm, 4.5*cm])
        t_calc.setStyle(TableStyle([
            ("LINEBELOW",     (0, 0), (-1, -2), 0.3, INK_100),
            ("LINEABOVE",     (0, -1), (-1, -1), 0.5, INK_400),
            ("BACKGROUND",    (0, -1), (-1, -1), INK_50),
            ("BACKGROUND",    (0, 3),  (-1, 3),  colors.HexColor("#FFFBEB")),
            ("BACKGROUND",    (0, 4),  (-1, 4),  EMRLD_50),
            ("TOPPADDING",    (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING",   (0, 0), (-1, -1), 6),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
            ("BOX",           (0, 0), (-1, -1), 0.3, INK_400),
        ]))
        elements.append(t_calc)
        elements.append(Spacer(1, 3))
        elements.append(Paragraph(
            f"(*) Estimativa para 2033 (sistema pleno). O credito de entrada de {int(cred_pct*100)}% "
            f"representa a parcela das aquisições que geram CBS/IBS aproveitavel. "
            f"Alíquotas de referencia sujeitas a confirmacao pelo Senado Federal.",
            ST["small_j"]))

        # Tabela ano a ano do credito (2027, 2029, 2031, 2033), com as alíquotas de cada ano
        # lidas do cronograma do motor (as mesmas do gráfico logo abaixo)
        anos_tabela = [2027, 2029, 2031, 2033]

        elements.append(KeepTogether([
            Spacer(1, 8),
            Paragraph("Progressao do Credito ao Longo da Transição", ST["h3"]),
            Spacer(1, 3),
        ]))

        yr_rows = [[
            Paragraph("Ano", ST["cell_header"]),
            Paragraph("CBS ef.(%)", ST["cell_header"]),
            Paragraph("IBS ef.(%)", ST["cell_header"]),
            Paragraph("CBS+IBS bruto/mes", ST["cell_header"]),
            Paragraph(f"Credito ({int(cred_pct*100)}%)/mes", ST["cell_header"]),
            Paragraph("Liquido/mes", ST["cell_header"]),
        ]]
        for yr in anos_tabela:
            cbs_a, ibs_a = aliquotas_do_ano(yr)
            c = round(cbs_a * (1 - redução), 4)
            ib = round(ibs_a * (1 - redução), 4)
            bruto = fat_mensal * (c + ib)
            cred  = bruto * cred_pct
            liq   = bruto - cred
            yr_rows.append([
                Paragraph(str(yr), ST["cell_bold"]),
                Paragraph(f"{c*100:.2f}%", ST["cell_r"]),
                Paragraph(f"{ib*100:.2f}%", ST["cell_r"]),
                Paragraph(brl(bruto), ST["cell_r"]),
                Paragraph(f"({brl(cred)})", ST["cell_green_r"]),
                Paragraph(brl(liq), ST["cell_bold_r"]),
            ])
        t_yr = Table(yr_rows, colWidths=[1.4*cm, 2.0*cm, 2.0*cm, 3.5*cm, 3.5*cm, 3.5*cm])
        t_yr.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, 0), NAVY),
            ("TEXTCOLOR",     (0, 0), (-1, 0), WHITE),
            ("ROWBACKGROUNDS",(0, 1), (-1, -1), [WHITE, INK_50, WHITE, INK_50]),
            ("LINEBELOW",     (0, 0), (-1, -1), 0.3, INK_100),
            ("BOX",           (0, 0), (-1, -1), 0.3, INK_400),
            ("TOPPADDING",    (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING",   (0, 0), (-1, -1), 6),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
        ]))
        elements.append(t_yr)
        elements.append(Spacer(1, 3))
        elements.append(Paragraph(
            "2027: CBS da referência menos 0,1 p.p. (Art. 347) + IBS de teste a 0,1%. "
            "2029: IBS a 10% da referencia. "
            "2031: IBS a 30% da referencia. "
            "2033: sistema pleno.",
            ST["small_j"]))

        _gsp = _seguro(grafico_split, fat_mensal, cred_pct, redução)
        if _gsp is not None:
            elements.append(Spacer(1, 6))
            elements.append(_bloco_grafico(
                ST, "CBS e IBS por mês: parte compensada por crédito e parte recolhida", _gsp,
                f"Estimativa mensal com crédito de entrada de {int(cred_pct*100)}%. A altura da coluna "
                "inteira é o CBS e IBS bruto sobre as vendas; a parte verde abate o valor a recolher."))

    elif regime in ("simples_nacional", "mei"):
        elements.append(Spacer(1, 6))
        elements.append(_insight_box(
            ST,
            f"No <b>{_REGIME_LABEL.get(regime, regime)}</b>, as regras de creditamento de CBS/IBS ainda "
            f"serao definidas pelo CG-IBS. A expectativa e incorporacao ao DAS de forma simplificada, "
            f"sem creditamento individual por padrao. O <b>Simples Hibrido</b> (opcional) permite destacar "
            f"CBS/IBS para clientes PJ aproveitarem o credito, avalie com o contador.",
            AMBER, colors.HexColor("#FFFBEB"),
        ))

    elif cred_pct == 0:
        elements.append(Spacer(1, 6))
        elements.append(_insight_box(
            ST,
            f"O credito de entrada informado e <b>0%</b>. Isso significa que nenhum credito de "
            f"CBS/IBS foi estimado sobre as aquisições. Caso a empresa realize compras de bens e "
            f"servicos tributados pelo CBS/IBS, o aproveitamento de credito pode reduzir "
            f"significativamente a carga liquida. Recomendamos revisar esse percentual com o contador.",
            AMBER, colors.HexColor("#FFFBEB"),
        ))

    # Caixa de destaque final (para LP com credito)
    if regime == "lucro_presumido" and cred_pct > 0:
        bruto_a = fat_mensal * (cbs_ef_dec + ibs_ef_dec) * 12
        cred_a  = bruto_a * cred_pct
        elements.append(Spacer(1, 6))
        elements.append(_insight_box(
            ST,
            f"Para {setor_nome}, a migracao do regime cumulativo (PIS/COFINS sem credito) para "
            f"o sistema não cumulativo (CBS/IBS com credito) representa um <b>credito estimado de "
            f"{brl(cred_a)} por ano</b> sobre as aquisições ({int(cred_pct*100)}% das entradas). "
            f"Esse credito abate diretamente o CBS/IBS a recolher, reduzindo a carga tributária liquida.",
            EMERALD, EMRLD_50,
        ))

    return elements


# ─── Cronograma Timeline ──────────────────────────────────────────────────────
def _cronograma_timeline_section(ST: dict, sec: int, setor_obj: dict | None, icms_uf: float) -> list:
    elements = []
    redução  = (setor_obj or {}).get("reducao_aliquota", 1.0)
    tipo     = (setor_obj or {}).get("tipo", "servico")
    tipo_trib = "ISS" if tipo == "servico" else "ICMS"
    red_pct  = int(round(redução * 100))
    setor_nome = (setor_obj or {}).get("nome", "analisado")

    CBS33, IBS33 = aliquotas_plenas()     # referência plena (2033), lida do cronograma
    cbs_ef = round(CBS33 * (1 - redução) * 100, 2)
    ibs_ef = round(IBS33 * (1 - redução) * 100, 2)
    total_ef = round((CBS33 + IBS33) * (1 - redução) * 100, 2)

    def ibs_yr(fator: float) -> str:
        return f"{round(IBS33 * fator * (1 - redução) * 100, 2):.2f}%"

    # Inline styles para as células do timeline
    yh = ParagraphStyle("_yh", fontName="Helvetica-Bold", fontSize=11,
                        textColor=WHITE, leading=14, alignment=TA_CENTER)
    yt = ParagraphStyle("_yt", fontName="Helvetica-Bold", fontSize=7.5,
                        textColor=INK_900, leading=10, alignment=TA_CENTER)
    yd = ParagraphStyle("_yd", fontName="Helvetica", fontSize=6.5,
                        textColor=INK_600, leading=9, alignment=TA_CENTER)
    yi = ParagraphStyle("_yi", fontName="Helvetica-Bold", fontSize=6.5,
                        textColor=WHITE, leading=9, alignment=TA_CENTER)
    yl = ParagraphStyle("_yl", fontName="Helvetica-Bold", fontSize=7.5,
                        textColor=INK_700, leading=10, alignment=TA_CENTER)

    # (ano, titulo_curto, descricao, impacto_cliente, cor_cabecalho)
    yr_info = [
        ("2026", "Fase de Testes",
         f"CBS 0,9% e IBS 0,1%\nnos doc. fiscais.\nSem carga adicional\nreal.",
         f"Adequar NFs e\nsistemas para\ndestaque de CBS/IBS.",
         colors.HexColor("#0D2340")),
        ("2027", "CBS Plena",
         f"PIS e COFINS\nextintos. CBS a\n{cbs_ef:.2f}% ef. via\nSplit Payment.",
         f"CBS {cbs_ef:.2f}% ef.\n{tipo_trib} mantido\nintegralmente.",
         colors.HexColor("#0B6E68")),
        ("2028", "Adaptacao",
         f"{tipo_trib}\nmantido integral.\nIBS 0,1% (teste).\nAno de ajustes.",
         f"Adaptar ERP,\ncontratos e\nprecificacao.",
         colors.HexColor("#0E9080")),
        ("2029", "10% IBS",
         f"{tipo_trib} reduzido\nem 10%. IBS a\n10% da alíquota\nde referencia.",
         f"{tipo_trib} a 90%.\nIBS {ibs_yr(0.1)} ef.",
         colors.HexColor("#2D8A40")),
        ("2030", "20% IBS",
         f"{tipo_trib} reduzido\nem 20%. IBS a\n20% da alíquota\nde referencia.",
         f"{tipo_trib} a 80%.\nIBS {ibs_yr(0.2)} ef.",
         colors.HexColor("#6BA83A")),
        ("2031", "30% IBS",
         f"{tipo_trib} reduzido\nem 30%. IBS a\n30% da alíquota\nde referencia.",
         f"{tipo_trib} a 70%.\nIBS {ibs_yr(0.3)} ef.",
         colors.HexColor("#C87C14")),
        ("2032", "40% IBS",
         f"{tipo_trib} reduzido\nem 40%. IBS a\n40% da alíquota\nde referencia.",
         f"{tipo_trib} a 60%.\nIBS {ibs_yr(0.4)} ef.",
         colors.HexColor("#BE5010")),
        ("2033", "IVA Dual Pleno",
         f"ICMS e ISS\nextintos. CBS e\nIBS em vigor\npleno.",
         f"CBS {cbs_ef:.2f}% +\nIBS {ibs_ef:.2f}% =\n{total_ef:.2f}% ef.",
         colors.HexColor("#0D2340")),
    ]

    COL_W = [2.0*cm, 2.1*cm, 2.1*cm, 1.85*cm, 1.85*cm, 1.85*cm, 1.85*cm, 2.2*cm]

    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph(f"{sec}. Cronograma da Transição Tributária (2026-2033)", ST["h1"]),
        Spacer(1, 3),
        Paragraph(
            f"Marcos e eventos da Reforma Tributária conforme LC 214/2025 e EC 132/2023. "
            + (f"Para o setor <b>{setor_nome}</b>, a redução de <b>{red_pct}%</b> nas alíquotas "
               f"ja e refletida na linha 'Impacto para a empresa'."
               if red_pct > 0 else
               "Cada fase indica o evento principal, as mudancas nos tributos vigentes e o impacto estimado para esta empresa."),
            ST["body_j"]),
        Spacer(1, 6),
    ]))

    # Linha 0: "TRANSICAO GRADUAL" spanning cols 3-6
    row0 = [Paragraph("", yl) for _ in range(8)]
    row0[3] = Paragraph("TRANSICAO GRADUAL", yl)

    row1 = [Paragraph(yi_[0], yh) for yi_ in yr_info]          # anos (coloridos)
    row2 = [Paragraph(yi_[1], yt) for yi_ in yr_info]          # titulo evento
    row3 = [Paragraph(yi_[2].replace("\n", "<br/>"), yd) for yi_ in yr_info]  # descricao
    row4 = [Paragraph(yi_[3].replace("\n", "<br/>"), yi) for yi_ in yr_info]  # impacto

    table_data = [row0, row1, row2, row3, row4]

    ts_cmds = [
        ("SPAN",          (3, 0), (6, 0)),
        ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",    (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING",   (0, 0), (-1, -1), 2),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 2),
        # Linha 0: so o label TRANSICAO GRADUAL
        ("BACKGROUND",    (0, 0), (-1, 0), WHITE),
        ("LINEBELOW",     (3, 0), (6, 0), 1.5, colors.HexColor("#2D8A40")),
        # Linhas 2-3: titulo e descricao
        ("BACKGROUND",    (0, 2), (-1, 2), WHITE),
        ("BACKGROUND",    (0, 3), (-1, 3), INK_50),
        ("TOPPADDING",    (0, 2), (-1, 3), 5),
        ("BOTTOMPADDING", (0, 2), (-1, 3), 5),
        ("TOPPADDING",    (0, 4), (-1, 4), 5),
        ("BOTTOMPADDING", (0, 4), (-1, 4), 5),
        ("TOPPADDING",    (0, 1), (-1, 1), 6),
        ("BOTTOMPADDING", (0, 1), (-1, 1), 6),
        # Bordas
        ("BOX",           (0, 1), (-1, -1), 0.4, INK_400),
        ("INNERGRID",     (0, 2), (-1, 3), 0.3, INK_100),
        ("LINEBELOW",     (0, 1), (-1, 1), 0, WHITE),
        ("LINEBELOW",     (0, 3), (-1, 3), 0.5, INK_400),
    ]

    # Cor de cabecalho e impacto por coluna
    for col, yi_ in enumerate(yr_info):
        ts_cmds.append(("BACKGROUND", (col, 1), (col, 1), yi_[4]))
        ts_cmds.append(("BACKGROUND", (col, 4), (col, 4), yi_[4]))

    cron_tbl = Table(table_data, colWidths=COL_W)
    cron_tbl.setStyle(TableStyle(ts_cmds))
    elements.append(cron_tbl)

    elements.append(Spacer(1, 3))
    elements.append(Paragraph(
        f"(*) Alíquotas CBS ({pct_br(CBS33 * 100, 1)}) e IBS ({pct_br(IBS33 * 100, 1)}) são referências provisórias, "
        f"sujeitas a confirmação por Resolução do Senado (LC 214/2025, Art. 361)."
        + _nota_cbs_senado()
        + (f" Setor com redução de {red_pct}%: CBS {cbs_ef:.2f}% + IBS {ibs_ef:.2f}% = {total_ef:.2f}% ef."
           if red_pct > 0 else ""),
        ST["small_j"]))

    _gvig = _seguro(grafico_vigencia, (setor_obj or {}).get("tipo"))
    if _gvig is not None:
        elements.append(Spacer(1, 8))
        elements.append(_bloco_grafico(
            ST, "Vigência de cada tributo durante a transição", _gvig,
            "Percentual da alíquota de referência de cada tributo em vigor em cada ano. A CBS "
            "substitui PIS e COFINS em 2027; o IBS vai substituindo ICMS e ISS de 2029 a 2032, "
            "até a extinção deles em 2033. Em 2026, CBS e IBS são apenas de teste."))

    return elements


# ─── Secao O que Muda ─────────────────────────────────────────────────────────
def _reforma_section(
    ST: dict,
    sec: int,
    comp,
    setor_obj: dict | None,
    inp,
    melhor_key: str | None,
    icms_uf: float,
) -> list:
    elements = []
    so = setor_obj or {}
    tipo      = so.get("tipo", "servico")
    redução   = so.get("reducao_aliquota", 1.0)
    red_pct   = int(round(redução * 100))
    tipo_trib = "ISS" if tipo == "servico" else "ICMS"
    setor_nome = so.get("nome", comp.setor)

    CBS33, IBS33 = aliquotas_plenas()     # referência plena (2033), lida do cronograma
    cbs_ef_dec  = CBS33 * (1 - redução)
    ibs_ef_dec  = IBS33 * (1 - redução)
    cbs_ef_pct  = round(cbs_ef_dec * 100, 2)
    ibs_ef_pct  = round(ibs_ef_dec * 100, 2)
    total_ef_pct = round((cbs_ef_dec + ibs_ef_dec) * 100, 2)

    fat_mensal  = inp.faturamento_anual / 12
    split_bruto = fat_mensal * (cbs_ef_dec + ibs_ef_dec)
    split_cred  = split_bruto * inp.credito_entrada
    split_liq   = split_bruto - split_cred

    regime_nome   = _REGIME_LABEL.get(inp.regime_atual or "", "Regime atual")
    melhor_nome_r = _REGIME_LABEL.get(melhor_key or inp.regime_atual or "", regime_nome)

    pis_r = 0.0065 if inp.regime_atual == "lucro_presumido" else 0.0165
    cof_r = 0.030  if inp.regime_atual == "lucro_presumido" else 0.076
    trib_r = get_iss_padrao(so) if tipo == "servico" else icms_uf

    # ── CABECALHO ───────────────────────────────────────────────────────────
    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph(f"{sec}. O que Muda com a Reforma Tributária", ST["h1"]),
        Spacer(1, 3),
        Paragraph(
            f"A Reforma Tributária (LC 214/2025 e EC 132/2023) institui o maior redesenho do "
            f"sistema fiscal brasileiro em decadas. Este capitulo analisa, de forma objetiva, "
            f"as principais mudancas que impactam <b>{inp.razao_social}</b>: quais tributos sao "
            f"substituidos, como funciona o novo sistema, os efeitos no fluxo de caixa e os "
            f"pontos criticos a acompanhar ate 2033.",
            ST["body_j"]),
        Spacer(1, 6),
    ]))

    # ── 1. TRIBUTOS SUBSTITUIDOS ─────────────────────────────────────────────
    elements.append(KeepTogether([
        Spacer(1, 4),
        Paragraph("Tributos Substituidos e Novos Tributos", ST["h3"]),
        Spacer(1, 3),
    ]))
    hdr = [
        Paragraph("Tributo atual", ST["cell_header_l"]),
        Paragraph("Tipo", ST["cell_header"]),
        Paragraph("Alíquota ref.", ST["cell_header"]),
        Paragraph("Substituto", ST["cell_header"]),
        Paragraph("Alíquota ef. (2033)", ST["cell_header"]),
        Paragraph("Extinção", ST["cell_header"]),
    ]
    sub_rows = [hdr, [
        Paragraph("<b>PIS</b>", ST["cell_bold"]),
        Paragraph("Federal", ST["cell_l"]),
        Paragraph(f"{pis_r*100:.2f}%", ST["cell_r"]),
        Paragraph("<b>CBS</b>", ST["cell_bold"]),
        Paragraph(f"{cbs_ef_pct:.2f}%*", ST["cell_green_r"]),
        Paragraph("31/12/2026", ST["cell_r"]),
    ], [
        Paragraph("<b>COFINS</b>", ST["cell_bold"]),
        Paragraph("Federal", ST["cell_l"]),
        Paragraph(f"{cof_r*100:.1f}%", ST["cell_r"]),
        Paragraph("<b>CBS</b> (compartilhada)", ST["cell_l"]),
        Paragraph("(inclusa acima)", ST["cell_r"]),
        Paragraph("31/12/2026", ST["cell_r"]),
    ], [
        Paragraph(f"<b>{tipo_trib}</b>", ST["cell_bold"]),
        Paragraph("Est./Municipal" if tipo == "servico" else "Estadual", ST["cell_l"]),
        Paragraph(f"{trib_r*100:.1f}%", ST["cell_r"]),
        Paragraph("<b>IBS</b>", ST["cell_bold"]),
        Paragraph(f"{ibs_ef_pct:.2f}%*", ST["cell_green_r"]),
        Paragraph("31/12/2032", ST["cell_r"]),
    ]]
    t_sub = Table(sub_rows, colWidths=[2.8*cm, 2.5*cm, 2.4*cm, 3.6*cm, 3.2*cm, 2.4*cm])
    t_sub.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR",     (0, 0), (-1, 0), WHITE),
        ("ROWBACKGROUNDS",(0, 1), (-1, -1), [WHITE, INK_50, WHITE]),
        ("LINEBELOW",     (0, 0), (-1, -1), 0.3, INK_100),
        ("BOX",           (0, 0), (-1, -1), 0.3, INK_400),
        ("TOPPADDING",    (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING",   (0, 0), (-1, -1), 6),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
    ]))
    elements.append(t_sub)
    if red_pct > 0:
        elements.append(Spacer(1, 3))
        elements.append(Paragraph(
            f"(*) Redução de <b>{red_pct}%</b> nas alíquotas de CBS e IBS para o setor "
            f"<b>{setor_nome}</b>, conforme a LC 214/2025 (Título IV, regimes diferenciados). "
            f"CBS: {pct_br(CBS33 * 100, 1)} reduzida para {cbs_ef_pct}%; "
            f"IBS: {pct_br(IBS33 * 100, 1)} reduzida para {ibs_ef_pct}%.",
            ST["small_j"]))

    # ── 2. CBS ──────────────────────────────────────────────────────────────
    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph("CBS, Contribuicao sobre Bens e Servicos (Federal)", ST["h3"]),
        Spacer(1, 3),
        Paragraph(
            f"A CBS e o novo tributo federal que substitui o PIS e a COFINS a partir de 2027. "
            f"Sua principal diferenca estrutural e a <b>não cumulatividade plena</b>: toda compra, "
            f"contratacao de servico ou aquisição de ativo ligada a atividade gera credito de CBS, "
            f"que reduz o imposto a pagar no período, eliminando o efeito cascata do sistema atual."
            + (f" Para o setor <b>{setor_nome}</b>, a alíquota de referencia de {pct_br(CBS33 * 100, 1)} e reduzida "
               f"em {red_pct}%, resultando em alíquota efetiva de <b>{cbs_ef_pct}%</b>."
               if red_pct > 0 else
               f" A alíquota de referencia da CBS para este setor e <b>{cbs_ef_pct}%</b>.")
            + f" O recolhimento ocorre via <b>Split Payment</b>: a CBS e retida automaticamente "
              f"pelo sistema bancario no momento do recebimento, antes de o valor liquido "
              f"chegar a conta da empresa.",
            ST["body_j"]),
    ]))

    # ── 3. IBS ──────────────────────────────────────────────────────────────
    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph(f"IBS, Imposto sobre Bens e Servicos (substitui {tipo_trib})", ST["h3"]),
        Spacer(1, 3),
        Paragraph(
            f"O IBS substitui o {tipo_trib} e passa a ser gerido pelo Comite Gestor do IBS (CG-IBS), "
            f"com alíquota de referencia de {pct_br(IBS33 * 100, 1)} compartilhada entre estados e municípios. "
            + (f"Com a redução setorial de {red_pct}%, a alíquota efetiva para <b>{setor_nome}</b> e "
               f"<b>{ibs_ef_pct}%</b>."
               if red_pct > 0 else
               f"A alíquota efetiva para este setor e <b>{ibs_ef_pct}%</b>.")
            + f" A transição e gradual entre 2029 e 2032: o {tipo_trib} e reduzido em 10 pontos "
              f"percentuais ao ano enquanto o IBS cresce proporcionalmente. "
              f"Em 2033, o {tipo_trib} e extinto definitivamente. "
              f"O IBS segue a mesma logica não cumulativa da CBS, com credito sobre aquisições e servicos.",
            ST["body_j"]),
    ]))

    # ── 4. NAO CUMULATIVIDADE ────────────────────────────────────────────────
    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph("Nao Cumulatividade e Creditos de CBS/IBS", ST["h3"]),
        Spacer(1, 3),
    ]))
    if inp.regime_atual == "lucro_presumido":
        nao_cum_txt = (
            f"No <b>Lucro Presumido</b> atual, PIS (0,65%) e COFINS (3%) sao <b>cumulativos</b>: "
            f"não ha credito sobre compras ou despesas. A partir de 2027, a CBS sera "
            f"estruturalmente não cumulativa mesmo para empresas do LP. "
            f"Compras, servicos contratados, aluguel e equipamentos utilizados na atividade "
            f"poderao gerar credito de CBS/IBS, reduzindo o imposto a pagar. "
            f"O percentual de credito de entrada informado neste estudo e "
            f"<b>{int(inp.credito_entrada*100)}%</b>. "
            f"Empresas com alto volume de entradas tributaveis tendem a se beneficiar "
            f"dessa transição do regime cumulativo para o não cumulativo."
        )
    elif inp.regime_atual == "lucro_real":
        nao_cum_txt = (
            f"No <b>Lucro Real</b>, PIS (1,65%) e COFINS (7,6%) ja sao não cumulativos. "
            f"A CBS segue a mesma logica: credito sobre aquisições de insumos, servicos e ativos. "
            f"O IBS funciona de forma identica ao substituir o {tipo_trib}. "
            f"O impacto liquido depende do saldo entre debitos (CBS/IBS sobre vendas) e creditos "
            f"(CBS/IBS sobre compras e servicos). O credito de entrada informado e "
            f"<b>{int(inp.credito_entrada*100)}%</b>: quanto maior esse percentual, "
            f"menor a carga liquida de CBS/IBS a recolher."
        )
    elif inp.regime_atual == "simples_nacional":
        nao_cum_txt = (
            f"No <b>Simples Nacional</b>, PIS e COFINS ja estao incorporados ao DAS. "
            f"As regras de CBS/IBS para o Simples ainda serao definidas pelo CG-IBS. "
            f"A tendencia e incorporacao ao DAS, mas existe a opcao do <b>Simples Hibrido</b>: "
            f"destaque opcional de CBS/IBS na NF para gerar credito ao comprador PJ, "
            f"ao custo de alíquota maior sobre essas operações. "
            f"Empresas com clientes predominantemente B2B devem avaliar essa opcao. "
            f"Em 2026, optantes do Simples estao dispensados do CBS/IBS-teste (Art. 348, III, c, LC 214/2025)."
        )
    elif inp.regime_atual == "mei":
        nao_cum_txt = (
            f"Para o <b>MEI</b>, as regras de CBS/IBS ainda serao regulamentadas pelo CG-IBS. "
            f"O DAS-MEI provavelmente incorporara CBS/IBS de forma simplificada. "
            f"Atentar ao limite de faturamento de R$ 81.000/ano: se superado, a migracao "
            f"para Simples Nacional e obrigatoria."
        )
    else:
        nao_cum_txt = (
            "O novo sistema e integralmente não cumulativo: cada etapa da cadeia recolhe "
            "CBS/IBS apenas sobre o valor que efetivamente agregou, abatendo os creditos "
            "das etapas anteriores e eliminando o efeito cascata."
        )
    elements.append(Paragraph(nao_cum_txt, ST["body_j"]))

    # ── 5. SPLIT PAYMENT ─────────────────────────────────────────────────────
    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph("Split Payment, Impacto no Fluxo de Caixa", ST["h3"]),
        Spacer(1, 3),
        Paragraph(
            f"O <b>Split Payment</b> e o mecanismo pelo qual CBS e IBS sao retidos automaticamente "
            f"pelo sistema bancario ou pela plataforma de pagamento no momento da transacao, "
            f"antes de o valor liquido ser creditado na conta da empresa. "
            f"Na pratica, a empresa recebe o valor <b>ja liquido</b> de CBS/IBS, sem a "
            f"possibilidade de usar esse recurso temporariamente antes do recolhimento, "
            f"como ocorre hoje com PIS, COFINS e {tipo_trib}. "
            f"Esse mecanismo exige revisao do capital de giro e do fluxo de caixa operacional "
            f"antes de 2027.",
            ST["body_j"]),
        Spacer(1, 4),
    ]))
    sp_rows = [
        [Paragraph("Faturamento mensal estimado", ST["cell_l"]),
         Paragraph(brl(fat_mensal), ST["cell_bold_r"])],
        [Paragraph(f"x Alíquota efetiva CBS ({cbs_ef_pct}%) + IBS ({ibs_ef_pct}%) = {total_ef_pct}%",
                   ST["cell_l"]),
         Paragraph(brl(split_bruto), ST["cell_r"])],
    ]
    if inp.credito_entrada > 0:
        sp_rows.append([
            Paragraph(f"(-) Creditos de entrada estimados ({int(inp.credito_entrada*100)}%)",
                      ST["cell_l"]),
            Paragraph(f"({brl(split_cred)})", ST["cell_r"]),
        ])
    sp_rows.append([
        Paragraph("<b>Retenção via Split Payment em 2033 (sistema pleno)</b>", ST["cell_bold"]),
        Paragraph(f"<b>{brl(split_liq)}/mes</b>", ST["cell_bold_r"]),
    ])
    t_sp = Table(sp_rows, colWidths=[12.5*cm, 4.0*cm])
    t_sp.setStyle(TableStyle([
        ("LINEBELOW",     (0, 0), (-1, -2), 0.3, INK_100),
        ("LINEABOVE",     (0, -1), (-1, -1), 0.5, INK_400),
        ("BACKGROUND",    (0, -1), (-1, -1), INK_50),
        ("TOPPADDING",    (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING",   (0, 0), (-1, -1), 6),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
        ("BOX",           (0, 0), (-1, -1), 0.3, INK_400),
    ]))
    elements.append(t_sp)
    elements.append(Spacer(1, 3))
    elements.append(Paragraph(
        "(*) Projeção para 2033 (sistema pleno) com alíquotas de referencia provisórias. "
        "Em 2027, apenas CBS entra em vigor. O IBS comeca em 2029. "
        "O capital de giro deve ser revisado antes do inicio de 2027. "
        "O cronograma e os limites do Split Payment dependem de regulamentação específica ainda pendente.",
        ST["small_j"]))

    # ── 5-B. CASHBACK TRIBUTARIO (apenas setores cujos produtos/servicos constam da lista LC 214) ──
    # O cashback não e um beneficio do setor empresarial, e uma devolução ao consumidor final
    # inscrito no CadUnico, restrita a bens específicos (gas GLP, energia, agua, telecom).
    # Nao se aplica a servicos de saude, educacao, operadoras, etc.
    _SETORES_CASHBACK = {
        "gas_cozinha", "gas_glp", "energia_eletrica", "agua_saneamento",
        "telecom", "telecomunicacoes", "servicos_basicos", "utilidades",
    }
    setor_id_ref = so.get("id", "")
    if setor_id_ref in _SETORES_CASHBACK or so.get("cashback_relevante", False):
        elements.append(KeepTogether([
            Spacer(1, 6),
            Paragraph("Cashback Tributário, Devolucao de CBS/IBS para Consumidores de Baixa Renda", ST["h3"]),
            Spacer(1, 3),
            Paragraph(
                f"Os produtos/servicos deste setor constam da lista de itens com cashback tributário "
                f"(LC 214/2025, Arts. 164-174). O CBS/IBS pago pelos consumidores inscritos no CadUnico "
                f"sera devolvido pelo governo:",
                ST["body_j"]),
            Spacer(1, 3),
        ]))
        cb_rows = [
            [Paragraph("Item", ST["cell_header_l"]), Paragraph("CBS (a partir de 2027)", ST["cell_header"]), Paragraph("IBS (a partir de 2029)", ST["cell_header"])],
            [Paragraph("Gas de cozinha (GLP 13 kg)", ST["cell_l"]),  Paragraph("100% devolvido", ST["cell_green_r"]), Paragraph("100% devolvido", ST["cell_green_r"])],
            [Paragraph("Energia eletrica / agua / telecom", ST["cell_l"]), Paragraph("100% devolvido", ST["cell_green_r"]), Paragraph("20% devolvido", ST["cell_r"])],
            [Paragraph("Alimentos cesta básica (redução total)", ST["cell_l"]), Paragraph("Alíquota zero, sem devolução", ST["cell_r"]), Paragraph("Alíquota zero, sem devolução", ST["cell_r"])],
            [Paragraph("Demais setores essenciais (redução parcial)", ST["cell_l"]), Paragraph("Proporcional a alíquota ef.", ST["cell_r"]), Paragraph("Proporcional (fase-in 2029)", ST["cell_r"])],
        ]
        t_cb = Table(cb_rows, colWidths=[7.5*cm, 4.5*cm, 4.5*cm])
        t_cb.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, 0), NAVY),
            ("ROWBACKGROUNDS",(0, 1), (-1, -1), [colors.white, INK_50]),
            ("LINEBELOW",     (0, 0), (-1, -2), 0.3, INK_100),
            ("TOPPADDING",    (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING",   (0, 0), (-1, -1), 6),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
            ("BOX",           (0, 0), (-1, -1), 0.3, INK_400),
        ]))
        elements.append(t_cb)
        elements.append(Spacer(1, 3))
        elements.append(Paragraph(
            "Para o empresario: o cashback não afeta o valor do tributo a recolher, apenas "
            "a devolução ao consumidor final. O impacto e indireto, pode aumentar o poder de compra "
            "do seu publico-alvo e reduzir resistencia ao repasse da carga tributária nos precos.",
            ST["small_j"]))

    # ── 5-C. IPI ZERADO 2027 (industria_geral) ──────────────────────────────
    if setor_id_ref == "industria_geral":
        elements.append(KeepTogether([
            Spacer(1, 6),
            Paragraph("IPI com Alíquota Zero a partir de 2027", ST["h3"]),
            Spacer(1, 3),
            Paragraph(
                "O IPI (Imposto sobre Produtos Industrializados) tera alíquota zero para a maioria dos "
                "produtos a partir de 02/02/2027 (LC 214/2025, Art. 410). "
                "Isso reduz o custo dos insumos industriais e pode melhorar a competitividade do setor.",
                ST["body_j"]),
            Spacer(1, 3),
            Paragraph(
                "<b>Excecoes, produtos que mantem alíquota de IPI:</b> produtos com vantagem competitiva "
                "da Zona Franca de Manaus (ZFM) acima do limiar de 6,5%, como motocicletas, televisores "
                "e aparelhos de ar-condicionado fabricados na ZFM; e bens de Tecnologia da Informacao e "
                "Comunicacao (TIC) com PPB obrigatorio. Para esses produtos o IPI continua como incentivo "
                "regional (Art. 150, par. 6-A, CF/88).",
                ST["body_j"]),
            Spacer(1, 3),
        ]))

    # ── 6. OBRIGACOES ACESSORIAS ─────────────────────────────────────────────
    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph("Novas Obrigacoes Acessorias e Adaptacoes Operacionais", ST["h3"]),
        Spacer(1, 3),
    ]))
    obrig = [
        ("<b>Nota Fiscal com CBS e IBS discriminados:</b> a partir de 2027, toda NF devera "
         "destacar separadamente os valores de CBS e IBS, requisito legal para que compradores "
         "aproveitem como credito tributário. Erros na discriminacao impedem o credito do comprador "
         "e podem gerar conflito comercial."),
        ("<b>EFD CBS/IBS (nova escrituracao digital):</b> substituira o SPED PIS/COFINS "
         "e parte do SPED ICMS. Periodicidade e layout ainda em regulamentação pelo CG-IBS "
         "e pela Receita Federal. Monitorar publicacoes oficiais."),
        ("<b>Atualizacao de ERP e sistemas de faturamento:</b> os sistemas precisarao "
         "calcular CBS/IBS por operação, controlar creditos de entrada, gerar os campos nas NFs "
         "e conciliar o Split Payment bancario com o saldo a recolher."),
        ("<b>Revisao de contratos de longo prazo:</b> contratos vigentes podem ter clausulas "
         "tributarias incompativeis com o novo sistema, preco fixo, reajuste por indice "
         "tributário ou isencoes de {0} que deixarao de existir. Revisao preventiva e essencial.".format(tipo_trib)),
        ("<b>Revisao de precificação:</b> com a não cumulatividade plena, o preco de venda "
         "pode ser ajustado para refletir o credito de CBS/IBS sobre insumos. "
         "Empresas antes no cumulativo (LP) tendem a ter maior margem de ajuste positivo."),
    ]
    if inp.perfil_clientes in ("pj", "misto"):
        obrig.append(
            f"<b>Comunicacao com clientes PJ (B2B):</b> compradores no Lucro Real ou Presumido "
            f"utilizarao o CBS/IBS discriminado na NF como credito tributário. "
            f"A correta emissao e requisito legal e um diferencial competitivo importante.")
    for txt in obrig:
        elements.append(Paragraph(f"• {txt}", ST["body_j"]))
        elements.append(Spacer(1, 2))

    # ── 7. IMPACTO POR REGIME ────────────────────────────────────────────────
    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph(f"Impacto Específico para o {regime_nome}", ST["h3"]),
        Spacer(1, 3),
    ]))
    if inp.regime_atual == "lucro_presumido":
        presunção = so.get("presuncao_irpj", 0.08 if so.get("tipo") == "produto" else 0.32)
        regime_txt = (
            f"No <b>Lucro Presumido</b>, as mudancas mais significativas sao: "
            f"(1) extinção do PIS/COFINS cumulativos (3,65% sem credito) e entrada da CBS "
            f"não cumulativa ({cbs_ef_pct}% ef., com credito sobre entradas); "
            f"(2) substituição progressiva do {tipo_trib} pelo IBS de 2029 a 2032. "
            f"A presunção de lucro de {int(presunção*100)}% para IRPJ/CSLL não e alterada "
            f"pela reforma. O principal impacto financeiro e o Split Payment, que retira o "
            f"CBS/IBS antes de o valor chegar a conta. Revisar o capital de giro antes de 2027."
            + (f" A analise indica que o <b>{melhor_nome_r}</b> pode ser o regime mais vantajoso "
               f"apos a reforma: consultar o contador para validacao."
               if melhor_key and inp.regime_atual != melhor_key else "")
        )
    elif inp.regime_atual == "lucro_real":
        regime_txt = (
            f"No <b>Lucro Real</b>, a logica ja familiar do PIS/COFINS não cumulativos "
            f"(1,65%+7,6%) se transfere para CBS/IBS. A adaptação operacional e menor. "
            f"O impacto principal e o Split Payment, que elimina o prazo de recolhimento "
            f"e exige revisao do capital de giro. O IRPJ e a CSLL continuam calculados "
            f"sobre o lucro apurado sem alteracoes estruturais pela reforma."
            + (f" A analise indica que o <b>{melhor_nome_r}</b> pode ser mais vantajoso "
               f"apos a reforma: consultar o contador."
               if melhor_key and inp.regime_atual != melhor_key else "")
        )
    elif inp.regime_atual == "simples_nacional":
        regime_txt = (
            f"Para o <b>Simples Nacional</b>, as regras de CBS/IBS ainda serao definidas "
            f"pelo CG-IBS. A expectativa e incorporacao ao DAS de forma simplificada. "
            f"Dois pontos criticos: (1) o <b>Simples Hibrido</b> permite destacar CBS/IBS "
            f"na NF para clientes B2B, ao custo de alíquota maior; "
            f"(2) a reforma pode tornar o Simples menos vantajoso para empresas com "
            f"faturamento proximo ao limite de R$ 4,8M. Avaliar migracao antecipada. "
            f"Em 2026, optantes estao dispensados do CBS/IBS-teste."
        )
    elif inp.regime_atual == "mei":
        regime_txt = (
            f"Para o <b>MEI</b>, as regras serao regulamentadas pelo CG-IBS de forma simplificada. "
            f"Atentar ao limite de R$ 81.000/ano: se superado, a migracao para Simples Nacional "
            f"e obrigatoria e deve ser planejada antes de 2029."
        )
    else:
        regime_txt = (
            f"A Reforma substitui PIS e COFINS pela CBS (2027) e {tipo_trib} pelo IBS "
            f"(transição 2029-2033). O recolhimento passa a ser via Split Payment. "
            f"IRPJ e CSLL permanecem sem alteracoes estruturais."
        )
    elements.append(Paragraph(regime_txt, ST["body_j"]))

    # ── 8. PONTOS DE ATENCAO ─────────────────────────────────────────────────
    elements.append(KeepTogether([
        Spacer(1, 8),
        Paragraph("Principais Pontos de Atenção", ST["h3"]),
        Spacer(1, 3),
    ]))
    atenção = [
        f"<b>2026, Período de testes (agir agora):</b> adequar os sistemas para destacar "
        f"CBS (0,9%) e IBS (0,1%) nas notas fiscais. Sem carga adicional real, mas a "
        f"adequação tecnica e obrigatoria. Oportunidade para capacitar a equipe e ajustar o ERP.",

        f"<b>2027, CBS plena (marco crítico):</b> PIS e COFINS extintos em 31/12/2026. "
        f"CBS a {cbs_ef_pct}% ef. retida via Split Payment. "
        f"Revisar contratos, precificação e capital de giro antes dessa data.",

        f"<b>2029-2032, Período hibrido:</b> CBS e {tipo_trib} coexistem durante a transição. "
        f"O {tipo_trib} e reduzido 10% ao ano enquanto o IBS avanca. "
        f"Dois sistemas rodando simultaneamente exigem controles paralelos e apuracao cuidadosa.",

        f"<b>2033, Sistema pleno (data final):</b> {tipo_trib} extinto. "
        f"CBS ({cbs_ef_pct}%) + IBS ({ibs_ef_pct}%) = {total_ef_pct}% ef. "
        f"Split Payment definitivo, creditamento pleno e operacional.",
    ]
    if red_pct > 0:
        atenção.insert(1,
            f"<b>CNAE, condicao para o beneficio fiscal:</b> a redução de {red_pct}% nas "
            f"alíquotas de CBS/IBS e condicionada ao CNAE correto cadastrado na Receita Federal "
            f"e na Prefeitura. Auditar e atualizar o CNAE e indispensavel para garantir o "
            f"beneficio desde o inicio da CBS em 2027 (LC 214/2025, Título IV).")
    if inp.perfil_clientes in ("pj", "misto"):
        atenção.append(
            "<b>Clientes B2B, credito de CBS/IBS:</b> compradores no Lucro Real ou Presumido "
            "utilizarao o CBS/IBS discriminado na NF como credito tributário. "
            "A correta emissao e requisito legal e diferencial competitivo. "
            "NFs incorretas podem gerar conflito comercial ou perda de clientes.")
    if melhor_key and inp.regime_atual and melhor_key != inp.regime_atual:
        atenção.append(
            f"<b>Avaliar mudanca de regime:</b> a analise indica que o "
            f"<b>{melhor_nome_r}</b> pode ser mais vantajoso apos a reforma. "
            f"A comunicação a Receita Federal deve ser feita no prazo correto: "
            f"consultar o contador antes de qualquer decisao.")
    for txt in atenção:
        elements.append(Paragraph(f"• {txt}", ST["body_j"]))
        elements.append(Spacer(1, 2))

    # Caixa de destaque final
    elements.append(Spacer(1, 6))
    if total_ef_pct < 15:
        msg = (
            f"O setor <b>{setor_nome}</b> conta com uma das menores alíquotas efetivas do "
            f"novo sistema: CBS {cbs_ef_pct}% + IBS {ibs_ef_pct}% = <b>{total_ef_pct}%</b>, "
            f"graças a redução de {red_pct}% garantida pela LC 214/2025. "
            f"O principal desafio e operacional (Split Payment, novos sistemas, CNAE correto), "
            f"não necessariamente tributário."
        )
    else:
        msg = (
            f"Com CBS {cbs_ef_pct}% + IBS {ibs_ef_pct}% = <b>{total_ef_pct}%</b> ef. em 2033, "
            f"o planejamento tributário antecipado e fundamental. "
            f"O aproveitamento máximo dos creditos de entrada e a adequação tempestiva do "
            f"fluxo de caixa ao Split Payment sao os dois maiores alavancadores de resultado."
        )
    elements.append(_insight_box(ST, msg, BRAND, colors.HexColor("#EFF6FF")))

    return elements


# ─── Gráficos ─────────────────────────────────────────────────────────────────
# Os gráficos vetoriais ficam em pdf_graficos.py (reportlab.graphics).


def _gerar_leitura_grafico(disponiveis: list, ano_ref: int, melhor_key: str,
                           pct_2033: float | None = None) -> str:
    """Gera frase automática de conclusão do gráfico de linha."""
    melhor = next((r for r in disponiveis if r.regime == melhor_key), None)
    if not melhor:
        return "Consulte os detalhes nas seções a seguir."
    # a variação sai dos valores já arredondados, para a frase fechar com os rótulos do gráfico
    atual = arredonda_pct(melhor.percentual_atual or 0)
    novo  = arredonda_pct(melhor.percentual_novo  or 0)
    delta = round(novo - atual, 1)
    if delta == 0:
        variacao = "sem variação"
    else:
        variacao = f"{'queda' if delta < 0 else 'alta'} de {pct_br(abs(delta), 1).replace('%', '')} p.p."
    if ano_ref >= 2033:
        frase_2033 = ""
    elif pct_2033 is not None:
        frase_2033 = (f"Em 2033, com o sistema pleno (IBS + CBS), a carga chega a "
                      f"{pct_br(pct_2033, 1)}. ")
    else:
        frase_2033 = ("Em 2033, com o sistema pleno (IBS + CBS), a carga atinge o valor "
                      "indicado no gráfico. ")
    return (
        f"No regime {melhor.nome}, a carga passa de {pct_br(atual, 1)} (sistema atual) "
        f"para {pct_br(novo, 1)} em {ano_ref} ({variacao}). "
        f"{frase_2033}"
        f"Os valores são estimativas sujeitas à regulamentação do CG-IBS."
    )


# ─── PDF builder ─────────────────────────────────────────────────────────────
def _build_pdf(inp: EstudoInput) -> bytes:
    buf = BytesIO()
    ST = _styles()
    W, H = A4
    margin = 2.0 * cm
    today = datetime.date.today().strftime("%d/%m/%Y")
    comp = inp.comparador
    disponiveis = [r for r in comp.comparativo if r.disponivel]
    melhor_key = comp.regime_mais_vantajoso

    # Pre-load setor/cron/icms se setor_id informado
    setor_obj: dict | None = None
    cron_obj: dict | None = None
    icms_uf: float = 0.18
    if inp.setor_id:
        try:
            setor_obj = get_setor(inp.setor_id, None, inp.cenario_reducao or None)
            cron_obj = get_cronograma(comp.ano)
            icms_uf = get_icms_uf(comp.uf)
        except Exception:
            setor_obj = None

    # Recalcular valores de cada regime diretamente no backend para garantir
    # consistência entre capa, gráficos e memória de cálculo.
    # Os valores vindos do frontend (comp.comparativo) podem estar desatualizados
    # se o usuário alterou parâmetros após abrir o modal do PDF.
    if setor_obj is not None and cron_obj is not None and comp.valor_base > 0:
        fat_arg_base = inp.faturamento_anual
        for r in comp.comparativo:
            if not r.disponivel:
                continue
            try:
                fat_arg = fat_arg_base if r.regime in ("mei", "simples_nacional") else None
                res_a = calcular_sistema_atual(
                    comp.valor_base, r.regime, setor_obj, comp.uf,
                    fat_arg, inp.folha_pagamento_mensal, _cred_regime(r.regime, inp.credito_entrada),
                    _icms_uf=icms_uf,
                )
                res_n = calcular_sistema_novo(
                    comp.valor_base, r.regime, setor_obj, comp.uf, comp.ano,
                    _cred_regime(r.regime, inp.credito_entrada), inp.faturamento_anual, inp.folha_pagamento_mensal,
                    _icms_uf=icms_uf,
                )
                irpj = _irpj_csll_por_operacao(
                    r.regime, setor_obj, comp.valor_base,
                    inp.faturamento_anual, inp.despesas_mensais, comp.ano,
                )
                r.total_atual = round(res_a.total + irpj, 2)
                r.total_novo  = round(res_n.total + irpj, 2)
                r.irpj_csll_estimado = round(irpj, 2)
                if comp.valor_base > 0:
                    r.percentual_atual = round(r.total_atual / comp.valor_base * 100, 2)
                    r.percentual_novo  = round(r.total_novo  / comp.valor_base * 100, 2)
                r.diferenca = round(r.total_novo - r.total_atual, 2)
                if r.total_atual and r.total_atual != 0:
                    r.diferenca_percentual = round(r.diferenca / r.total_atual * 100, 2)
                if fat_arg_base and comp.valor_base > 0:
                    scaling = fat_arg_base / comp.valor_base
                    r.economia_anual_estimada = round(
                        -r.diferenca * scaling, 2
                    )
            except Exception:
                pass
        # Atualizar melhor_key com base nos valores recalculados
        _disp_recalc = [r for r in comp.comparativo if r.disponivel and r.total_novo is not None]
        if _disp_recalc:
            melhor_key = min(_disp_recalc, key=lambda x: x.total_novo or float("inf")).regime
            comp.regime_mais_vantajoso = melhor_key

    disponiveis = [r for r in comp.comparativo if r.disponivel]

    def on_page(canvas, doc):
        canvas.saveState()
        # Header, apenas nas páginas internas (não na capa)
        if doc.page > 1:
            canvas.setFont("Helvetica", 8)
            canvas.setFillColor(INK_600)
            canvas.drawString(
                margin, H - margin + 8,
                f"Estudo tribut\xe1rio \xb7 {inp.razao_social}",
            )
            canvas.setFont("Helvetica-Bold", 9)
            canvas.setFillColor(NAVY)
            canvas.drawRightString(W - margin, H - margin + 8, "conflex")
            canvas.setStrokeColor(INK_400)
            canvas.setLineWidth(0.5)
            canvas.line(margin, H - margin + 3, W - margin, H - margin + 3)

        # Footer
        canvas.setStrokeColor(INK_400)
        canvas.setLineWidth(0.3)
        canvas.line(margin, margin - 4, W - margin, margin - 4)
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(INK_600)
        canvas.drawCentredString(
            W / 2, margin - 13,
            "Rua XV de Novembro, 1155, 10\xba andar \xb7 Centro \xb7 Curitiba/PR \xb7 (41) 3277-1313 \xb7 conflex.com.br",
        )
        canvas.setFont("Helvetica-Bold", 8)
        canvas.setFillColor(NAVY)
        canvas.drawRightString(W - margin, margin - 13, str(doc.page))

        canvas.restoreState()

    doc = _EstudoDoc(
        buf, pagesize=A4,
        leftMargin=margin, rightMargin=margin,
        topMargin=margin + 14, bottomMargin=margin + 14,
    )
    story = []

    # ── CAPA ────────────────────────────────────────────────────────────────
    _logo_path = os.path.normpath(os.path.join(os.path.dirname(__file__), '..', 'assets', 'conflex-logo.png'))
    _logo_cell: list = []
    if os.path.exists(_logo_path):
        _logo = Image(_logo_path, width=5.2*cm, height=5.2*cm/4.15)
        _logo.hAlign = "RIGHT"
        _logo_cell = [_logo]

    _capa_hdr = Table(
        [[
            [Paragraph("Estudo Tributário", ST["title_inv"]),
             Paragraph("Análise Comparativa de Regimes, Sistema Atual e Reforma Tributária (LC 214/2025)", ST["subtitle_inv"])],
            _logo_cell or [Paragraph("", ST["body"])],
        ]],
        colWidths=[W - 2 * margin - 5.6 * cm, 5.6 * cm],
    )
    _capa_hdr.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), NAVY),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING",   (0, 0), (0, 0),   18),
        ("RIGHTPADDING",  (0, 0), (0, 0),   8),
        ("TOPPADDING",    (0, 0), (-1, -1), 18),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 18),
        ("LEFTPADDING",   (1, 0), (1, 0),   8),
        ("RIGHTPADDING",  (1, 0), (1, 0),   16),
        ("ALIGN",         (1, 0), (1, 0),   "RIGHT"),
    ]))
    story.append(_capa_hdr)
    story.append(Spacer(1, 8))

    info_rows = [[Paragraph("<b>Empresa</b>", ST["cell_bold"]), Paragraph(inp.razao_social, ST["cell_l"])]]
    if inp.cnpj:
        info_rows.append([Paragraph("<b>CNPJ</b>", ST["cell_bold"]), Paragraph(inp.cnpj, ST["cell_l"])])
    info_rows += [
        [Paragraph("<b>Setor</b>",             ST["cell_bold"]), Paragraph(comp.setor, ST["cell_l"])],
        [Paragraph("<b>Estado (UF)</b>",        ST["cell_bold"]), Paragraph(comp.uf, ST["cell_l"])],
        [Paragraph("<b>Ano de referência</b>",  ST["cell_bold"]), Paragraph(str(comp.ano), ST["cell_l"])],
        [Paragraph("<b>Faturamento anual</b>",  ST["cell_bold"]), Paragraph(brl(inp.faturamento_anual), ST["cell_l"])],
        [Paragraph("<b>Operação base</b>",      ST["cell_bold"]), Paragraph(brl(comp.valor_base), ST["cell_l"])],
        [Paragraph("<b>Crédito de entrada</b>", ST["cell_bold"]), Paragraph(pct(inp.credito_entrada * 100, 0), ST["cell_l"])],
        [Paragraph("<b>Data de emissão</b>",    ST["cell_bold"]), Paragraph(today, ST["cell_l"])],
    ]
    if inp.despesas_mensais:
        info_rows.append([Paragraph("<b>Despesas mensais (est.)</b>", ST["cell_bold"]),
                          Paragraph(brl(inp.despesas_mensais), ST["cell_l"])])
    if inp.regime_atual:
        info_rows.append([Paragraph("<b>Regime atual</b>", ST["cell_bold"]),
                          Paragraph(_REGIME_LABEL.get(inp.regime_atual, inp.regime_atual), ST["cell_l"])])
    if inp.resultado_financeiro:
        info_rows.append([Paragraph("<b>Resultado atual</b>", ST["cell_bold"]),
                          Paragraph(_RESULTADO_LABEL.get(inp.resultado_financeiro, inp.resultado_financeiro), ST["cell_l"])])
    if inp.perfil_clientes:
        info_rows.append([Paragraph("<b>Perfil dos clientes</b>", ST["cell_bold"]),
                          Paragraph(_PERFIL_LABEL.get(inp.perfil_clientes, inp.perfil_clientes), ST["cell_l"])])
    if inp.objetivo_estudo:
        obj_labels = ", ".join(_OBJETIVO_LABEL.get(o, o) for o in inp.objetivo_estudo)
        info_rows.append([Paragraph("<b>Objetivo do estudo</b>", ST["cell_bold"]),
                          Paragraph(obj_labels, ST["cell_l"])])

    info_t = Table(info_rows, colWidths=[5.5*cm, None])
    info_t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("LINEBELOW", (0, 0), (-1, -2), 0.3, INK_100),
    ]))
    story.append(info_t)
    story.append(Spacer(1, 6))

    # ── Faixa de métricas-chave ──────────────────────────────────────────────
    _melhor_capa = next((r for r in disponiveis if r.regime == melhor_key), None)
    _pior_capa   = max(disponiveis, key=lambda x: x.total_novo or 0) if disponiveis else None
    if _melhor_capa and _pior_capa and comp.valor_base > 0:
        _eco_capa = (
            ((_pior_capa.total_novo or 0) - (_melhor_capa.total_novo or 0))
            / comp.valor_base * inp.faturamento_anual
        )
        _col_w = (W - 2 * margin) / 3
        _mc_data = [[
            Paragraph(brl(inp.faturamento_anual), ST["metric"]),
            Paragraph(_melhor_capa.nome, ST["metric"]),
            Paragraph(brl(_eco_capa) if _eco_capa > 0 else "-", ST["metric"]),
        ], [
            Paragraph("Faturamento anual", ST["metric_lbl"]),
            Paragraph(f"Regime mais vantajoso ({comp.ano})", ST["metric_lbl"]),
            Paragraph(f"Economia est. vs {_pior_capa.nome}", ST["metric_lbl"]),
        ]]
        _mc = Table(_mc_data, colWidths=[_col_w, _col_w, _col_w])
        _mc.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, -1), INK_50),
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING",    (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ("LEFTPADDING",   (0, 0), (-1, -1), 8),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
            ("BOX",           (0, 0), (-1, -1), 0.5, INK_400),
            ("LINEAFTER",     (0, 0), (1, -1),  0.3, INK_400),
            ("LINEABOVE",     (0, 0), (0, 0),   3, BRAND),
            ("LINEABOVE",     (1, 0), (1, 0),   3, EMERALD),
            ("LINEABOVE",     (2, 0), (2, 0),   3, EMERALD),
        ]))
        story.append(_mc)

    # ── SUMÁRIO ──────────────────────────────────────────────────────────────
    toc = TableOfContents()
    toc.levelStyles = [ST["toc0"], ST["toc1"]]
    toc.dotsMinLevel = 0
    # linhas mais juntas: com os gráficos novos o sumário ganhou entradas e passava para a página 3
    toc.tableStyle = TableStyle([
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 0),
        ("LEFTPADDING",   (0, 0), (-1, -1), 0),
        ("TOPPADDING",    (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ])
    story.append(PageBreak())
    story.append(Paragraph("Sumário", ST["toc_title"]))
    story.append(HRFlowable(width="100%", thickness=1, color=BRAND, spaceAfter=8))
    story.append(toc)
    story.append(PageBreak())

    # ── VISÃO GERAL VISUAL ───────────────────────────────────────────────────
    if setor_obj is not None and len(disponiveis) >= 2 and comp.valor_base > 0:
        # Os gráficos são montados antes dos títulos: se um falhar (o _seguro devolve None), o
        # PDF sai sem o título e sem a leitura dele, em vez de um título solto sem gráfico.
        _g1 = _seguro(grafico_comparativo, disponiveis, comp.ano, melhor_key,
                      inp.regime_atual, comp, inp, setor_obj, icms_uf)
        _g2 = _seguro(grafico_evolucao, disponiveis, comp.ano, melhor_key,
                      comp, inp, setor_obj, icms_uf)
        sec = 1
        if _g1 is not None:
            story.append(Paragraph(f"{sec}. Comparativo entre regimes", ST["h1"]))
            story.append(Paragraph(
                "Carga tributária total como % do faturamento · valores ilustrativos",
                ST["small"]))
            story.append(Spacer(1, 6))
            story.append(_g1)
            story.append(Spacer(1, 16))
            sec += 1
        if _g2 is not None:
            story.append(Paragraph(f"{sec}. Evolução da carga ano a ano", ST["h1"]))
            story.append(Paragraph(
                f"Carga total como % do faturamento, 2026 a 2033 · valores ilustrativos",
                ST["small"]))
            story.append(Spacer(1, 6))
            story.append(_g2)
            story.append(Spacer(1, 4))
            story.append(Paragraph(
                "Faixa azul-clara: ano de referência do estudo.", ST["small"]))
            story.append(Spacer(1, 10))
            sec += 1

        # Box "Leitura do gráfico": só com os dois gráficos, porque a frase compara hoje,
        # o ano do estudo e 2033
        if _g1 is not None and _g2 is not None:
            _melhor_obj = next((r for r in disponiveis if r.regime == melhor_key), None)
            _p33 = (_seguro(carga_no_ano, _melhor_obj, 2033, comp, inp, setor_obj, icms_uf)
                    if _melhor_obj is not None else None)
            story.append(_caixa_leitura(
                ST, _gerar_leitura_grafico(disponiveis, comp.ano, melhor_key, _p33)))
        if _g1 is not None or _g2 is not None:
            story.append(PageBreak())

        # ── Segunda página de gráficos: de onde vem a carga ──────────────────
        _pg2: list = []
        _leit2: list[str] = []
        _g3 = _seguro(grafico_composicao_regimes, disponiveis, comp.ano, melhor_key,
                      inp.regime_atual, comp, inp, setor_obj, icms_uf)
        if _g3 is not None:
            _pg2 += [
                Paragraph(f"{sec}. Composição da carga por tributo", ST["h1"]),
                Paragraph(
                    f"Carga total como % do faturamento, dividida por tributo · "
                    f"sistema atual e novo sistema em {comp.ano}",
                    ST["small"]),
                Spacer(1, 6), _g3[0], Spacer(1, 16),
            ]
            _leit2.append(_g3[1])
            sec += 1
        _r_melhor = next((r for r in disponiveis if r.regime == melhor_key), disponiveis[0])
        _g4 = _seguro(grafico_composicao_anual, _r_melhor, comp.ano, comp, inp, setor_obj, icms_uf)
        if _g4 is not None:
            _pg2 += [
                Paragraph(f"{sec}. Evolução da composição da carga ({_r_melhor.nome})", ST["h1"]),
                Paragraph(
                    "Carga total como % do faturamento, 2026 a 2033 · "
                    "faixa azul-clara: ano de referência do estudo",
                    ST["small"]),
                Spacer(1, 6), _g4[0], Spacer(1, 10),
            ]
            _leit2.append(_g4[1])
            sec += 1
        if _pg2:
            story.extend(_pg2)
            story.append(_caixa_leitura(ST, "<br/>".join(_leit2)))
            story.append(PageBreak())
    else:
        sec = 1

    story.append(Spacer(1, 8))

    # Intro
    objs = inp.objetivo_estudo
    if "reforma" in objs and "mudanca" in objs:
        regime_atual_nome = _REGIME_LABEL.get(inp.regime_atual, "regime atual") if inp.regime_atual else "regime atual"
        intro = (
            f"Este estudo avalia, para <b>{inp.razao_social}</b>, tanto a viabilidade de mudanca de regime "
            f"(atualmente no <b>{regime_atual_nome}</b>) quanto o impacto da Reforma Tributária (LC 214/2025) "
            f"sobre a carga tributária a partir de {comp.ano}. A análise cobre os quatro regimes disponíveis "
            "no sistema atual e no novo sistema, com memorias de cálculo detalhadas por tributo e por regime."
        )
    elif "reforma" in objs:
        intro = (
            f"Este estudo analisa o impacto da Reforma Tributária (LC 214/2025) sobre a carga tributária de "
            f"<b>{inp.razao_social}</b>, comparando o sistema atual com o novo sistema a partir de {comp.ano}, "
            "com memorias de cálculo detalhadas por tributo e por regime."
        )
    elif "mudanca" in objs:
        regime_atual_nome = _REGIME_LABEL.get(inp.regime_atual, "regime atual") if inp.regime_atual else "regime atual"
        intro = (
            f"Este estudo avalia a viabilidade de mudanca de regime tributário para <b>{inp.razao_social}</b>, "
            f"atualmente no <b>{regime_atual_nome}</b>. A análise compara os quatro regimes disponíveis "
            f"(MEI, Simples Nacional, Lucro Presumido e Lucro Real) com memorias de cálculo detalhadas, "
            "para identificar o regime mais adequado no sistema atual e no novo sistema."
        )
    else:
        intro = (
            f"Este estudo compara os regimes de tributação disponíveis no Brasil para <b>{inp.razao_social}</b>, "
            f"com memorias de cálculo detalhadas por tributo e por regime, analisando o sistema atual "
            f"e o novo sistema (Reforma Tributária - LC 214/2025) a partir de {comp.ano}."
        )
    story.append(Paragraph(intro, ST["body_j"]))

    if comp.valores_projetados:
        _cbs_pl, _ibs_pl = aliquotas_plenas()
        story.append(Spacer(1, 4))
        story.append(Paragraph(
            f"<b>Atenção:</b> As alíquotas de referencia do IBS ({pct_br(_ibs_pl * 100, 1)}) e CBS "
            f"({pct_br(_cbs_pl * 100, 1)}) "
            "são provisórias e sujeitas a confirmação por Resolução do Senado Federal "
            "(LC 214/2025, Art. 361)." + _nota_cbs_senado() + " Os valores do novo sistema são estimativas.",
            ST["small"]))

    # ── BASE LEGAL ───────────────────────────────────────────────────────────
    if setor_obj is not None:
        story.extend(_base_legal_section(ST, sec, setor_obj, comp.setor, inp.regime_atual or "", comp.uf, icms_uf))
        sec += 1

    # ── PERFIL FINANCEIRO ────────────────────────────────────────────────────
    if inp.resultado_financeiro or inp.despesas_mensais is not None:
        story.append(Paragraph(f"{sec}. Perfil Financeiro da Empresa", ST["h1"]))
        if inp.resultado_financeiro:
            res_label = _RESULTADO_LABEL.get(inp.resultado_financeiro, "")
            if inp.resultado_financeiro == "lucrativa":
                res_txt = (
                    f"A empresa se encontra em situacao <b>{res_label}</b>. "
                    "No Lucro Real, havera IRPJ e CSLL sobre o lucro apurado. "
                    "O Simples Nacional e o Lucro Presumido calculam o imposto sobre o faturamento, "
                    "independentemente do resultado."
                )
            elif inp.resultado_financeiro == "prejuizo":
                res_txt = (
                    f"A empresa se encontra em situacao de <b>{res_label}</b>. "
                    "No Lucro Real, o prejuizo elimina o IRPJ e a CSLL do período. "
                    "O prejuizo acumulado pode ser compensado em ate 30% do lucro de anos futuros. "
                    "ISS (ou IBS), PIS e COFINS (ou CBS) continuam devidos sobre o faturamento."
                )
            else:
                res_txt = (
                    f"A empresa se encontra em <b>{res_label}</b>. "
                    "No Lucro Real, o IRPJ e a CSLL incidem apenas sobre o lucro positivo, "
                    "em situacao de equilibrio, tendem a ser reduzidos ou zerados."
                )
            story.append(Paragraph(res_txt, ST["body_j"]))
        if inp.despesas_mensais is not None:
            story.append(Paragraph(
                f"<b>Despesas medias mensais informadas (Lucro Real):</b> {brl(inp.despesas_mensais)}, "
                "utilizadas para estimar a base de cálculo do IRPJ/CSLL.",
                ST["body"]))
        sec += 1

    # ── 2. COMPARATIVO, SISTEMA ATUAL ───────────────────────────────────────
    hdr_a = [Paragraph("Regime", ST["cell_header_l"]),
              Paragraph("Carga Total", ST["cell_header"]),
              Paragraph("% s/ Operação", ST["cell_header"]),
              Paragraph("Situação", ST["cell_header"])]
    rows_a = [hdr_a]
    for r in comp.comparativo:
        is_best = r.regime == melhor_key and r.disponivel
        is_current = r.regime == inp.regime_atual
        nome_txt = r.nome + (" (atual)" if is_current else "")
        nome_p = Paragraph(f"<b>{nome_txt}</b>" if is_best or is_current else nome_txt,
                           ST["cell_bold"] if is_best or is_current else ST["cell_l"])
        if r.disponivel:
            rows_a.append([nome_p,
                           Paragraph(brl(r.total_atual or 0), ST["cell_bold_r"] if is_best else ST["cell_r"]),
                           Paragraph(pct(r.percentual_atual or 0), ST["cell_r"]),
                           Paragraph("Disponível", ST["badge_ok"])])
        else:
            rows_a.append([nome_p, Paragraph("--", ST["cell_r"]),
                           Paragraph("--", ST["cell_r"]), Paragraph("Vedado", ST["badge_no"])])
    t_a = Table(rows_a, colWidths=[7.5*cm, 4.0*cm, 4.0*cm, 3.0*cm], repeatRows=1)
    t_a.setStyle(_table_style())
    story.append(Paragraph(f"{sec}. Sistema Atual, Carga por Regime", ST["h1"]))
    story.append(Paragraph(
        f"Carga tributária por operação de {brl(comp.valor_base)}, incluindo IRPJ/CSLL atribuivel.",
        ST["body"]))
    story.append(t_a)
    if disponiveis:
        _melhor_atual = min(disponiveis, key=lambda x: x.total_atual or float("inf"))
        _narra_a = (
            f"Entre os regimes disponíveis, o <b>{_melhor_atual.nome}</b> apresenta a menor carga "
            f"tributária no sistema atual: <b>{brl(_melhor_atual.total_atual or 0)}</b> "
            f"({pct(_melhor_atual.percentual_atual or 0)} sobre a operação de {brl(comp.valor_base)}). "
        )
        _atual_r = next((r for r in disponiveis if r.regime == inp.regime_atual), None)
        if _atual_r and _atual_r.regime != _melhor_atual.regime:
            _dif_a = (_atual_r.total_atual or 0) - (_melhor_atual.total_atual or 0)
            _narra_a += (
                f"O regime atual da empresa ({_atual_r.nome}) apresenta carga de "
                f"{brl(_atual_r.total_atual or 0)} ({pct(_atual_r.percentual_atual or 0)}), "
                f"com diferenca de {brl(_dif_a)} em relacao ao mais vantajoso."
            )
        story.append(Spacer(1, 4))
        story.append(Paragraph(_narra_a, ST["body_j"]))
    sec += 1

    # ── 3. COMPARATIVO, NOVO SISTEMA ────────────────────────────────────────
    sorted_disp = sorted(disponiveis, key=lambda x: x.total_novo or 0)
    ranking = {r.regime: i + 1 for i, r in enumerate(sorted_disp)}

    hdr_n = [Paragraph("Regime", ST["cell_header_l"]),
              Paragraph("Carga Nova", ST["cell_header"]),
              Paragraph("% s/ Operação", ST["cell_header"]),
              Paragraph("Ranking", ST["cell_header"])]
    rows_n = [hdr_n]
    for r in comp.comparativo:
        is_best = r.regime == melhor_key and r.disponivel
        is_current = r.regime == inp.regime_atual
        nome_txt = r.nome + (" (atual)" if is_current else "")
        nome_p = Paragraph(f"<b>{nome_txt}</b>" if is_best or is_current else nome_txt,
                           ST["cell_bold"] if is_best or is_current else ST["cell_l"])
        if r.disponivel:
            rank = ranking.get(r.regime, "--")
            rk_txt = f"#{rank}" + (" (Melhor)" if is_best else "")
            rows_n.append([nome_p,
                           Paragraph(brl(r.total_novo or 0), ST["cell_bold_r"] if is_best else ST["cell_r"]),
                           Paragraph(pct(r.percentual_novo or 0), ST["cell_r"]),
                           Paragraph(rk_txt, ST["cell_bold"] if is_best else ST["cell_l"])])
        else:
            rows_n.append([nome_p, Paragraph("--", ST["cell_r"]),
                           Paragraph("--", ST["cell_r"]), Paragraph("Vedado", ST["badge_no"])])
    t_n = Table(rows_n, colWidths=[7.5*cm, 4.0*cm, 4.0*cm, 3.0*cm], repeatRows=1)
    t_n.setStyle(_table_style())
    story.append(KeepTogether([
        Spacer(1, 8),
        Paragraph(f"{sec}. Novo Sistema ({comp.ano}), Carga por Regime", ST["h1"]),
    ]))
    story.append(t_n)
    if disponiveis and setor_obj is not None:
        _red_setor = setor_obj.get("reducao_aliquota", 1.0)
        _red_pct_n = int(round(_red_setor * 100))
        _melhor_n = next((r for r in disponiveis if r.regime == melhor_key), None)
        _narra_n = ""
        if _red_pct_n > 0:
            try:
                _c33 = get_cronograma(2033)
                _cbs33 = round(_c33.get("cbs_percentual", 0.105) * (1 - _red_setor) * 100, 2)
                _ibs33 = round(_c33.get("ibs_percentual", 0.175) * (1 - _red_setor) * 100, 2)
                _narra_n += (
                    f"O setor <b>{comp.setor}</b> beneficia-se de redução setorial de <b>{_red_pct_n}%</b>, "
                    f"com alíquotas efetivas de CBS {_cbs33}% e IBS {_ibs33}% (em 2033). "
                )
            except Exception:
                pass
        if _melhor_n:
            _narra_n += (
                f"No novo sistema, o <b>{_melhor_n.nome}</b> é o regime mais vantajoso em {comp.ano}, "
                f"com carga de {brl(_melhor_n.total_novo or 0)} ({pct(_melhor_n.percentual_novo or 0)}) "
                f"por operação de {brl(comp.valor_base)}."
            )
        if _narra_n:
            story.append(Spacer(1, 4))
            story.append(Paragraph(_narra_n, ST["body_j"]))
    sec += 1

    # ── 4. VARIACAO ───────────────────────────────────────────────────────────
    hdr_v = [Paragraph("Regime", ST["cell_header_l"]),
              Paragraph("Atual", ST["cell_header"]),
              Paragraph("Novo", ST["cell_header"]),
              Paragraph("Diferenca", ST["cell_header"]),
              Paragraph("Var. %", ST["cell_header"]),
              Paragraph("Econ./Ano est.", ST["cell_header"])]
    rows_v = [hdr_v]
    for r in comp.comparativo:
        is_best = r.regime == melhor_key and r.disponivel
        is_current = r.regime == inp.regime_atual
        nome_txt = r.nome + (" (atual)" if is_current else "")
        nome_p = Paragraph(f"<b>{nome_txt}</b>" if is_best or is_current else nome_txt,
                           ST["cell_bold"] if is_best or is_current else ST["cell_l"])
        if r.disponivel:
            diff = r.diferenca or 0
            prefix = "+" if diff > 0 else ""
            eco = economia_anual(r, comp, inp)    # a mesma conta do gráfico de impacto
            rows_v.append([nome_p,
                           Paragraph(brl(r.total_atual or 0), ST["cell_r"]),
                           Paragraph(brl(r.total_novo or 0), ST["cell_bold_r"] if is_best else ST["cell_r"]),
                           Paragraph(f"{prefix}{brl(diff)}", ST["cell_bold_r"]),
                           Paragraph(f"{prefix}{pct(r.diferenca_percentual or 0, 1)}", ST["cell_r"]),
                           Paragraph(brl(eco), ST["cell_bold_r"])])
        else:
            rows_v.append([nome_p] + [Paragraph("--", ST["cell_r"])] * 5)
    t_v = Table(rows_v, colWidths=[5.0*cm, 3.0*cm, 3.0*cm, 3.0*cm, 2.5*cm, 3.5*cm], repeatRows=1)
    t_v.setStyle(_table_style())
    story.append(KeepTogether([
        Spacer(1, 8),
        Paragraph(f"{sec}. Variação: Sistema Atual x Novo Sistema", ST["h1"]),
    ]))
    story.append(t_v)
    if disponiveis and comp.valor_base > 0:
        _gv = _seguro(grafico_impacto_reforma, disponiveis, inp.regime_atual, comp, inp)
        if _gv is not None:
            story.append(Spacer(1, 8))
            story.append(_bloco_grafico(
                ST, f"Impacto anual da reforma em cada regime ({comp.ano} contra o sistema atual)", _gv,
                f"Estimativa anual sobre o faturamento de {brl(inp.faturamento_anual)}, a mesma "
                "da coluna Econ./Ano est. da tabela."))
    if disponiveis:
        _sorted_var = sorted(disponiveis, key=lambda x: x.diferenca or 0)
        _mv = _sorted_var[0]
        if (_mv.diferenca or 0) < 0:
            _narra_v = (
                f"A reforma tributária é favorável para o <b>{_mv.nome}</b>, "
                f"resultando em redução de carga de {brl(abs(_mv.diferenca or 0))} por operação "
                f"({pct(abs(_mv.diferenca_percentual or 0), 1)})."
            )
        else:
            _narra_v = (
                f"A reforma tributária representa acréscimo de carga tributária para este setor. "
                f"O <b>{_mv.nome}</b> apresenta o menor impacto: acréscimo de "
                f"{brl(_mv.diferenca or 0)} por operação ({pct(_mv.diferenca_percentual or 0, 1)})."
            )
        story.append(Spacer(1, 6))
        _var_positivo = (_mv.diferenca or 0) < 0
        story.append(_insight_box(
            ST, _narra_v,
            EMERALD if _var_positivo else AMBER,
            colors.HexColor("#ECFDF5") if _var_positivo else colors.HexColor("#FFFBEB"),
        ))
    sec += 1

    # ── 5. DESTAQUE DO MELHOR REGIME ─────────────────────────────────────────
    melhor_obj = next((r for r in disponiveis if r.regime == melhor_key), None) if melhor_key else None
    if melhor_obj:
        story.append(Spacer(1, 8))
        story.append(KeepTogether([
            Paragraph(f"{sec}. Regime Mais Vantajoso para o Novo Sistema", ST["h1"]),
            ColorBar(EMERALD, height=3), Spacer(1, 5),
        ]))
        pior = max(disponiveis, key=lambda x: x.total_novo or 0)
        eco_op = (pior.total_novo or 0) - (melhor_obj.total_novo or 0)
        eco_anual = (eco_op / comp.valor_base * inp.faturamento_anual if comp.valor_base > 0 else 0)
        dest_rows = [
            [Paragraph("Regime recomendado", ST["cell_bold"]),
             Paragraph(melhor_obj.nome, ST["cell_bold_r"])],
            [Paragraph("Carga tributária (novo sistema)", ST["cell_bold"]),
             Paragraph(brl(melhor_obj.total_novo or 0), ST["cell_bold_r"])],
            [Paragraph("% sobre operação", ST["cell_bold"]),
             Paragraph(pct(melhor_obj.percentual_novo or 0), ST["cell_r"])],
        ]
        if eco_anual > 0:
            dest_rows.append([Paragraph(f"Economia anual estimada vs {pior.nome}", ST["cell_bold"]),
                              Paragraph(brl(eco_anual), ST["cell_bold_r"])])
        if inp.regime_atual and inp.regime_atual != melhor_key:
            atual_obj = next((r for r in disponiveis if r.regime == inp.regime_atual), None)
            if atual_obj:
                dif = (atual_obj.total_novo or 0) - (melhor_obj.total_novo or 0)
                eco_vs = dif / comp.valor_base * inp.faturamento_anual if comp.valor_base > 0 else 0
                if eco_vs > 0:
                    dest_rows.append([Paragraph(f"Economia vs regime atual ({atual_obj.nome})", ST["cell_bold"]),
                                      Paragraph(brl(eco_vs), ST["cell_bold_r"])])
        if (melhor_obj.irpj_csll_estimado or 0) > 0:
            dest_rows.append([Paragraph("IRPJ/CSLL incluído", ST["cell_bold"]),
                              Paragraph(brl(melhor_obj.irpj_csll_estimado or 0), ST["cell_r"])])
        dest_t = Table(dest_rows, colWidths=[9.5*cm, None])
        dest_t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, INK_50]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("LINEBELOW", (0, 0), (-1, -2), 0.3, INK_100),
            ("BOX", (0, 0), (-1, -1), 0.5, INK_400),
            ("LINEBEFORE", (0, 0), (0, -1), 3, NAVY),
        ]))
        story.append(dest_t)
        _gm = _seguro(grafico_economia_migracao, disponiveis, inp.regime_atual, comp, inp)
        if _gm is not None:
            story.append(Spacer(1, 8))
            story.append(_bloco_grafico(
                ST,
                f"Economia anual ao mudar de regime, em relação ao {_gm[1]}",
                _gm[0],
                f"Novo sistema em {comp.ano}, sobre o faturamento de {brl(inp.faturamento_anual)}. "
                + ("A referência é o regime atual da empresa." if _gm[2]
                   else "A referência é o regime de maior carga entre os comparados.")))
        if eco_anual > 0:
            _atual_obj_dest = next((r for r in disponiveis if r.regime == inp.regime_atual), None)
            if _atual_obj_dest and inp.regime_atual != melhor_key:
                _dif_dest = (_atual_obj_dest.total_novo or 0) - (melhor_obj.total_novo or 0)
                _eco_dest = _dif_dest / comp.valor_base * inp.faturamento_anual if comp.valor_base > 0 else 0
                _txt_dest = (
                    f"Ao adotar o <b>{melhor_obj.nome}</b> no novo sistema, a economia estimada é de "
                    f"<b>{brl(_eco_dest)}</b> anuais em relação ao {_atual_obj_dest.nome} (regime atual), "
                    f"com base no faturamento de {brl(inp.faturamento_anual)}."
                )
            else:
                _txt_dest = (
                    f"O <b>{melhor_obj.nome}</b> é o regime mais vantajoso no novo sistema em {comp.ano}, "
                    f"com economia de <b>{brl(eco_anual)}</b> anuais em relação ao regime de maior carga ({pior.nome})."
                )
            story.append(Spacer(1, 6))
            story.append(_insight_box(ST, _txt_dest))
        sec += 1

    # ── DRE SIMULADA ────────────────────────────────────────────────────────
    _dre_regime_key = melhor_key or inp.regime_atual
    if _dre_regime_key and setor_obj is not None and cron_obj is not None:
        _dre_r = next((r for r in disponiveis if r.regime == _dre_regime_key), None)
        if _dre_r:
            dre_els = _dre_section(
                ST, sec,
                _dre_regime_key, _dre_r.nome,
                setor_obj, comp.uf, comp.ano,
                comp.valor_base, inp.faturamento_anual,
                inp.despesas_mensais, _dre_r.irpj_csll_estimado or 0.0,
                _cred_regime(_dre_regime_key, inp.credito_entrada), inp.folha_pagamento_mensal,
                cron_obj, icms_uf,
            )
            if dre_els:
                story.extend(dre_els)
                sec += 1

    # ── ANALISE POR REGIME ───────────────────────────────────────────────────
    if setor_obj is not None and len(disponiveis) > 1:
        _ar_els = _analise_regimes_section(ST, sec, comp, setor_obj, inp)
        if _ar_els:
            story.extend(_ar_els)
            sec += 1

    # ── CONCLUSAO E RECOMENDACAO ─────────────────────────────────────────────
    story.append(KeepTogether([
        Spacer(1, 8),
        Paragraph(f"{sec}. Conclusão e Recomendação", ST["h1"]),
        Spacer(1, 3),
    ]))
    melhor_obj2 = next((r for r in disponiveis if r.regime == melhor_key), None) if melhor_key else None

    if "mudanca" in objs and inp.regime_atual and melhor_key and inp.regime_atual != melhor_key:
        regime_atual_nome = _REGIME_LABEL.get(inp.regime_atual, inp.regime_atual)
        melhor_nome = melhor_obj2.nome if melhor_obj2 else melhor_key
        conclusao = (
            f"Com base na análise realizada, a empresa <b>{inp.razao_social}</b> pode se beneficiar "
            f"de uma mudanca do <b>{regime_atual_nome}</b> para o <b>{melhor_nome}</b>, "
            f"que representa a menor carga tributária no novo sistema para o ano {comp.ano}. "
        )
        if melhor_obj2:
            conclusao += (
                f"A carga estimada no {melhor_nome} seria de <b>{brl(melhor_obj2.total_novo or 0)}</b> "
                f"por operação de {brl(comp.valor_base)} ({pct(melhor_obj2.percentual_novo or 0)} sobre o valor). "
            )
        conclusao += (
            "A saida do regime atual por escolha propria geralmente vale a partir de 1 de janeiro "
            "do ano seguinte. Recomendamos acompanhar os resultados ao longo do segundo semestre "
            "para confirmar se a mudanca e vantajosa antes da comunicação a Receita Federal."
        )
        if "reforma" in objs:
            conclusao += (
                " Quanto a Reforma Tributária, o CBS substituira PIS/COFINS a partir de 2027 e o IBS "
                "substituira ISS/ICMS progressivamente ate 2032. Os valores projetados sao estimativas "
                "recomendamos revisar esta análise anualmente conforme as alíquotas definitivas forem publicadas."
            )
    elif "reforma" in objs:
        if melhor_obj2:
            conclusao = (
                f"Diante da Reforma Tributária (LC 214/2025), o regime mais vantajoso para "
                f"<b>{inp.razao_social}</b> em {comp.ano} e o <b>{melhor_obj2.nome}</b>, "
                f"com carga de <b>{brl(melhor_obj2.total_novo or 0)}</b> por operação de {brl(comp.valor_base)}. "
                "O CBS substituira PIS/COFINS a partir de 2027 e o IBS substituira ISS/ICMS progressivamente "
                "ate 2032. Os valores apresentados sao estimativas, recomendamos revisar anualmente."
            )
        else:
            conclusao = "A Reforma Tributária introduz mudancas relevantes que devem ser acompanhadas anualmente."
    else:
        if melhor_obj2:
            conclusao = (
                f"Com base nos dados analisados, o regime mais vantajoso para "
                f"<b>{inp.razao_social}</b> no novo sistema tributário ({comp.ano}) "
                f"e o <b>{melhor_obj2.nome}</b>, com carga de "
                f"<b>{brl(melhor_obj2.total_novo or 0)}</b> por operação de "
                f"{brl(comp.valor_base)} ({pct(melhor_obj2.percentual_novo or 0)} sobre o valor)."
            )
        else:
            conclusao = "Nenhum regime disponível foi identificado para os parâmetros informados."

    story.append(Paragraph(conclusao, ST["body_j"]))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "Recomendamos revisar esta análise anualmente, ao fechar o balanco, "
        "para confirmar se o regime continua sendo a melhor opcao a luz do "
        "faturamento, lucro e estrutura de despesas do período.",
        ST["body_j"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph("Proximos passos recomendados:", ST["h3"]))
    story.append(Spacer(1, 3))
    _acoes_conclusao = []
    if "mudanca" in objs and inp.regime_atual and melhor_key and inp.regime_atual != melhor_key:
        _melhor_nome_c = melhor_obj2.nome if melhor_obj2 else melhor_key
        _acoes_conclusao.append(
            f"<b>Avaliar mudanca para {_melhor_nome_c}:</b> a opcao pelo novo regime deve ser "
            "comunicada à Receita Federal em janeiro do ano seguinte. Confirme os resultados "
            "do segundo semestre com seu contador antes de formalizar a mudanca."
        )
    _acoes_conclusao += [
        "<b>Monitorar a publicacao das alíquotas definitivas de CBS e IBS</b> pelo Senado Federal (previsao 2025/2026). Os valores deste estudo sao estimativas com base na LC 214/2025.",
        "<b>Organizar o registro de créditos de entrada</b> (insumos, servicos e bens usados na atividade) para aproveitamento de IBS e CBS a partir de 2027.",
        "<b>Revisar contratos, precos e notas fiscais</b> para adaptar o destaque de CBS e IBS conforme exigido pela nova legislacao.",
        "<b>Revisar este estudo anualmente</b>, ao fechar o balanco do exercício, para confirmar se o regime escolhido permanece vantajoso.",
    ]
    if inp.perfil_clientes == "pj":
        _acoes_conclusao.append(
            "<b>Avaliar o Simples Híbrido (se aplicável):</b> clientes PJ aproveitam o CBS e IBS destacados "
            "na nota como crédito tributário. Consulte seu contador sobre a viabilidade."
        )
    for _acao in _acoes_conclusao:
        story.append(Paragraph(f"• {_acao}", ST["body_j"]))
        story.append(Spacer(1, 2))

    sec += 1

    # ── 6. VARIACAO ANO A ANO (2026-2033) ────────────────────────────────────
    story.append(KeepTogether([
        Spacer(1, 8),
        Paragraph(f"{sec}. Evolução da Carga Tributária, Ano a Ano (2026-2033)", ST["h1"]),
        Paragraph(
            f"Projeção da carga tributária por operação de {brl(comp.valor_base)}, para cada regime "
            "disponível, ao longo da transição da Reforma Tributária. A redução do PIS/COFINS e "
            "ICMS/ISS e compensada pelo crescimento progressivo do CBS e IBS conforme o cronograma "
            "da LC 214/2025. Os valores incluem IRPJ/CSLL estimado atribuivel a operação.",
            ST["body_j"]),
        Spacer(1, 6),
    ]))

    ANOS = list(range(2026, 2034))

    if setor_obj is not None:
        irpj_by_regime = {r.regime: (r.irpj_csll_estimado or 0.0) for r in comp.comparativo if r.disponivel}

        year_data: dict = {}
        for r in disponiveis:
            year_data[r.regime] = {}
            fat_a = inp.faturamento_anual if r.regime in ("mei", "simples_nacional") else None
            for yr in ANOS:
                try:
                    cron_yr = get_cronograma(yr)
                    res = calcular_sistema_novo(
                        comp.valor_base, r.regime, setor_obj, comp.uf, yr,
                        _cred_regime(r.regime, inp.credito_entrada), fat_a, inp.folha_pagamento_mensal,
                        _cron=cron_yr, _icms_uf=icms_uf,
                    )
                    year_data[r.regime][yr] = res.total + irpj_by_regime.get(r.regime, 0.0)
                except Exception:
                    year_data[r.regime][yr] = None

        def brl_k(v: float | None) -> str:
            if v is None:
                return "--"
            abs_v = abs(v)
            s = f"{abs_v:,.0f}".replace(",", ".")
            return f"-{s}" if v < 0 else s

        ref_col = ANOS.index(comp.ano) + 1  # +1 pois col 0 = regime

        # Tabela de valores absolutos (BRL, sem centavos)
        hdr_brl = [Paragraph("Regime", ST["cell_header_l"])]
        for yr in ANOS:
            lbl = f"<b>{yr}</b>" if yr == comp.ano else str(yr)
            hdr_brl.append(Paragraph(lbl, ST["cell_header"]))
        rows_brl = [hdr_brl]

        for r in disponiveis:
            is_best = r.regime == melhor_key
            nome_p = Paragraph(f"<b>{r.nome}</b>" if is_best else r.nome,
                               ST["cell_bold"] if is_best else ST["cell_l"])
            row = [nome_p]
            for yr in ANOS:
                v = year_data[r.regime].get(yr)
                is_ref = yr == comp.ano
                style = ST["cell_bold_r"] if is_ref or is_best else ST["cell_r"]
                row.append(Paragraph(brl_k(v), style))
            rows_brl.append(row)

        # Linha de variação media 2026 → cada ano
        var_row = [Paragraph("Var. média vs 2026", ST["cell_bold"])]
        for yr in ANOS:
            vals = []
            for r in disponiveis:
                v26 = year_data[r.regime].get(2026)
                v = year_data[r.regime].get(yr)
                if v is not None and v26 and v26 > 0:
                    vals.append((v - v26) / v26 * 100)
            if vals:
                avg = sum(vals) / len(vals)
                prefix = "+" if avg > 0 else ""
                style = ST["cell_bold_r"]
                var_row.append(Paragraph(f"{prefix}{avg:.1f}%", style))
            else:
                var_row.append(Paragraph("--", ST["cell_r"]))
        rows_brl.append(var_row)

        col_w = [3.8*cm] + [1.65*cm] * 8
        t_brl = Table(rows_brl, colWidths=col_w, repeatRows=1)
        tbl_style_ano = TableStyle([
            ("BACKGROUND",    (0, 0), (-1, 0), NAVY),
            ("ROWBACKGROUNDS",(0, 1), (-1, -2), [WHITE, INK_50]),
            ("BACKGROUND",    (0, -1), (-1, -1), INK_100),
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING",    (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING",   (0, 0), (-1, -1), 4),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 4),
            ("FONTSIZE",      (0, 0), (-1, -1), 8.5),
            ("LINEBELOW",     (0, 0), (-1, -2), 0.25, INK_100),
            ("LINEABOVE",     (0, -1), (-1, -1), 0.5, INK_400),
            ("BACKGROUND",    (ref_col, 1), (ref_col, -2), INK_50),
        ])
        t_brl.setStyle(tbl_style_ano)
        story.append(KeepTogether([
            Paragraph("Valor total dos tributos por operação (R$, sem centavos)", ST["label"]),
            Spacer(1, 3),
        ]))
        story.append(t_brl)
        story.append(Spacer(1, 3))
        story.append(Paragraph(
            f"Coluna em negrito = ano de referencia ({comp.ano}). Valores sem centavos. Inclui IRPJ/CSLL estimado.",
            ST["small"]))

        story.append(Spacer(1, 6))

        # Tabela de percentual sobre valor da operação
        hdr_pct = [Paragraph("Regime", ST["cell_header_l"])]
        for yr in ANOS:
            lbl = f"<b>{yr}</b>" if yr == comp.ano else str(yr)
            hdr_pct.append(Paragraph(lbl, ST["cell_header"]))
        rows_pct = [hdr_pct]

        for r in disponiveis:
            is_best = r.regime == melhor_key
            nome_p = Paragraph(f"<b>{r.nome}</b>" if is_best else r.nome,
                               ST["cell_bold"] if is_best else ST["cell_l"])
            pct_row = [nome_p]
            for yr in ANOS:
                v = year_data[r.regime].get(yr)
                if v is not None and comp.valor_base > 0:
                    p = v / comp.valor_base * 100
                    is_ref = yr == comp.ano
                    style = ST["cell_bold_r"] if is_ref or is_best else ST["cell_r"]
                    pct_row.append(Paragraph(f"{p:.1f}%", style))
                else:
                    pct_row.append(Paragraph("--", ST["cell_r"]))
            rows_pct.append(pct_row)

        t_pct = Table(rows_pct, colWidths=col_w, repeatRows=1)
        tbl_style_pct = TableStyle([
            ("BACKGROUND",    (0, 0), (-1, 0), NAVY),
            ("ROWBACKGROUNDS",(0, 1), (-1, -1), [WHITE, INK_50]),
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING",    (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING",   (0, 0), (-1, -1), 4),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 4),
            ("FONTSIZE",      (0, 0), (-1, -1), 8.5),
            ("LINEBELOW",     (0, 0), (-1, -2), 0.25, INK_100),
            ("BACKGROUND",    (ref_col, 1), (ref_col, -1), INK_50),
        ])
        t_pct.setStyle(tbl_style_pct)
        story.append(KeepTogether([
            Paragraph("Carga tributária como % do valor da operação", ST["label"]),
            Spacer(1, 3),
        ]))
        story.append(t_pct)
        story.append(Spacer(1, 3))
        story.append(Paragraph(
            "Alíquotas de CBS e IBS sujeitas a confirmação pelo Senado Federal. Valores estimados com base na LC 214/2025.",
            ST["small"]))
    else:
        story.append(Paragraph(
            "Projeção ano a ano indisponível, setor não informado. "
            "Preencha todos os campos da aba Regime ideal e gere novamente.",
            ST["body"]))
    sec += 1

    # ── 7. MEMORIA DE CALCULO ────────────────────────────────────────────────
    story.append(KeepTogether([
        Spacer(1, 8),
        Paragraph(f"{sec}. Memória de Cálculo, Detalhamento por Tributo e por Regime", ST["h1"]),
        Paragraph(
            f"Detalhamento completo de cada tributo nas duas fases (sistema atual e novo sistema em {comp.ano}), "
            f"para uma operação de {brl(comp.valor_base)} no setor {comp.setor}, UF {comp.uf}. "
            "Fórmulas com base legal citada. Valores de IRPJ/CSLL estimados proporcionalmente por operação.",
            ST["body_j"]),
        Spacer(1, 6),
    ]))

    if setor_obj is not None and cron_obj is not None:
        for r in comp.comparativo:
            if not r.disponivel:
                continue
            irpj_csll = r.irpj_csll_estimado or 0.0
            is_current = r.regime == inp.regime_atual
            mem_elements = _memoria_regime_tables(
                ST, r.regime, r.nome, setor_obj, comp.uf, comp.ano,
                comp.valor_base, inp.faturamento_anual,
                _cred_regime(r.regime, inp.credito_entrada), inp.folha_pagamento_mensal,
                inp.despesas_mensais, irpj_csll, cron_obj, icms_uf, is_current,
            )
            story.extend(mem_elements)

        # Notas metodológicas
        story.append(Spacer(1, 6))
        story.append(HRFlowable(width="100%", thickness=0.3, color=INK_100, spaceAfter=6))
        story.append(Paragraph("<b>Notas metodológicas:</b>", ST["label"]))
        notas = [
            "IBS e CBS sao calculados por fora: somados ao preço, sobre base que exclui outros tributos (ICMS, ISS, PIS/COFINS). No sistema atual, esses tributos sao calculados por dentro.",
            "Em 2026, CBS (0,9%) e IBS (0,1%) sao simbolicos, compensados com PIS/COFINS, não aumentam a carga real.",
            "Crédito de entrada: compras e insumos usados na atividade geram crédito de IBS/CBS que abate o imposto a pagar.",
            "IRPJ e CSLL não sao alterados pela reforma tributária, incidem sobre o lucro como hoje.",
            f"Alíquotas de referencia utilizadas: CBS ~{cron_obj.get('cbs_percentual', 0)*100:.1f}% e IBS ~{cron_obj.get('ibs_percentual', 0)*100:.1f}% (sujeitas a Resolucao do Senado Federal).",
            "Para Simples Nacional e MEI, a partir de 2027, o simulador usa projeção do regime híbrido, regulamentação definitiva pendente do Comitê Gestor do IBS (CG-IBS).",
        ]
        for nota in notas:
            story.append(Paragraph(f"• {nota}", ST["small_j"]))
    else:
        story.append(Paragraph(
            "Memoria de cálculo detalhada indisponível, setor não informado no momento da geração do PDF. "
            "Preencha todos os campos da aba Regime ideal e gere novamente para obter o detalhamento completo.",
            ST["body"]))
    sec += 1

    # ── 7. CRONOGRAMA DE TRANSICAO ────────────────────────────────────────────
    story.extend(_cronograma_timeline_section(ST, sec, setor_obj, icms_uf))
    sec += 1

    # ── 8. O QUE MUDA COM A REFORMA ──────────────────────────────────────────
    story.extend(_reforma_section(ST, sec, comp, setor_obj, inp, melhor_key, icms_uf))
    sec += 1

    # ── 9. DIREITO A CREDITO DE CBS E IBS ────────────────────────────────────
    story.extend(_direito_credito_section(ST, sec, setor_obj, inp, icms_uf))
    sec += 1

    # ── 10. SIMPLES NACIONAL, GUIA ESPECIFICO (so para simples/mei) ─────────
    simples_els = _simples_nacional_section(ST, sec, setor_obj, inp, comp)
    if simples_els:
        story.extend(simples_els)
        sec += 1

    # ── ASSINATURA, sempre ao final de tudo ────────────────────────────────
    # Tudo num KeepTogether: com os gráficos o fecho cai perto do fim da página e a
    # linha de assinatura ficava numa página e o nome do contador na seguinte.
    fecho = [
        Spacer(1, 14),
        HRFlowable(width="100%", thickness=0.5, color=INK_100, spaceAfter=8),
        Paragraph(
            "Este estudo tem carater informativo e foi elaborado com base nos dados fornecidos "
            "e na legislacao vigente na data de emissão. Nao substitui a análise individualizada "
            "do contador responsavel. Decisões de mudança de regime tributário devem ser validadas "
            "por profissional habilitado antes de qualquer comunicação a Receita Federal.",
            ST["disclaimer"]),
        Spacer(1, 14),
        Paragraph("______________________________", ST["body"]),
    ]
    if inp.contador_nome:
        fecho.append(Paragraph(inp.contador_nome, ST["body"]))
        if inp.contador_crc:
            fecho.append(Paragraph(f"CRC {inp.contador_crc}", ST["small"]))
    else:
        fecho.append(Paragraph("Conflex Contabilidade", ST["body"]))
        fecho.append(Paragraph(f"Data: {today}", ST["small"]))
    story.append(KeepTogether(fecho))

    doc.multiBuild(story, onFirstPage=on_page, onLaterPages=on_page)
    return buf.getvalue()


# ─── Route ───────────────────────────────────────────────────────────────────
@router.post("/gerar-estudo-tributario")
def gerar_estudo_tributario(inp: EstudoInput):
    pdf_bytes = _build_pdf(inp)
    nome = re.sub(r"[^\w\-]", "", inp.razao_social.replace(" ", "_"))[:40] or "empresa"
    filename = f"Estudo_Tributario_{nome}_{inp.comparador.ano}.pdf"
    ascii_name = unicodedata.normalize("NFKD", filename).encode("ascii", "ignore").decode("ascii")
    return StreamingResponse(
        BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}"},
    )
