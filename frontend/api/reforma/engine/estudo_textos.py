"""Textos e blocos de interface reaproveitados pelas páginas do estudo em HTML."""
from __future__ import annotations

from .estudo_base import _esc, _br, _fmt_ref_pct, REGIME_LABEL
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


# ─── Regime específico (setores que o estudo não reproduz por inteiro) ────────────────────────────
#
# Planos de assistência à saúde (Arts. 234 a 243 e 300 a 303): a base do IBS e da CBS é a margem apurada em
# base de caixa, não o faturamento, e não há crédito sobre o custo assistencial (Arts. 235, 302 e 303).
# O estudo aplica as alíquotas sobre o valor informado, então o cliente precisa ler isso logo no início.

SETORES_PLANOS_SAUDE = ("operadoras_planos_saude_odontologicos", "planos_saude_animal")

# Trecho do alerta que o motor (calculadora.simular) gera para setor com regime específico não reproduzido por inteiro.
FRASE_ALERTA_REGIME_ESPECIFICO = "não reproduz todas as regras deste regime"


def regime_planos_saude(setor) -> bool:
    """True para operadoras de planos de saúde (ANS) e planos de saúde de animais domésticos."""
    return (setor or {}).get("id") in SETORES_PLANOS_SAUDE


def _para_o_cliente(txt: str) -> str:
    """Os avisos do cadastro falam com quem opera o simulador; o estudo é lido pelo cliente."""
    return txt.replace("no simulador", "no estudo").replace("O simulador", "Este estudo").replace("o simulador", "o estudo")


def aviso_regime_especifico(dados):
    """
    (título, texto) do aviso sobre regime específico que o estudo não reproduz por inteiro (setor com
    regime_especifico.modelado = false e sem bloqueio), ou None quando o setor não tem esse caso.
    """
    setor = dados.regimes[dados.principal].setor or {}
    rge = setor.get("regime_especifico") or {}
    if not rge or rge.get("modelado", True) or rge.get("bloquear_simulacao"):
        return None
    titulo = f"{rge.get('nome', 'Regime específico')} ({rge.get('artigos', 'LC 214/2025')})"
    if regime_planos_saude(setor):
        texto = (
            "O IBS e a CBS incidem sobre a margem apurada em base de caixa: prêmios e contraprestações efetivamente "
            "recebidos, menos os custos assistenciais e as demais deduções efetivamente pagos (Art. 235). "
            f"Este estudo aplica as alíquotas sobre o valor informado como base mensal da operação ({_br(dados.valor)}); "
            "para refletir a regra legal, esse valor deve ser a margem do mês. PIS, COFINS, ISS e IRPJ/CSLL também são "
            "estimados sobre esse mesmo valor, embora tenham bases de cálculo próprias; por isso a comparação entre "
            "regimes é uma estimativa inicial, a refinar com os dados contábeis da operadora."
        )
    else:
        texto = _para_o_cliente(rge.get("aviso") or "")
    return (titulo, texto) if texto else None


def _dest(txt: str) -> str:
    return f'<strong style="color:#0A2540">{txt}</strong>'


# Página "Direito a crédito" dos planos de saúde: o crédito é amplo nas compras operacionais (Art. 302), mas
# vedado sobre o que é deduzido da base (Art. 303), e o contratante do plano não toma crédito (Art. 238).
CREDITO_PLANOS_SAUDE = {
    "gera": [
        f"Aquisições {_dest('administrativas e operacionais')} com CBS/IBS destacado",
        "Tecnologia, software e sistemas de gestão da operadora",
        "Auditoria, consultoria e serviços de apoio administrativo",
        "Locação de imóveis e de equipamentos usados na operação",
        "Telecomunicações e atendimento ao beneficiário",
        "Bens de capital (ativo imobilizado) usados na atividade",
    ],
    "nao_gera": [
        f"{_dest('Custo assistencial e indenizações pagas')} (rede credenciada, reembolsos, corresponsabilidade cedida), já deduzidos da base (Arts. 235 e 303)",
        "Demais valores deduzidos da base: cancelamentos, restituições, intermediação e taxa de administração (Art. 303)",
        "Folha de pagamento e encargos sociais (CPP)",
        "Pró-labore de sócios",
        f"Despesas {_dest('não ligadas à atividade')} e consumo pessoal dos sócios",
        "Operações imunes ou isentas de CBS/IBS",
    ],
    "nota_titulo": "Particularidades dos planos de saúde",
}


def nota_credito_planos_saude(setor) -> str:
    """Nota da página de crédito: o que a operadora aproveita e por que o contratante do plano não toma crédito."""
    base = (
        "A operadora apropria crédito sobre as compras operacionais (Art. 302), mas não sobre os valores deduzidos da base, "
        "como o custo assistencial (Art. 303). "
    )
    if (setor or {}).get("id") == "planos_saude_animal":
        return base + "O contratante do plano de saúde animal também não toma crédito de CBS/IBS sobre as contraprestações (Art. 243)."
    return base + (
        "O contratante do plano também não toma crédito de CBS/IBS sobre as contraprestações (Art. 238); a exceção é o "
        "empregador que contrata plano para empregados e dependentes por acordo ou convenção coletiva de trabalho "
        "(Art. 238, parágrafo único, e Art. 57, § 3º, IV, f)."
    )
