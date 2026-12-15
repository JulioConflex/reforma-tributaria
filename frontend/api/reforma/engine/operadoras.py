"""
Operadoras de planos de saúde: base de cálculo pela margem e cooperativas.

Regime específico dos planos de assistência à saúde (LC 214/2025, Arts. 234 a 243 e 300 a 303): o IBS e a CBS incidem
sobre a margem apurada em base de caixa, isto é, as contraprestações efetivamente recebidas menos os eventos
indenizáveis efetivamente pagos e as demais deduções do Art. 235, II.

Operadora cooperativa (Art. 234, III e IV): fica sujeita ao mesmo tempo a esse regime e ao das sociedades
cooperativas (Arts. 271 e 272).

Este módulo concentra os textos e as regras que o simulador, a tela Regime ideal e o estudo em HTML compartilham,
para que os três digam a mesma coisa.
"""
from __future__ import annotations

# Texto curto do motivo de o Simples Nacional não estar disponível para a cooperativa (LC 123/2006, Art. 3º, § 4º, VI).
MOTIVO_SIMPLES_COOPERATIVA = (
    "Sociedade cooperativa não pode optar pelo Simples Nacional, salvo as de consumo (LC 123/2006, Art. 3º, § 4º, VI)."
)

# Frase do alerta do simulador (a tela mostra o texto completo ao lado do campo).
ALERTA_COOPERATIVA = (
    "Operadora cooperativa: além do regime dos planos de saúde, vale o regime das cooperativas (Arts. 271 e 272); "
    "o Simples Nacional não está disponível."
)

# Nota completa, em linguagem de cliente, para o estudo e para a memória de cálculo.
NOTA_COOPERATIVA = (
    "Operadora cooperativa: aplicam-se os dois regimes específicos, o dos planos de assistência à saúde (Arts. 234 a 243) "
    "e o das sociedades cooperativas (Arts. 271 e 272). A venda de planos a terceiros segue a base do Art. 235. "
    "Quem optou pelo regime das cooperativas tem alíquota zero de IBS e CBS na operação em que o cooperado fornece serviço "
    "à cooperativa e na que a cooperativa fornece bem ou serviço a cooperado no regime regular (Art. 271), e os cooperados "
    "podem transferir à cooperativa os créditos das operações antecedentes (Art. 272); esses créditos podem ser refletidos "
    "no crédito de entrada. O sistema não calcula as regras próprias de PIS/COFINS e de IRPJ/CSLL das cooperativas, e o "
    "Simples Nacional não está disponível (LC 123/2006, Art. 3º, § 4º, VI)."
)

# Passo da conclusão do estudo para a cooperativa.
PASSO_COOPERATIVA = (
    "Confirme se a cooperativa exerceu a opção pelo regime específico do Art. 271 (feita no ano-calendário anterior ao início "
    "dos efeitos, § 3º) e organize a transferência dos créditos dos cooperados à cooperativa (Art. 272)."
)


def base_por_margem(setor) -> bool:
    """True para o setor cuja base de IBS/CBS é a margem do Art. 235 (planos de saúde)."""
    return (setor or {}).get("regime_calculo") == "margem"


def aceita_cooperativa(setor) -> bool:
    """True para o setor em que a operadora pode ser cooperativa (Art. 234, III e IV)."""
    return bool((setor or {}).get("permite_cooperativa"))


def eventos_do_setor(setor, eventos_pagos) -> float:
    """Eventos pagos que valem para o setor: só os de base por margem deduzem da base; os demais ignoram o campo."""
    if not base_por_margem(setor):
        return 0.0
    return max(0.0, float(eventos_pagos or 0.0))


def cooperativa_do_setor(setor, cooperativa) -> bool:
    """A marca de cooperativa só vale para o setor que a aceita."""
    return bool(cooperativa) and aceita_cooperativa(setor)


def alerta_margem(nome: str, artigos: str, aviso: str, eventos: float, cooperativa: bool) -> str:
    """
    Alerta do simulador para setor de base por margem (regime específico não reproduzido por inteiro).
    Mantém a frase 'não reproduz todas as regras deste regime', que o estudo usa para trocá-la pelo próprio aviso.
    """
    if eventos > 0:
        texto = (
            f"⚠️ {nome} ({artigos}): o IBS e a CBS foram calculados sobre a margem do Art. 235 (valor informado menos os "
            f"eventos pagos). O simulador não reproduz todas as regras deste regime: PIS, COFINS, ISS e IRPJ/CSLL seguem sobre "
            f"o valor informado, e as demais deduções do Art. 235 (cancelamentos, comissões de intermediação e taxa de "
            f"administração) podem ser somadas aos eventos pagos."
        )
    else:
        texto = (
            f"⚠️ {nome} ({artigos}): o simulador não reproduz todas as regras deste regime. {aviso}"
        ).strip()
    if cooperativa:
        texto += f" {ALERTA_COOPERATIVA}"
    return texto
