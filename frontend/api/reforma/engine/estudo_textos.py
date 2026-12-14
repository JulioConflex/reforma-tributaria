"""Textos e blocos de interface reaproveitados pelas páginas do estudo em HTML."""
from __future__ import annotations

from .estudo_base import _esc, _fmt_ref_pct, REGIME_LABEL
from .estudo_dados import REGIMES_COM_CREDITO


def _txt_credito(dados) -> str:
    """Texto curto do crédito de entrada usado no estudo (padrão por regime ou valor informado)."""
    if dados.credito_manual and dados.credito_informado is not None:
        com_dentro = any(r in dados.regimes for r in ("simples_nacional", "mei"))
        return (
            f"{_fmt_ref_pct(dados.credito_informado)} (valor informado, usado no Lucro Presumido e no Lucro Real"
            + ("; Simples Nacional e MEI não aproveitam crédito)" if com_dentro else ")")
        )
    partes = [
        f"{REGIME_LABEL[r]} {_fmt_ref_pct(dados.regimes[r].credito)}"
        for r in REGIMES_COM_CREDITO if r in dados.regimes
    ]
    return "padrão do sistema por regime (" + ", ".join(partes) + "; Simples Nacional e MEI não aproveitam crédito)"


def definicao_credito(exemplo_pct: float = 0.4) -> str:
    """Definição de 'crédito de entrada' em linguagem de cliente, com exemplo numérico."""
    p = round(exemplo_pct * 100)
    return (
        "O <strong>crédito de entrada</strong> é a parte do CBS/IBS devido nas suas vendas que é abatida pelos "
        "créditos das suas compras (insumos, serviços e bens usados na atividade). "
        f"Exemplo: com crédito de {p}%, de cada R$ 100 de CBS/IBS devidos nas vendas, R$ {p} são abatidos pelos "
        f"créditos das compras e R$ {100 - p} são pagos. Quanto mais a empresa compra de fornecedores que destacam "
        "CBS/IBS em nota fiscal, maior tende a ser esse percentual."
    )


def frase_sensibilidade(dados):
    """
    Uma frase sobre a estabilidade da recomendação diante do crédito de entrada, com a referência cruzada à seção
    de cenários (@@SEC:cenarios@@ e @@PAG:cenarios@@ são resolvidos em estudo_base.numerar). None sem sensibilidade.
    """
    sens = dados.sensibilidade
    if sens is None:
        return None
    ref = "(seção @@SEC:cenarios@@, página @@PAG:cenarios@@)"
    if sens.sem_efeito_ref:
        return ("No ano de referência o CBS e o IBS ainda são simbólicos, então o crédito de entrada não altera a carga; "
                f"o efeito aparece a partir de 2027 {ref}.")
    if sens.estavel_ref:
        lo, hi = min(sens.deltas_tabela), max(sens.deltas_tabela)
        if lo == 0:
            faixa = f"até {hi} pontos percentuais acima do informado"
        elif hi == 0:
            faixa = f"até {abs(lo)} pontos percentuais abaixo do informado"
        else:
            faixa = f"de {abs(lo)} pontos percentuais abaixo até {hi} acima do informado"
        return f"A recomendação se mantém para créditos {faixa} {ref}."
    return ("A recomendação depende do crédito aproveitado: com créditos diferentes do informado, "
            f"outro regime passa a ter a menor carga {ref}.")


AVISO_PRELIMINAR = (
    "Resultado preliminar: as despesas mensais não foram informadas, então o IRPJ e a CSLL do Lucro Real não entraram "
    "na conta, o que favorece esse regime na comparação. Informe as despesas no simulador e gere o estudo novamente "
    "para um resultado completo."
)
