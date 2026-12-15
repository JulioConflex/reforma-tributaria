"""
Seção "Conclusão e Recomendação" do estudo em HTML (duas páginas).

Todos os números vêm de `EstudoDados`, a mesma base da tela "Regime ideal": a recomendação, os cartões de
IRPJ/CSLL e o texto usam a carga total (tributos sobre a receita + IRPJ/CSLL), sem misturar definições.
"""
from __future__ import annotations

from .estudo_base import _esc, _br, _pct, _wrap, _sec, _C_SRC, _ptbr, REGIME_LABEL
from .estudo_dados import ANO_PLENO, trechos_melhor
from .estudo_graficos import rs_inteiro
from .estudo_textos import frase_sensibilidade, aviso_regime_especifico, regime_planos_saude, FRASE_ALERTA_REGIME_ESPECIFICO
from .operadoras import PASSO_COOPERATIVA


def _lbl(rg: str) -> str:
    return REGIME_LABEL.get(rg, rg)


def _cartao_numero(titulo: str, valor: str, detalhe: str, destaque: bool = False) -> str:
    bg, bord, cor = ("#EFF6FF", "#BFDBFE", "#1D4ED8") if destaque else ("#F5F7FC", "#DCE3EF", "#334E6E")
    return (
        f'<div style="background:{bg};border:1px solid {bord};border-radius:8px;padding:10px 12px;flex:1;min-width:0">'
        f'<div style="font-size:9px;text-transform:uppercase;letter-spacing:.08em;color:{cor};font-weight:600;margin-bottom:4px">{_esc(titulo)}</div>'
        f'<div style="font-size:14px;font-weight:700;color:{"#1D4ED8" if destaque else "#0A2540"};font-variant-numeric:tabular-nums">{valor}</div>'
        f'<div style="font-size:9.5px;color:#6B7592;margin-top:3px;line-height:1.45">{detalhe}</div></div>'
    )


# ─── Cartão de recomendação ──────────────────────────────────────────────

def _recomendacao(dados) -> str:
    rp, best = dados.regimes[dados.principal], dados.melhor()
    rb = dados.regimes[best]
    ano = dados.ano
    dif = rb.carga_novo - rp.carga_atual
    dif_pct = dif / rp.carga_atual * 100 if rp.carga_atual else 0.0
    economia = dif < 0
    neutro = abs(dif) < 0.005
    ordem = sorted(dados.regimes, key=lambda k: round(dados.regimes[k].carga_novo, 2))
    ranking = " · ".join(
        f'{i + 1}º {_esc(_lbl(k))} {_esc(_pct(dados.regimes[k].pct(dados.regimes[k].carga_novo)))}' for i, k in enumerate(ordem)
    )
    caixa = "background:rgba(255,255,255,.08);border-radius:8px;padding:12px 16px;flex:1"
    rot = "font-size:9px;text-transform:uppercase;letter-spacing:.08em;color:#8BA3C2;margin-bottom:4px"
    mesmo = best == dados.principal
    prelim = (
        '<div style="background:rgba(232,168,56,.16);border:1px solid rgba(232,168,56,.5);border-radius:8px;padding:8px 12px;'
        'font-size:10px;color:#F6D58E;line-height:1.55;margin-bottom:12px"><strong>Resultado preliminar.</strong> '
        'Sem as despesas mensais, o IRPJ e a CSLL do Lucro Real não entraram na conta, o que o favorece na comparação.</div>'
        if dados.preliminar else ""
    )
    return (
        f'<div style="background:#0A2540;border-radius:12px;color:white;position:relative;overflow:hidden">'
        f'<img src="{_C_SRC}" style="position:absolute;right:24px;top:50%;transform:translateY(-50%);height:240px;width:auto;opacity:0.13;pointer-events:none">'
        f'<div style="padding:20px 24px;position:relative">'
        f'<div style="font-size:9px;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:#01D1FF;margin-bottom:8px">RECOMENDAÇÃO</div>'
        f'<div style="font-size:18px;font-weight:800;margin-bottom:6px">{_esc(_lbl(best))}</div>'
        f'<div style="font-size:11px;color:#8BA3C2;margin-bottom:12px;line-height:1.5">Regime de menor carga total em {ano}: '
        f'{_esc(_pct(rb.pct(rb.carga_novo)))} da receita ({_esc(rs_inteiro(rb.carga_novo))} por mês). '
        f'{"É o regime atual da empresa." if mesmo else "Difere do regime simulado (" + _esc(_lbl(dados.principal)) + ")."}</div>'
        f'{prelim}'
        f'<div style="display:flex;gap:12px">'
        f'<div style="{caixa}"><div style="{rot}">Hoje, no {_esc(_lbl(dados.principal))}</div>'
        f'<div style="font-size:16px;font-weight:700;color:white">{_esc(_pct(rp.pct(rp.carga_atual)))}</div>'
        f'<div style="font-size:10px;color:#8BA3C2;margin-top:2px">{_esc(rs_inteiro(rp.carga_atual))} por mês</div></div>'
        f'<div style="{caixa}"><div style="{rot}">Em {ano}, no {_esc(_lbl(best))}</div>'
        f'<div style="font-size:16px;font-weight:700;color:#01D1FF">{_esc(_pct(rb.pct(rb.carga_novo)))}</div>'
        f'<div style="font-size:10px;color:#8BA3C2;margin-top:2px">{_esc(rs_inteiro(rb.carga_novo))} por mês</div></div>'
        f'<div style="{caixa}"><div style="{rot}">{"Sem alteração" if neutro else ("Economia" if economia else "Acréscimo")} frente a hoje</div>'
        f'<div style="font-size:16px;font-weight:700;color:{"#8BA3C2" if neutro else ("#4ADE80" if economia else "#F87171")};white-space:nowrap">'
        f'{"=" if neutro else ("▼" if economia else "▲")} {_esc(rs_inteiro(abs(dif)))}</div>'
        f'<div style="font-size:10px;color:#8BA3C2;margin-top:2px">{_esc(_pct(abs(dif_pct)))} por mês</div></div>'
        f'</div>'
        f'<div style="font-size:9.5px;color:#8BA3C2;margin-top:12px;line-height:1.5">Ranking de {ano} (carga total): {ranking}</div>'
        f'</div></div>'
    )


# ─── IRPJ/CSLL: Lucro Presumido x Lucro Real ─────────────────────────────

def _bloco_irpj(dados) -> str:
    lp, lr = dados.regimes.get("lucro_presumido"), dados.regimes.get("lucro_real")
    if lp is None or lr is None:
        return ""
    v = dados.valor or 1.0
    ii = lp.res.irpj_csll_info
    pres_irpj = (ii.irpj_percentual or 0.0) / 0.15 if ii and ii.estimavel else None
    pres_csll = (ii.csll_percentual or 0.0) / 0.09 if ii and ii.estimavel else None
    det_lp = (
        f"Base presumida: IRPJ {_pct(pres_irpj)} e CSLL {_pct(pres_csll)} da receita"
        if pres_irpj is not None else "Base presumida em lei"
    )
    cards = _cartao_numero("IRPJ/CSLL no Lucro Presumido", _esc(rs_inteiro(lp.ic_op)), det_lp + f" · {_esc(_pct(lp.pct(lp.ic_op)))} da receita")

    if not lr.ic_estimavel:
        cards += _cartao_numero("IRPJ/CSLL no Lucro Real", "não estimado", "Despesas mensais não informadas")
        texto = (
            "As despesas mensais não foram informadas, então o IRPJ/CSLL do Lucro Real não pôde ser estimado e ficou de fora da carga total. "
            "Isso <strong>favorece o Lucro Real</strong> na comparação. Informe as despesas no simulador para um resultado completo."
        )
        return _caixa_irpj("Atenção: IRPJ/CSLL do Lucro Real não estimado", texto, cards, aviso=True)

    mc = lr.res.memoria_calculo
    lucro = next((p.valor for p in (mc.passos_irpj_csll if mc else []) if "lucro real" in p.rotulo.lower()), None)
    marg = (lucro / v * 100) if lucro is not None else None
    det_lr = (f"Lucro tributável: {_pct(marg)} da receita" if marg is not None else "Sobre o lucro efetivo") + f" · {_pct(lr.pct(lr.ic_op))} da receita"
    cards += _cartao_numero("IRPJ/CSLL no Lucro Real", _esc(rs_inteiro(lr.ic_op)), det_lr, destaque=lr.ic_op < lp.ic_op)
    diff = lr.ic_op - lp.ic_op
    if abs(diff) < 0.5:
        cards += _cartao_numero("Diferença", "praticamente igual", "O IRPJ/CSLL não decide a escolha")
        texto = "O IRPJ/CSLL é praticamente o mesmo nos dois regimes, então a escolha depende do CBS/IBS."
        return _caixa_irpj("IRPJ/CSLL: Lucro Presumido x Lucro Real", texto, cards, aviso=False)
    cards += _cartao_numero(
        "Lucro Real frente ao Presumido", f'{"▼" if diff < 0 else "▲"} {_esc(rs_inteiro(abs(diff)))}',
        "menos IRPJ/CSLL por mês" if diff < 0 else "mais IRPJ/CSLL por mês",
    )
    if diff < 0:
        texto = (
            f"No Lucro Real o IRPJ/CSLL é <strong>{_esc(rs_inteiro(abs(diff)))} por mês menor</strong>: ele incide sobre o lucro efetivo"
            + (f" ({_esc(_pct(marg))} da receita)" if marg is not None else "")
            + ", e não sobre a base presumida do Lucro Presumido"
            + (f" ({_esc(_pct(pres_irpj))} no IRPJ e {_esc(_pct(pres_csll))} na CSLL)" if pres_irpj is not None else "")
            + ". Essa vantagem soma-se à do CBS/IBS."
        )
        return _caixa_irpj("Vantagem adicional: IRPJ/CSLL", texto, cards, aviso=False)
    texto = (
        f"No Lucro Real o IRPJ/CSLL é <strong>{_esc(rs_inteiro(diff))} por mês maior</strong>: o lucro efetivo"
        + (f" ({_esc(_pct(marg))} da receita)" if marg is not None else "")
        + " supera a base presumida do Lucro Presumido. Para o Lucro Real compensar, a economia de CBS/IBS com os créditos precisa superar esse acréscimo."
    )
    return _caixa_irpj("Atenção: IRPJ/CSLL no Lucro Real", texto, cards, aviso=True)


def _caixa_irpj(titulo: str, texto: str, cards: str, aviso: bool) -> str:
    bg, bord, cor_t, cor_x = ("#FFFBEB", "#FDE68A", "#92400E", "#78350F") if aviso else ("#EFF6FF", "#BFDBFE", "#1D4ED8", "#1E40AF")
    return (
        f'<div style="background:{bg};border:1px solid {bord};border-radius:10px;padding:14px 16px">'
        f'<div style="font-size:9px;font-weight:700;letter-spacing:.10em;text-transform:uppercase;color:{cor_t};margin-bottom:6px">{_esc(titulo)}</div>'
        f'<div style="font-size:11px;color:{cor_x};line-height:1.6">{texto}</div>'
        f'<div style="display:flex;gap:8px;margin-top:10px">{cards}</div></div>'
    )


# ─── Narrativa ───────────────────────────────────────────────────────────

def _p(txt: str) -> str:
    return f'<p style="font-size:11px;color:#3D4559;line-height:1.75;margin:0 0 10px 0">{txt}</p>'


def _narrativa(dados) -> str:
    principal, best = dados.principal, dados.melhor()
    rp, rb = dados.regimes[principal], dados.regimes[best]
    ano = dados.ano
    setor = dados.resultado.setor_nome or "da empresa"
    lp_atual = _lbl(principal)
    dif_stay = rp.carga_novo - rp.carga_atual
    dif_best = rb.carga_novo - rp.carga_atual
    sobe_stay = "um <strong>acréscimo</strong>" if dif_stay > 0.004 else "uma <strong>redução</strong>" if dif_stay < -0.004 else "<strong>nenhuma alteração</strong>"
    pct_atual = _pct(rp.pct(rp.carga_atual))

    if best == principal:
        if abs(dif_stay) < 0.005:
            p1 = (
                f'Com base nas simulações realizadas, para a atividade de <strong>{_esc(setor)}</strong>, a Reforma Tributária praticamente não '
                f'altera a carga total do {_esc(lp_atual)}: {pct_atual} da receita hoje e {_pct(rp.pct(rp.carga_novo))} em {ano}.'
            )
        else:
            p1 = (
                f'Com base nas simulações realizadas, para a atividade de <strong>{_esc(setor)}</strong>, a Reforma Tributária representa '
                f'{sobe_stay} de <strong>{_esc(rs_inteiro(abs(dif_stay)))} por mês</strong> na carga total do {_esc(lp_atual)}: '
                f'de {pct_atual} da receita hoje para {_pct(rp.pct(rp.carga_novo))} em {ano}'
                f'{", mesmo sendo o regime de menor carga entre os comparados" if dif_stay > 0 else ""}.'
            )
    else:
        p1 = (
            f'Com base nas simulações realizadas, para a atividade de <strong>{_esc(setor)}</strong>, permanecer no {_esc(lp_atual)} '
            f'levaria a carga total de {pct_atual} da receita hoje para {_pct(rp.pct(rp.carga_novo))} em {ano} '
            f'({_esc(rs_inteiro(dif_stay, sinal=True))} por mês). No <strong>{_esc(_lbl(best))}</strong>, regime de menor carga, '
            f'ela seria de {_pct(rb.pct(rb.carga_novo))} ({_esc(rs_inteiro(dif_best, sinal=True))} por mês frente ao que a empresa paga hoje).'
        )
    p1 += (
        ' Como o CBS e o IBS são cobrados "por fora" (calculados sobre o valor da operação, sem estarem embutidos no preço), '
        'a formação de preço de venda e os contratos de longo prazo precisam ser revistos para preservar a rentabilidade.'
    )

    p2 = (
        'Sob o aspecto contábil, a CBS e o IBS serão destacados separadamente nas notas fiscais e registrados como obrigações perante o Fisco, '
        'em consonância com a Lei Complementar nº 214/2025 e com os princípios do CPC 47 (reconhecimento de receita). Como regra geral, esses tributos '
        '<strong>não comporão a receita reconhecida na DRE</strong>, mas transitarão por contas de passivo fiscal antes do recolhimento.'
    )

    if dados.preliminar:
        p3 = (
            'O <strong>Lucro Real</strong> aparece como o regime de menor carga, mas este resultado é <strong>preliminar</strong>: '
            'sem as despesas mensais, o IRPJ e a CSLL do Lucro Real não entraram na conta, o que o favorece. Informe as despesas '
            'no simulador e gere o estudo novamente para uma conclusão completa, a ser confirmada com o contador responsável.'
        )
    elif best == principal:
        p3 = (
            f'As simulações indicam que o <strong>{_esc(lp_atual)}, regime atual da empresa, permanece como a opção mais vantajosa</strong> '
            f'no sistema novo. Essa conclusão decorre do conjunto dos impactos da reforma e deve ser reavaliada sempre que houver mudanças relevantes '
            f'na operação, nas alíquotas ou na regulamentação.'
        )
    else:
        p3 = (
            f'Com base nas premissas adotadas, conclui-se que a migração para o <strong>{_esc(_lbl(best))}</strong> deve ser avaliada com prioridade. '
            f'A vantagem decorre do conjunto dos impactos da reforma: carga de CBS/IBS, estrutura de créditos e tributação sobre o lucro. '
            f'A conclusão deve ser confirmada com o contador responsável e reavaliada quando as alíquotas definitivas forem conhecidas.'
        )
    return (
        f'<div style="background:#F5F7FC;border:1px solid #DCE3EF;border-radius:10px;padding:16px 18px">'
        f'<div style="font-size:9px;font-weight:700;letter-spacing:.10em;text-transform:uppercase;color:#334E6E;margin-bottom:10px">Conclusão</div>'
        + _p(p1) + _p(p2) + _p(p3).replace("margin:0 0 10px 0", "margin:0") + '</div>'
    )


# ─── Próximos passos e pontos de atenção ─────────────────────────────────

def _passos(dados) -> list:
    principal, best = dados.principal, dados.melhor()
    rp, rb = dados.regimes[principal], dados.regimes[best]
    best_lbl = _lbl(best)
    sobe = (rb.carga_novo - rp.carga_atual) > 0
    saude = regime_planos_saude(rp.setor)
    passos: list = []
    if best != principal:
        passos.append(f"Avalie a migração para o {best_lbl} antes de 2027, quando entra a CBS. Em regra, a mudança de regime só produz efeito a partir do início do ano-calendário seguinte.")
    else:
        passos.append(f"Mantenha o {best_lbl} como regime atual: nenhuma mudança de regime é necessária por ora.")
    if saude:
        passos.append(
            "Acompanhe a apuração mensal em base de caixa: o IBS e a CBS incidem sobre os prêmios e contraprestações efetivamente recebidos, "
            "menos os custos assistenciais e demais deduções efetivamente pagos (Art. 235). Pagamentos acima dos recebimentos geram base "
            "negativa, compensável nas bases positivas dos 5 anos seguintes, sem atualização (Art. 301)."
        )
    if saude and rp.res.memoria_calculo and rp.res.memoria_calculo.cooperativa:
        passos.append(PASSO_COOPERATIVA)
    if best == "lucro_real":
        if saude:
            passos.append(
                "Certifique-se de que todos os pagamentos são comprovados por documento fiscal idôneo: o crédito de CBS/IBS sobre as compras "
                "e a dedução do custo assistencial da base exigem documentação completa. Pagamentos sem nota fiscal são acrescidos à base "
                "de cálculo do IRPJ/CSLL."
            )
        else:
            passos.append(
                "Certifique-se de que todos os pagamentos são comprovados por NF-e: as deduções de PIS/COFINS (e futuramente de CBS/IBS) exigem "
                "documentação fiscal completa. Pagamentos sem nota fiscal são acrescidos à base de cálculo do IRPJ/CSLL."
            )
        if best != principal:
            passos.append(
                "Analise o histórico trimestral de resultado antes de protocolar a mudança: o Lucro Real compensa principalmente quando há prejuízo "
                "contábil consistente em pelo menos três trimestres, pois o retorno ao lucro pode tornar a mudança desvantajosa."
            )
    passos.append("Adapte os sistemas de emissão de NF-e para o destaque separado de CBS e IBS (obrigatório a partir de 2026).")
    if saude:
        passos.append(
            "Implemente controle de fornecedores para aproveitar os créditos de CBS/IBS sobre as compras operacionais (não há crédito sobre o "
            "custo assistencial, já deduzido da base: Art. 303): quanto maior o crédito, menor a carga."
        )
    else:
        passos.append("Implemente controle de fornecedores para aproveitar os créditos de CBS/IBS sobre as compras: quanto maior o crédito, menor a carga.")
    if sobe:
        passos.append(
            "Revise os contratos com clientes: o CBS e o IBS são cobrados 'por fora' (calculados sobre o valor da operação), diferente do ISS atual; "
            "o markup precisará ser ajustado."
        )
    passos.append("Confirme com o contador as alíquotas definitivas de CBS e IBS (os anos seguintes ainda são projeções) e valide o planejamento.")
    return passos


def _pontos_atencao(dados) -> list:
    pts: list = []
    frase = frase_sensibilidade(dados)
    if frase:
        pts.append(("Crédito de entrada", frase))
    pts.append(("Alíquotas provisórias", "O CBS e o IBS usam alíquotas de referência provisórias. Qualquer mudança nelas altera os valores e pode alterar a ordem entre os regimes."))
    pts.append(("IRPJ e CSLL", "São estimados para uma operação mensal típica e mantidos constantes ao longo dos anos, pois a reforma não os altera."))
    lr = dados.regimes.get("lucro_real")
    if lr is not None and not lr.ic_estimavel:
        pts.append(("Despesas não informadas", "Sem as despesas mensais o IRPJ/CSLL do Lucro Real não foi estimado, o que favorece esse regime na comparação."))
    aviso = aviso_regime_especifico(dados)
    if aviso:
        pts.append(("Regime específico", f"{aviso[0]}. {aviso[1]}"))
    alertas = []
    for rg, rgd in dados.regimes.items():
        # o alerta do regime específico já saiu acima, em linguagem de cliente
        if rgd.res.alerta and rgd.res.alerta not in alertas and not (aviso and FRASE_ALERTA_REGIME_ESPECIFICO in rgd.res.alerta):
            alertas.append(rgd.res.alerta)
    for a in alertas[:1]:
        pts.append(("Valores projetados", _ptbr(a).replace("⚠️", "").strip()))
    return pts


def _bloco_passos(dados) -> str:
    itens = ""
    for i, txt in enumerate(_passos(dados), start=1):
        itens += (
            f'<div style="display:flex;align-items:flex-start;gap:10px;margin-bottom:9px">'
            f'<div style="min-width:22px;height:22px;border-radius:50%;background:#0A2540;display:flex;align-items:center;justify-content:center;flex-shrink:0">'
            f'<span style="font-size:9px;font-weight:700;color:white">{i}</span></div>'
            f'<div style="font-size:11px;color:#3D4559;line-height:1.55;padding-top:3px">{_esc(txt)}</div></div>'
        )
    return (
        f'<div><div style="font-size:11px;font-weight:700;color:#0A2540;margin-bottom:10px">Próximos passos recomendados</div>{itens}</div>'
    )


def _bloco_atencao(dados) -> str:
    itens = ""
    for tit, txt in _pontos_atencao(dados):
        itens += (
            f'<div style="padding:8px 0;border-bottom:1px solid #FDE68A">'
            f'<div style="font-size:10px;font-weight:700;color:#92400E">{_esc(tit)}</div>'
            f'<div style="font-size:10px;color:#78350F;line-height:1.6;margin-top:2px">{_esc(txt)}</div></div>'
        )
    return (
        f'<div style="background:#FFFBEB;border:1px solid #FDE68A;border-radius:10px;padding:12px 16px">'
        f'<div style="font-size:9px;font-weight:700;letter-spacing:.10em;text-transform:uppercase;color:#92400E;margin-bottom:2px">Pontos de atenção</div>{itens}</div>'
    )


def p_conclusao(empresa: str, dados) -> list:
    pag1 = _wrap(
        _sec("conclusao", "Conclusão e Recomendação") +
        _recomendacao(dados) +
        _bloco_irpj(dados) +
        _narrativa(dados),
        empresa,
    )
    pag2 = _wrap(
        _sec("conclusao", "Conclusão e Recomendação", cont=True) +
        _bloco_passos(dados) +
        _bloco_atencao(dados),
        empresa,
    )
    return [pag1, pag2]


# ─── Principais conclusões (usado no Resumo Executivo) ────────────────────

def _faixa_anos(trechos: list) -> str:
    partes = []
    for rg, ini, fim in trechos:
        partes.append(f'{_esc(_lbl(rg))} {"em " + str(ini) if ini == fim else "de " + str(ini) + " a " + str(fim)}')
    return ", ".join(partes[:-1]) + " e " + partes[-1] if len(partes) > 1 else partes[0]


def _variacao_anual(dados, delta_mensal: float) -> str:
    anual = dados.anualiza(delta_mensal)
    if abs(anual) < 0.5:
        return "não altera a carga"
    return f'{"aumenta" if anual > 0 else "reduz"} a carga em <strong>{_esc(rs_inteiro(abs(anual)))} por ano</strong>'


def bloco_principais_conclusoes(dados) -> str:
    """Quatro ou cinco frases, todas calculadas, que resumem o estudo para quem lê só a primeira página."""
    principal, best = dados.principal, dados.melhor()
    rp, rb = dados.regimes[principal], dados.regimes[best]
    ano = dados.ano
    itens: list = []

    if best == principal:
        itens.append(
            f'Em {ano}, o <strong>{_esc(_lbl(best))}</strong>, regime atual da empresa, tem a menor carga total: '
            f'{_esc(_pct(rb.pct(rb.carga_novo)))} da receita ({_esc(rs_inteiro(rb.carga_novo))} por mês).'
        )
    else:
        itens.append(
            f'Em {ano}, o regime de menor carga total é o <strong>{_esc(_lbl(best))}</strong>: '
            f'{_esc(_pct(rb.pct(rb.carga_novo)))} da receita, contra {_esc(_pct(rp.pct(rp.carga_novo)))} no {_esc(_lbl(principal))}.'
        )

    if dados.preliminar:
        itens[0] += ' <strong>Resultado preliminar:</strong> as despesas mensais não foram informadas e o IRPJ/CSLL do Lucro Real não entrou na conta.'

    hoje, ref, pleno = rp.pct(rp.carga_atual), rp.pct(rp.carga_novo), rp.pct(rp.carga_pleno)
    if abs(ref - hoje) < 0.005 and abs(pleno - hoje) < 0.005:
        itens.append(f'No {_esc(_lbl(principal))}, a carga total permanece em {_esc(_pct(hoje))} da receita ao longo da transição.')
    elif ano == ANO_PLENO:
        itens.append(f'No {_esc(_lbl(principal))}, a carga total vai de {_esc(_pct(hoje))} da receita hoje para {_esc(_pct(ref))} em {ano}.')
    else:
        itens.append(
            f'No {_esc(_lbl(principal))}, a carga total vai de {_esc(_pct(hoje))} da receita hoje para {_esc(_pct(ref))} em {ano} '
            f'e {_esc(_pct(pleno))} em {ANO_PLENO}, quando a reforma estiver plena.'
        )

    trechos = trechos_melhor(dados.melhor_por_ano())
    if len(trechos) > 1:
        itens.append('O regime de menor carga muda ao longo da transição: ' + _faixa_anos(trechos) + '.')
    else:
        itens.append(f'O {_esc(_lbl(trechos[0][0]))} tem a menor carga em todos os anos da transição (2026 a {ANO_PLENO}).')

    fat = _esc(_br(dados.faturamento_anual)) if dados.faturamento_anual else "a base informada"
    if best == principal:
        itens.append(
            f'Em valores anuais (faturamento de {fat}), a reforma {_variacao_anual(dados, rp.carga_novo - rp.carga_atual)} '
            f'do {_esc(_lbl(principal))} em {ano}.'
        )
    else:
        itens.append(
            f'Frente ao que a empresa paga hoje, em {ano} e em valores anuais (faturamento de {fat}): permanecer no '
            f'{_esc(_lbl(principal))} {_variacao_anual(dados, rp.carga_novo - rp.carga_atual)}; migrar para o '
            f'{_esc(_lbl(best))} {_variacao_anual(dados, rb.carga_novo - rp.carga_atual)}.'
        )

    frase = frase_sensibilidade(dados)
    if frase:
        itens.append(frase)

    lis = "".join(
        f'<div style="display:flex;gap:8px;margin-bottom:5px"><div style="color:#01D1FF;font-weight:800;font-size:10.5px;line-height:1.6">•</div>'
        f'<div style="font-size:10.5px;color:#3D4559;line-height:1.6">{i}</div></div>'
        for i in itens
    )
    return (
        f'<div style="border:1px solid #DCE3EF;border-left:3px solid #01D1FF;border-radius:0 10px 10px 0;padding:11px 15px">'
        f'<div style="font-size:9px;font-weight:700;letter-spacing:.10em;text-transform:uppercase;color:#334E6E;margin-bottom:6px">Principais conclusões</div>'
        f'{lis}</div>'
    )
