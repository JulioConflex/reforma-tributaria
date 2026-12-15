"""
Gerador de estudo tributário em HTML printável (A4).

As páginas são montadas em `gerar_html_estudo` e numeradas automaticamente (ver `estudo_base.numerar`).
Páginas novas ficam em `estudo_pag_graficos.py`, `estudo_pag_conclusao.py`, `estudo_pag_cenarios.py` e `estudo_pag_memoria.py`;
os números vêm de `estudo_dados.py` (mesma base da tela "Regime ideal") e os gráficos de `estudo_graficos.py`.
"""
from datetime import date
from typing import Optional

from ..models.schemas import SimulacaoComProjecaoOutput
from .regras import get_cronograma
from .estudo_base import (  # noqa: F401  (alguns nomes são reexportados para as páginas deste arquivo)
    _esc, _br, _n, _pct, _pct1, _pp, _sinal_br, _ref_plena, _ref_txt, _sufixo_cenario, _ptbr,
    REGIME_LABEL, REGIME_COLOR, LOGO_LIGHT, LOGO_DARK, WM, _LOGO_SRC, _C_SRC,
    _hdr, _ftr, _wrap, _sec, _titulo_simples, numerar, TOK_PG,
)
from .estudo_dados import trechos_melhor
from .operadoras import cooperativa_do_setor
from .estudo_textos import (
    _txt_credito, aviso_regime_especifico, regime_planos_saude, nota_credito_planos_saude, CREDITO_PLANOS_SAUDE,
)
from .estudo_pag_graficos import p_graficos
from .estudo_pag_cenarios import p_cenarios_credito
from .estudo_pag_memoria import p_memoria
from .estudo_pag_conclusao import p_conclusao, bloco_principais_conclusoes
from .estudo_sensibilidade import garantir_sensibilidade

# ─── Page generators ───────────────────────────────────────────────────────

def _p1_capa(empresa: str, r: SimulacaoComProjecaoOutput, today: str) -> str:
    regime = REGIME_LABEL.get(r.regime, r.regime)
    economia = r.economia_ou_acrescimo
    neutro = abs(economia) < 0.005  # carga igual nos dois sistemas (ex.: Simples Nacional sem mudança)
    economia_sinal = "=" if neutro else ("▲" if economia > 0 else "▼")
    economia_cor = "#9BA8C2" if neutro else ("#1A6B3C" if economia < 0 else "#C0392B")
    economia_lbl = "sem alteração" if neutro else ("economia" if economia < 0 else "acréscimo")

    return f'''<div class="page" style="background:#0A2540;display:flex;flex-direction:column;width:794px;height:1122px;position:relative;overflow:hidden">
  <!-- Decorative circles -->
  <svg style="position:absolute;top:-80px;right:-80px;opacity:.08" viewBox="0 0 400 400" width="400"><circle cx="200" cy="200" r="200" fill="#01D1FF"/></svg>
  <svg style="position:absolute;bottom:-120px;left:-60px;opacity:.06" viewBox="0 0 320 320" width="320"><circle cx="160" cy="160" r="160" fill="#01D1FF"/></svg>

  <!-- Top bar -->
  <div style="padding:28px 56px 0;flex-shrink:0;position:relative;z-index:1">{LOGO_LIGHT}</div>

  <!-- Main content -->
  <div style="flex:1;padding:0 56px;display:flex;flex-direction:column;justify-content:center;position:relative;z-index:1">
    <div style="font-size:11px;font-weight:600;letter-spacing:.18em;text-transform:uppercase;color:#01D1FF;margin-bottom:14px">PLANEJAMENTO TRIBUTÁRIO · LC 214/2025</div>
    <div style="font-size:68px;font-weight:800;color:white;letter-spacing:-.04em;line-height:1.05;margin-bottom:8px">Estudo<br>Tributário</div>
    <div style="width:60px;height:4px;background:#E8A838;border-radius:2px;margin-bottom:20px"></div>
    <div style="font-size:17px;color:#8BA3C2;line-height:1.6">Análise comparativa de regimes e impacto<br>da Reforma Tributária, Ano de referência {r.ano}</div>

    <!-- Client info -->
    <div style="margin-top:36px;background:rgba(255,255,255,.07);border-radius:14px;padding:20px 24px;border:1px solid rgba(255,255,255,.12)">
      <div style="display:flex;gap:32px;flex-wrap:wrap">
        <div>
          <div style="font-size:9px;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:#01D1FF;margin-bottom:4px">EMPRESA</div>
          <div style="font-size:14px;font-weight:700;color:white">{_esc(empresa)}</div>
        </div>
        <div>
          <div style="font-size:9px;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:#01D1FF;margin-bottom:4px">REGIME SIMULADO</div>
          <div style="font-size:14px;font-weight:700;color:white">{_esc(regime)}</div>
        </div>
        <div>
          <div style="font-size:9px;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:#01D1FF;margin-bottom:4px">SETOR</div>
          <div style="font-size:14px;font-weight:700;color:white">{_esc(r.setor_nome)}</div>
        </div>
        <div>
          <div style="font-size:9px;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:#01D1FF;margin-bottom:4px">UF</div>
          <div style="font-size:14px;font-weight:700;color:white">{_esc(r.uf)}</div>
        </div>
      </div>
    </div>

    <!-- KPIs -->
    <div style="margin-top:16px;display:flex;gap:12px">
      <div style="flex:1;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.1);border-radius:10px;padding:14px 18px;border-top:3px solid #E8A838">
        <div style="font-size:9px;text-transform:uppercase;letter-spacing:.1em;color:#8BA3C2;margin-bottom:4px">Base da Operação</div>
        <div style="font-size:18px;font-weight:800;color:white">{_br(r.valor_operacao)}</div>
      </div>
      <div style="flex:1;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.1);border-radius:10px;padding:14px 18px;border-top:3px solid #334E6E">
        <div style="font-size:9px;text-transform:uppercase;letter-spacing:.1em;color:#8BA3C2;margin-bottom:4px">Sistema Atual</div>
        <div style="font-size:18px;font-weight:800;color:white">{_pct(r.sistema_atual.percentual_sobre_valor)}</div>
      </div>
      <div style="flex:1;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.1);border-radius:10px;padding:14px 18px;border-top:3px solid #01D1FF">
        <div style="font-size:9px;text-transform:uppercase;letter-spacing:.1em;color:#8BA3C2;margin-bottom:4px">Sistema Novo ({r.ano})</div>
        <div style="font-size:18px;font-weight:800;color:white">{_pct(r.sistema_novo.percentual_sobre_valor)}</div>
      </div>
      <div style="flex:1;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.1);border-radius:10px;padding:14px 18px;border-top:3px solid {economia_cor}">
        <div style="font-size:9px;text-transform:uppercase;letter-spacing:.1em;color:#8BA3C2;margin-bottom:4px">Variação ({economia_lbl})</div>
        <div style="font-size:18px;font-weight:800;color:white;white-space:nowrap">{economia_sinal} {_pct(abs(r.economia_percentual))}</div>
      </div>
    </div>
  </div>

  <!-- Footer -->
  <div style="padding:0 56px 24px;flex-shrink:0;display:flex;justify-content:space-between;align-items:flex-end;position:relative;z-index:1">
    <div style="font-size:9px;color:#4A6080">Curitiba, {today} · Departamento de Planejamento Tributário · conflex.com.br</div>
    <div style="font-size:9px;font-weight:600;color:#8BA3C2">1</div>
  </div>
</div>'''


_DESC_SECAO = {
    "resumo": "Os números principais e o regime recomendado, em uma página.",
    "graficos": "Carga por regime, evolução 2026-2033, composição por tributo, ponte do sistema atual ao novo e impacto anual.",
    "comparativo": "Os regimes elegíveis lado a lado, com a composição do sistema novo.",
    "base_legal": "Normas aplicáveis e premissas do perfil simulado.",
    "dre": "Efeito da reforma no resultado da empresa.",
    "analise": "Tributo a tributo, no sistema atual e no sistema novo, em cada regime.",
    "conclusao": "Recomendação, justificativa e próximos passos.",
    "cenarios": "O que muda no resultado se o crédito de entrada for diferente do estimado.",
    "evolucao": "Carga de cada regime em cada ano da transição.",
    "memoria": "Premissas, fórmulas e passo a passo de cada valor apresentado.",
    "cronograma": "Linha do tempo da transição, de 2026 a 2033.",
    "reforma": "Tributos substituídos, CBS, IBS e Split Payment.",
    "credito": "O que gera e o que não gera crédito de CBS/IBS.",
}


def _p2_sumario(empresa: str, secoes: list) -> str:
    """Sumário gerado a partir das seções que realmente entraram no documento (ver estudo_base.numerar)."""
    rows = ""
    for num, chave, titulo, pg in secoes:
        desc = _DESC_SECAO.get(chave, "")
        rows += (
            f'<div style="margin-bottom:11px">'
            f'<div style="display:flex;align-items:baseline;gap:4px">'
            f'<span style="font-size:10px;font-weight:600;color:#334E6E;min-width:28px">{num}.</span>'
            f'<span style="font-size:12px;font-weight:600;color:#0A2540">{_esc(titulo)}</span>'
            f'<span style="border-bottom:1px dotted #DCE3EF;flex:1;margin:0 8px 3px"></span>'
            f'<span style="font-size:11px;font-weight:600;color:#334E6E">{pg}</span>'
            f'</div>'
            + (f'<div style="font-size:9.5px;color:#9BA8C2;margin:1px 0 0 32px">{_esc(desc)}</div>' if desc else "")
            + f'</div>'
        )

    body = (
        _titulo_simples("Sumário") +
        f'<div style="margin-top:8px">{rows}</div>'
        f'<div style="background:#F5F7FC;border-radius:8px;padding:12px 16px;border:1px solid #DCE3EF;margin-top:8px">'
        f'<div style="font-size:9px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:#334E6E;margin-bottom:4px">Sobre este estudo</div>'
        f'<div style="font-size:10px;color:#6B7592;line-height:1.65">'
        f'Este estudo foi elaborado com base na simulação tributária do Sistema Reforma Tributária Conflex, '
        f'utilizando as premissas informadas para a empresa {_esc(empresa)} e as regras da LC 214/2025. '
        f'As alíquotas de CBS ({_ref_txt(_ref_plena()[0])}) e IBS ({_ref_txt(_ref_plena()[1])}) são provisórias e sujeitas a alteração. '
        f'Os valores projetados têm fins de planejamento e não constituem garantia de resultado.</div></div>'
    )
    return _wrap(body, empresa)


def _aviso_regime_especifico_html(dados) -> str:
    """Aviso, no Resumo, de que o setor tem regime específico que o estudo não reproduz por inteiro (ex.: planos de saúde)."""
    aviso = aviso_regime_especifico(dados, resumido=True)
    if not aviso:
        return ""
    titulo, texto = aviso
    return (
        f'<div style="background:#FFF4E5;border:1px solid #F5C77E;border-left:4px solid #E8A838;border-radius:8px;padding:10px 14px">'
        f'<div style="font-size:9px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:#9A6B00;margin-bottom:3px">'
        f'Atenção: regime específico</div>'
        f'<div style="font-size:10px;color:#6B5700;line-height:1.6"><strong>{_esc(titulo)}.</strong> {_esc(texto)}</div>'
        f'</div>'
    )


def _p3_metricas(empresa: str, r: SimulacaoComProjecaoOutput, comparativo: dict, dados) -> str:
    regime_atual = REGIME_LABEL.get(r.regime, r.regime)
    regime_cor = REGIME_COLOR.get(r.regime, "#0A2540")

    # Regime recomendado: menor carga total (tributos sobre a receita + IRPJ/CSLL da operação),
    # a mesma conta da tela "Regime ideal" (ver estudo_dados).
    best_regime = dados.melhor()
    regime_rec = REGIME_LABEL.get(best_regime, best_regime)
    regime_rec_cor = REGIME_COLOR.get(best_regime, "#0A2540")

    economia_abs = abs(r.economia_ou_acrescimo)
    economia_pct = abs(r.economia_percentual)
    is_economy = r.economia_ou_acrescimo < 0
    neutro = abs(r.economia_ou_acrescimo) < 0.005
    kpi_cor = "#9BA8C2" if neutro else ("#1A6B3C" if is_economy else "#C0392B")
    kpi_sinal = "=" if neutro else ("▼" if is_economy else "▲")
    kpi_tit = "Sem alteração" if neutro else ("Economia" if is_economy else "Acréscimo")
    kpi_sub = "Igual ao sistema atual" if neutro else (("Redução" if is_economy else "Aumento") + " em relação ao sistema atual")

    intro = (
        f'<div style="font-size:11px;color:#3D4559;line-height:1.7;background:#F5F7FC;border-radius:8px;padding:12px 16px;border:1px solid #DCE3EF">'
        f'Este estudo analisa o impacto da <strong style="color:#0A2540">Reforma Tributária (LC 214/2025)</strong> sobre as operações de '
        f'<strong style="color:#0A2540">{_esc(empresa)}</strong>, simulado no regime de <strong style="color:#0A2540">{_esc(regime_atual)}</strong>, '
        f'setor <strong style="color:#0A2540">{_esc(r.setor_nome)}</strong>, para o ano de referência <strong style="color:#0A2540">{r.ano}</strong>. '
        f'O <em>Sistema Atual</em> representa os tributos sobre a receita vigentes hoje (PIS/COFINS e ISS/ICMS, ou o DAS no Simples e no MEI). '
        f'O <em>Sistema Novo</em> estima a carga após a entrada do IBS e da CBS, conforme cronograma da reforma. '
        f'O IRPJ e a CSLL, que a reforma não altera, são somados na comparação entre regimes (carga total).'
        f'</div>'
    )

    kpi_row = (
        f'<div style="display:flex;gap:10px">'
        f'<div style="flex:1;border:1px solid #DCE3EF;border-radius:10px;padding:12px 14px;border-top:3px solid #334E6E">'
        f'<div style="font-size:9px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:#9BA8C2;margin-bottom:3px">Base da Operação</div>'
        f'<div style="font-size:9px;color:#C4CCE0;margin-bottom:5px">Valor mensal utilizado como base de cálculo</div>'
        f'<div style="font-size:17px;font-weight:800;color:#0A2540">{_br(r.valor_operacao)}</div></div>'
        f'<div style="flex:1;border:1px solid #DCE3EF;border-radius:10px;padding:12px 14px;border-top:3px solid {regime_cor}">'
        f'<div style="font-size:9px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:#9BA8C2;margin-bottom:3px">Sistema Atual</div>'
        f'<div style="font-size:9px;color:#C4CCE0;margin-bottom:5px">Tributos sobre a receita devidos hoje</div>'
        f'<div style="font-size:17px;font-weight:800;color:#0A2540">{_br(r.sistema_atual.total)}</div>'
        f'<div style="font-size:10px;color:#9BA8C2;margin-top:2px">{_pct(r.sistema_atual.percentual_sobre_valor)} do faturamento</div></div>'
        f'<div style="flex:1;border:1px solid #DCE3EF;border-radius:10px;padding:12px 14px;border-top:3px solid #01D1FF">'
        f'<div style="font-size:9px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:#9BA8C2;margin-bottom:3px">Sistema Novo ({r.ano})</div>'
        f'<div style="font-size:9px;color:#C4CCE0;margin-bottom:5px">Estimativa com IBS + CBS após a reforma</div>'
        f'<div style="font-size:17px;font-weight:800;color:#0A2540">{_br(r.sistema_novo.total)}</div>'
        f'<div style="font-size:10px;color:#9BA8C2;margin-top:2px">{_pct(r.sistema_novo.percentual_sobre_valor)} do faturamento</div></div>'
        f'<div style="flex:1;border:1px solid #DCE3EF;border-radius:10px;padding:12px 14px;border-top:3px solid {kpi_cor}">'
        f'<div style="font-size:9px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:#9BA8C2;margin-bottom:3px">{kpi_tit}</div>'
        f'<div style="font-size:9px;color:#C4CCE0;margin-bottom:5px">{kpi_sub}</div>'
        f'<div style="font-size:17px;font-weight:800;color:{kpi_cor};white-space:nowrap">{kpi_sinal} {_br(economia_abs)}</div>'
        f'<div style="font-size:10px;color:#9BA8C2;margin-top:2px">{_pct(economia_pct)} da carga atual</div></div>'
        f'</div>'
    )

    regime_cards = (
        f'<div style="display:flex;gap:10px">'
        f'<div style="flex:1;border:1px solid #DCE3EF;border-radius:10px;padding:14px 16px">'
        f'<div style="font-size:9px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:#9BA8C2;margin-bottom:3px">Regime Simulado</div>'
        f'<div style="font-size:9px;color:#C4CCE0;margin-bottom:5px">Regime tributário atual da empresa, conforme informado</div>'
        f'<div style="font-size:14px;font-weight:700;color:#0A2540">{_esc(regime_atual)}</div></div>'
        f'<div style="flex:1;border:1px solid #DCE3EF;border-radius:10px;padding:14px 16px;background:#EDF7F2;border-color:#B6E0C8">'
        f'<div style="font-size:9px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:#2E7D52;margin-bottom:3px">Regime Recomendado</div>'
        f'<div style="font-size:9px;color:#6BAF8A;margin-bottom:5px">Regime com menor carga tributária estimada no sistema novo</div>'
        f'<div style="font-size:14px;font-weight:700;color:#0A2540">{_esc(regime_rec)}</div>'
        f'<div style="font-size:10px;color:{"#9A6B00" if dados.preliminar else "#2E7D52"};margin-top:4px">{"Resultado preliminar: informe as despesas mensais para confirmar." if dados.preliminar else ("Mesmo regime atual: nenhuma mudança necessária." if best_regime == r.regime else "Recomenda-se avaliar migração de regime antes de 2027.")}</div></div>'
        f'</div>'
    )

    mc = r.memoria_calculo
    mc_note = ""
    if mc:
        mc_note = (
            f'<div style="background:#FFFBF0;border-left:3px solid #E8A838;border-radius:0 8px 8px 0;padding:10px 14px">'
            f'<div style="font-size:9px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:#9A6B00;margin-bottom:3px">Premissas utilizadas no cálculo</div>'
            f'<div style="font-size:10px;color:#6B5700;line-height:1.7">'
            f'<strong>Crédito de entrada:</strong> {_txt_credito(dados)} · '
            f'<strong>CBS:</strong> {_pct(mc.cbs_percentual * 100)} · <strong>IBS:</strong> {_pct(mc.ibs_percentual * 100)} (alíquotas provisórias) · '
            f'<strong>Redução setorial:</strong> {_pct(mc.reducao_setor * 100)}{_sufixo_cenario(mc)} · <strong>UF:</strong> {_esc(r.uf)} · <strong>Setor:</strong> {_esc(r.setor_nome)}'
            + (f' · <strong>Eventos pagos:</strong> {_br(mc.eventos_pagos_mensais)} por mês' if mc.eventos_pagos_mensais else '')
            + (' · <strong>Operadora cooperativa:</strong> sim' if mc.cooperativa else '') +
            f'</div></div>'
        )

    # Performance financeira estimada
    perf_html = ""
    if mc and mc.faturamento_mensal:
        fat_pf   = mc.faturamento_mensal
        desp_pf  = mc.despesas_mensais
        irpj_mes = dados.regimes[r.regime].ic_op      # IRPJ/CSLL da operação, igual ao da tela (0 no Simples/MEI)
        imp_pf = r.sistema_atual.total + irpj_mes
        rot_trib = (
            "(-) DAS (inclui IRPJ/CSLL)" if r.regime in ("simples_nacional", "mei")
            else "(-) Tributos atuais (sobre a receita + IRPJ/CSLL)" if irpj_mes > 0
            else "(-) Tributos atuais (sobre a receita)"
        )

        def _tr(lbl: str, val: str, bold: bool = False, vermelho: bool = False, border_top: bool = False) -> str:
            cor = "#C0392B" if vermelho else ("#0A2540" if bold else "#3D4559")
            fw  = "700" if bold else "400"
            bt  = "border-top:2px solid #0A2540;" if border_top else ""
            return (
                f'<tr>'
                f'<td style="padding:5px 10px;font-size:10px;color:{cor};font-weight:{fw};{bt}border-bottom:1px solid #F0F3F8">{lbl}</td>'
                f'<td style="padding:5px 10px;font-size:10px;color:{cor};font-weight:{fw};text-align:right;{bt}border-bottom:1px solid #F0F3F8;font-variant-numeric:tabular-nums">{val}</td>'
                f'</tr>'
            )

        rows_pf  = _tr("Receita Operacional (mensal)", _br(fat_pf))
        if desp_pf:
            rows_pf += _tr("(-) Despesas estimadas", f"({_br(desp_pf)})", vermelho=True)
        rows_pf += _tr(rot_trib, f"({_br(imp_pf)})", vermelho=True)
        if desp_pf:
            resultado_pf = fat_pf - desp_pf - imp_pf
            margem_pf    = resultado_pf / fat_pf * 100 if fat_pf else 0.0
            vermelho_res = resultado_pf < 0
            rows_pf += _tr("Resultado líquido estimado", _br(resultado_pf), bold=True, vermelho=vermelho_res, border_top=True)
            rows_pf += _tr("Margem líquida estimada", _pct(margem_pf), bold=True, vermelho=vermelho_res)

        perf_html = (
            f'<div style="margin-top:12px;border:1px solid #DCE3EF;border-radius:10px;overflow:hidden">'
            f'<div style="background:#0A2540;padding:8px 10px">'
            f'<div style="font-size:9px;font-weight:700;letter-spacing:.10em;text-transform:uppercase;color:#8BA3C2">Performance Financeira Estimada</div>'
            f'<div style="font-size:9px;color:#4A6080;margin-top:1px">Base mensal · premissas informadas no simulador · valores estimados</div>'
            f'</div>'
            f'<table style="width:100%;border-collapse:collapse"><tbody>{rows_pf}</tbody></table>'
            f'</div>'
        )

    body = _sec("resumo", "Resumo Executivo", f"Regime: {regime_atual} · Setor: {r.setor_nome} · Ano de referência: {r.ano}") + intro + _aviso_regime_especifico_html(dados) + kpi_row + regime_cards + bloco_principais_conclusoes(dados) + mc_note + perf_html
    return _wrap(body, empresa)


def _linha_tributo(d, valor_op: float, pad: str, com_pct: bool, valor_negrito: bool) -> str:
    """
    Linha de tributo das tabelas de composição. Linhas informativas (base de cálculo do CBS/IBS, CBS simbólica,
    tributo já incluído no DAS) não são tributos devidos: aparecem esmaecidas, entre parênteses e sem % do faturamento,
    para não parecerem parte do total.
    """
    base = f"font-size:10px;padding:{pad};border-bottom:1px solid #F0F3F8;"
    num = "text-align:right;font-variant-numeric:tabular-nums;"
    mudo = "color:#9BA8C2;font-style:italic;"
    vazio = f'<td style="{base}{num}"></td>'
    if d.separador:
        cels = (
            f'<td style="{base}{mudo}">{_esc(_ptbr(d.nome))}</td>{vazio}'
            f'<td style="{base}{num}{mudo}">{_n(d.valor)}</td>'
        )
    elif d.informativo:
        cels = (
            f'<td style="{base}{mudo}">{_esc(_ptbr(d.nome))}</td>'
            f'<td style="{base}{num}{mudo}">{_pct(d.aliquota_aplicada)}</td>'
            f'<td style="{base}{num}{mudo}">({_n(d.valor)})</td>'
        )
    else:
        peso = "font-weight:600;" if valor_negrito else ""
        cels = (
            f'<td style="{base}color:#6B7592">{_esc(_ptbr(d.nome))}</td>'
            f'<td style="{base}{num}">{_pct(d.aliquota_aplicada)}</td>'
            f'<td style="{base}{num}{peso}">{_n(d.valor)}</td>'
        )
    if com_pct:
        if d.separador or d.informativo:
            cels += vazio
        else:
            cels += f'<td style="{base}{num}">{_pct(d.valor / valor_op * 100 if valor_op else 0)}</td>'
    return f"<tr>{cels}</tr>"


def _p5_comparativo(empresa: str, r: SimulacaoComProjecaoOutput, comparativo: dict, dados) -> str:
    regimes_order = ["lucro_real", "lucro_presumido", "simples_nacional", "mei"]
    all_results = {r.regime: r}
    all_results.update(comparativo)
    melhor = dados.melhor()

    def _regime_badge(rg: str) -> str:
        cor = REGIME_COLOR.get(rg, "#334E6E")
        return f'<span style="display:inline-block;padding:2px 7px;background:{cor}20;border-radius:3px;font-size:9px;font-weight:600;color:{cor}">{REGIME_LABEL.get(rg, rg)}</span>'

    def _celula(valor: float, pct: float, destaque: bool = False, cor: str = "") -> str:
        cor_css = f"color:{cor};" if cor else ""
        peso = "font-weight:700;" if destaque else "font-weight:600;"
        return (
            f'<td class="r"><div style="{peso}{cor_css}">{_n(valor)}</div>'
            f'<div style="font-size:9px;color:#9BA8C2;font-weight:400">{_pct(pct)}</div></td>'
        )

    # Tabela comparativa: tributos sobre a receita (atual e novo) + IRPJ/CSLL = carga total, que é o
    # critério da recomendação (o mesmo da tela "Regime ideal").
    thead = (
        f'<tr>'
        f'<th style="text-align:left;width:140px">Regime</th>'
        f'<th class="r">Atual</th>'
        f'<th class="r">Novo</th>'
        f'<th class="r">Variação</th>'
        f'<th class="r">IRPJ/CSLL</th>'
        f'<th class="r">Carga total no novo</th>'
        f'</tr>'
    )
    tbody = ""
    for rg in regimes_order:
        if rg not in all_results:
            continue
        res = all_results[rg]
        rgd = dados.regimes[rg]
        var = res.economia_ou_acrescimo
        var_pct = res.economia_percentual
        is_eco = var < 0
        var_cor = "#1A6B3C" if is_eco else "#C0392B"
        if abs(var) < 0.005:
            var_cel = '<td class="r" style="font-size:9px;color:#9BA8C2;white-space:nowrap">sem variação</td>'
        else:
            var_cel = f'<td class="r" style="font-weight:700;color:{var_cor};white-space:nowrap">{"▼" if is_eco else "▲"} {_pct(abs(var_pct))}</td>'
        is_this = rg == r.regime
        is_best = rg == melhor
        highlight = 'style="background:#F5FFFE"' if is_this else ""
        if rg in ("simples_nacional", "mei"):
            ic_cel = '<td class="r" style="font-size:9px;color:#9BA8C2">no DAS</td>'
        elif not rgd.ic_estimavel:
            ic_cel = '<td class="r" style="font-size:9px;color:#C0392B">não estimado</td>'
        else:
            ic_cel = _celula(rgd.ic_op, rgd.pct(rgd.ic_op))
        marca = '<div style="font-size:8px;font-weight:700;color:#1A6B3C;margin-top:3px">★ menor carga total</div>' if is_best else ""
        tbody += (
            f'<tr {highlight}>'
            f'<td style="font-weight:{"700" if is_this else "500"};color:#0A2540">{_regime_badge(rg)}{marca}</td>'
            f'{_celula(res.sistema_atual.total, res.sistema_atual.percentual_sobre_valor)}'
            f'{_celula(res.sistema_novo.total, res.sistema_novo.percentual_sobre_valor)}'
            f'{var_cel}'
            f'{ic_cel}'
            f'{_celula(rgd.carga_novo, rgd.pct(rgd.carga_novo), destaque=True, cor="#0A2540")}'
            f'</tr>'
        )
    aviso_lr = ""
    lr_rg = dados.regimes.get("lucro_real")
    if lr_rg is not None and not lr_rg.ic_estimavel:
        aviso_lr = (
            '<div style="font-size:10px;color:#9A3412;background:#FFF4E5;border-left:3px solid #E8A838;'
            'border-radius:0 8px 8px 0;padding:8px 12px;line-height:1.6">'
            '<strong>Atenção:</strong> as despesas mensais não foram informadas, então o IRPJ/CSLL do Lucro Real '
            'não pôde ser estimado e ficou de fora da carga total. Isso favorece o Lucro Real na comparação. '
            'Informe as despesas no simulador para um comparativo completo.</div>'
        )

    table_css = (
        '<style>table.cmp{width:100%;border-collapse:collapse}'
        'table.cmp th{font-size:9px;font-weight:600;letter-spacing:.07em;text-transform:uppercase;color:#9BA8C2;padding:7px 10px;border-bottom:2px solid #DCE3EF;text-align:left}'
        'table.cmp th.r{text-align:right}'
        'table.cmp td{font-size:11px;padding:9px 10px;border-bottom:1px solid #F0F3F8;font-variant-numeric:tabular-nums}'
        'table.cmp td.r{text-align:right}</style>'
    )

    # Detail tables for each regime in the new system
    detail_rows = ""
    for rg in regimes_order:
        if rg not in all_results:
            continue
        res = all_results[rg]
        cor = REGIME_COLOR.get(rg, "#334E6E")
        lbl = REGIME_LABEL.get(rg, rg)
        rows_d = ""
        for d in res.sistema_novo.detalhes:
            rows_d += _linha_tributo(d, res.valor_operacao, "5px 10px", com_pct=False, valor_negrito=True)
        rows_d += (
            f'<tr style="background:#F5F7FC;font-weight:700"><td style="font-size:10px;padding:5px 10px;color:#0A2540">Total</td><td></td>'
            f'<td style="text-align:right;font-size:10px;padding:5px 10px;color:{cor};font-variant-numeric:tabular-nums">{_n(res.sistema_novo.total)}</td></tr>'
        )
        detail_rows += (
            f'<div style="border:1px solid #DCE3EF;border-radius:8px;overflow:hidden;border-left:3px solid {cor}">'
            f'<div style="padding:7px 12px;background:#F9FAFB;font-size:10px;font-weight:700;color:{cor}">{_esc(lbl)}'
            f'<span style="font-weight:400;color:#9BA8C2;margin-left:8px">{_pct(res.sistema_novo.percentual_sobre_valor)} da operação</span></div>'
            f'<table style="width:100%;border-collapse:collapse">'
            f'<thead><tr>'
            f'<th style="font-size:8px;text-transform:uppercase;color:#9BA8C2;padding:5px 10px;border-bottom:1px solid #DCE3EF;text-align:left">Tributo</th>'
            f'<th style="font-size:8px;text-transform:uppercase;color:#9BA8C2;padding:5px 10px;border-bottom:1px solid #DCE3EF;text-align:right">Alíq.</th>'
            f'<th style="font-size:8px;text-transform:uppercase;color:#9BA8C2;padding:5px 10px;border-bottom:1px solid #DCE3EF;text-align:right">R$</th>'
            f'</tr></thead>'
            f'<tbody>{rows_d}</tbody></table></div>'
        )

    body = (
        table_css +
        _sec("comparativo", "Comparativo de Regimes", f"Base: {_br(r.valor_operacao)} · Ano: {r.ano}") +
        f'<div style="font-size:9.5px;color:#6B7592;line-height:1.5">Valores em R$ por mês; abaixo de cada valor, o percentual da receita. '
        f'A <strong>carga total</strong> soma os tributos sobre a receita do sistema novo com o IRPJ e a CSLL, e é o critério da recomendação.</div>' +
        f'<table class="cmp"><thead>{thead}</thead><tbody>{tbody}</tbody></table>' +
        aviso_lr +
        f'<div style="font-size:10px;font-weight:700;color:#0A2540;margin-top:4px;margin-bottom:8px">Composição do Sistema Novo por Regime</div>' +
        f'<div style="display:flex;flex-direction:column;gap:6px">{detail_rows}</div>'
    )
    return _wrap(body, empresa)


def _p6_base_legal(empresa: str, r: SimulacaoComProjecaoOutput, dados) -> str:
    mc = r.memoria_calculo
    ent = dados.regimes[r.regime].entrada
    legal_rows = (
        f'<tr><td style="color:#C0392B;font-weight:600">PIS / COFINS</td><td>CBS, Contribuição sobre Bens e Serviços</td><td style="font-size:10px;color:#1A6B3C">Substituído</td><td style="font-size:10px">Lei 9.718/98 → LC 214/2025</td></tr>'
        f'<tr><td style="color:#C0392B;font-weight:600">ISS</td><td>IBS, Imposto sobre Bens e Serviços</td><td style="font-size:10px;color:#1A6B3C">Substituído</td><td style="font-size:10px">LC 116/2003 → LC 214/2025</td></tr>'
        f'<tr><td style="color:#334E6E;font-weight:500">IRPJ / CSLL</td><td>Mantido, incide sobre o lucro</td><td style="font-size:10px;color:#9BA8C2">Vigente</td><td style="font-size:10px">Lei 9.249/95 / Lei 7.689/88</td></tr>'
        f'<tr><td style="color:#334E6E;font-weight:500">IBS</td><td>Alíquota provisória: {_pct((mc.ibs_percentual * 100) if mc else _ref_plena()[1])}</td><td style="font-size:10px;color:#E8A838">Provisória</td><td style="font-size:10px">Comitê Gestor / Senado</td></tr>'
        f'<tr><td style="color:#334E6E;font-weight:500">CBS</td><td>Alíquota provisória: {_pct((mc.cbs_percentual * 100) if mc else _ref_plena()[0])}</td><td style="font-size:10px;color:#E8A838">Provisória</td><td style="font-size:10px">Resolução Senado Federal</td></tr>'
    )

    profile_items = [
        ("Empresa", _esc(empresa)),
        ("Regime tributário", _esc(REGIME_LABEL.get(r.regime, r.regime))),
        ("Setor", _esc(r.setor_nome)),
        ("UF", _esc(r.uf)),
        ("Base da operação", _br(r.valor_operacao)),
        ("Ano de referência", str(r.ano)),
    ]
    if dados.faturamento_anual:
        profile_items.append(("Faturamento anual", _br(dados.faturamento_anual)))
    if mc:
        if mc.faturamento_mensal:
            profile_items.append(("Faturamento mensal (base)", _br(mc.faturamento_mensal)))
        if mc.despesas_mensais:
            profile_items.append(("Despesas mensais", _br(mc.despesas_mensais)))
        if ent.folha_pagamento_mensal:
            profile_items.append(("Folha de pagamento mensal", _br(ent.folha_pagamento_mensal)))
        profile_items.append(("Crédito de entrada", _txt_credito(dados)))
        profile_items.append(("Redução setorial", _pct(mc.reducao_setor * 100) + _sufixo_cenario(mc)))

    profile_rows = "".join(
        f'<tr><td style="color:#9BA8C2">{lbl}</td><td style="font-weight:600;color:#0A2540">{val}</td></tr>'
        for lbl, val in profile_items
    )

    body = (
        _sec("base_legal", "Base Legal e Perfil Financeiro") +
        f'<div>'
        f'<div style="font-size:10px;font-weight:700;color:#0A2540;margin-bottom:6px">Base Legal, Tributos da Reforma</div>'
        f'<table style="width:100%;border-collapse:collapse">'
        f'<thead><tr>'
        f'<th style="font-size:9px;font-weight:600;text-transform:uppercase;letter-spacing:.07em;color:#9BA8C2;padding:7px 10px;border-bottom:2px solid #DCE3EF;text-align:left;width:130px">Tributo</th>'
        f'<th style="font-size:9px;font-weight:600;text-transform:uppercase;letter-spacing:.07em;color:#9BA8C2;padding:7px 10px;border-bottom:2px solid #DCE3EF;text-align:left">Descrição</th>'
        f'<th style="font-size:9px;font-weight:600;text-transform:uppercase;letter-spacing:.07em;color:#9BA8C2;padding:7px 10px;border-bottom:2px solid #DCE3EF;text-align:left;width:90px">Status</th>'
        f'<th style="font-size:9px;font-weight:600;text-transform:uppercase;letter-spacing:.07em;color:#9BA8C2;padding:7px 10px;border-bottom:2px solid #DCE3EF;text-align:left">Norma</th>'
        f'</tr></thead>'
        f'<tbody style="font-size:11px">{legal_rows}</tbody></table></div>' +
        f'<div>'
        f'<div style="font-size:10px;font-weight:700;color:#0A2540;margin-bottom:6px">Perfil da Simulação</div>'
        f'<table style="width:100%;border-collapse:collapse">'
        f'<tbody style="font-size:11px">{profile_rows}</tbody></table></div>'
    )
    return _wrap(body, empresa)


def _p7_dre(empresa: str, r: SimulacaoComProjecaoOutput, comparativo: dict, dados) -> str:
    val = r.valor_operacao
    mc = r.memoria_calculo
    desp = mc.despesas_mensais if mc and mc.despesas_mensais else val * 0.6
    desp_nota = "informado" if mc and mc.despesas_mensais else "estimativa 60% da receita"

    # Regime recomendado: o mesmo critério da conclusão (menor carga total, igual à tela)
    best = dados.melhor()

    def _build_dre_table(res: SimulacaoComProjecaoOutput, despesas: float) -> str:
        trib_atual = sum(
            d.valor for d in res.sistema_atual.detalhes
            if "IRPJ" not in d.nome and "CSLL" not in d.nome and "adicional" not in d.nome.lower()
        )
        # IRPJ/CSLL da operação: o mesmo valor usado na comparação de regimes (e na tela). No Lucro Real
        # sem despesas informadas, a DRE usa a despesa assumida acima para estimá-lo.
        rg_dre = dados.regimes.get(res.regime)
        if rg_dre is None:
            irpjcsll_atual = 0.0
        elif rg_dre.ic_estimavel:
            irpjcsll_atual = rg_dre.ic_op
        else:
            irpjcsll_atual = rg_dre.ic_com_despesas(despesas)

        trib_novo = res.sistema_novo.total
        rl_atual = val - trib_atual
        rl_novo  = val - trib_novo
        lajir_atual = rl_atual - despesas
        lajir_novo  = rl_novo  - despesas

        # A reforma não altera IRPJ/CSLL: mesmo valor nos dois sistemas
        irpjcsll_novo = irpjcsll_atual

        res_atual = lajir_atual - irpjcsll_atual
        res_novo  = lajir_novo  - irpjcsll_novo

        def _drow(label: str, v1: float, v2: float, style: str = "", bold: bool = False) -> str:
            wt = "font-weight:700;" if bold else ""
            sign1 = "−" if v1 < 0 else ""
            sign2 = "−" if v2 < 0 else ""
            diff = v2 - v1
            diff_cor = "#1A6B3C" if diff > 0 else "#C0392B" if diff < 0 else "#9BA8C2"
            return (
                f'<tr style="border-bottom:1px solid #F0F3F8;{style}">'
                f'<td style="font-size:10px;padding:7px 0;color:#3D4559;{wt}">{_esc(label)}</td>'
                f'<td style="font-size:10px;padding:7px 10px;text-align:right;{wt};font-variant-numeric:tabular-nums">{sign1}{_n(abs(v1))}</td>'
                f'<td style="font-size:10px;padding:7px 10px;text-align:right;{wt};font-variant-numeric:tabular-nums">{sign2}{_n(abs(v2))}</td>'
                f'<td style="font-size:10px;padding:7px 0;text-align:right;font-weight:600;color:{diff_cor};font-variant-numeric:tabular-nums">{"+" if diff > 0 else ""}{_n(diff)}</td>'
                f'</tr>'
            )

        rows = (
            _drow("Receita Bruta", val, val) +
            _drow("(−) Tributos sobre Receita", -trib_atual, -trib_novo) +
            _drow("(=) Receita Líquida", rl_atual, rl_novo, bold=True) +
            _drow("(−) Despesas Operacionais", -despesas, -despesas) +
            _drow("(=) LAJIR", lajir_atual, lajir_novo, bold=True) +
            _drow("(−) IRPJ / CSLL", -irpjcsll_atual, -irpjcsll_novo) +
            _drow("(=) Resultado Líquido", res_atual, res_novo, style="border-bottom:2px solid #0A2540", bold=True)
        )
        return (
            f'<table style="width:100%;border-collapse:collapse">'
            f'<thead><tr>'
            f'<th style="font-size:9px;text-transform:uppercase;letter-spacing:.07em;color:#9BA8C2;padding:7px 0;border-bottom:2px solid #DCE3EF;text-align:left">Item</th>'
            f'<th style="font-size:9px;text-transform:uppercase;letter-spacing:.07em;color:#9BA8C2;padding:7px 10px;border-bottom:2px solid #DCE3EF;text-align:right;width:140px">Sistema Atual (R$)</th>'
            f'<th style="font-size:9px;text-transform:uppercase;letter-spacing:.07em;color:#9BA8C2;padding:7px 10px;border-bottom:2px solid #DCE3EF;text-align:right;width:140px">Sistema Novo (R$)</th>'
            f'<th style="font-size:9px;text-transform:uppercase;letter-spacing:.07em;color:#9BA8C2;padding:7px 0;border-bottom:2px solid #DCE3EF;text-align:right;width:100px">Variação</th>'
            f'</tr></thead>'
            f'<tbody>{rows}</tbody></table>'
        )

    # DRE do regime simulado
    lbl_atual = REGIME_LABEL.get(r.regime, r.regime)
    table_atual = (
        f'<div style="font-size:10px;font-weight:700;color:#0A2540;margin-bottom:6px">{_esc(lbl_atual)}</div>'
        + _build_dre_table(r, desp)
    )

    # DRE do regime recomendado (se diferente)
    table_best = ""
    if best != r.regime and best in comparativo:
        best_res = comparativo[best]
        lbl_best = REGIME_LABEL.get(best, best)
        cor_best = REGIME_COLOR.get(best, "#0A2540")
        table_best = (
            f'<div style="margin-top:18px">'
            f'<div style="display:flex;align-items:center;gap:8px;margin-bottom:6px">'
            f'<span style="font-size:10px;font-weight:700;color:{cor_best}">{_esc(lbl_best)}</span>'
            f'<span style="font-size:9px;background:{cor_best};color:white;border-radius:4px;padding:1px 6px;font-weight:600">RECOMENDADO</span>'
            f'</div>'
            + _build_dre_table(best_res, desp)
            + f'</div>'
        )

    note = (
        f'<div style="background:#F5F7FC;border-radius:8px;padding:10px 14px;border:1px solid #DCE3EF;margin-top:12px">'
        f'<div style="font-size:9px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:#334E6E;margin-bottom:3px">Nota metodológica</div>'
        f'<div style="font-size:9px;color:#6B7592;line-height:1.6">'
        f'Despesas operacionais estimadas em {_br(desp)} ({_esc(desp_nota)}). '
        f'IRPJ/CSLL calculados sobre o lucro efetivo (Lucro Real) ou sobre base presumida. '
        f'Resultado para fins de planejamento tributário; não substitui demonstração contábil oficial.</div></div>'
    )

    body = _sec("dre", "DRE, Impacto da Reforma Tributária", f"Base: {_br(r.valor_operacao)}") + table_atual + table_best + note
    return _wrap(body, empresa)


def _p8_analise(empresa: str, r: SimulacaoComProjecaoOutput, comparativo: dict, dados) -> str:
    regimes_order = ["lucro_real", "lucro_presumido", "simples_nacional", "mei"]
    all_results = {r.regime: r}
    all_results.update(comparativo)

    sections = ""
    for rg in regimes_order:
        if rg not in all_results:
            continue
        res = all_results[rg]
        cor = REGIME_COLOR.get(rg, "#334E6E")
        lbl = REGIME_LABEL.get(rg, rg)
        is_this = rg == r.regime
        highlight_bg = "#F9FAFB" if is_this else ""
        this_note = ' <span style="font-size:9px;color:#9BA8C2">(regime simulado)</span>' if is_this else ""

        rows_atual = ""
        for d in res.sistema_atual.detalhes:
            rows_atual += _linha_tributo(d, res.valor_operacao, "5px 8px", com_pct=True, valor_negrito=False)
        rows_atual += (
            f'<tr style="font-weight:700;background:#F5F7FC">'
            f'<td style="font-size:10px;padding:5px 8px;color:#0A2540">Total atual</td>'
            f'<td></td>'
            f'<td style="text-align:right;font-size:10px;padding:5px 8px;color:{cor};font-variant-numeric:tabular-nums">{_n(res.sistema_atual.total)}</td>'
            f'<td style="text-align:right;font-size:10px;padding:5px 8px;color:{cor};font-variant-numeric:tabular-nums">{_pct(res.sistema_atual.percentual_sobre_valor)}</td></tr>'
        )

        rows_novo = ""
        for d in res.sistema_novo.detalhes:
            rows_novo += _linha_tributo(d, res.valor_operacao, "5px 8px", com_pct=True, valor_negrito=False)
        rows_novo += (
            f'<tr style="font-weight:700;background:#F5F7FC">'
            f'<td style="font-size:10px;padding:5px 8px;color:#0A2540">Total novo</td>'
            f'<td></td>'
            f'<td style="text-align:right;font-size:10px;padding:5px 8px;color:{cor};font-variant-numeric:tabular-nums">{_n(res.sistema_novo.total)}</td>'
            f'<td style="text-align:right;font-size:10px;padding:5px 8px;color:{cor};font-variant-numeric:tabular-nums">{_pct(res.sistema_novo.percentual_sobre_valor)}</td></tr>'
        )

        col_hdr = (
            f'<thead><tr>'
            f'<th style="font-size:8px;text-transform:uppercase;letter-spacing:.06em;color:#9BA8C2;padding:5px 8px;border-bottom:1px solid #DCE3EF;text-align:left">Tributo</th>'
            f'<th style="font-size:8px;text-transform:uppercase;letter-spacing:.06em;color:#9BA8C2;padding:5px 8px;border-bottom:1px solid #DCE3EF;text-align:right">Alíq.</th>'
            f'<th style="font-size:8px;text-transform:uppercase;letter-spacing:.06em;color:#9BA8C2;padding:5px 8px;border-bottom:1px solid #DCE3EF;text-align:right">R$</th>'
            f'<th style="font-size:8px;text-transform:uppercase;letter-spacing:.06em;color:#9BA8C2;padding:5px 8px;border-bottom:1px solid #DCE3EF;text-align:right">% fat.</th>'
            f'</tr></thead>'
        )

        sections += (
            f'<div style="border:1px solid #DCE3EF;border-radius:8px;overflow:hidden;border-left:3px solid {cor};background:{highlight_bg}">'
            f'<div style="padding:8px 12px;display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid #DCE3EF">'
            f'<span style="font-size:10px;font-weight:700;color:{cor}">{_esc(lbl)}{this_note}</span>'
            f'<span style="font-size:10px;font-weight:600;color:#0A2540">{_br(res.sistema_novo.total)} no sistema novo ({_pct(res.sistema_novo.percentual_sobre_valor)})</span>'
            f'</div>'
            f'<div style="display:flex">'
            f'<div style="flex:1;border-right:1px solid #F0F3F8">'
            f'<div style="font-size:9px;text-transform:uppercase;letter-spacing:.07em;color:#9BA8C2;padding:5px 10px;background:#FAFAFA;border-bottom:1px solid #F0F3F8">Sistema atual</div>'
            f'<table style="width:100%;border-collapse:collapse">{col_hdr}<tbody>{rows_atual}</tbody></table></div>'
            f'<div style="flex:1">'
            f'<div style="font-size:9px;text-transform:uppercase;letter-spacing:.07em;color:#01D1FF;padding:5px 10px;background:#F5FFFE;border-bottom:1px solid #F0F3F8">Sistema novo</div>'
            f'<table style="width:100%;border-collapse:collapse">{col_hdr}<tbody>{rows_novo}</tbody></table></div>'
            f'</div></div>'
        )

    body = _sec("analise", "Análise Detalhada por Regime", f"Base de cálculo: {_br(r.valor_operacao)}") + sections
    return _wrap(body, empresa)


def _p10_evolucao(empresa: str, r: SimulacaoComProjecaoOutput, comparativo: dict, dados) -> str:
    proj = r.projecao_2026_2033
    if not proj:
        return _wrap(_sec("evolucao", "Evolução da Carga (2026-2033)", "Dados de projeção não disponíveis"), empresa)

    anos = [p.ano for p in proj]
    regimes_avail = list(dados.regimes.keys())
    cargas = {rg: {a: dados.regimes[rg].carga_ano(a) for a in anos} for rg in regimes_avail}
    melhor_por_ano = {a: dados.melhor({rg: cargas[rg][a] for rg in regimes_avail}) for a in anos}

    def _th(a: int) -> str:
        ref = a == r.ano
        return (
            f'<th style="font-size:9px;text-transform:uppercase;letter-spacing:.06em;color:{"#1A4F9C" if ref else "#9BA8C2"};'
            f'padding:7px 6px;border-bottom:2px solid #DCE3EF;text-align:center;{"background:#EDF5FF;" if ref else ""}">{a}{" ★" if ref else ""}</th>'
        )

    thead = (
        '<tr><th style="font-size:9px;text-transform:uppercase;letter-spacing:.06em;color:#9BA8C2;padding:7px 10px;'
        'border-bottom:2px solid #DCE3EF;text-align:left;width:130px">Regime</th>'
        + "".join(_th(a) for a in anos) + '</tr>'
    )

    def _tabela(formato) -> str:
        linhas = ""
        for rg in regimes_avail:
            cor = REGIME_COLOR.get(rg, "#334E6E")
            lbl = REGIME_LABEL.get(rg, rg) + (" (simulado)" if rg == r.regime else "")
            celulas = ""
            for a in anos:
                melhor = melhor_por_ano[a] == rg
                estilo = "background:#E7F5EE;font-weight:700;color:#1A6B3C;" if melhor else (
                    "background:#EDF5FF;color:#0A2540;" if a == r.ano else "color:#3D4559;")
                celulas += (
                    f'<td style="text-align:center;font-size:10px;padding:8px 4px;font-variant-numeric:tabular-nums;{estilo}">'
                    f'{formato(rg, a)}</td>'
                )
            linhas += (
                f'<tr style="border-top:1px solid #F0F3F8"><td style="font-size:10px;padding:8px 10px;font-weight:600;color:{cor}">{_esc(lbl)}</td>{celulas}</tr>'
            )
        return f'<table style="width:100%;border-collapse:collapse"><thead>{thead}</thead><tbody>{linhas}</tbody></table>'

    tabela_pct = _tabela(lambda rg, a: _pct(dados.regimes[rg].pct(cargas[rg][a])))
    tabela_rs = _tabela(lambda rg, a: _n(cargas[rg][a], 0))

    # Leitura: quem tem a menor carga em cada fase
    partes = []
    for rg, ini, fim in trechos_melhor(melhor_por_ano):
        per = f"em {ini}" if ini == fim else f"de {ini} a {fim}"
        partes.append(f"<strong>{_esc(REGIME_LABEL.get(rg, rg))}</strong> {per}")
    ultimo = anos[-1]
    rg_ult = melhor_por_ano[ultimo]
    leitura = (
        "O regime de menor carga total é " + ", ".join(partes[:-1]) + (" e " if len(partes) > 1 else "") + partes[-1] + ". "
        if len(partes) > 1 else
        f"O regime de menor carga total é <strong>{_esc(REGIME_LABEL.get(rg_ult, rg_ult))}</strong> em todos os anos da transição. "
    )
    leitura += (
        f"No sistema pleno ({ultimo}), a carga do {_esc(REGIME_LABEL.get(rg_ult, rg_ult))} é de "
        f"{_pct(dados.regimes[rg_ult].pct(cargas[rg_ult][ultimo]))} da receita."
    )

    nota_ic = (
        "IRPJ e CSLL não são alterados pela reforma: entram com o mesmo valor do ano de referência em todas as colunas. "
        "No Simples Nacional e no MEI eles já estão dentro do DAS."
    )

    body = (
        _sec("evolucao", "Evolução da Carga Tributária, Ano a Ano",
             "2026-2033 · ★ = ano de referência · verde = menor carga do ano") +
        f'<div>'
        f'<div style="font-size:10px;font-weight:700;color:#0A2540;margin-bottom:2px">Carga total como % da receita</div>'
        f'<div style="font-size:9px;color:#9BA8C2;margin-bottom:6px">Tributos sobre a receita (PIS/COFINS, ISS/ICMS, CBS, IBS ou DAS) + IRPJ/CSLL</div>'
        f'{tabela_pct}</div>'
        f'<div>'
        f'<div style="font-size:10px;font-weight:700;color:#0A2540;margin-bottom:2px">Carga total em R$ por mês</div>'
        f'<div style="font-size:9px;color:#9BA8C2;margin-bottom:6px">Sobre a base mensal de {_br(r.valor_operacao)}</div>'
        f'{tabela_rs}</div>'
        f'<div style="background:#F5F7FC;border-radius:8px;padding:11px 14px;border:1px solid #DCE3EF;font-size:10.5px;color:#3D4559;line-height:1.7">'
        f'<div style="font-size:9px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:#334E6E;margin-bottom:3px">Leitura</div>'
        f'{leitura}</div>'
        f'<div style="font-size:9px;color:#9BA8C2;line-height:1.6">{nota_ic} '
        f'Em 2026 a carga ainda é a do sistema atual (CBS e IBS em fase de testes). '
        f'O detalhamento das fases da transição está na seção de cronograma.</div>'
    )
    return _wrap(body, empresa)


def _p12_cronograma(empresa: str) -> str:
    body = (
        _sec("cronograma", "Cronograma da Transição Tributária", "Período 2026-2033 · conforme LC 214/2025") +
        f'''<div style="position:relative;padding-left:24px">
  <div style="position:absolute;left:11px;top:12px;bottom:12px;width:2px;background:#DCE3EF;border-radius:1px"></div>

  <div style="position:relative;margin-bottom:14px">
    <div style="position:absolute;left:-18px;top:4px;width:14px;height:14px;border-radius:50%;background:#334E6E;border:2px solid #fff;box-shadow:0 0 0 2px #334E6E"></div>
    <div style="display:flex;gap:12px"><div style="min-width:52px;padding-top:3px;font-size:11px;font-weight:700;color:#334E6E">2026</div>
    <div style="flex:1;border:1px solid #DCE3EF;border-radius:8px;padding:10px 14px">
      <div style="font-size:11px;font-weight:700;color:#0A2540;margin-bottom:3px">Preparação, sistema atual em plena vigência</div>
      <div style="font-size:9px;color:#6B7592;line-height:1.5">PIS/COFINS/ISS/IRPJ/CSLL vigentes · Publicação das regulamentações iniciais da LC 214/2025 · Revisão da estrutura contábil</div>
    </div></div>
  </div>

  <div style="position:relative;margin-bottom:14px">
    <div style="position:absolute;left:-18px;top:4px;width:14px;height:14px;border-radius:50%;background:#E8A838;border:2px solid #fff;box-shadow:0 0 0 2px #E8A838"></div>
    <div style="display:flex;gap:12px"><div style="min-width:52px;padding-top:3px;font-size:11px;font-weight:700;color:#9A6B00">2027</div>
    <div style="flex:1;border:1px solid #F3D88A;border-radius:8px;padding:10px 14px;background:#FFFBF0">
      <div style="font-size:11px;font-weight:700;color:#0A2540;margin-bottom:3px">Entrada da CBS, Substituição do PIS/COFINS</div>
      <div style="font-size:9px;color:#6B7592;line-height:1.5">CBS entra em vigor (substitui PIS/COFINS) · ISS ainda vigente · Split Payment para CBS · Adaptação de NF-e e EFD</div>
    </div></div>
  </div>

  <div style="position:relative;margin-bottom:14px">
    <div style="position:absolute;left:-18px;top:4px;width:14px;height:14px;border-radius:50%;background:#E8A838;border:2px solid #fff;box-shadow:0 0 0 2px #E8A838"></div>
    <div style="display:flex;gap:12px"><div style="min-width:52px;padding-top:3px;font-size:11px;font-weight:700;color:#9A6B00">2028</div>
    <div style="flex:1;border:1px solid #F3D88A;border-radius:8px;padding:10px 14px;background:#FFFBF0">
      <div style="font-size:11px;font-weight:700;color:#0A2540;margin-bottom:3px">Consolidação da CBS + testes do IBS</div>
      <div style="font-size:9px;color:#6B7592;line-height:1.5">CBS em operação plena ({_ref_txt(_ref_plena()[0])} provisório) · Período de testes e convivência para o IBS · Alíquotas definitivas pelo Comitê Gestor</div>
    </div></div>
  </div>

  <div style="position:relative;margin-bottom:14px">
    <div style="position:absolute;left:-18px;top:4px;width:14px;height:14px;border-radius:50%;background:#0A2540;border:2px solid #fff;box-shadow:0 0 0 2px #0A2540"></div>
    <div style="display:flex;gap:12px"><div style="min-width:52px;padding-top:3px;font-size:11px;font-weight:700;color:#0A2540">2029 ★</div>
    <div style="flex:1;border:1px solid #B6D0EE;border-radius:8px;padding:10px 14px;background:#EEF5FF">
      <div style="font-size:11px;font-weight:700;color:#0A2540;margin-bottom:3px">Entrada plena do IBS, Substituição do ISS</div>
      <div style="font-size:9px;color:#3D5A8A;line-height:1.5">IBS pleno ({_ref_txt(_ref_plena()[1])} provisório) · ISS extinto · CBS + IBS em operação conjunta · Split Payment completo · <strong>Ano de referência deste estudo</strong></div>
    </div></div>
  </div>

  <div style="position:relative">
    <div style="position:absolute;left:-18px;top:4px;width:14px;height:14px;border-radius:50%;background:#17A589;border:2px solid #fff;box-shadow:0 0 0 2px #17A589"></div>
    <div style="display:flex;gap:12px"><div style="min-width:52px;padding-top:3px;font-size:11px;font-weight:700;color:#17A589">2030-33</div>
    <div style="flex:1;border:1px solid #B6E0C8;border-radius:8px;padding:10px 14px;background:#EDF7F2">
      <div style="font-size:11px;font-weight:700;color:#0A2540;margin-bottom:3px">Transição plena, sistema dual em vigor</div>
      <div style="font-size:9px;color:#2E7D52;line-height:1.5">Alíquotas CBS/IBS crescem gradativamente · Em 2033: sistema tributário completamente reformulado (IVA-dual)</div>
    </div></div>
  </div>
</div>'''
    )
    return _wrap(body, empresa)


def _p13_reforma(empresa: str) -> str:
    body = (
        _sec("reforma", "O que Muda com a Reforma Tributária") +
        f'''<div>
  <div style="font-size:10px;font-weight:700;color:#0A2540;margin-bottom:7px">Tributos Substituídos e Novos Tributos</div>
  <table style="width:100%;border-collapse:collapse">
    <thead><tr>
      <th style="font-size:9px;text-transform:uppercase;letter-spacing:.07em;color:#9BA8C2;padding:7px 10px;border-bottom:2px solid #DCE3EF;text-align:left;width:180px">Tributo Atual</th>
      <th style="font-size:9px;text-transform:uppercase;letter-spacing:.07em;color:#9BA8C2;padding:7px 10px;border-bottom:2px solid #DCE3EF;text-align:left">Substituto (Novo Sistema)</th>
      <th style="font-size:9px;text-transform:uppercase;letter-spacing:.07em;color:#9BA8C2;padding:7px 10px;border-bottom:2px solid #DCE3EF;text-align:left;width:120px">Vigência</th>
    </tr></thead>
    <tbody style="font-size:11px">
      <tr><td style="padding:8px 10px;border-bottom:1px solid #F0F3F8;color:#C0392B;font-weight:600">PIS</td><td style="padding:8px 10px;border-bottom:1px solid #F0F3F8;color:#1A6B3C">CBS, Contribuição sobre Bens e Serviços (Federal)</td><td style="padding:8px 10px;border-bottom:1px solid #F0F3F8;font-size:10px;color:#9BA8C2">A partir de 2027</td></tr>
      <tr><td style="padding:8px 10px;border-bottom:1px solid #F0F3F8;color:#C0392B;font-weight:600">COFINS</td><td style="padding:8px 10px;border-bottom:1px solid #F0F3F8;color:#1A6B3C">CBS, Contribuição sobre Bens e Serviços (Federal)</td><td style="padding:8px 10px;border-bottom:1px solid #F0F3F8;font-size:10px;color:#9BA8C2">A partir de 2027</td></tr>
      <tr><td style="padding:8px 10px;border-bottom:1px solid #F0F3F8;color:#C0392B;font-weight:600">ISS</td><td style="padding:8px 10px;border-bottom:1px solid #F0F3F8;color:#1A6B3C">IBS, Imposto sobre Bens e Serviços (Estadual/Municipal)</td><td style="padding:8px 10px;border-bottom:1px solid #F0F3F8;font-size:10px;color:#9BA8C2">A partir de 2029</td></tr>
      <tr><td style="padding:8px 10px;color:#334E6E;font-weight:500">IRPJ / CSLL</td><td style="padding:8px 10px;color:#334E6E">Mantido inalterado, incide sobre o lucro</td><td style="padding:8px 10px;font-size:10px;color:#9BA8C2">Sempre vigente</td></tr>
    </tbody>
  </table>
</div>
<div style="display:flex;gap:10px">
  <div style="flex:1;border:1px solid #DCE3EF;border-radius:8px;padding:14px;border-top:3px solid #0A2540">
    <div style="font-size:10px;font-weight:700;color:#0A2540;margin-bottom:6px">CBS, Federal</div>
    <div style="font-size:10px;color:#6B7592;line-height:1.6"><strong style="color:#0A2540">Alíquota:</strong> {_ref_txt(_ref_plena()[0])} (provisória)<br><strong style="color:#0A2540">Base:</strong> Operações com bens e serviços<br><strong style="color:#0A2540">Crédito:</strong> Não-cumulativo (aproveitamento pleno)<br><strong style="color:#0A2540">Vigência:</strong> A partir de jan/2027</div>
  </div>
  <div style="flex:1;border:1px solid #DCE3EF;border-radius:8px;padding:14px;border-top:3px solid #17A589">
    <div style="font-size:10px;font-weight:700;color:#0A2540;margin-bottom:6px">IBS, Estadual/Municipal</div>
    <div style="font-size:10px;color:#6B7592;line-height:1.6"><strong style="color:#0A2540">Alíquota:</strong> {_ref_txt(_ref_plena()[1])} (provisória)<br><strong style="color:#0A2540">Base:</strong> Operações com bens e serviços<br><strong style="color:#0A2540">Crédito:</strong> Não-cumulativo (aproveitamento pleno)<br><strong style="color:#0A2540">Vigência:</strong> A partir de jan/2029</div>
  </div>
</div>
<div style="border:1px solid #DCE3EF;border-radius:8px;padding:14px">
  <div style="font-size:10px;font-weight:700;color:#0A2540;margin-bottom:6px">Split Payment, Impacto no Fluxo de Caixa</div>
  <div style="font-size:10px;color:#6B7592;line-height:1.65">O <strong style="color:#0A2540">Split Payment</strong> determina que, ao receber um pagamento, o CBS e IBS são <strong style="color:#C0392B">retidos automaticamente pelo sistema bancário</strong> e repassados ao Fisco. <strong style="color:#E8A838">Impacto direto:</strong> Redução imediata do fluxo de caixa disponível · Necessidade de planejamento de capital de giro.</div>
</div>'''
    )
    return _wrap(body, empresa)


_CREDITO_GERA_PADRAO = [
    'Aquisição de <strong style="color:#0A2540">insumos tributados</strong> com CBS/IBS',
    'Serviços contratados <strong style="color:#0A2540">ligados à atividade-fim</strong>',
    'Locação de imóveis para uso operacional',
    'Equipamentos e tecnologia utilizados na prestação do serviço',
    'Software e licenças de uso profissional',
    'Telecomunicações ligadas à atividade',
]
_CREDITO_NAO_GERA_PADRAO = [
    'Folha de pagamento e encargos sociais (CPP)',
    'Pró-labore de sócios',
    'Despesas <strong style="color:#0A2540">não ligadas à atividade-fim</strong>',
    'Consumo pessoal dos sócios / administradores',
    'Operações imunes ou isentas de CBS/IBS',
    'Serviços adquiridos de contribuintes do Simples Nacional',
]


def _itens_credito(itens: list) -> str:
    """Linhas de uma coluna da página de crédito (a última não leva divisória)."""
    n = len(itens)
    return "\n".join(
        f'        <div style="padding:8px 12px{";border-bottom:1px solid #F0F3F8" if i < n - 1 else ""}">{txt}</div>'
        for i, txt in enumerate(itens)
    )


def _p14_credito(empresa: str, today: str, contador_nome: Optional[str] = None, contador_crc: Optional[str] = None,
                 setor: Optional[dict] = None, cooperativa: bool = False) -> str:
    saude = regime_planos_saude(setor)
    gera = CREDITO_PLANOS_SAUDE["gera"] if saude else _CREDITO_GERA_PADRAO
    nao_gera = CREDITO_PLANOS_SAUDE["nao_gera"] if saude else _CREDITO_NAO_GERA_PADRAO
    nota_setor = "\n" + (
        f'<div style="background:#F5F7FC;border:1px solid #DCE3EF;border-radius:8px;padding:12px 16px">'
        f'<div style="font-size:9px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:#334E6E;margin-bottom:5px">'
        f'{_esc(CREDITO_PLANOS_SAUDE["nota_titulo"])}</div>'
        f'<div style="font-size:10px;color:#3D4559;line-height:1.65">{_esc(nota_credito_planos_saude(setor, cooperativa))}</div></div>'
    ) if saude else ""
    body = (
        _sec("credito", "Direito a Crédito de CBS e IBS", "O que gera e o que não gera crédito, conforme LC 214/2025") +
        f'''<div style="display:flex;gap:12px">
  <div style="flex:1">
    <div style="font-size:10px;font-weight:700;color:#1A6B3C;margin-bottom:8px">Gera crédito de CBS/IBS</div>
    <div style="border:1px solid #B6E0C8;border-radius:8px;overflow:hidden">
      <div style="font-size:9px;font-weight:700;text-transform:uppercase;letter-spacing:.07em;color:#2E7D52;padding:7px 12px;background:#EDF7F2;border-bottom:1px solid #B6E0C8">Operações que geram crédito</div>
      <div style="font-size:11px;color:#3D4559;line-height:1.5">
{_itens_credito(gera)}
      </div>
    </div>
  </div>
  <div style="flex:1">
    <div style="font-size:10px;font-weight:700;color:#C0392B;margin-bottom:8px">Não gera crédito de CBS/IBS</div>
    <div style="border:1px solid #F4B8B8;border-radius:8px;overflow:hidden">
      <div style="font-size:9px;font-weight:700;text-transform:uppercase;letter-spacing:.07em;color:#9B1C1C;padding:7px 12px;background:#FEF0F0;border-bottom:1px solid #F4B8B8">Operações sem direito a crédito</div>
      <div style="font-size:11px;color:#3D4559;line-height:1.5">
{_itens_credito(nao_gera)}
      </div>
    </div>
  </div>
</div>{nota_setor}
<div style="border:1px solid #DCE3EF;border-radius:8px;padding:12px 16px">
  <div style="font-size:9px;font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:#9BA8C2;margin-bottom:5px">Nota de Responsabilidade</div>
  <div style="font-size:9px;color:#6B7592;line-height:1.65">Este estudo foi elaborado com base na legislação tributária vigente e na LC 214/2025. As alíquotas de CBS ({_ref_txt(_ref_plena()[0])}) e IBS ({_ref_txt(_ref_plena()[1])}) são provisórias e sujeitas a alteração. As projeções são estimativas para fins de planejamento e não constituem garantia de resultado. A decisão sobre alteração de regime deve ser precedida de análise contábil e jurídica específica.</div>
</div>
<div style="display:flex;justify-content:flex-end;margin-top:4px">
  <div style="text-align:right;border-top:1px solid #DCE3EF;padding-top:14px;min-width:260px">
    <div style="font-size:9px;color:#9BA8C2;margin-bottom:2px">Curitiba, {_esc(today)}</div>
    <div style="font-size:11px;font-weight:600;color:#0A2540;margin-top:12px">Departamento de Planejamento Tributário</div>
    {f'<div style="font-size:11px;color:#3D4559;margin-top:4px">{_esc(contador_nome)}</div>' if contador_nome else ''}
    {f'<div style="font-size:9px;color:#9BA8C2;margin-top:2px">CRC: {_esc(contador_crc)}</div>' if contador_crc else ''}
    <div style="margin-top:4px">{LOGO_DARK}</div>
    <div style="font-size:9px;color:#9BA8C2;margin-top:2px">conflex.com.br · (41) 3277-1313</div>
  </div>
</div>'''
    )
    return _wrap(body, empresa)


# ─── Main entry point ──────────────────────────────────────────────────────

def gerar_html_estudo(
    empresa_nome: str,
    dados,
    contador_nome: Optional[str] = None,
    contador_crc: Optional[str] = None,
) -> str:
    """
    Monta o estudo a partir dos `dados` consolidados (ver estudo_dados.montar_dados).
    As páginas são numeradas na ordem final; o sumário sai do que realmente entrou no documento.
    """
    today = date.today().strftime("%d de %B de %Y").replace(
        "January", "janeiro").replace("February", "fevereiro").replace("March", "março"
        ).replace("April", "abril").replace("May", "maio").replace("June", "junho"
        ).replace("July", "julho").replace("August", "agosto").replace("September", "setembro"
        ).replace("October", "outubro").replace("November", "novembro").replace("December", "dezembro")

    resultado = dados.resultado
    comparativo = dados.comparativo
    garantir_sensibilidade(dados)  # antes das páginas: a Conclusão e os Cenários leem o mesmo resultado

    paginas = [
        _p1_capa(empresa_nome, resultado, today),
        "@@SUMARIO@@",
        _p3_metricas(empresa_nome, resultado, comparativo, dados),
        *p_graficos(empresa_nome, dados),
        _p5_comparativo(empresa_nome, resultado, comparativo, dados),
        _p6_base_legal(empresa_nome, resultado, dados),
        _p7_dre(empresa_nome, resultado, comparativo, dados),
        _p8_analise(empresa_nome, resultado, comparativo, dados),
        *p_conclusao(empresa_nome, dados),
        *p_cenarios_credito(empresa_nome, dados),
        _p10_evolucao(empresa_nome, resultado, comparativo, dados),
        *p_memoria(empresa_nome, dados),
        _p12_cronograma(empresa_nome),
        _p13_reforma(empresa_nome),
        _p14_credito(empresa_nome, today, contador_nome, contador_crc, dados.regimes[dados.principal].setor,
                     cooperativa_do_setor(dados.regimes[dados.principal].setor, dados.regimes[dados.principal].entrada.cooperativa)),
    ]
    numeradas, secoes = numerar(paginas)
    numeradas[1] = _p2_sumario(empresa_nome, secoes).replace(TOK_PG, "2")
    pages = "\n".join(numeradas)

    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Estudo Tributário, {_esc(empresa_nome)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap">
<style>
*{{box-sizing:border-box;margin:0;padding:0;-webkit-print-color-adjust:exact!important;print-color-adjust:exact!important}}
body{{font-family:'Inter',sans-serif;background:#E8ECF5;padding:20px 0}}
.page{{width:794px;min-height:1122px;margin:0 auto 20px;background:white;display:flex;flex-direction:column;overflow:hidden}}
@media print{{
  body{{background:white;padding:0}}
  .page{{margin:0;page-break-before:always;page-break-after:always;min-height:0;height:1122px}}
  .page:first-child{{page-break-before:avoid}}
  .no-print{{display:none!important}}
}}
@page{{size:A4 portrait;margin:0}}
.pb>*{{flex-shrink:0}}
</style>
</head>
<body>
{pages}
<div class="no-print" style="text-align:center;padding:16px 24px;font-size:12px;color:#334E6E;font-family:Inter,sans-serif;background:#EEF5FF;border-radius:10px;width:794px;margin:0 auto 24px;border:1px solid #B6D0EE">
  <strong>Para salvar como PDF com todas as cores:</strong> pressione <kbd style="background:#0A2540;color:white;padding:2px 7px;border-radius:4px;font-size:11px">Ctrl+P</kbd> → em <em>Impressora</em> selecione <em>"Salvar como PDF"</em> → clique em <strong>Mais configurações</strong> → marque <strong>Gráficos de fundo</strong> &nbsp;·&nbsp; conflex.com.br
</div>
<script>
/* Rede de segurança: se uma página tiver mais conteúdo do que cabe em A4, reduz a escala do conteúdo dela
   (no mínimo 72%) em vez de cortar o que passa. Roda ao abrir e depois que a fonte carrega. */
(function(){{
  var ALTURA = 1122;
  function ajustar(){{
    var paginas = document.querySelectorAll('.page');
    for (var i = 0; i < paginas.length; i++){{
      var p = paginas[i], c = p.children[1];
      if (!c) continue;
      c.style.zoom = '';
      p.removeAttribute('data-zoom');
      var z = 1, voltas = 0;
      while (p.offsetHeight > ALTURA + 1 && z > 0.72 && voltas < 30){{
        z -= 0.02; c.style.zoom = z.toFixed(2); voltas++;
      }}
      if (z < 1) p.setAttribute('data-zoom', z.toFixed(2));
    }}
  }}
  window.addEventListener('load', function(){{
    ajustar();
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(ajustar);
  }});
}})();
</script>
</body>
</html>"""
