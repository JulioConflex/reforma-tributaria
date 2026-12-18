"""
Seção "DRE" do estudo em HTML.

Uma DRE por regime (o simulado primeiro), com o sistema atual ao lado do regime regular do IBS e CBS no ano de referência:
tributos sobre a receita por família, despesas, IRPJ e CSLL separados e o resultado líquido, cada linha também em % da
receita. Sob cada tabela fica a base de cálculo do IRPJ/CSLL do regime, para que o resultado seja refeito à mão.
"""
from __future__ import annotations

from .estudo_base import _esc, _br, _n, _pct, _wrap, _sec, REGIME_LABEL, REGIME_COLOR, _fmt_ref_pct
from .estudo_dados import decompor, FAMILIAS_ORDEM, FAMILIA_LABEL

DESPESA_ASSUMIDA = 0.60          # quando as despesas não foram informadas (mesma regra de sempre da DRE do estudo)
_TH = ("font-size:8.5px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:#9BA8C2;"
       "padding:6px 6px;border-bottom:2px solid #DCE3EF;")


# ─── Números de cada regime ───────────────────────────────────────────────

def _despesas(dados) -> tuple:
    """(despesa mensal usada, nota sobre a origem)."""
    ent = dados.regimes[dados.principal].entrada
    if ent.despesas_mensais is not None:
        return float(ent.despesas_mensais), "informadas no simulador"
    return dados.valor * DESPESA_ASSUMIDA, f"estimadas em {_fmt_ref_pct(DESPESA_ASSUMIDA)} da receita (não foram informadas)"


def _familias(sistema) -> dict:
    """Valor por família de tributo (sem as linhas informativas e a base de cálculo)."""
    return {f: v["valor"] for f, v in decompor(sistema).items() if f in FAMILIAS_ORDEM and abs(v["valor"]) >= 0.005}


def _calculo(rg, desp: float) -> dict:
    """Todos os valores da DRE de um regime, no sistema atual e no regime regular do IBS e CBS."""
    val = rg.valor
    tem_ic = rg.regime in ("lucro_presumido", "lucro_real")
    det = rg.ic_detalhe(desp, periodo="ref") if tem_ic else None      # regras do ano de referência e tributos do regime regular
    det_a = rg.ic_detalhe(desp, periodo="hoje") if tem_ic else None   # regras de hoje (2026) e tributos do sistema atual
    out = {"rg": rg, "val": val, "det": det, "det_atual": det_a, "desp": desp,
           "irpj": det["irpj"] if det else 0.0, "csll": det["csll"] if det else 0.0}
    for chave, sistema, d in (("atual", rg.res.sistema_atual, det_a), ("novo", rg.res.sistema_novo, det)):
        trib = sistema.total
        lair = val - trib - desp
        irpj, csll = (d["irpj"], d["csll"]) if d else (0.0, 0.0)
        out[chave] = {
            "trib": trib, "fam": _familias(sistema), "rec_liq": val - trib,
            "lair": lair, "irpj": irpj, "csll": csll, "liquido": lair - irpj - csll,
        }
    return out


# ─── Tabela ───────────────────────────────────────────────────────────────

def _fmt_val(v: float) -> str:
    return "0,00" if abs(v) < 0.005 else _n(v)


def _fmt_dif(d: float) -> str:
    if abs(d) < 0.005:
        return "0,00"
    return ("+" if d > 0 else "−") + _n(abs(d))


def _fmt_pct_linha(v: float, val: float) -> str:
    p = v / val * 100 if val else 0.0
    return "" if abs(p) < 0.005 else _pct(p)


def _linha(rotulo: str, v1: float, v2: float, val: float, nivel: int = 0, negrito: bool = False, fecha: bool = False) -> str:
    """Uma linha da DRE: valores com sinal (despesa negativa), % da receita e variação (verde melhora o resultado)."""
    dif = v2 - v1
    cor_dif = "#1A6B3C" if dif > 0.004 else "#C0392B" if dif < -0.004 else "#9BA8C2"
    peso = "font-weight:700;" if negrito else ""
    fonte = "10px" if nivel == 0 else "9px"
    cor_txt = "#0A2540" if negrito else ("#3D4559" if nivel == 0 else "#6B7592")
    pad = "5px" if nivel == 0 else "2px"
    borda = "border-bottom:2px solid #0A2540;" if fecha else "border-bottom:1px solid #F0F3F8;"
    recuo = "" if nivel == 0 else "padding-left:16px;"
    num = f"font-size:{fonte};padding:{pad} 6px;text-align:right;font-variant-numeric:tabular-nums;{peso}color:{cor_txt};"
    pct = f"font-size:8.5px;padding:{pad} 6px;text-align:right;font-variant-numeric:tabular-nums;color:#9BA8C2;"
    return (
        f'<tr style="{borda}">'
        f'<td style="font-size:{fonte};padding:{pad} 6px;{recuo}{peso}color:{cor_txt}">{_esc(rotulo)}</td>'
        f'<td style="{num}">{_fmt_val(v1)}</td><td style="{pct}">{_fmt_pct_linha(v1, val)}</td>'
        f'<td style="{num}">{_fmt_val(v2)}</td><td style="{pct}">{_fmt_pct_linha(v2, val)}</td>'
        f'<td style="font-size:{fonte};padding:{pad} 6px;text-align:right;font-weight:600;color:{cor_dif};'
        f'font-variant-numeric:tabular-nums">{_fmt_dif(dif)}</td></tr>'
    )


def _rotulo_familia(f: str, cred: float) -> str:
    nome = FAMILIA_LABEL.get(f, "Outros")
    if f in ("cbs", "ibs"):
        return f"{nome} (líquido do crédito de entrada de {_fmt_ref_pct(cred)})"
    return nome


def _tabela(c: dict, ano: int) -> str:
    rg, val, desp = c["rg"], c["val"], c["desp"]
    a, n = c["atual"], c["novo"]
    cab = (
        f'<th style="{_TH}text-align:left">Item (R$ por mês)</th>'
        f'<th style="{_TH}text-align:right;width:92px">Hoje</th><th style="{_TH}text-align:right;width:54px">% rec.</th>'
        f'<th style="{_TH}text-align:right;width:92px">Regime regular {ano}</th><th style="{_TH}text-align:right;width:54px">% rec.</th>'
        f'<th style="{_TH}text-align:right;width:88px">Variação</th>'
    )
    linhas = _linha("Receita bruta", val, val, val, negrito=True)
    linhas += _linha("(−) Tributos sobre a receita", -a["trib"], -n["trib"], val)
    for f in FAMILIAS_ORDEM:
        if f == "irpj_csll":
            continue
        v1, v2 = a["fam"].get(f, 0.0), n["fam"].get(f, 0.0)
        if abs(v1) < 0.005 and abs(v2) < 0.005:
            continue
        linhas += _linha(_rotulo_familia(f, rg.credito), -v1, -v2, val, nivel=1)
    linhas += _linha("(=) Receita líquida", a["rec_liq"], n["rec_liq"], val, negrito=True)
    linhas += _linha("(−) Despesas operacionais", -desp, -desp, val)
    linhas += _linha("(=) Resultado antes do IRPJ/CSLL", a["lair"], n["lair"], val, negrito=True)
    if c["det"] is not None:
        linhas += _linha("(−) IRPJ (15% mais adicional de 10%)", -a["irpj"], -n["irpj"], val)
        linhas += _linha("(−) CSLL (9%)", -a["csll"], -n["csll"], val)
    else:
        linhas += _linha("(−) IRPJ e CSLL (já incluídos no DAS)", 0.0, 0.0, val)
    linhas += _linha("(=) Resultado líquido", a["liquido"], n["liquido"], val, negrito=True, fecha=True)
    return (
        f'<table style="width:100%;border-collapse:collapse;table-layout:fixed">'
        f'<thead><tr>{cab}</tr></thead><tbody>{linhas}</tbody></table>'
    )


# ─── Base do IRPJ/CSLL ────────────────────────────────────────────────────

def _pp2(frac: float) -> str:
    """Fração como percentual com até duas casas: 0,0948 -> 9,48%; 0,08 -> 8%."""
    return (f"{frac * 100:.2f}".rstrip("0").rstrip(".")).replace(".", ",") + "%"


def _base_irpj(c: dict) -> str:
    det, val = c["det"], c["val"]
    if det is None:
        return "No Simples Nacional e no MEI, o IRPJ e a CSLL já estão dentro do DAS e não são somados de novo."
    if c["rg"].regime == "lucro_presumido":
        txt = (
            f'<strong>Base de cálculo (Lucro Presumido):</strong> a receita de {_esc(_br(val))} é tratada como lucro na proporção de '
            f'{_pp2(det["pres_irpj"])} para o IRPJ ({_esc(_br(det["base_irpj"]))}) e {_pp2(det["pres_csll"])} para a CSLL '
            f'({_esc(_br(det["base_csll"]))}), qualquer que seja o resultado real. '
        )
        if det["acrescimo"] > 0:
            pi_exc, pc_exc = det["pres_irpj_base"] * (1 + det["acrescimo"]), det["pres_csll_base"] * (1 + det["acrescimo_csll"])
            txt += (
                f'Os percentuais legais da atividade ({_pp2(det["pres_irpj_base"])} e {_pp2(det["pres_csll_base"])}) valem até '
                f'R$ 5 milhões de receita no ano (R$ 1,25 milhão por trimestre); sobre a parcela acima disso a presunção passa a '
                f'{_pp2(pi_exc)} no IRPJ e, em média no ano, {_pp2(pc_exc)} na CSLL: {_esc(det["nota_acrescimo"])}. '
                f'Base legal: art. 4º, §§ 4º e 5º, da LC 224/2025. Os percentuais da primeira linha são a média ponderada pela receita. '
            )
        txt += (
            f'O IRPJ é 15% da base mais {_esc(_br(det["adicional_irpj"]))} de adicional (10% sobre o que passa de R$ 20.000 por mês); '
            f'a CSLL é 9% da base. '
        )
        if (c["rg"].setor.get("tipo", "servico") == "servico" and det["pres_irpj_base"] < 0.32
                and not c["rg"].setor.get("presuncao_lp_escolhida")):
            txt += (
                f'Essa presunção reduzida vale, em regra, para a construção por empreitada com todos os materiais; a mão de obra sem material e '
                f'os serviços em geral têm 32% (veja a conclusão). '
            )
        da = c["det_atual"]
        if da is not None and (abs(da["acrescimo"] - det["acrescimo"]) > 1e-9 or abs(da["acrescimo_csll"] - det["acrescimo_csll"]) > 1e-9):
            txt += (
                f' <strong>Na coluna "hoje"</strong> valem as regras de 2026, com {_esc(da["nota_acrescimo"])}: '
                f'presunção média de {_pp2(da["pres_irpj"])} (IRPJ) e {_pp2(da["pres_csll"])} (CSLL), '
                f'o que dá IRPJ/CSLL de {_esc(_br(da["total"]))}. A partir de 2027 o acréscimo passa a 20% '
                f'(LC 239/2026), e por isso o IRPJ/CSLL do Lucro Presumido muda entre as duas colunas.'
            )
        return txt
    # Lucro Real
    da = c["det_atual"]
    ano = c["rg"].res.ano
    pct = det["lucro"] / val * 100 if val else 0.0
    if det["lucro"] <= 0:
        resto = "O lucro real é zero ou negativo, então não há IRPJ/CSLL a recolher no período."
    else:
        resto = (
            f'O IRPJ é 15% do lucro mais {_esc(_br(det["adicional_irpj"]))} de adicional (10% sobre o que passa de R$ 20.000 por mês); '
            f'a CSLL é 9% do lucro.'
        )
    txt = (
        f'<strong>Base de cálculo (Lucro Real, coluna {_esc(str(ano))}):</strong> receita {_esc(_br(val))} − despesas {_esc(_br(det["despesas"]))} − '
        f'tributos sobre a receita, líquidos do crédito de entrada, {_esc(_br(det["tributos_dedutiveis"]))} = lucro real de '
        f'{_esc(_br(det["lucro"]))} ({_pct(pct)} da receita), o mesmo "resultado antes do IRPJ/CSLL" da tabela. {resto} '
    )
    if da is not None:
        txt += (
            f'<strong>Na coluna "hoje"</strong> os tributos do sistema atual somam {_esc(_br(da["tributos_dedutiveis"]))}, o lucro real é '
            f'{_esc(_br(da["lucro"]))} e o IRPJ/CSLL é {_esc(_br(da["total"]))}. O IRPJ/CSLL muda entre as colunas porque a reforma muda os tributos '
            f'sobre a receita e, com eles, o lucro. '
        )
    txt += (
        'As despesas informadas são tratadas como valores brutos (com os tributos das compras embutidos), então o crédito de '
        'entrada reduz o tributo e aumenta o lucro. O lucro real de verdade sai da escrituração contábil da empresa, com as adições e '
        'exclusões do LALUR.'
    )
    return txt


# ─── Blocos e páginas ─────────────────────────────────────────────────────

def _informadas(dados) -> bool:
    return dados.regimes[dados.principal].entrada.despesas_mensais is not None


def _bloco(dados, c: dict, melhor: str) -> str:
    rg = c["rg"]
    cor = REGIME_COLOR.get(rg.regime, "#334E6E")

    def _selo(txt: str, fundo: str) -> str:
        return (f'<span style="font-size:8px;font-weight:700;letter-spacing:.05em;background:{fundo};color:white;'
                f'border-radius:4px;padding:1px 6px">{txt}</span>')

    selos = ""
    if rg.regime == dados.principal:
        selos += _selo("REGIME SIMULADO", "#334E6E")
    if rg.regime == melhor:
        selos += _selo("MENOR CARGA TOTAL" if _informadas(dados) else "MAIOR RESULTADO (DESPESAS ESTIMADAS)", "#1A6B3C")
    return (
        f'<div>'
        f'<div style="display:flex;align-items:center;gap:8px;margin-bottom:5px">'
        f'<span style="font-size:11.5px;font-weight:800;color:{cor}">{_esc(REGIME_LABEL.get(rg.regime, rg.regime))}</span>{selos}</div>'
        f'{_tabela(c, dados.ano)}'
        f'<div style="font-size:8.5px;color:#6B7592;line-height:1.55;margin-top:5px;background:#F7F9FC;border-radius:6px;padding:6px 10px">'
        f'{_base_irpj(c)}</div></div>'
    )


def _resumo(dados, calculos: list, melhor: str) -> str:
    """Resultado líquido de cada regime, hoje e no regime regular, e a distância para o melhor."""
    val = dados.valor or 1.0
    ref = max(c["novo"]["liquido"] for c in calculos)
    th = _TH
    cab = (f'<th style="{th}text-align:left">Regime</th>'
           f'<th style="{th}text-align:right">Resultado líquido hoje</th>'
           f'<th style="{th}text-align:right">Resultado líquido em {dados.ano}</th>'
           f'<th style="{th}text-align:right">Em relação ao melhor</th>')
    linhas = ""
    for c in calculos:
        rg = c["rg"]
        eh_melhor = abs(c["novo"]["liquido"] - ref) < 0.005
        cor = REGIME_COLOR.get(rg.regime, "#334E6E")
        fundo = "background:#E7F5EE;" if eh_melhor else ""
        dist = c["novo"]["liquido"] - ref
        dist_txt = "melhor resultado" if eh_melhor else f"{_fmt_dif(dist)} por mês"
        linhas += (
            f'<tr style="border-bottom:1px solid #F0F3F8;{fundo}">'
            f'<td style="font-size:10px;font-weight:700;padding:6px;color:{cor}">{_esc(REGIME_LABEL.get(rg.regime, rg.regime))}</td>'
            f'<td style="font-size:10px;padding:6px;text-align:right;font-variant-numeric:tabular-nums">{_n(c["atual"]["liquido"])} '
            f'<span style="font-size:8.5px;color:#9BA8C2">({_pct(c["atual"]["liquido"] / val * 100)})</span></td>'
            f'<td style="font-size:10px;padding:6px;text-align:right;font-weight:700;font-variant-numeric:tabular-nums">{_n(c["novo"]["liquido"])} '
            f'<span style="font-size:8.5px;font-weight:400;color:#9BA8C2">({_pct(c["novo"]["liquido"] / val * 100)})</span></td>'
            f'<td style="font-size:9.5px;padding:6px;text-align:right;color:{"#1A6B3C" if eh_melhor else "#C0392B"};font-weight:600">{_esc(dist_txt)}</td></tr>'
        )
    return (
        f'<div><div style="font-size:11px;font-weight:700;color:#0A2540;margin-bottom:2px">Quanto sobra para a empresa em cada regime</div>'
        f'<div style="font-size:9px;color:#9BA8C2;margin-bottom:5px">Resultado líquido estimado por mês, depois de tributos e despesas '
        f'(percentual da receita entre parênteses)</div>'
        f'<table style="width:100%;border-collapse:collapse"><thead><tr>{cab}</tr></thead><tbody>{linhas}</tbody></table></div>'
    )


def _aviso_despesas(dados, calculos: list, desp: float) -> str:
    """Sem despesas informadas a DRE usa uma premissa. Se ela inverter a recomendação preliminar da conclusão, o texto avisa."""
    if _informadas(dados):
        return ""
    lbl = lambda k: REGIME_LABEL.get(k, k)
    top = max(calculos, key=lambda c: c["novo"]["liquido"])["rg"].regime
    txt = (
        f'As despesas mensais não foram informadas. Esta DRE usa despesas de {_esc(_br(desp))} por mês ({_fmt_ref_pct(DESPESA_ASSUMIDA)} da receita), '
        f'iguais em todos os regimes, só para estimar o IRPJ e a CSLL do Lucro Real.'
    )
    if "lucro_real" in dados.regimes and dados.melhor() != top:
        txt += (
            f' Com essa premissa, o regime com maior resultado é o <strong>{_esc(lbl(top))}</strong>, e não o <strong>{_esc(lbl(dados.melhor()))}</strong> '
            f'indicado como preliminar na conclusão, que deixa de fora o IRPJ/CSLL do Lucro Real. Informe as despesas reais no simulador antes de decidir.'
        )
    else:
        txt += ' Informe as despesas reais no simulador para um resultado confiável.'
    return (
        f'<div style="background:#FFFBEB;border:1px solid #FDE68A;border-radius:8px;padding:8px 12px;font-size:9.5px;color:#78350F;line-height:1.55">'
        f'<strong>Atenção.</strong> {txt}</div>'
    )


def _leitura(dados, calculos: list, melhor: str) -> str:
    ordem = sorted(calculos, key=lambda c: c["novo"]["liquido"], reverse=True)
    top = ordem[0]
    lbl = lambda c: REGIME_LABEL.get(c["rg"].regime, c["rg"].regime)
    val = dados.valor or 1.0
    partes = [
        f'Em {dados.ano}, o <strong>{_esc(lbl(top))}</strong> deixa o maior resultado líquido estimado: '
        f'{_esc(_br(top["novo"]["liquido"]))} por mês ({_pct(top["novo"]["liquido"] / val * 100)} da receita).'
    ]
    if len(ordem) > 1:
        seg = ordem[1]
        dif = top["novo"]["liquido"] - seg["novo"]["liquido"]
        partes.append(
            f'Frente ao {_esc(lbl(seg))}, são {_esc(_br(dif))} a mais por mês ({_esc(_br(dados.anualiza(dif)))} por ano).'
        )
    return " ".join(partes)


def _nota(dados, desp_nota: str, desp: float) -> str:
    cred = next(iter(dados.regimes.values())).credito
    itens = [
        f'Despesas operacionais de {_esc(_br(desp))} por mês, {_esc(desp_nota)}; são as mesmas em todos os regimes e em todos os cenários.',
        f'CBS e IBS aparecem líquidos do crédito de entrada ({_fmt_ref_pct(cred)} no regime em questão) e entram em "tributos sobre a receita" '
        f'para a comparação com o sistema atual. Na nota fiscal eles são destacados por fora e não compõem a receita reconhecida.',
        'IRPJ e CSLL: a reforma (LC 214/2025) não muda as alíquotas, mas muda a base no Lucro Real, que é a receita menos despesas e tributos sobre a '
        'receita (líquidos do crédito de entrada): com tributos diferentes em cada coluna, o IRPJ/CSLL também difere. No Lucro Presumido a diferença '
        'entre as colunas vem do acréscimo da presunção acima de R$ 5 milhões por ano (10% em 2026, 20% em 2027, LC 224/2025 e LC 239/2026); '
        'no Simples o IRPJ e a CSLL estão no DAS.',
        'Resultado para fins de planejamento tributário; não substitui a demonstração contábil oficial.',
    ]
    lis = "".join(f'<li style="margin-bottom:2px">{t}</li>' for t in itens)
    return (
        f'<div style="background:#F5F7FC;border-radius:8px;padding:10px 14px;border:1px solid #DCE3EF">'
        f'<div style="font-size:9px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:#334E6E;margin-bottom:3px">Nota metodológica</div>'
        f'<ul style="font-size:9px;color:#6B7592;line-height:1.55;margin:0;padding-left:16px">{lis}</ul></div>'
    )


def _card_leitura(texto: str) -> str:
    return (
        f'<div style="background:#F3FAF6;border:1px solid #B6E0C8;border-radius:10px;padding:10px 14px">'
        f'<div style="font-size:9px;font-weight:700;letter-spacing:.09em;text-transform:uppercase;color:#1A6B3C;margin-bottom:4px">Leitura</div>'
        f'<div style="font-size:10.5px;color:#3D4559;line-height:1.65">{texto}</div></div>'
    )


def p_dre(empresa: str, dados) -> list:
    """DRE de todos os regimes comparados, o simulado primeiro; duas páginas quando há mais de um regime."""
    desp, desp_nota = _despesas(dados)
    ordem = [dados.principal] + [k for k in dados.regimes if k != dados.principal]
    calculos = [_calculo(dados.regimes[k], desp) for k in ordem]
    # Com despesas informadas, maior resultado líquido e menor carga total são o mesmo regime; sem elas, vale o da própria DRE.
    melhor = dados.melhor() if _informadas(dados) else max(calculos, key=lambda c: c["novo"]["liquido"])["rg"].regime
    sub = f"Base: {_br(dados.valor)} por mês · hoje e regime regular do IBS e CBS em {dados.ano}"
    blocos = [_bloco(dados, c, melhor) for c in calculos]

    paginas = []
    cabecalho = _sec("dre", "DRE, Impacto da Reforma Tributária", sub)
    if len(calculos) > 1:
        paginas.append(_wrap(cabecalho + _aviso_despesas(dados, calculos, desp)
                             + _resumo(dados, calculos, melhor) + blocos[0], empresa))
        resto = blocos[1:]
        grupos = [resto[i:i + 2] for i in range(0, len(resto), 2)]
        for k, g in enumerate(grupos):
            ultimo = k == len(grupos) - 1
            extra = (_card_leitura(_leitura(dados, calculos, melhor)) + _nota(dados, desp_nota, desp)) if ultimo and len(g) == 1 else ""
            corpo = _sec("dre", "DRE, Impacto da Reforma Tributária", cont=True) + "".join(g) + extra
            paginas.append(_wrap(corpo, empresa))
            if ultimo and len(g) == 2:
                paginas.append(_wrap(
                    _sec("dre", "DRE, Impacto da Reforma Tributária", cont=True)
                    + _card_leitura(_leitura(dados, calculos, melhor)) + _nota(dados, desp_nota, desp), empresa))
    else:
        paginas.append(_wrap(cabecalho + _aviso_despesas(dados, calculos, desp) + blocos[0] + _nota(dados, desp_nota, desp), empresa))
    return paginas
