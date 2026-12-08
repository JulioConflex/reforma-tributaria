"""Contabilização do IBS e da CBS (módulo Contador).

Os lançamentos aqui são MODELOS SUGERIDOS, extraídos do treinamento "Reforma Tributária IBS e CBS"
da Dickel Consultores (10/11/2026, operadoras ANS) e da Orientação Técnica CFC nº 1/2026. A própria
fonte diz que os exemplos devem ser analisados, estudados e homologados: nada aqui substitui o
julgamento do contador nem o plano de contas da entidade.

Os valores monetários são calculados com Decimal e arredondados em centavos (meio para cima),
para reproduzir exatamente os exemplos do estudo.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from .regras import get_cronograma, get_setor

_CENT = Decimal("0.01")
FONTE = "Treinamento Dickel (10/11/2026)"
AVISO_MODELO = (
    "Modelo sugerido, a homologar pelo contador: o treinamento que o originou diz que os exemplos devem ser "
    "analisados e homologados, a OT CFC nº 1/2026 não é vinculante e a ANS ainda não criou contas para IBS e CBS."
)


def _d(x) -> Decimal:
    return Decimal(str(x)) if x is not None else Decimal("0")


def _q(x: Decimal) -> Decimal:
    return x.quantize(_CENT, rounding=ROUND_HALF_UP)


def _f(x: Decimal) -> float:
    return float(_q(x))


def _brl(x) -> str:
    s = f"{float(x):,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def _pct(x) -> str:
    s = f"{float(x):.4f}".rstrip("0").rstrip(".")
    return s.replace(".", ",") + "%"


# ═════════════════════════════════════════════════════════════════════════════
# Catálogo de contas (chaves lógicas; o contador mapeia cada uma para o código da sua contabilidade)
# ═════════════════════════════════════════════════════════════════════════════

G_CRED = "Ativo circulante, créditos tributários de IBS e CBS"
G_APOIO = "Ativo e passivo, contas de apoio"
G_PASS = "Passivo circulante, IBS e CBS a recolher"
G_RES = "Resultado, receitas, deduções e despesas"
G_TESTE = "Período de teste de 2026 (contas redutoras)"


# Tipo da conta: o que ela é no balanço ou no resultado. As contas redutoras (as que têm "(-)" no nome) reduzem uma
# conta do tipo indicado. A tela mostra o tipo sempre que cita o nome de uma conta.
TIPOS_CONTA = (
    "ativo", "passivo", "receita", "despesa",
    "redutora_ativo", "redutora_passivo", "redutora_receita", "redutora_despesa",
)


def _c(chave, nome, grupo, natureza, uso, *, tipo, teste=False, perfil="geral", fonte=""):
    assert tipo in TIPOS_CONTA, (chave, tipo)
    return {
        "chave": chave, "nome": nome, "grupo": grupo, "natureza": natureza, "tipo": tipo,
        "redutora": tipo.startswith("redutora_"),
        "teste": teste, "perfil": perfil, "uso": uso, "fonte": fonte,
    }


CONTAS = [
    _c("ibs_a_apropriar", "IBS a Apropriar", G_CRED, "devedora",
       "Expectativa de crédito lançada na entrada da nota fiscal, enquanto o débito da etapa anterior não foi extinto.",
       fonte="Slides 15 e 16 (Regulamento, Art. 2º, VI, a)", tipo="ativo"),
    _c("cbs_a_apropriar", "CBS a Apropriar", G_CRED, "devedora",
       "Expectativa de crédito lançada na entrada da nota fiscal, enquanto o débito da etapa anterior não foi extinto.",
       fonte="Slides 15 e 16 (Regulamento, Art. 2º, VI, a)", tipo="ativo"),
    _c("ibs_apropriado", "IBS Apropriado", G_CRED, "devedora",
       "Crédito disponível para compensação ou ressarcimento, depois da extinção do débito da etapa anterior (Art. 27 da LC 214).",
       fonte="Slides 15 a 19 (Regulamento, Art. 2º, VI, b)", tipo="ativo"),
    _c("cbs_apropriado", "CBS Apropriado", G_CRED, "devedora",
       "Crédito disponível para compensação ou ressarcimento, depois da extinção do débito da etapa anterior (Art. 27 da LC 214).",
       fonte="Slides 15 a 19 (Regulamento, Art. 2º, VI, b)", tipo="ativo"),
    _c("ibs_ressarcimento", "IBS, Pedido de Ressarcimento", G_CRED, "devedora",
       "Crédito de IBS com pedido de ressarcimento enviado e ainda não recebido.", fonte="Slide 16", tipo="ativo"),
    _c("cbs_ressarcimento", "CBS, Pedido de Ressarcimento", G_CRED, "devedora",
       "Crédito de CBS com pedido de ressarcimento enviado e ainda não recebido.", fonte="Slide 16", tipo="ativo"),
    _c("credito_ibs_teste", "(-) Crédito IBS Período Teste", G_TESTE, "credora",
       "Contrapartida dos créditos de IBS lançados em 2026; neutraliza o ativo e é baixada em 31/12/2026.",
       teste=True, fonte="Slides 6 a 8", tipo="redutora_ativo"),
    _c("credito_cbs_teste", "(-) Crédito CBS Período Teste", G_TESTE, "credora",
       "Contrapartida dos créditos de CBS lançados em 2026; neutraliza o ativo e é baixada em 31/12/2026.",
       teste=True, fonte="Slides 6 a 8", tipo="redutora_ativo"),
    _c("ibs_recolher_teste", "(-) IBS a Recolher Período de Teste", G_TESTE, "devedora",
       "Contrapartida dos débitos de IBS destacados em 2026; neutraliza o passivo e é zerada em 31/12/2026.",
       teste=True, fonte="Slides 6 a 8", tipo="redutora_passivo"),
    _c("cbs_recolher_teste", "(-) CBS a Recolher Período de Teste", G_TESTE, "devedora",
       "Contrapartida dos débitos de CBS destacados em 2026; neutraliza o passivo e é zerada em 31/12/2026.",
       teste=True, fonte="Slides 6 a 8", tipo="redutora_passivo"),
    _c("ibs_a_recolher", "IBS a Recolher", G_PASS, "credora",
       "Débito de IBS destacado nas notas emitidas; extingue-se por compensação, pagamento ou split payment (Art. 27).",
       fonte="Slides 7, 13 e 19", tipo="passivo"),
    _c("cbs_a_recolher", "CBS a Recolher", G_PASS, "credora",
       "Débito de CBS destacado nas notas emitidas; extingue-se por compensação, pagamento ou split payment (Art. 27).",
       fonte="Slides 7, 13 e 19", tipo="passivo"),
    _c("contas_receber", "Contas a Receber (clientes)", G_APOIO, "devedora", "Valor total da nota, com IBS e CBS.", fonte="Slide 13", tipo="ativo"),
    _c("bancos", "Bancos", G_APOIO, "devedora", "Pagamentos e recebimentos.", fonte="Slides 28 e 38", tipo="ativo"),
    _c("estoque", "Estoques", G_APOIO, "devedora", "Aquisição de mercadorias e insumos para revenda ou produção.", tipo="ativo"),
    _c("imobilizado", "Imobilizado", G_APOIO, "devedora",
       "Custo do bem sem o IBS e a CBS recuperáveis; é a base de depreciação.", fonte="Slide 31", tipo="ativo"),
    _c("adiantamento_fornecedores", "Adiantamento a Fornecedores", G_APOIO, "devedora",
       "Pagamento antecipado, baixado quando a nota de fornecimento referencia a nota de antecipação.", fonte="Slide 38", tipo="ativo"),
    _c("fornecedores", "Fornecedores", G_APOIO, "credora", "Valor total da nota de compra, com IBS e CBS.", fonte="Slides 18 e 21", tipo="passivo"),
    _c("receita", "Receita de Vendas e Serviços", G_RES, "credora", "Receita pelo valor sem o tributo (tributo por fora) ou pelo valor total (com dedução).", fonte="Slide 13", tipo="receita"),
    _c("ibs_s_receitas_uf", "(-) IBS s/ Receitas, estadual", G_RES, "devedora",
       "Dedução da receita, no modelo em que a receita é lançada pelo valor total da nota.", fonte="Slides 11 e 13", tipo="redutora_receita"),
    _c("ibs_s_receitas_mun", "(-) IBS s/ Receitas, municipal", G_RES, "devedora",
       "Dedução da receita, no modelo em que a receita é lançada pelo valor total da nota.", fonte="Slides 11 e 13", tipo="redutora_receita"),
    _c("cbs_s_receitas", "(-) CBS s/ Receitas", G_RES, "devedora",
       "Dedução da receita, no modelo em que a receita é lançada pelo valor total da nota.", fonte="Slides 11 e 13", tipo="redutora_receita"),
    _c("despesa", "Despesa ou Custo da Aquisição", G_RES, "devedora",
       "Registrada pelo valor total da nota e reduzida pelo crédito de IBS e CBS a apropriar.", fonte="Slide 18", tipo="despesa"),
    _c("custo_assistencial", "Custo Assistencial (operadoras)", G_RES, "devedora",
       "Rede credenciada: sem crédito, o tributo integra o custo (o valor é deduzido da base, Arts. 235 e 303).",
       perfil="ans", fonte="Slide 21", tipo="despesa"),
    _c("receita_financeira", "Receita Financeira (multa e juros recebidos)", G_RES, "credora",
       "Multa e juros recebidos por atraso; entram na base do IBS e da CBS (Art. 12, § 1º, II).", fonte="Slides 23 a 25", tipo="receita"),
    _c("despesa_financeira", "Despesa Financeira (multa e juros pagos)", G_RES, "devedora",
       "Multa e juros pagos por atraso.", fonte="Slides 28 e 29", tipo="despesa"),
    _c("credito_multa_juros", "(-) Crédito IBS/CBS sobre Multas e Juros Pagos", G_RES, "credora",
       "Alternativa à redução direta da despesa financeira pelo crédito de IBS e CBS da nota de multa e juros.",
       fonte="Slides 28 e 29", tipo="redutora_despesa"),
]

_NOME = {c["chave"]: c["nome"] for c in CONTAS}
_TIPO = {c["chave"]: c["tipo"] for c in CONTAS}

# Códigos que o plano da ANS já traz para contas parecidas (carteira médico-hospitalar e odontológica).
ANS_CODIGOS = {
    "medico_hospitalar": {
        "cbs_s_receitas": "3.2.1.1.1.9.0.1.1",
        "ibs_s_receitas_uf": "3.2.1.1.1.9.0.1.2",
        "ibs_s_receitas_mun": "3.2.1.1.1.9.0.1.3",
        "receita_financeira": "3.5.2.1.1.9.0.1.1",
    },
    "odontologica": {
        "cbs_s_receitas": "3.2.1.1.2.9.0.1.1",
        "ibs_s_receitas_uf": "3.2.1.1.2.9.0.1.2",
        "ibs_s_receitas_mun": "3.2.1.1.2.9.0.1.3",
        "receita_financeira": "3.5.2.1.1.9.0.1.1",
    },
}

PLANO_ANS_REFERENCIA = [
    {"codigo": "3.2.1.1.1.9", "nome": "(-) Tributos Diretos de Operações de Assistência Médico-Hospitalar", "nivel": "grupo", "tipo": "redutora_receita", "uso": ""},
    {"codigo": "3.2.1.1.1.9.0.1", "nome": "(-) Tributos Diretos de Operações de Assistência Médico-Hospitalar", "nivel": "grupo", "tipo": "redutora_receita", "uso": ""},
    {"codigo": "3.2.1.1.1.9.0.1.1", "nome": "(-) Tributos Federais", "nivel": "conta", "tipo": "redutora_receita", "uso": "Sugestão: CBS."},
    {"codigo": "3.2.1.1.1.9.0.1.2", "nome": "(-) Tributos Estaduais", "nivel": "conta", "tipo": "redutora_receita", "uso": "Sugestão: IBS estadual."},
    {"codigo": "3.2.1.1.1.9.0.1.3", "nome": "(-) Tributos Municipais", "nivel": "conta", "tipo": "redutora_receita", "uso": "Sugestão: IBS municipal."},
    {"codigo": "3.2.1.1.2.9", "nome": "(-) Tributos Diretos de Operações de Assistência Odontológica", "nivel": "grupo", "tipo": "redutora_receita", "uso": ""},
    {"codigo": "3.2.1.1.2.9.0.1", "nome": "(-) Tributos Diretos de Operações de Assistência Odontológica", "nivel": "grupo", "tipo": "redutora_receita", "uso": ""},
    {"codigo": "3.2.1.1.2.9.0.1.1", "nome": "(-) Tributos Federais", "nivel": "conta", "tipo": "redutora_receita", "uso": "Sugestão: CBS."},
    {"codigo": "3.2.1.1.2.9.0.1.2", "nome": "(-) Tributos Estaduais", "nivel": "conta", "tipo": "redutora_receita", "uso": "Sugestão: IBS estadual."},
    {"codigo": "3.2.1.1.2.9.0.1.3", "nome": "(-) Tributos Municipais", "nivel": "conta", "tipo": "redutora_receita", "uso": "Sugestão: IBS municipal."},
    {"codigo": "3.5.2.1.1.9.0.1.1", "nome": "Receitas por Recebimentos em Atraso", "nivel": "conta", "tipo": "receita",
     "uso": "Onde cairiam os juros recebidos; a segregação do IBS e da CBS sobre eles é dúvida em aberto (slide 25)."},
    {"codigo": "1.2.6.1.1.9", "nome": "Créditos Tributários", "nivel": "grupo", "tipo": "ativo",
     "uso": "Não há contas específicas para IBS e CBS (slide 2); criar subcontas neste grupo até a ANS definir."},
    {"codigo": "1.2.6.1.1.9.0.8.8", "nome": "Outros Créditos Tributários e Previdenciários", "nivel": "conta", "tipo": "ativo", "uso": "Conta residual existente no plano."},
]

OPERACOES = [
    {"id": "venda", "grupo": "Receitas", "nome": "Venda de mercadoria ou serviço",
     "descricao": "Tributo cobrado por fora do preço, com dois modelos de apresentação da receita (slide 13)."},
    {"id": "compra", "grupo": "Compras", "nome": "Compra de insumo, mercadoria ou serviço",
     "descricao": "Crédito de IBS e CBS a apropriar, ou compra sem crédito, em que o tributo vira custo (slides 18 e 21)."},
    {"id": "imobilizado", "grupo": "Compras", "nome": "Aquisição de bem do ativo imobilizado",
     "descricao": "Crédito integral e imediato; o custo do bem fica sem o IBS e a CBS (slides 30 a 33)."},
    {"id": "devolucao_compra", "grupo": "Compras", "nome": "Devolução de compra",
     "descricao": "Efeito depende de o crédito estar a apropriar, apropriado ou já utilizado (slide 39)."},
    {"id": "adiantamento", "grupo": "Compras", "nome": "Compra com pagamento antecipado",
     "descricao": "Antecipação do tributo no pagamento e abatimento na nota de fornecimento (slides 37 e 38)."},
    {"id": "multa_juros_pagos", "grupo": "Multa e juros", "nome": "Multa e juros pagos (comprador)",
     "descricao": "Pagamento em atraso: a nota de multa e juros leva IBS e CBS, que geram crédito (slides 22 a 29)."},
    {"id": "multa_juros_recebidos", "grupo": "Multa e juros", "nome": "Multa e juros recebidos (fornecedor)",
     "descricao": "Recebimento em atraso: o fornecedor emite a nota de débito de multa e juros (slides 23 a 25)."},
    {"id": "apropriacao_credito", "grupo": "Ciclo do crédito e da apuração", "nome": "Apropriação do crédito",
     "descricao": "Passa de a apropriar para apropriado quando o débito da etapa anterior é extinto (slides 16 e 19)."},
    {"id": "compensacao", "grupo": "Ciclo do crédito e da apuração", "nome": "Compensação do crédito com o débito do período",
     "descricao": "Usa o crédito apropriado contra o IBS ou a CBS a recolher (slide 16)."},
    {"id": "recolhimento", "grupo": "Ciclo do crédito e da apuração", "nome": "Pagamento do saldo devedor",
     "descricao": "Recolhimento do que sobrou a pagar depois das compensações."},
    {"id": "pedido_ressarcimento", "grupo": "Ciclo do crédito e da apuração", "nome": "Pedido de ressarcimento",
     "descricao": "Lançado na data do envio do pedido (slide 16)."},
    {"id": "recebimento_ressarcimento", "grupo": "Ciclo do crédito e da apuração", "nome": "Recebimento do ressarcimento",
     "descricao": "Lançado no recebimento do valor (slide 16)."},
]
_TITULO_OP = {o["id"]: o["nome"] for o in OPERACOES}
_CICLO = {"apropriacao_credito", "compensacao", "recolhimento", "pedido_ressarcimento", "recebimento_ressarcimento"}

ALERTAS_DERE = [
    {"texto": "Não há como lançar, no evento D-1121, a nota fiscal de devolução de custo assistencial.",
     "fonte": "Treinamento Dickel, slide 43", "a_confirmar": True},
    {"texto": "Verificar a natureza das contas de apuração de resultado no PGCC: deve ser natureza 7 (outras).",
     "fonte": "Treinamento Dickel, slide 43", "a_confirmar": True},
    {"texto": "Verificar se é possível enviar plano de contas com conta na natureza 7, para o caso de erro em conta referencial.",
     "fonte": "Treinamento Dickel, slide 43", "a_confirmar": True},
    {"texto": "A origem da informação para confirmar o crédito sobre serviços financeiros, tarifas, comissões e seguros é a DeRE das entidades fornecedoras, enviada depois do fechamento mensal da operadora.",
     "fonte": "Treinamento Dickel, slide 36", "a_confirmar": False},
    {"texto": "A DeRE é a declaração mensal, em XML, dos regimes específicos (planos de saúde, serviços financeiros, prognósticos). Fontes secundárias apontam obrigatoriedade a partir da competência 10/2026: conferir o manual da Receita e do CGIBS.",
     "fonte": "Pesquisa na internet, dezembro de 2026", "a_confirmar": True},
]

# Soma das alíquotas de IBS e CBS sobre serviços financeiros, Art. 233 (redação da LC 227/2026), em %.
_ALIQ_FINANCEIRA = {2027: 10.85, 2028: 10.85, 2029: 11.00, 2030: 11.15, 2031: 11.30, 2032: 11.50, 2033: 12.50}


def catalogo() -> dict:
    return {
        "contas": CONTAS,
        "ans_codigos": ANS_CODIGOS,
        "plano_ans_referencia": PLANO_ANS_REFERENCIA,
        "operacoes": OPERACOES,
        "alertas_dere": ALERTAS_DERE,
        "aliquota_financeira": _ALIQ_FINANCEIRA,
        "aviso_modelo": AVISO_MODELO,
    }


# ═════════════════════════════════════════════════════════════════════════════
# Alíquotas do motor do sistema (para preencher o gerador de lançamentos)
# ═════════════════════════════════════════════════════════════════════════════

def aliquotas_motor(setor_id: str, ano: int, cenario: str | None = None, overrides: dict | None = None) -> dict:
    ov = overrides or {}
    setor = get_setor(setor_id, ov.get("setores"), cenario)
    cron = get_cronograma(ano, ov.get("cronograma"))
    fator = 1.0 - float(setor.get("reducao_aliquota") or 0.0)
    pp = float(cron.get("cbs_reducao_transicao_pp", 0.0))
    cbs = max(0.0, float(cron["cbs_percentual"]) - pp) * fator * 100
    ibs = float(cron["ibs_percentual"]) * fator * 100
    if ano == 2026:
        obs = "Alíquotas de teste, destacadas na nota e dispensadas de recolhimento para quem cumpre as acessórias (Art. 348)."
    elif ano <= 2028:
        obs = "O IBS de teste é dividido entre Estados e Municípios; a divisão em partes iguais é uma premissa do sistema, ajuste se precisar."
    else:
        obs = "A partir de 2029 o IBS varia por ente federado; o sistema usa a alíquota de referência dividida em partes iguais, ajuste se precisar."
    return {
        "ano": ano,
        "setor_id": setor_id,
        "setor_nome": setor.get("nome", setor_id),
        "reducao_setor_pct": round(float(setor.get("reducao_aliquota") or 0.0) * 100, 2),
        "cbs": round(cbs, 4),
        "ibs_total": round(ibs, 4),
        "ibs_estadual": round(ibs / 2, 4),
        "ibs_municipal": round(ibs / 2, 4),
        "simbolico": ano == 2026,
        "observacao": obs,
    }


# ═════════════════════════════════════════════════════════════════════════════
# Gerador de lançamentos por operação
# ═════════════════════════════════════════════════════════════════════════════

def _L(conta: str, d: Decimal | None = None, c: Decimal | None = None, h: str = "") -> dict:
    return {
        "conta": conta,
        "conta_nome": _NOME[conta],
        "conta_tipo": _TIPO[conta],
        "debito": _f(d) if d else 0.0,
        "credito": _f(c) if c else 0.0,
        "historico": h,
    }


def _G(titulo: str, linhas: list[dict], descricao: str = "") -> dict:
    linhas = [x for x in linhas if x["debito"] or x["credito"]]
    td = round(sum(x["debito"] for x in linhas), 2)
    tc = round(sum(x["credito"] for x in linhas), 2)
    return {
        "titulo": titulo, "descricao": descricao, "linhas": linhas,
        "total_debito": td, "total_credito": tc, "equilibrado": abs(td - tc) < 0.005,
    }


class _T:
    """Base e tributos de uma operação (tudo em Decimal, já arredondado em centavos)."""

    def __init__(self, base: Decimal, ibs_uf: Decimal, ibs_mun: Decimal, cbs: Decimal):
        self.base, self.ibs_uf, self.ibs_mun, self.cbs = base, ibs_uf, ibs_mun, cbs

    @property
    def ibs(self) -> Decimal:
        return self.ibs_uf + self.ibs_mun

    @property
    def trib(self) -> Decimal:
        return self.ibs + self.cbs

    @property
    def doc(self) -> Decimal:
        return self.base + self.trib


def _tributos(p) -> _T:
    if p.modo == "valores":
        total = _q(_d(p.valor_total_documento))
        if total <= 0:
            raise ValueError("Informe o valor total da nota.")
        ibs_uf = _q(_d(p.valores.ibs_estadual))
        ibs_mun = _q(_d(p.valores.ibs_municipal))
        cbs = _q(_d(p.valores.cbs))
        base = total - ibs_uf - ibs_mun - cbs
        if base < 0:
            raise ValueError("O IBS e a CBS informados superam o valor total da nota.")
        return _T(base, ibs_uf, ibs_mun, cbs)
    base = _q(_d(p.valor))
    if base <= 0:
        raise ValueError("Informe o valor da operação (sem IBS e CBS).")
    a = p.aliquotas
    return _T(
        base,
        _q(base * _d(a.ibs_estadual) / 100),
        _q(base * _d(a.ibs_municipal) / 100),
        _q(base * _d(a.cbs) / 100),
    )


def _resumo_tributos(t: _T, rotulo_base: str = "Valor da operação (sem IBS e CBS)") -> list[dict]:
    r = [{"rotulo": rotulo_base, "valor": _f(t.base)}]
    if t.ibs_uf:
        r.append({"rotulo": "IBS estadual", "valor": _f(t.ibs_uf)})
    if t.ibs_mun:
        r.append({"rotulo": "IBS municipal", "valor": _f(t.ibs_mun)})
    r.append({"rotulo": "CBS", "valor": _f(t.cbs)})
    r.append({"rotulo": "Total da nota", "valor": _f(t.doc), "destaque": True})
    return r


def _linhas_trib(t: _T, conta_ibs: str, conta_cbs: str, lado: str, sufixo: str = "") -> list[dict]:
    """Linhas de IBS (estadual e municipal, separadas no histórico) e CBS, todas do mesmo lado (d ou c)."""
    def mk(conta, v, h):
        return _L(conta, d=v, h=h + sufixo) if lado == "d" else _L(conta, c=v, h=h + sufixo)
    return [mk(conta_ibs, t.ibs_uf, "IBS estadual"), mk(conta_ibs, t.ibs_mun, "IBS municipal"), mk(conta_cbs, t.cbs, "CBS")]


def _teste_credito(t: _T) -> dict:
    return _G(
        "Crédito destacado na nota de entrada (período de teste de 2026)",
        _linhas_trib(t, "ibs_a_apropriar", "cbs_a_apropriar", "d")
        + [_L("credito_ibs_teste", c=t.ibs, h="IBS"), _L("credito_cbs_teste", c=t.cbs, h="CBS")],
        "O valor comercial da compra é lançado como hoje; este registro guarda o crédito destacado, com contrapartida em conta redutora do ativo.",
    )


def _op_venda(p) -> dict:
    t = _tributos(p)
    avisos, fontes = [], [f"{FONTE}, slide 13", "LC 214/2025, Art. 12, § 2º, I (tributo por fora)"]
    if p.fase == "teste_2026":
        grupos = [_G(
            "Débito destacado na nota emitida (período de teste de 2026)",
            [_L("ibs_recolher_teste", d=t.ibs, h="IBS"), _L("cbs_recolher_teste", d=t.cbs, h="CBS"),
             _L("ibs_a_recolher", c=t.ibs, h="IBS"), _L("cbs_a_recolher", c=t.cbs, h="CBS")],
            "A venda em si é lançada como hoje; este registro guarda o débito destacado, com contrapartida em conta redutora do passivo.",
        )]
        avisos.append("Em 2026 o recolhimento é dispensado para quem cumpre as obrigações acessórias (Art. 348, § 1º); PIS e COFINS seguem devidos.")
        fontes.append(f"{FONTE}, slides 6 e 7")
    elif p.modelo_receita == "por_fora":
        grupos = [_G(
            "Venda com o tributo cobrado por fora (não integra a receita)",
            [_L("contas_receber", d=t.doc, h="Total da nota"),
             *_linhas_trib(t, "ibs_a_recolher", "cbs_a_recolher", "c"),
             _L("receita", c=t.base, h="Valor da operação")],
        )]
        avisos.append("O IBS e a CBS cobrados por fora não são receita: vão direto ao passivo tributário, sem passar pelo resultado (OT CFC nº 1/2026, itens 5, 6 e 16.2).")
    else:
        grupos = [
            _G("Venda com a receita pelo valor total da nota", [_L("contas_receber", d=t.doc, h="Total da nota"), _L("receita", c=t.doc, h="Total da nota")]),
            _G("Dedução do IBS e da CBS sobre a receita", [
                _L("ibs_s_receitas_uf", d=t.ibs_uf, h="IBS estadual"), _L("ibs_a_recolher", c=t.ibs_uf, h="IBS estadual"),
                _L("ibs_s_receitas_mun", d=t.ibs_mun, h="IBS municipal"), _L("ibs_a_recolher", c=t.ibs_mun, h="IBS municipal"),
                _L("cbs_s_receitas", d=t.cbs, h="CBS"), _L("cbs_a_recolher", c=t.cbs, h="CBS"),
            ]),
        ]
        avisos.append("Modelo alternativo do slide 13: receita bruta com dedução. No plano da ANS as deduções caem nas contas redutoras da receita (-) Tributos Federais, Estaduais e Municipais.")
    return {"resumo": _resumo_tributos(t), "grupos": grupos, "avisos": avisos, "fontes": fontes, "extras": {}}


def _op_compra(p) -> dict:
    t = _tributos(p)
    conta = p.conta_debito
    avisos, fontes = [], [f"{FONTE}, slides 18 e 21"]
    gera = p.gera_credito
    if conta == "custo_assistencial":
        gera = False
        avisos.append("Custo assistencial não gera crédito: o valor já é deduzido da base do IBS e da CBS (Arts. 235 e 303), e tomar crédito seria duplo benefício.")
    if p.fase == "teste_2026":
        grupos = [_teste_credito(t)] if gera else [_G("Compra sem crédito (período de teste de 2026)", [_L(conta, d=t.doc), _L("fornecedores", c=t.doc)])]
        fontes.append(f"{FONTE}, slides 6 e 7")
    elif not gera:
        grupos = [_G("Compra sem crédito: o IBS e a CBS integram o custo", [_L(conta, d=t.doc, h="Total da nota"), _L("fornecedores", c=t.doc, h="Total da nota")])]
        if conta != "custo_assistencial":
            avisos.append("Sem crédito, o tributo fica no custo ou na despesa. Use esta opção para uso e consumo pessoal ou quando o documento não permitir o crédito (Arts. 47 e 57).")
    else:
        grupos = [
            _G("Registro da nota de compra", [_L(conta, d=t.doc, h="Total da nota"), _L("fornecedores", c=t.doc, h="Total da nota")]),
            _G("Crédito de IBS e CBS a apropriar", [
                _L("ibs_a_apropriar", d=t.ibs_uf, h="IBS estadual"), _L(conta, c=t.ibs_uf, h="IBS estadual"),
                _L("ibs_a_apropriar", d=t.ibs_mun, h="IBS municipal"), _L(conta, c=t.ibs_mun, h="IBS municipal"),
                _L("cbs_a_apropriar", d=t.cbs, h="CBS"), _L(conta, c=t.cbs, h="CBS"),
            ], "O crédito reduz a despesa: o custo líquido fica igual ao valor da operação sem IBS e CBS."),
        ]
        avisos.append("O crédito exige documento fiscal idôneo e só é apropriado quando o débito da etapa anterior é extinto (Arts. 27 e 47); até lá fica em 'a apropriar'.")
    return {"resumo": _resumo_tributos(t), "grupos": grupos, "avisos": avisos, "fontes": fontes, "extras": {}}


def _op_imobilizado(p) -> dict:
    t = _tributos(p)
    avisos = [
        "O crédito de IBS e CBS é integral e imediato: sem CIAP, sem fracionamento em 48 meses e sem proporcionalização por saídas tributadas.",
        "O ICMS sem direito a crédito, se houver, integra o custo do bem. A base de depreciação é o valor do imobilizado abaixo, sem o IBS e a CBS.",
        "No controle patrimonial, guarde o valor total da nota e o valor do crédito (e a taxa anual de depreciação) para um eventual estorno por furto ou roubo.",
        "Envie o evento 'Imobilização de Item' (NF-e modelo 55, tipo 211130), que fixa o prazo do ressarcimento do crédito (Art. 40, I).",
    ]
    fontes = [f"{FONTE}, slides 30 a 33", "LC 214/2025, Art. 40, I"]
    if p.fase == "teste_2026":
        grupos = [_teste_credito(t)]
    else:
        grupos = [_G(
            "Aquisição de bem do ativo imobilizado",
            [_L("imobilizado", d=t.base, h="Custo do bem, sem IBS e CBS"),
             *_linhas_trib(t, "ibs_a_apropriar", "cbs_a_apropriar", "d"),
             _L("fornecedores", c=t.doc, h="Total da nota")],
        )]
    extras = {
        "base_depreciacao": _f(t.base),
        "evento_imobilizacao": {
            "tipo_evento": "211130", "modelo": "NF-e modelo 55", "autor": "Destinatário da NF-e (adquirente)",
            "campos": [{"campo": "vIBS", "valor": _f(t.ibs)}, {"campo": "vCBS", "valor": _f(t.cbs)}],
        },
    }
    resumo = _resumo_tributos(t, "Custo do bem (sem IBS e CBS)")
    return {"resumo": resumo, "grupos": grupos, "avisos": avisos, "fontes": fontes, "extras": extras}


def _op_devolucao(p) -> dict:
    t = _tributos(p)
    ativo = p.conta_ativo
    est = p.estado_credito
    contas = {
        "a_apropriar": ("ibs_a_apropriar", "cbs_a_apropriar"),
        "apropriado": ("ibs_apropriado", "cbs_apropriado"),
        "utilizado": ("ibs_a_recolher", "cbs_a_recolher"),
    }[est]
    grupos = [_G(
        "Devolução de compra",
        [_L("fornecedores", d=t.doc, h="Total da nota devolvida"),
         _L(ativo, c=t.base, h="Valor devolvido"),
         *_linhas_trib(t, contas[0], contas[1], "c")],
    )]
    avisos_est = {
        "a_apropriar": "Crédito ainda a apropriar (conta do ativo): estorna o crédito e a parcela do débito do fornecedor que ainda não foi extinta.",
        "apropriado": "Crédito apropriado (conta do ativo) e ainda não utilizado: estorna o crédito apropriado; para o fornecedor, a parcela extinta volta pela modalidade de extinção que a originou.",
        "utilizado": "Crédito já utilizado: a devolução gera um débito do mesmo valor na apuração do adquirente (conta do passivo a recolher).",
    }
    avisos = [avisos_est[est], "Use a nota de devolução com o mesmo IBS e CBS da nota de origem; a nota de crédito do fornecedor deve referenciá-la."]
    return {"resumo": _resumo_tributos(t, "Valor devolvido (sem IBS e CBS)"), "grupos": grupos, "avisos": avisos,
            "fontes": [f"{FONTE}, slide 39"], "extras": {}}


def _op_adiantamento(p) -> dict:
    t = _tributos(p)
    pct = _d(p.percentual_antecipado) / 100
    base_ad = _q(t.base * pct)
    if p.modo == "valores":
        ibs_uf_ad, ibs_mun_ad, cbs_ad = _q(t.ibs_uf * pct), _q(t.ibs_mun * pct), _q(t.cbs * pct)
    else:
        a = p.aliquotas
        ibs_uf_ad = _q(base_ad * _d(a.ibs_estadual) / 100)
        ibs_mun_ad = _q(base_ad * _d(a.ibs_municipal) / 100)
        cbs_ad = _q(base_ad * _d(a.cbs) / 100)
    ta = _T(base_ad, ibs_uf_ad, ibs_mun_ad, cbs_ad)
    ativo = p.conta_ativo
    grupos = [
        _G("Momento 2: pagamento antecipado",
           [_L("adiantamento_fornecedores", d=ta.base, h="Parcela paga"),
            *_linhas_trib(ta, "ibs_a_apropriar", "cbs_a_apropriar", "d", " (antecipação)"),
            _L("bancos", c=ta.doc, h="Pagamento")],
           "Antecipação do tributo sobre a parcela paga (Art. 10, § 4º, I)."),
        _G("Momento 3: entrega do bem ou serviço",
           [_L(ativo, d=t.base, h="Valor total da operação"),
            *_linhas_trib(t, "ibs_a_apropriar", "cbs_a_apropriar", "d"),
            _L("fornecedores", c=t.doc, h="Total da nota de fornecimento")],
           "Base e alíquotas definitivas na data do fornecimento (Art. 10, § 4º, II)."),
        _G("Abatimento do pagamento antecipado",
           [_L("fornecedores", d=ta.doc, h="Baixa pela antecipação"),
            _L("adiantamento_fornecedores", c=ta.base, h="Baixa do adiantamento"),
            *_linhas_trib(ta, "ibs_a_apropriar", "cbs_a_apropriar", "c", " (estorno da antecipação)")],
           "A nota de fornecimento informa a chave da nota de antecipação."),
    ]
    resumo = _resumo_tributos(t, "Valor total da operação (sem IBS e CBS)") + [
        {"rotulo": "Parcela antecipada (sem IBS e CBS)", "valor": _f(ta.base)},
        {"rotulo": "Total pago na antecipação", "valor": _f(ta.doc)},
    ]
    avisos = [
        "No pagamento, as alíquotas são as vigentes na data da nota de antecipação ou do pagamento, o que ocorrer primeiro; na entrega valem as da data do fornecimento. Este modelo usa as mesmas alíquotas nos dois momentos.",
        "Se as antecipações forem menores que o valor definitivo, a diferença vira débito na apuração; se forem maiores, aplicam-se as regras do pagamento indevido ou a maior (Art. 10, § 4º).",
    ]
    return {"resumo": resumo, "grupos": grupos, "avisos": avisos, "fontes": [f"{FONTE}, slides 37 e 38", "LC 214/2025, Art. 10, § 4º"], "extras": {}}


def _meses_cheios(venc: date, pgto: date) -> int:
    if pgto <= venc:
        return 0
    meses = (pgto.year - venc.year) * 12 + (pgto.month - venc.month)
    if pgto.day < venc.day:
        meses -= 1
    return max(0, meses)


def _calc_multa_juros(p) -> dict:
    orig = _q(_d(p.valor_original))
    if orig <= 0:
        raise ValueError("Informe o valor original do documento (com IBS e CBS).")
    multa = juros = None
    meses = None
    if p.total_multa_juros and p.total_multa_juros > 0:
        total_mj = _q(_d(p.total_multa_juros))
    else:
        if p.meses_atraso is not None:
            meses = _d(p.meses_atraso)
        elif p.vencimento and p.pagamento:
            meses = Decimal(_meses_cheios(p.vencimento, p.pagamento))
        else:
            raise ValueError("Informe os meses de atraso, as datas de vencimento e pagamento ou o total de multa e juros.")
        multa = _q(orig * _d(p.multa_pct) / 100)
        juros = _q(orig * _d(p.juros_am_pct) / 100 * meses)
        total_mj = multa + juros
    if total_mj <= 0:
        raise ValueError("Não há multa nem juros a lançar.")
    a = p.aliquotas
    soma = _d(a.cbs) + _d(a.ibs_estadual) + _d(a.ibs_municipal)
    base = _q(total_mj / (1 + soma / 100))
    ibs_uf = _q(base * _d(a.ibs_estadual) / 100)
    ibs_mun = _q(base * _d(a.ibs_municipal) / 100)
    cbs = _q(base * _d(a.cbs) / 100)
    ajuste = total_mj - (base + ibs_uf + ibs_mun + cbs)
    if abs(ajuste) <= Decimal("0.02") and cbs + ajuste >= 0:
        cbs += ajuste  # arredondamento: a nota de multa e juros fecha com o valor efetivamente cobrado
    t = _T(base, ibs_uf, ibs_mun, cbs)
    return {"orig": orig, "multa": multa, "juros": juros, "meses": meses, "total_mj": total_mj, "t": t}


def _resumo_mj(c: dict) -> list[dict]:
    r = [{"rotulo": "Valor original do documento", "valor": _f(c["orig"])}]
    if c["multa"] is not None:
        r.append({"rotulo": "Multa", "valor": _f(c["multa"])})
        r.append({"rotulo": f"Juros ({c['meses']} meses)", "valor": _f(c["juros"])})
    r.append({"rotulo": "Total de multa e juros", "valor": _f(c["total_mj"]), "destaque": True})
    t = c["t"]
    r.append({"rotulo": "Base da nota de multa e juros (sem IBS e CBS)", "valor": _f(t.base)})
    if t.ibs_uf:
        r.append({"rotulo": "IBS estadual", "valor": _f(t.ibs_uf)})
    if t.ibs_mun:
        r.append({"rotulo": "IBS municipal", "valor": _f(t.ibs_mun)})
    r.append({"rotulo": "CBS", "valor": _f(t.cbs)})
    return r


def _op_mj_pagos(p) -> dict:
    c = _calc_multa_juros(p)
    t, orig, mj = c["t"], c["orig"], c["total_mj"]
    contra = "credito_multa_juros" if p.contrapartida_credito == "conta_redutora" else "despesa_financeira"
    grupos = [
        _G("Pagamento em atraso",
           [_L("fornecedores", d=orig, h="Valor original"), _L("despesa_financeira", d=mj, h="Multa e juros"),
            _L("bancos", c=orig + mj, h="Total pago")]),
        _G("Nota de multa e juros: lançar só os tributos",
           [*_linhas_trib(t, "ibs_a_apropriar", "cbs_a_apropriar", "d"),
            _L(contra, c=t.trib, h="Crédito de IBS e CBS sobre multa e juros")],
           "A segunda opção do estudo usa uma conta redutora da despesa específica em vez de reduzir diretamente a despesa financeira."),
    ]
    avisos = [
        "O fornecedor deve emitir a nota de débito 'tipo 04, Multa e Juros'. Se não emitir, o adquirente pode suprir com a nota de crédito 'tipo 01, Multa e Juros', referenciando os itens da nota original.",
        "O crédito do adquirente emitente depende do aceite do fornecedor (evento específico) e da extinção do débito correspondente pelo fornecedor.",
        "A base da nota é o valor cobrado dividido por (1 + alíquotas): o tributo está dentro do que foi pago.",
    ]
    if p.origem_custo_assistencial:
        avisos.append("Atenção: multa e juros de custo assistencial. O próprio estudo lança crédito (slide 29), mas isso parece conflitar com o slide 21 e com o Art. 303 (sem crédito sobre valores deduzidos da base). Ponto em aberto: confirmar com a DeRE antes de adotar.")
    return {"resumo": _resumo_mj(c), "grupos": grupos, "avisos": avisos,
            "fontes": [f"{FONTE}, slides 22 a 29", "LC 214/2025, Art. 12, § 1º, II"], "extras": {}}


def _op_mj_recebidos(p) -> dict:
    c = _calc_multa_juros(p)
    t, orig, mj = c["t"], c["orig"], c["total_mj"]
    if p.modelo_receita == "por_fora":
        grupos = [_G(
            "Recebimento em atraso, tributo por fora",
            [_L("bancos", d=orig + mj, h="Total recebido"), _L("contas_receber", c=orig, h="Valor original"),
             _L("receita_financeira", c=t.base, h="Multa e juros, sem IBS e CBS"),
             *_linhas_trib(t, "ibs_a_recolher", "cbs_a_recolher", "c")],
        )]
    else:
        grupos = [
            _G("Recebimento em atraso, receita financeira pelo total",
               [_L("bancos", d=orig + mj, h="Total recebido"), _L("contas_receber", c=orig, h="Valor original"),
                _L("receita_financeira", c=mj, h="Multa e juros")]),
            _G("Dedução do IBS e da CBS sobre a multa e os juros",
               [_L("ibs_s_receitas_uf", d=t.ibs_uf, h="IBS estadual"), _L("ibs_a_recolher", c=t.ibs_uf, h="IBS estadual"),
                _L("ibs_s_receitas_mun", d=t.ibs_mun, h="IBS municipal"), _L("ibs_a_recolher", c=t.ibs_mun, h="IBS municipal"),
                _L("cbs_s_receitas", d=t.cbs, h="CBS"), _L("cbs_a_recolher", c=t.cbs, h="CBS")]),
        ]
    avisos = [
        "O fornecedor deve emitir a nota de débito 'tipo 04, Multa e Juros' no momento do recebimento; o débito entra no período de apuração do recebimento.",
        "Cada item da nota referencia o item da nota original, com a mesma classificação tributária e a mesma alíquota efetiva.",
        "Operadora de plano de saúde: por analogia a multa e os juros seriam tributados na DeRE, depois das deduções de eventos. A pergunta foi encaminhada ao Fale Conosco da DeRE e a segregação contábil do tributo sobre os juros está em aberto (slide 25).",
    ]
    return {"resumo": _resumo_mj(c), "grupos": grupos, "avisos": avisos,
            "fontes": [f"{FONTE}, slides 23 a 25", "LC 214/2025, Art. 12, § 1º, II"], "extras": {}}


def _op_ciclo(p) -> dict:
    ibs = _q(_d(p.valores.ibs_estadual) + _d(p.valores.ibs_municipal))
    cbs = _q(_d(p.valores.cbs))
    if ibs <= 0 and cbs <= 0:
        raise ValueError("Informe o valor de IBS ou de CBS do movimento.")
    pares = {
        "apropriacao_credito": ("ibs_apropriado", "cbs_apropriado", "ibs_a_apropriar", "cbs_a_apropriar",
                                "Transferência de a apropriar para apropriado, quando o débito da etapa anterior é extinto (Art. 27)."),
        "compensacao": ("ibs_a_recolher", "cbs_a_recolher", "ibs_apropriado", "cbs_apropriado",
                        "Compensação do crédito apropriado com o débito do período (Art. 27, I)."),
        "pedido_ressarcimento": ("ibs_ressarcimento", "cbs_ressarcimento", "ibs_apropriado", "cbs_apropriado",
                                 "Lançado na data do envio do pedido de ressarcimento."),
    }
    grupos = []
    if p.operacao in pares:
        di, dc, ci, cc, desc = pares[p.operacao]
        if ibs > 0:
            grupos.append(_G("IBS", [_L(di, d=ibs), _L(ci, c=ibs)], desc))
        if cbs > 0:
            grupos.append(_G("CBS", [_L(dc, d=cbs), _L(cc, c=cbs)], desc))
    elif p.operacao == "recebimento_ressarcimento":
        if ibs > 0:
            grupos.append(_G("IBS", [_L("bancos", d=ibs, h="Ressarcimento recebido"), _L("ibs_ressarcimento", c=ibs)]))
        if cbs > 0:
            grupos.append(_G("CBS", [_L("bancos", d=cbs, h="Ressarcimento recebido"), _L("cbs_ressarcimento", c=cbs)]))
    else:  # recolhimento
        if ibs > 0:
            grupos.append(_G("IBS", [_L("ibs_a_recolher", d=ibs, h="Pagamento do saldo devedor"), _L("bancos", c=ibs)]))
        if cbs > 0:
            grupos.append(_G("CBS", [_L("cbs_a_recolher", d=cbs, h="Pagamento do saldo devedor"), _L("bancos", c=cbs)]))
    resumo = []
    if ibs > 0:
        resumo.append({"rotulo": "IBS", "valor": _f(ibs)})
    if cbs > 0:
        resumo.append({"rotulo": "CBS", "valor": _f(cbs)})
    avisos = ["Lançamentos derivados do quadro do slide 16; a informação de que o débito do fornecedor foi extinto vem da apuração assistida ou da DeRE, exceto no split payment e no recolhimento pelo adquirente."]
    return {"resumo": resumo, "grupos": grupos, "avisos": avisos, "fontes": [f"{FONTE}, slides 16 e 19"], "extras": {}}


_OPS = {
    "venda": _op_venda, "compra": _op_compra, "imobilizado": _op_imobilizado, "devolucao_compra": _op_devolucao,
    "adiantamento": _op_adiantamento, "multa_juros_pagos": _op_mj_pagos, "multa_juros_recebidos": _op_mj_recebidos,
}
_FASE_TESTE_OK = {"venda", "compra", "imobilizado"}


def gerar_lancamentos(p) -> dict:
    op = p.operacao
    if p.fase == "teste_2026" and op not in _FASE_TESTE_OK:
        raise ValueError("Em 2026 (período de teste) há registro apenas de venda, compra e imobilizado; as demais operações valem a partir de 2027.")
    r = _op_ciclo(p) if op in _CICLO else _OPS[op](p)
    return {
        "operacao": op,
        "titulo": _TITULO_OP[op],
        "fase": p.fase,
        "resumo": r["resumo"],
        "grupos": r["grupos"],
        "avisos": [AVISO_MODELO] + r["avisos"],
        "fontes": r["fontes"],
        "extras": r["extras"],
        "equilibrado": all(g["equilibrado"] for g in r["grupos"]),
    }


# ═════════════════════════════════════════════════════════════════════════════
# Planos de saúde: regime específico de caixa (Arts. 234 a 243 e 300 a 303)
# ═════════════════════════════════════════════════════════════════════════════

def apurar_saude(p) -> dict:
    al = aliquotas_motor("operadoras_planos_saude_odontologicos", p.ano, None, p.config_overrides)
    cbs_pct = _d(p.cbs_pct if p.cbs_pct is not None else al["cbs"])
    ibs_pct = _d(p.ibs_pct if p.ibs_pct is not None else al["ibs_total"])
    soma = cbs_pct + ibs_pct
    ibs_est_pct = ibs_pct / 2
    saldo_neg = _q(_d(p.base_negativa_inicial))
    ans = ANS_CODIGOS[p.carteira]

    meses, tot = [], {"receitas": Decimal(0), "deducoes": Decimal(0), "base": Decimal(0), "cbs": Decimal(0), "ibs": Decimal(0), "recebido": Decimal(0)}
    for i, m in enumerate(p.meses, start=1):
        rot = m.rotulo.strip() or f"Mês {i}"
        recebido = _q(_d(m.contraprestacoes_recebidas))
        fin = _q(_d(m.receitas_financeiras_liquidadas))
        receitas = recebido + fin
        eventos, cancel = _q(_d(m.eventos_pagos)), _q(_d(m.cancelamentos_restituicoes))
        interm, taxa = _q(_d(m.intermediacao_paga)), _q(_d(m.taxa_administracao_paga))
        deducoes = eventos + cancel + interm + taxa
        resultado = receitas - deducoes
        if p.extrair_imposto_da_base and resultado > 0:
            base_pre = _q(resultado / (1 + soma / 100))
        else:
            base_pre = _q(resultado)
        if base_pre < 0:
            gerada, compens, base_trib = -base_pre, Decimal(0), Decimal(0)
            saldo_neg += gerada
        else:
            gerada = Decimal(0)
            compens = min(saldo_neg, base_pre)
            base_trib = base_pre - compens
            saldo_neg -= compens
        cbs = _q(base_trib * cbs_pct / 100)
        # O IBS é calculado pelo total e só depois dividido entre Estado e Município (o centavo de
        # arredondamento fica com o Município), para fechar com o exemplo do estudo (slide 10).
        ibs = _q(base_trib * ibs_pct / 100)
        ibs_uf = _q(ibs / 2)
        ibs_mun = ibs - ibs_uf
        total = cbs + ibs

        comp = None
        if m.contraprestacoes_emitidas is not None and m.eventos_competencia is not None:
            emit = _q(_d(m.contraprestacoes_emitidas))
            evc = _q(_d(m.eventos_competencia))
            res_comp = emit + fin - evc - cancel - interm - taxa
            base_comp = _q(res_comp / (1 + soma / 100)) if (p.extrair_imposto_da_base and res_comp > 0) else _q(res_comp)
            imposto_comp = _q(max(base_comp, Decimal(0)) * soma / 100)
            desc_rec = emit - recebido
            desc_ev = evc - eventos
            partes = []
            if desc_rec > 0:
                partes.append(f"{_brl(desc_rec)} foram faturados e não recebidos: a receita contábil existe, mas o tributo só nasce no recebimento")
            elif desc_rec < 0:
                partes.append(f"{_brl(-desc_rec)} foram recebidos de contraprestações faturadas antes: tributo no mês do recebimento")
            if desc_ev > 0:
                partes.append(f"{_brl(desc_ev)} de eventos estão provisionados ou avisados e não pagos: a despesa contábil existe, mas ainda não reduz a base")
            elif desc_ev < 0:
                partes.append(f"{_brl(-desc_ev)} de eventos de meses anteriores foram pagos agora e reduzem a base de hoje")
            leitura = "; ".join(partes) + "." if partes else "Competência e caixa coincidem neste mês."
            comp = {
                "contraprestacoes_emitidas": _f(emit), "eventos_competencia": _f(evc),
                "descasamento_receita": _f(desc_rec), "descasamento_eventos": _f(desc_ev),
                "imposto_por_competencia": _f(imposto_comp), "diferenca_vs_caixa": _f(total - imposto_comp),
                "leitura": leitura,
            }

        lanc = [_G(
            f"Apuração de {rot}",
            [_L("cbs_s_receitas", d=cbs, h="CBS"), _L("cbs_a_recolher", c=cbs, h="CBS"),
             _L("ibs_s_receitas_uf", d=ibs_uf, h="IBS estadual"), _L("ibs_a_recolher", c=ibs_uf, h="IBS estadual"),
             _L("ibs_s_receitas_mun", d=ibs_mun, h="IBS municipal"), _L("ibs_a_recolher", c=ibs_mun, h="IBS municipal")],
            "Modelo com dedução da receita; no plano da ANS, nas contas redutoras da receita (-) Tributos Federais (CBS), Estaduais e Municipais (IBS).",
        )]
        meses.append({
            "rotulo": rot,
            "receitas": _f(receitas), "deducoes": _f(deducoes), "resultado": _f(resultado),
            "base_apos_extracao": _f(base_pre), "base_negativa_gerada": _f(gerada), "compensacao_base_negativa": _f(compens),
            "base_tributavel": _f(base_trib), "saldo_base_negativa": _f(saldo_neg),
            "cbs": _f(cbs), "ibs": _f(ibs), "ibs_estadual": _f(ibs_uf), "ibs_municipal": _f(ibs_mun), "total": _f(total),
            "carga_sobre_recebido_pct": round(float(total / recebido * 100), 2) if recebido > 0 else 0.0,
            "competencia": comp, "lancamentos": lanc,
        })
        tot["receitas"] += receitas
        tot["deducoes"] += deducoes
        tot["base"] += base_trib
        tot["cbs"] += cbs
        tot["ibs"] += ibs
        tot["recebido"] += recebido

    avisos = [
        "Base de caixa e apuração mensal (Arts. 235 e 300): conta o que foi efetivamente recebido e só se deduz o custo assistencial efetivamente pago.",
        "Base negativa: pagamentos acima dos recebimentos geram base negativa, dedutível das bases positivas dos 5 anos seguintes, sem atualização (Art. 301). Este cálculo não controla o prazo de 5 anos.",
        "Reembolsos a beneficiários entram nas deduções (Art. 235, § 1º, II), mas não sofrem incidência nem geram crédito (§ 5º).",
        "O estudo extrai o imposto do valor recebido, dividindo por (1 + alíquotas), como no slide 10. Esse passo deve ser confirmado na documentação da DeRE; desmarque a opção para usar o valor sem extração.",
        "A alíquota é a de referência reduzida em 60% (Art. 237). A divisão do IBS entre Estado e Município, em partes iguais, é uma premissa do sistema.",
    ]
    if p.ano == 2026:
        avisos.append("Em 2026 as alíquotas são de teste e o recolhimento é dispensado para quem cumpre as acessórias (Art. 348).")
    return {
        "aliquotas": {"ano": p.ano, "cbs_pct": float(cbs_pct), "ibs_pct": float(ibs_pct), "ibs_estadual_pct": float(ibs_est_pct),
                      "ibs_municipal_pct": float(ibs_pct - ibs_est_pct), "reducao_pct": al["reducao_setor_pct"],
                      "origem": "informadas pelo usuário" if (p.cbs_pct is not None or p.ibs_pct is not None) else "motor do sistema"},
        "meses": meses,
        "totais": {k: _f(v) for k, v in tot.items()} | {"total": _f(tot["cbs"] + tot["ibs"]), "saldo_base_negativa_final": _f(saldo_neg)},
        "avisos": avisos,
        "dere": ALERTAS_DERE,
        "contas_ans": ans,
    }


# ═════════════════════════════════════════════════════════════════════════════
# Crédito sobre juros de empréstimo (Art. 194)
# ═════════════════════════════════════════════════════════════════════════════

def credito_financeiro(p) -> dict:
    if p.aliquota_pct is not None:
        aliq, origem = _d(p.aliquota_pct), "informada pelo usuário"
    else:
        if p.ano not in _ALIQ_FINANCEIRA:
            raise ValueError("A alíquota de serviços financeiros (Art. 233) existe de 2027 a 2033; informe-a manualmente para outro ano.")
        aliq, origem = _d(_ALIQ_FINANCEIRA[p.ano]), f"Art. 233 da LC 214 (redação da LC 227/2026), ano {p.ano}"
    cron = get_cronograma(p.ano, (p.config_overrides or {}).get("cronograma"))
    cbs_ref, ibs_ref = _d(cron["cbs_percentual"]), _d(cron["ibs_percentual"])
    parte_cbs = cbs_ref / (cbs_ref + ibs_ref) if (cbs_ref + ibs_ref) > 0 else Decimal(1)

    linhas, tot = [], {"despesa": Decimal(0), "base": Decimal(0), "credito": Decimal(0), "cbs": Decimal(0), "ibs": Decimal(0)}
    grupos = []
    for i, parc in enumerate(p.parcelas, start=1):
        rot = parc.rotulo.strip() or f"Parcela {i}"
        valor, princ, selic = _q(_d(parc.valor_parcela)), _q(_d(parc.principal)), _q(_d(parc.selic_sobre_principal))
        despesa = valor - princ
        if despesa < 0:
            raise ValueError(f"{rot}: o principal contido na parcela supera o valor da parcela.")
        base = max(despesa - selic, Decimal(0))
        credito = _q(base * aliq / 100)
        cred_cbs = _q(credito * parte_cbs)
        cred_ibs = credito - cred_cbs
        linhas.append({
            "rotulo": rot, "valor_parcela": _f(valor), "principal": _f(princ), "despesa_financeira": _f(despesa),
            "selic_sobre_principal": _f(selic), "base_credito": _f(base), "credito": _f(credito),
            "credito_cbs": _f(cred_cbs), "credito_ibs": _f(cred_ibs),
        })
        grupos.append(_G(f"{rot}: crédito sobre os juros efetivamente pagos",
                         [_L("ibs_a_apropriar", d=cred_ibs, h="IBS"), _L("cbs_a_apropriar", d=cred_cbs, h="CBS"),
                          _L("despesa_financeira", c=credito, h="Crédito de IBS e CBS sobre juros (Art. 194)")]))
        tot["despesa"] += despesa
        tot["base"] += base
        tot["credito"] += credito
        tot["cbs"] += cred_cbs
        tot["ibs"] += cred_ibs
    avisos = [
        "Crédito pelo regime de caixa: só sobre a despesa financeira efetivamente paga, depois de deduzir o principal contido na parcela e a Selic aplicada sobre o principal (Art. 194).",
        "A despesa financeira segue o regime de competência na contabilidade; o crédito é de caixa. Observe o descasamento.",
        "A origem da informação para confirmar o crédito é a DeRE da instituição financeira, enviada depois do fechamento mensal. O mesmo vale para tarifas, comissões e seguros.",
        f"Alíquota usada: {_pct(aliq)} ({origem}). A divisão entre CBS e IBS segue a proporção das alíquotas de referência do ano no cronograma do sistema (estimativa).",
        "Vale para quem toma crédito e não está sujeito ao regime específico de serviços financeiros; o crédito se limita ao que o tomador efetivamente pagou.",
    ]
    return {
        "aliquota_pct": float(aliq), "origem_aliquota": origem, "linhas": linhas,
        "totais": {k: _f(v) for k, v in tot.items()}, "grupos": grupos, "avisos": avisos,
        "fontes": [f"{FONTE}, slides 34 a 36", "LC 214/2025, Arts. 194 e 233"],
    }


# ═════════════════════════════════════════════════════════════════════════════
# Razão auxiliar de créditos e conciliação com a apuração assistida
# ═════════════════════════════════════════════════════════════════════════════

def _razao_tributo(nome: str, m, conta_ap, conta_apr, conta_res, conta_rec) -> dict:
    ini_ap, ent, est_ap, apropr = _q(_d(m.a_apropriar_inicial)), _q(_d(m.entradas)), _q(_d(m.estornos_a_apropriar)), _q(_d(m.apropriado_no_periodo))
    ini_apr, est_apr, util, pedido = _q(_d(m.apropriado_inicial)), _q(_d(m.estornos_apropriado)), _q(_d(m.utilizado_compensacao)), _q(_d(m.pedido_ressarcimento))
    deb = _q(_d(m.debitos_periodo))
    fin_ap = ini_ap + ent - est_ap - apropr
    fin_apr = ini_apr + apropr - est_apr - util - pedido
    inconsist = []
    if fin_ap < 0:
        inconsist.append(f"{nome}: o saldo final da conta do ativo a apropriar ficou negativo; confira as entradas e as apropriações.")
    if fin_apr < 0:
        inconsist.append(f"{nome}: o saldo final da conta do ativo apropriado ficou negativo; a utilização e o pedido superam o crédito disponível.")
    if util > deb:
        inconsist.append(f"{nome}: a compensação supera o débito do período.")
    resultado = deb - util  # positivo: devedor
    grupos = []
    if apropr > 0:
        grupos.append(_G(f"{nome}: apropriação do crédito", [_L(conta_apr, d=apropr), _L(conta_ap, c=apropr)]))
    if util > 0:
        grupos.append(_G(f"{nome}: compensação com o débito do período", [_L(conta_res, d=util), _L(conta_apr, c=util)]))
    if pedido > 0:
        grupos.append(_G(f"{nome}: pedido de ressarcimento", [_L(conta_rec, d=pedido), _L(conta_apr, c=pedido)]))
    return {
        "nome": nome,
        "a_apropriar": {"inicial": _f(ini_ap), "entradas": _f(ent), "estornos": _f(est_ap), "apropriado": _f(apropr), "final": _f(fin_ap)},
        "apropriado": {"inicial": _f(ini_apr), "apropriado": _f(apropr), "estornos": _f(est_apr), "utilizado": _f(util),
                       "pedido_ressarcimento": _f(pedido), "final": _f(fin_apr)},
        "debitos": _f(deb), "resultado_contabil": _f(resultado),
        "total_creditos_final": _f(fin_ap + fin_apr),
        "grupos": grupos, "inconsistencias": inconsist,
    }


def razao_creditos(p) -> dict:
    out = {"periodo": p.periodo, "ibs": _razao_tributo("IBS", p.ibs, "ibs_a_apropriar", "ibs_apropriado", "ibs_a_recolher", "ibs_ressarcimento"),
           "cbs": _razao_tributo("CBS", p.cbs, "cbs_a_apropriar", "cbs_apropriado", "cbs_a_recolher", "cbs_ressarcimento")}
    conc = []
    for chave, m in (("ibs", p.ibs), ("cbs", p.cbs)):
        r = out[chave]
        portal = m.resultado_apuracao_assistida
        if portal is None:
            continue
        dif = _q(_d(r["resultado_contabil"]) - _d(portal))
        ok = abs(dif) <= Decimal("0.05")
        sug = []
        if not ok and dif > 0:
            sug = [
                "O portal mostra menos imposto a pagar que a contabilidade: pode haver crédito reconhecido no portal que ainda está 'a apropriar' ou fora da escrituração.",
                "Verifique notas de entrada ainda não escrituradas e débitos da contabilidade que o portal não registrou (notas canceladas, ajustes).",
            ]
        elif not ok:
            sug = [
                "O portal mostra mais imposto a pagar que a contabilidade: pode haver crédito contabilizado que o portal não reconhece, por débito do fornecedor ainda não extinto.",
                "Verifique notas de saída não escrituradas, estornos lançados só na contabilidade e juros ou multas.",
            ]
        conc.append({"tributo": r["nome"], "resultado_contabil": r["resultado_contabil"], "resultado_portal": _f(_d(portal)),
                     "diferenca": _f(dif), "conciliado": ok, "sugestoes": sug})
    out["conciliacao"] = conc
    out["avisos"] = [
        AVISO_MODELO,
        "Resultado positivo é devedor (imposto a pagar) e negativo é credor, como no portal da apuração assistida.",
        "O crédito (contas do ativo) só passa de 'a apropriar' para 'apropriado' quando o débito da etapa anterior é extinto (Art. 27); a apuração assistida mostra essa informação.",
    ]
    return out
