"""
Dados consolidados do estudo tributário em HTML.

O estudo precisa mostrar os mesmos números da tela "Regime ideal" (/comparar-regimes):

  * crédito de entrada por regime: o padrão do sistema (Lucro Presumido 30%, Lucro Real 50%,
    Simples e MEI sem crédito) ou, no modo personalizado, o valor informado para os dois regimes
    que aproveitam crédito;
  * carga total = tributos sobre a receita (sistema atual ou novo) + IRPJ/CSLL atribuível à
    operação, calculado por `_irpj_csll_por_operacao` (a mesma função da tela, que inclui o
    adicional de 10% do IRPJ).

Este módulo não depende das rotas: o crédito padrão por regime chega como parâmetro.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from ..models.schemas import RegimeTributario, SimulacaoComProjecaoOutput, SimulacaoInput
from .calculadora import _irpj_csll_detalhe, _irpj_csll_por_operacao, simular
from .operadoras import cooperativa_do_setor
from .regras import get_setor, validar_mei, validar_simples

REGIMES = ("lucro_real", "lucro_presumido", "simples_nacional", "mei")
REGIMES_COM_CREDITO = ("lucro_presumido", "lucro_real")
LIMITE_LP = 78_000_000.0
MOTIVO_LIMITE_LP = "Faturamento anual acima do limite do Lucro Presumido (R$ 78 milhões/ano), obrigatório Lucro Real."
ANO_PLENO = 2033
ANO_SISTEMA_ATUAL = 2026   # "hoje": as regras em vigor na data do estudo (presunção do Lucro Presumido com acréscimo de 10%)
_ROTULO = {"mei": "MEI", "simples_nacional": "Simples Nacional", "lucro_presumido": "Lucro Presumido", "lucro_real": "Lucro Real"}


@dataclass
class RegimeEstudo:
    """Resultado de um regime, já com o crédito e o IRPJ/CSLL que a tela usa."""
    regime: str
    credito: float                          # fração 0..1 aplicada a este regime
    entrada: SimulacaoInput                 # entrada usada em simular() (para refazer cenários)
    res: SimulacaoComProjecaoOutput         # no ano de referência
    res_pleno: SimulacaoComProjecaoOutput   # em 2033 (sistema pleno), para detalhar a composição
    ic_op: float                            # IRPJ + CSLL da operação (R$), igual ao da tela
    ic_estimavel: bool = True               # False: Lucro Real sem despesas informadas (IRPJ/CSLL = 0)
    setor: dict = field(default_factory=dict)
    faturamento_anual: float = 0.0
    _cache_ic: dict = field(default_factory=dict, repr=False)

    @property
    def valor(self) -> float:
        return self.res.valor_operacao

    def _tributos_op(self, periodo, res=None) -> float:
        """
        Tributos sobre a receita da operação (R$, líquidos do crédito de entrada) no período, no `res` dado (padrão: o do regime).
        periodo: "hoje" (sistema atual), "ref" (regime regular no ano de referência) ou um ano da transição.
        """
        res = res or self.res
        if periodo == "hoje":
            return res.sistema_atual.total
        ano = res.ano if periodo == "ref" else periodo
        if ano == res.ano:
            return res.sistema_novo.total
        for p in res.projecao_2026_2033:
            if p.ano == ano:
                return p.total_sistema_novo
        raise KeyError(ano)

    def _ano_regras(self, periodo) -> int:
        """Ano cujas regras de IRPJ/CSLL valem no período: "hoje" é 2026, "ref" é o ano de referência."""
        if periodo == "hoje":
            return min(self.res.ano, ANO_SISTEMA_ATUAL)
        return self.res.ano if periodo == "ref" else periodo

    def ic_detalhe(
        self, despesas_mensais: Optional[float] = None, ano: Optional[int] = None,
        periodo=None, res=None,
    ) -> Optional[dict]:
        """
        Passo a passo do IRPJ/CSLL da operação (bases, percentuais, adicional) no período: "hoje", "ref" (padrão, ano de
        referência) ou um ano (`ano=`). `res` refaz o cálculo com outro resultado do motor (outro crédito de entrada).
        No Lucro Real o lucro é a receita menos as despesas menos os tributos sobre a receita DO PRÓPRIO PERÍODO, líquidos do
        crédito (o "resultado antes do IRPJ/CSLL" da DRE); no Presumido só as regras do ano mudam. None no Simples/MEI e sem
        despesas no Lucro Real.
        """
        if periodo is None:
            periodo = ano if ano is not None else "ref"
        desp = despesas_mensais if despesas_mensais is not None else self.entrada.despesas_mensais
        return _irpj_csll_detalhe(
            self.regime, self.setor, self.valor, self.faturamento_anual, desp, self._ano_regras(periodo),
            aliquota_iss=self.entrada.aliquota_iss,
            tributos_liquidos_op=self._tributos_op(periodo, res) if self.regime == "lucro_real" else None,
        )

    def ic_total(self, periodo, res=None) -> float:
        """IRPJ + CSLL da operação (R$) no período, com as despesas informadas (0 quando não há o que calcular)."""
        det = self.ic_detalhe(periodo=periodo, res=res)
        return det["total"] if det else 0.0

    def ic_ano(self, ano: int) -> float:
        """
        IRPJ + CSLL da operação no ano da transição. Muda entre anos no Lucro Presumido (acréscimo da presunção sobre a parcela
        acima de R$ 5 milhões: 10% em 2026, 20% de 2027 em diante) e no Lucro Real (os tributos sobre a receita de cada ano mudam
        o lucro); no Simples e no MEI não há IRPJ/CSLL somado.
        """
        if ano == self.res.ano:
            return self.ic_op
        if self.regime not in ("lucro_presumido", "lucro_real"):
            return self.ic_op
        if ano not in self._cache_ic:
            self._cache_ic[ano] = self.ic_total(ano)
        return self._cache_ic[ano]

    @property
    def ic_hoje(self) -> float:
        """IRPJ/CSLL de hoje (a coluna "sistema atual"): regras de 2026 e, no Lucro Real, os tributos do sistema atual."""
        if "hoje" not in self._cache_ic:
            self._cache_ic["hoje"] = self.ic_total("hoje") if self.regime in ("lucro_presumido", "lucro_real") else self.ic_op
        return self._cache_ic["hoje"]

    @property
    def ic_pleno(self) -> float:
        return self.ic_ano(ANO_PLENO)

    @property
    def carga_atual(self) -> float:
        return self.res.sistema_atual.total + self.ic_hoje

    @property
    def carga_novo(self) -> float:
        return self.res.sistema_novo.total + self.ic_op

    @property
    def carga_pleno(self) -> float:
        return self.res_pleno.sistema_novo.total + self.ic_pleno

    def carga_ano(self, ano: int) -> float:
        """Carga total do ano da transição: tributos da projeção + IRPJ/CSLL com as regras daquele ano."""
        for p in self.res.projecao_2026_2033:
            if p.ano == ano:
                return p.total_sistema_novo + self.ic_ano(ano)
        raise KeyError(ano)

    def pct(self, v: float) -> float:
        return v / self.valor * 100 if self.valor else 0.0


@dataclass
class EstudoDados:
    principal: str
    ano: int
    regimes: dict                           # regime -> RegimeEstudo (ordem de REGIMES)
    credito_manual: bool
    credito_informado: Optional[float]      # fração, só no modo personalizado
    despesas_informadas: bool
    faturamento_anual: float
    sensibilidade: Optional[object] = None  # preenchido por estudo_sensibilidade.calcular_sensibilidade

    @property
    def resultado(self) -> SimulacaoComProjecaoOutput:
        return self.regimes[self.principal].res

    @property
    def comparativo(self) -> dict:
        return {k: v.res for k, v in self.regimes.items() if k != self.principal}

    @property
    def valor(self) -> float:
        return self.regimes[self.principal].valor

    def anualiza(self, delta_mensal: float) -> float:
        """Diferença mensal (sobre a base da operação) projetada para um ano, pelo faturamento anual informado."""
        base = self.valor or 1.0
        fat = self.faturamento_anual or base * 12
        return delta_mensal / base * fat

    @property
    def preliminar(self) -> bool:
        """
        True quando o regime recomendado é o Lucro Real mas o IRPJ/CSLL dele não pôde ser estimado (despesas não
        informadas): ele aparece com carga menor do que teria de fato. Se outro regime vence mesmo assim, a
        conclusão é robusta, porque somar o IRPJ/CSLL só amplia a diferença.
        """
        lr = self.regimes.get("lucro_real")
        return lr is not None and not lr.ic_estimavel and self.melhor() == "lucro_real"

    def melhor_por_ano(self, anos=range(2026, 2034)) -> dict:
        """Regime de menor carga total em cada ano da transição: {ano: regime}."""
        return {a: self.melhor({k: v.carga_ano(a) for k, v in self.regimes.items()}) for a in anos}

    def melhor(self, cargas: Optional[dict] = None) -> str:
        """Regime de menor carga total. No empate, mantém o regime atual."""
        if cargas is None:
            cargas = {k: v.carga_novo for k, v in self.regimes.items()}
        return melhor_regime(cargas, self.principal)


def melhor_regime(cargas: dict, principal: str) -> str:
    """Menor carga total; empate (centavos) favorece o regime atual e depois a ordem de REGIMES."""
    ordem = {r: i for i, r in enumerate(REGIMES)}
    return min(cargas, key=lambda k: (round(cargas[k], 2), 0 if k == principal else 1, ordem.get(k, 9)))


def credito_do_regime(regime: str, informado: float, manual: bool, padrao: dict) -> float:
    """Mesma regra da tela: personalizado vale para Lucro Presumido e Lucro Real, o resto usa o padrão."""
    if manual and regime in REGIMES_COM_CREDITO:
        return informado
    return padrao.get(regime, informado)


def montar_dados(
    entrada: SimulacaoInput,
    credito_manual: Optional[bool],
    credito_padrao: dict,
) -> EstudoDados:
    """
    Roda o motor para os regimes elegíveis, com o crédito e o IRPJ/CSLL da tela.

    `credito_manual=None` é o legado (cliente antigo sem o campo): considera personalizado quando
    o percentual enviado é maior que zero, porque a interface antiga enviava 0 no modo automático.
    Levanta ValueError se o regime simulado não puder ser calculado ou não for permitido para o faturamento
    e a atividade informados (a rota responde 400 com a mesma mensagem da tela).
    """
    informado = float(entrada.percentual_credito_entrada or 0.0)
    manual = bool(credito_manual) if credito_manual is not None else informado > 0.0

    ov = entrada.config_overrides
    ov_set = ov.setores if ov else {}
    setor = get_setor(entrada.setor_id, ov_set or None, entrada.cenario_reducao, entrada.presuncao_lp)

    fat = entrada.faturamento_anual or 0.0
    valor = entrada.valor
    base = entrada
    if base.faturamento_mensal is None and valor > 0:
        # A tela "Regime ideal" não envia a receita mensal: o estudo trata a base da operação como mensal.
        base = base.model_copy(update={"faturamento_mensal": valor})

    principal = entrada.regime.value if hasattr(entrada.regime, "value") else str(entrada.regime)
    cooperativa = cooperativa_do_setor(setor, entrada.cooperativa)

    # Como na tela, o regime simulado precisa ser permitido para o faturamento e a atividade informados: um estudo
    # que "recomenda" um regime que a tela marca como indisponível seria enganoso.
    if principal == "simples_nacional":
        permitido, motivo = validar_simples(setor, fat, cooperativa)
    elif principal == "mei":
        permitido, motivo = validar_mei(setor, fat)
    elif principal == "lucro_presumido":
        permitido, motivo = fat <= LIMITE_LP, MOTIVO_LIMITE_LP
    else:
        permitido, motivo = True, ""
    if not permitido:
        raise ValueError(f"O regime simulado ({_ROTULO.get(principal, principal)}) não é permitido para esta empresa: {motivo}")

    regimes: dict = {}
    for r in REGIMES:
        if r != principal:
            if r == "simples_nacional" and not validar_simples(setor, fat, cooperativa)[0]:
                continue
            if r == "lucro_presumido" and fat > LIMITE_LP:
                continue
            if r == "mei" and not validar_mei(setor, fat)[0]:
                continue
        cred = credito_do_regime(r, informado, manual, credito_padrao)
        try:
            ent = base.model_copy(update={"regime": RegimeTributario(r), "percentual_credito_entrada": cred})
            res = simular(ent)
            res_pleno = simular(ent.model_copy(update={"ano": ANO_PLENO}))
        except Exception:
            if r == principal:
                raise
            continue
        ic = _irpj_csll_por_operacao(r, setor, valor, fat, entrada.despesas_mensais, entrada.ano,
                                     aliquota_iss=entrada.aliquota_iss,
                                     tributos_liquidos_op=res.sistema_novo.total if r == "lucro_real" else None)
        estimavel = not (r == "lucro_real" and entrada.despesas_mensais is None)
        regimes[r] = RegimeEstudo(
            regime=r, credito=cred, entrada=ent, res=res, res_pleno=res_pleno,
            ic_op=ic, ic_estimavel=estimavel, setor=setor, faturamento_anual=fat,
        )

    return EstudoDados(
        principal=principal,
        ano=entrada.ano,
        regimes=regimes,
        credito_manual=manual,
        credito_informado=informado if manual else None,
        despesas_informadas=entrada.despesas_mensais is not None,
        faturamento_anual=fat,
    )


# ─── Decomposição por tributo (gráficos e memória de cálculo) ──────────────

FAMILIAS_ORDEM = ("pis_cofins", "icms", "iss", "is", "das", "cbs", "ibs", "irpj_csll")

FAMILIA_LABEL = {
    "pis_cofins": "PIS/COFINS",
    "icms": "ICMS",
    "iss": "ISS",
    "is": "Imposto Seletivo",
    "das": "DAS",
    "cbs": "CBS",
    "ibs": "IBS",
    "irpj_csll": "IRPJ/CSLL",
}

# Tons quentes: tributos do sistema atual. Tons frios: os da reforma. Cinza hachurado: IRPJ/CSLL.
FAMILIA_COR = {
    "pis_cofins": "#E8A838",
    "icms": "#BA4A00",
    "iss": "#E67E22",
    "is": "#C0392B",
    "das": "#17A589",
    "cbs": "#01D1FF",
    "ibs": "#1E6FD9",
    "irpj_csll": "#7C8BA8",
}


def familia(nome: str) -> str:
    """Família do tributo a partir do nome devolvido pelo motor ('CBS (alíquota-ref. 10.5%...)' -> 'cbs')."""
    n = (nome or "").strip().upper()
    if n.startswith("BASE DE CÁLCULO"):
        return "base"
    if n.startswith(("PIS", "COFINS")):
        return "pis_cofins"
    if n.startswith("ICMS"):
        return "icms"
    if n.startswith("ISS"):
        return "iss"
    if n.startswith("CBS"):
        return "cbs"
    if n.startswith("IBS"):
        return "ibs"
    if n.startswith("IS,") or n.startswith("IS "):
        return "is"
    if n.startswith("DAS"):
        return "das"
    return "outros"


def decompor(sistema) -> dict:
    """
    Soma os tributos de um sistema por família, sem as linhas informativas (que não entram no total).
    Retorna {família: {"valor": R$ devido, "bruto": R$ antes do crédito (ou o próprio valor)}}.
    """
    saida: dict = {}
    for d in sistema.detalhes:
        if d.informativo:
            continue
        f = familia(d.nome)
        acc = saida.setdefault(f, {"valor": 0.0, "bruto": 0.0})
        acc["valor"] += d.valor
        acc["bruto"] += d.valor_bruto if d.valor_bruto is not None else d.valor
    return saida


def composicao_pct(rg: "RegimeEstudo", periodo: str) -> list:
    """
    Carga total por família em % da operação, na ordem canônica: [(família, %)].
    periodo: 'hoje' (sistema atual), 'ref' (sistema novo no ano de referência) ou 'pleno' (2033).
    """
    if periodo == "hoje":
        sistema, ic = rg.res.sistema_atual, rg.ic_hoje
    elif periodo == "pleno":
        sistema, ic = rg.res_pleno.sistema_novo, rg.ic_pleno
    else:
        sistema, ic = rg.res.sistema_novo, rg.ic_op
    por_fam = decompor(sistema)
    v = rg.valor or 1.0
    saida = []
    for f in FAMILIAS_ORDEM:
        if f == "irpj_csll":
            val = ic
        else:
            val = por_fam.get(f, {}).get("valor", 0.0)
        saida.append((f, val / v * 100))
    # o que o motor devolver fora das famílias conhecidas não pode sumir do total
    outros = por_fam.get("outros", {}).get("valor", 0.0)
    if abs(outros) > 0.004:
        saida.append(("outros", outros / v * 100))
    return saida


def ponte(res: SimulacaoComProjecaoOutput) -> list:
    """
    Passos da cascata 'sistema atual -> sistema novo' (tributos sobre a receita, sem IRPJ/CSLL):
    o que sai (PIS/COFINS, ISS/ICMS), o que entra (CBS e IBS brutos) e o crédito de entrada que os abate.
    A soma dos passos fecha exatamente com o total do sistema novo.
    """
    atual, novo = decompor(res.sistema_atual), decompor(res.sistema_novo)
    passos = [{"rotulo": "Sistema atual", "valor": res.sistema_atual.total, "tipo": "total"}]

    def delta(f: str) -> float:
        return novo.get(f, {"valor": 0.0})["valor"] - atual.get(f, {"valor": 0.0})["valor"]

    for f in ("pis_cofins", "icms", "iss", "is", "das", "outros"):
        d = delta(f)
        if abs(d) < 0.005:
            continue
        nome = FAMILIA_LABEL.get(f, "Outros")
        zerou = abs(novo.get(f, {"valor": 0.0})["valor"]) < 0.005
        if f in ("pis_cofins", "icms", "iss", "das") and d < 0:
            rotulo = f"{nome} extinto" if zerou else f"{nome} reduzido"
        else:
            rotulo = nome
        passos.append({"rotulo": rotulo, "valor": d, "tipo": "delta", "familia": f})

    credito = 0.0
    for f in ("cbs", "ibs"):
        if f in novo and abs(novo[f]["bruto"]) >= 0.005:
            passos.append({"rotulo": f"{FAMILIA_LABEL[f]} bruto", "valor": novo[f]["bruto"], "tipo": "delta", "familia": f})
            credito += novo[f]["bruto"] - novo[f]["valor"]
    if credito >= 0.005:
        passos.append({"rotulo": "Créditos de entrada", "valor": -credito, "tipo": "delta", "familia": "credito"})
    passos.append({"rotulo": f"Sistema novo ({res.ano})", "valor": res.sistema_novo.total, "tipo": "total"})
    return passos


def trechos_melhor(melhor_por_ano: dict) -> list:
    """Agrupa anos consecutivos com o mesmo regime de menor carga: [(regime, ano_ini, ano_fim)]."""
    trechos: list = []
    for ano in sorted(melhor_por_ano):
        rg = melhor_por_ano[ano]
        if trechos and trechos[-1][0] == rg:
            trechos[-1][2] = ano
        else:
            trechos.append([rg, ano, ano])
    return [tuple(t) for t in trechos]
