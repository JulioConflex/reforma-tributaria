"""
Sensibilidade do estudo ao crédito de entrada.

Ninguém sabe ao certo quanto do CBS/IBS das vendas será compensado por créditos das compras. Este módulo
refaz a comparação de regimes com créditos próximos ao informado (padrão: de 20 em 20 pontos percentuais
para cada lado, de 10 em 10) e responde três perguntas:

  1. O regime recomendado muda se o crédito for diferente do estimado?
  2. Quanto vale cada ponto percentual de crédito?
  3. Que crédito a empresa precisaria aproveitar para a reforma não aumentar a sua carga?

O deslocamento (delta) é aplicado ao crédito-base de cada regime: no modo personalizado os dois regimes que
aproveitam crédito (Lucro Presumido e Lucro Real) têm o mesmo crédito-base; no modo automático cada um parte
do seu padrão. Simples e MEI não aproveitam crédito e ficam constantes.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Optional

from .calculadora import simular
from .estudo_dados import ANO_PLENO, REGIMES_COM_CREDITO, EstudoDados, RegimeEstudo, melhor_regime

JANELA_TABELA = (-20, -10, 0, 10, 20)   # pontos percentuais em relação ao crédito-base
PASSO_TABELA = 10
ALCANCE_CURVA = 30                       # pontos percentuais para cada lado, no gráfico


@dataclass
class PontoCredito:
    delta: int
    credito: dict          # regime -> fração 0..1
    atual: dict            # regime -> carga total (R$) do sistema atual
    ref: dict              # regime -> carga total (R$) do sistema novo no ano de referência
    pleno: dict            # regime -> carga total (R$) do sistema novo em 2033
    melhor_ref: str
    melhor_pleno: str


@dataclass
class Equilibrio:
    """Crédito em que o sistema novo custa o mesmo que o atual (só tributos que a reforma altera)."""
    status: str                  # "cruza" | "sempre_menor" | "sempre_maior"
    credito: Optional[float]     # fração; None quando não cruza dentro de 0% a 100%


@dataclass
class Virada:
    delta: int                   # pontos percentuais (negativo: crédito menor que o base)
    para: str                    # regime que passa a ter a menor carga


@dataclass
class Sensibilidade:
    ano_ref: int
    sensiveis: list              # regimes presentes que aproveitam crédito
    base: dict                   # regime -> crédito-base (fração), todos os regimes presentes
    deltas_tabela: list
    deltas: list                 # todos os pontos avaliados (de 1 em 1 ponto)
    pontos: dict                 # delta -> PontoCredito
    equilibrio_ref: dict         # regime sensível -> Equilibrio
    equilibrio_pleno: dict
    viradas_ref: dict            # {"baixo": Virada | None, "cima": Virada | None}
    viradas_pleno: dict
    melhor_base_ref: str
    melhor_base_pleno: str
    reais_por_pp_ref: dict = field(default_factory=dict)     # regime -> R$ de carga por ponto percentual de crédito (por operação)
    reais_por_pp_pleno: dict = field(default_factory=dict)

    @property
    def estavel_ref(self) -> bool:
        return all(self.pontos[d].melhor_ref == self.melhor_base_ref for d in self.deltas_tabela)

    @property
    def estavel_pleno(self) -> bool:
        return all(self.pontos[d].melhor_pleno == self.melhor_base_pleno for d in self.deltas_tabela)

    @property
    def sem_efeito_ref(self) -> bool:
        """No ano de referência o crédito não muda nada (ex.: 2026, quando CBS/IBS são simbólicos)."""
        return all(
            abs(self.pontos[d].ref[r] - self.pontos[0].ref[r]) < 0.005
            for d in self.deltas_tabela for r in self.sensiveis
        )


def _clip(x: float) -> float:
    return max(0.0, min(1.0, round(x, 6)))


def _janela(lo_abs: int, hi_abs: int) -> list:
    """Cinco cenários em torno do crédito-base; se bater em 0% ou 100%, desloca a janela."""
    w = list(JANELA_TABELA)
    while w[0] < lo_abs and w[-1] + PASSO_TABELA <= hi_abs:
        w = [x + PASSO_TABELA for x in w]
    while w[-1] > hi_abs and w[0] - PASSO_TABELA >= lo_abs:
        w = [x - PASSO_TABELA for x in w]
    return [x for x in w if lo_abs <= x <= hi_abs]


def _avaliar(rg: RegimeEstudo, credito: float) -> tuple:
    """(atual, ref, pleno) em carga total para um crédito."""
    res = simular(rg.entrada.model_copy(update={"percentual_credito_entrada": credito}))
    pleno = next(p.total_sistema_novo for p in res.projecao_2026_2033 if p.ano == ANO_PLENO)
    # No Lucro Real o IRPJ/CSLL acompanha o crédito (ele reduz os tributos sobre a receita e, com isso, o lucro cresce); no
    # Presumido o `res` não influi.
    return (
        res.sistema_atual.total + rg.ic_total("hoje", res),
        res.sistema_novo.total + rg.ic_total("ref", res),
        pleno + rg.ic_total(ANO_PLENO, res),
    )


def _diferenca_tributos(rg: RegimeEstudo, credito: float) -> tuple:
    """(novo - atual) nos tributos sobre a receita, no ano de referência e em 2033."""
    res = simular(rg.entrada.model_copy(update={"percentual_credito_entrada": credito}))
    pleno = next(p.total_sistema_novo for p in res.projecao_2026_2033 if p.ano == ANO_PLENO)
    atual = res.sistema_atual.total
    return res.sistema_novo.total - atual, pleno - atual


def _equilibrio(rg: RegimeEstudo, idx: int) -> Equilibrio:
    """Crédito em que novo == atual; idx 0 = ano de referência, 1 = 2033."""
    def f(c: float) -> float:
        return _diferenca_tributos(rg, c)[idx]

    f0, f1 = f(0.0), f(1.0)
    if f0 <= 0.005:
        return Equilibrio("sempre_menor", 0.0)
    if f1 > 0.005:
        return Equilibrio("sempre_maior", None)
    c = f0 / (f0 - f1)                      # raiz da reta; a função é linear no crédito
    if abs(f(c)) > 0.005:                   # se não for, refina por bisseção
        lo, hi = 0.0, 1.0
        for _ in range(40):
            mid = (lo + hi) / 2
            if f(mid) > 0:
                lo = mid
            else:
                hi = mid
        c = (lo + hi) / 2
    return Equilibrio("cruza", round(c, 4))


def calcular_sensibilidade(dados: EstudoDados) -> Optional[Sensibilidade]:
    sensiveis = [r for r in REGIMES_COM_CREDITO if r in dados.regimes]
    if not sensiveis:
        return None
    base = {r: rg.credito for r, rg in dados.regimes.items()}
    base_pp = {r: round(base[r] * 100, 6) for r in sensiveis}
    lo_abs = -int(math.floor(min(base_pp.values())))
    hi_abs = int(math.floor(100 - max(base_pp.values())))

    deltas_tabela = _janela(lo_abs, hi_abs)
    if 0 not in deltas_tabela:
        deltas_tabela = sorted(set(deltas_tabela) | {0})
    lo = min(max(lo_abs, -ALCANCE_CURVA), min(deltas_tabela))
    hi = max(min(hi_abs, ALCANCE_CURVA), max(deltas_tabela))
    deltas = list(range(lo, hi + 1))

    pontos: dict = {}
    for d in deltas:
        credito, atual, ref, pleno = {}, {}, {}, {}
        for r, rg in dados.regimes.items():
            if r in sensiveis:
                c = _clip(base[r] + d / 100)
                a, n, p = _avaliar(rg, c)
                credito[r], atual[r], ref[r], pleno[r] = c, a, n, p
            else:
                credito[r], atual[r], ref[r], pleno[r] = base[r], rg.carga_atual, rg.carga_novo, rg.carga_pleno
        pontos[d] = PontoCredito(
            delta=d, credito=credito, atual=atual, ref=ref, pleno=pleno,
            melhor_ref=melhor_regime(ref, dados.principal),
            melhor_pleno=melhor_regime(pleno, dados.principal),
        )

    melhor_base_ref = pontos[0].melhor_ref
    melhor_base_pleno = pontos[0].melhor_pleno

    def _viradas(attr: str, melhor_base: str) -> dict:
        out: dict = {"baixo": None, "cima": None}
        for d in range(-1, lo - 1, -1):
            m = getattr(pontos[d], attr)
            if m != melhor_base:
                out["baixo"] = Virada(d, m)
                break
        for d in range(1, hi + 1):
            m = getattr(pontos[d], attr)
            if m != melhor_base:
                out["cima"] = Virada(d, m)
                break
        return out

    por_pp_ref, por_pp_pleno = {}, {}
    if hi > lo:
        for r in sensiveis:
            por_pp_ref[r] = (pontos[hi].ref[r] - pontos[lo].ref[r]) / (hi - lo)
            por_pp_pleno[r] = (pontos[hi].pleno[r] - pontos[lo].pleno[r]) / (hi - lo)

    return Sensibilidade(
        ano_ref=dados.ano,
        sensiveis=sensiveis,
        base=base,
        deltas_tabela=deltas_tabela,
        deltas=deltas,
        pontos=pontos,
        equilibrio_ref={r: _equilibrio(dados.regimes[r], 0) for r in sensiveis},
        equilibrio_pleno={r: _equilibrio(dados.regimes[r], 1) for r in sensiveis},
        viradas_ref=_viradas("melhor_ref", melhor_base_ref),
        viradas_pleno=_viradas("melhor_pleno", melhor_base_pleno),
        melhor_base_ref=melhor_base_ref,
        melhor_base_pleno=melhor_base_pleno,
        reais_por_pp_ref=por_pp_ref,
        reais_por_pp_pleno=por_pp_pleno,
    )


def garantir_sensibilidade(dados: EstudoDados) -> Optional[Sensibilidade]:
    """
    Calcula a sensibilidade ao crédito de entrada uma única vez e a guarda em `dados.sensibilidade`.
    Se o cálculo falhar, o estudo sai sem a seção de cenários em vez de falhar por inteiro.
    """
    if dados.sensibilidade is None:
        try:
            dados.sensibilidade = calcular_sensibilidade(dados)
        except Exception:  # noqa: BLE001 (a seção é opcional; o erro fica no log)
            logging.getLogger(__name__).warning("Falha ao calcular a sensibilidade ao crédito", exc_info=True)
            dados.sensibilidade = None
    return dados.sensibilidade
