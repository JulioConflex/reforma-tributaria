import json
from pathlib import Path
from functools import lru_cache

from .operadoras import MOTIVO_SIMPLES_COOPERATIVA

_BASE = Path(__file__).parent.parent.parent / "dados"


@lru_cache(maxsize=1)
def _load(nome: str) -> dict:
    with open(_BASE / f"{nome}.json", encoding="utf-8") as f:
        return json.load(f)


# Presunção do Lucro Presumido que o usuário pode escolher (Lei 9.249/1995, Arts. 15 e 20): IRPJ e CSLL sobre a receita bruta.
# Cada setor traz a sua presunção padrão em setores.json; esta tabela serve para quando a atividade da empresa não é a do setor
# (ex.: construção só com mão de obra, que tem 32%, dentro de "construção civil", que tem 8% e 12%).
PRESUNCOES_LP: dict[str, dict] = {
    "1_6_12": {"irpj": 0.016, "csll": 0.12, "rotulo": "1,6% (IRPJ) e 12% (CSLL)",
               "atividade": "Revenda de combustíveis e gás natural"},
    "8_12": {"irpj": 0.08, "csll": 0.12, "rotulo": "8% (IRPJ) e 12% (CSLL)",
             "atividade": "Comércio, indústria, transporte de cargas, serviços hospitalares, construção por empreitada com todos os materiais"},
    "16_12": {"irpj": 0.16, "csll": 0.12, "rotulo": "16% (IRPJ) e 12% (CSLL)",
              "atividade": "Transporte de passageiros"},
    "32_32": {"irpj": 0.32, "csll": 0.32, "rotulo": "32% (IRPJ) e 32% (CSLL)",
              "atividade": "Serviços em geral, intermediação, locação, construção só com mão de obra ou sem fornecer os materiais"},
}


def get_setor(setor_id: str, overrides: dict | None = None, cenario: str | None = None,
              presuncao: str | None = None) -> dict:
    """Setor com os ajustes do painel de administração, o cenário de enquadramento e a presunção do Lucro Presumido, se pedidos.

    Alguns setores têm enquadramento que depende de interpretação (ex.: obras de infraestrutura e
    saneamento dentro de "construção civil", Art. 252, V) e trazem `cenarios_reducao` em setores.json.
    O cenário marcado como `padrao` mantém a redução do setor (inclusive ajuste do administrador);
    os demais substituem `reducao_aliquota`.
    """
    setores = {s["id"]: s for s in _load("setores")["setores"]}
    if setor_id not in setores:
        raise ValueError(f"Setor '{setor_id}' não encontrado.")
    setor = dict(setores[setor_id])
    if overrides and setor_id in overrides:
        setor.update({k: v for k, v in overrides[setor_id].items() if v is not None})
    if presuncao:
        pres = PRESUNCOES_LP.get(presuncao)
        if pres is None:
            raise ValueError(f"Presunção '{presuncao}' não existe. Opções: {', '.join(PRESUNCOES_LP)}.")
        setor["presuncao_irpj"] = pres["irpj"]
        setor["presuncao_csll"] = pres["csll"]
        setor["presuncao_lp_escolhida"] = presuncao
    if cenario:
        escolhido = next((c for c in (setor.get("cenarios_reducao") or []) if c["id"] == cenario), None)
        if escolhido is None:
            raise ValueError(f"Cenário '{cenario}' não existe para o setor '{setor_id}'.")
        if not escolhido.get("padrao"):
            setor["reducao_aliquota"] = escolhido["reducao"]
        setor["cenario_reducao"] = {
            "id": escolhido["id"],
            "rotulo": escolhido["rotulo"],
            "descricao": escolhido.get("descricao", ""),
            "padrao": bool(escolhido.get("padrao")),
        }
    return setor


def listar_setores() -> list[dict]:
    return _load("setores")["setores"]


def get_cronograma(ano: int, overrides: dict | None = None) -> dict:
    dados = _load("cronograma")["anos"]
    key = str(ano)
    if key not in dados:
        raise ValueError(f"Ano {ano} fora do período de transição (2026-2033).")
    cron = dict(dados[key])
    if overrides and key in overrides:
        cron.update({k: v for k, v in overrides[key].items() if v is not None})
    return cron


def get_icms_uf(uf: str, overrides: dict | None = None) -> float:
    if overrides and uf.upper() in overrides:
        return float(overrides[uf.upper()])
    estados = _load("estados")["icms_interno"]
    return estados.get(uf.upper(), 0.18)


# ─────────────────────────────────────────────────────────────────────────────
# Tabelas do Simples Nacional, LC 123/2006, Anexos I a V
# Cada linha: (limite_rbt12, aliquota_nominal, parcela_a_deduzir)
# ─────────────────────────────────────────────────────────────────────────────

# Anexo I, Comércio
_ANEXO_I = [
    (180_000,    0.040, 0),
    (360_000,    0.073, 5_940),
    (720_000,    0.095, 13_860),
    (1_800_000,  0.107, 22_500),
    (3_600_000,  0.143, 87_300),
    (4_800_000,  0.190, 378_000),
]

# Anexo II, Indústria
_ANEXO_II = [
    (180_000,    0.045, 0),
    (360_000,    0.078, 5_940),
    (720_000,    0.100, 13_860),
    (1_800_000,  0.112, 22_500),
    (3_600_000,  0.147, 85_500),
    (4_800_000,  0.300, 720_000),
]

# Anexo III, Serviços e Locação de Bens Móveis
_ANEXO_III = [
    (180_000,    0.060, 0),
    (360_000,    0.112, 9_360),
    (720_000,    0.135, 17_640),
    (1_800_000,  0.160, 35_640),
    (3_600_000,  0.210, 125_640),
    (4_800_000,  0.330, 648_000),
]

# Anexo IV, Construção Civil, Limpeza, Vigilância, Obras (CPP separado por GPS)
_ANEXO_IV = [
    (180_000,    0.045, 0),
    (360_000,    0.090, 8_100),
    (720_000,    0.102, 12_420),
    (1_800_000,  0.140, 39_780),
    (3_600_000,  0.220, 183_780),
    (4_800_000,  0.330, 828_000),
]

# Anexo V, Serviços intelectuais/técnicos (TI, engenharia, saúde, contabilidade etc.)
_ANEXO_V = [
    (180_000,    0.155, 0),
    (360_000,    0.180, 4_500),
    (720_000,    0.195, 9_900),
    (1_800_000,  0.205, 17_100),
    (3_600_000,  0.230, 62_100),
    (4_800_000,  0.305, 540_000),
]

_TABELAS = {
    "I":   _ANEXO_I,
    "II":  _ANEXO_II,
    "III": _ANEXO_III,
    "IV":  _ANEXO_IV,
    "V":   _ANEXO_V,
}

# Limites MEI
_LIMITE_MEI = 81_000.0

# Salário mínimo 2026 para cálculo do DAS-MEI
_SALARIO_MINIMO_2026 = 1_621.0

# Fator R: folha/RBT12 ≥ 28% → Anexo III; < 28% → Anexo V
FATOR_R_THRESHOLD = 0.28


def _aliq_efetiva(rbt12: float, tabela: list) -> tuple[float, str]:
    """
    Calcula a alíquota efetiva do Simples Nacional pela fórmula correta:
        (RBT12 × Alíq.Nominal − Parcela a Deduzir) / RBT12

    Retorna (alíquota_efetiva, descrição_da_faixa).
    """
    for limite, aliq_nom, pd in tabela:
        if rbt12 <= limite:
            efetiva = (rbt12 * aliq_nom - pd) / rbt12
            return round(max(efetiva, 0.0), 6), (
                f"Alíq. nominal {aliq_nom*100:.1f}%, "
                f"parcela a deduzir R$ {pd:,.0f}, "
                f"alíq. efetiva {efetiva*100:.2f}%"
            )
    # Última faixa
    aliq_nom, pd = tabela[-1][1], tabela[-1][2]
    efetiva = (rbt12 * aliq_nom - pd) / rbt12
    return round(max(efetiva, 0.0), 6), (
        f"Última faixa, alíq. nominal {aliq_nom*100:.1f}%, "
        f"parcela a deduzir R$ {pd:,.0f}, "
        f"alíq. efetiva {efetiva*100:.2f}%"
    )


def calcular_fator_r(folha_mensal_12m: float, rbt12: float) -> float:
    """Fator R = (folha de salários dos últimos 12 meses) / RBT12."""
    if rbt12 <= 0:
        return 0.0
    return round(folha_mensal_12m / rbt12, 4)


# ─────────────────────────────────────────────────────────────────────────────
# Simples Nacional na LC 214/2025: nova redação dos Anexos I a V da LC 123 (Anexos XVIII a XXII
# da LC 214) e Anexo VII do MEI (Anexo XXIII). Dados transcritos em dados/simples_lc123.json.
# ─────────────────────────────────────────────────────────────────────────────

LIMITE_SIMPLES = 4_800_000.0
SUBLIMITE_SIMPLES = 3_600_000.0
_SUBNACIONAIS = ("ICMS", "ISS", "IBS")


def _simples_lc123() -> dict:
    return _load("simples_lc123")


def _entrada_do_ano(entradas: list[dict], ano: int) -> dict | None:
    for e in entradas:
        if e["inicio"] <= ano and (e["fim"] is None or ano <= e["fim"]):
            return e
    return None


def _anexo_para_ano(anexo_id: str, ano: int | None) -> str:
    """
    LC 123, Art. 18, §§ 4º e 5º (redação da LC 214/2025, efeitos a partir de 1º/1/2027): a indústria
    passa a ser tributada pelo Anexo I; só a venda de mercadorias com IPI mantido (ZFM) segue no Anexo II.
    """
    if ano is not None and ano >= 2027 and anexo_id == "II":
        return "I"
    return anexo_id


def _tabela_do_ano(anexo_id: str, ano: int | None) -> list:
    """Linhas (limite_superior, aliquota_nominal, parcela_a_deduzir) do anexo para o ano."""
    if ano is None or ano < 2027 or anexo_id not in _TABELAS:
        return _TABELAS.get(anexo_id, _ANEXO_III)
    ent = _entrada_do_ano(_simples_lc123()["anexos"][anexo_id]["tabelas"], ano)
    if ent is None:
        return _TABELAS[anexo_id]
    return [(f["limite_superior"], f["aliquota_nominal"], f["valor_deduzir"]) for f in ent["faixas"]]


def _anexo_efetivo(setor: dict, faturamento_anual: float, folha_pagamento_mensal: float | None, ano: int | None) -> str:
    anexo_id = setor.get("anexo_simples", "III")
    if anexo_id == "FATOR_R":
        if folha_pagamento_mensal is None:
            return "V"
        fr = calcular_fator_r(folha_pagamento_mensal * 12, faturamento_anual)
        return "III" if fr >= FATOR_R_THRESHOLD else "V"
    if anexo_id in _TABELAS:
        return _anexo_para_ano(anexo_id, ano)
    return "III"


def get_aliquota_simples(
    setor: dict,
    faturamento_anual: float | None,
    folha_pagamento_mensal: float | None = None,
    ano: int | None = None,
) -> tuple[float, str, str | None]:
    """
    Retorna (alíquota_efetiva, base_legal_descricao, aviso_extra | None).

    Lógica de seleção do Anexo:
    - anexo_simples "I"       → Anexo I (Comércio)
    - anexo_simples "II"      → Anexo II (Indústria); a partir de 2027 vai ao Anexo I
    - anexo_simples "III"     → Anexo III (Serviços gerais e locação de bens móveis)
    - anexo_simples "IV"      → Anexo IV (Construção/Limpeza/Vigilância/Advocacia, CPP SEPARADO via GPS)
    - anexo_simples "V"       → Anexo V (Serviços intelectuais)
    - anexo_simples "FATOR_R" → Fator R decide III vs V
                                 Se folha informada: usa o Anexo correto
                                 Se não informada: usa Anexo V (conservador) + aviso

    Com `ano` >= 2027 usa as tabelas dos Anexos XVIII a XXII da LC 214/2025 (nova redação dos
    Anexos I a V da LC 123). Sem `ano` (ou antes de 2027) mantém as tabelas atuais da LC 123.
    """
    fat = faturamento_anual or 360_000.0
    anexo_id = setor.get("anexo_simples", "III")

    aviso: str | None = None

    if anexo_id == "FATOR_R":
        if folha_pagamento_mensal is not None:
            folha_12m = folha_pagamento_mensal * 12
            fr = calcular_fator_r(folha_12m, fat)
            if fr >= FATOR_R_THRESHOLD:
                nome_anexo = "III"
                aviso = f"Fator R = {fr*100:.1f}% ≥ 28% → Anexo III aplicável."
            else:
                nome_anexo = "V"
                folha_min = fat * FATOR_R_THRESHOLD / 12
                aviso = (
                    f"Fator R = {fr*100:.1f}% < 28% → Anexo V aplicável. "
                    f"Para usar Anexo III, a folha mensal precisaria ser ≥ R$ {folha_min:,.0f}."
                )
        else:
            # Sem folha informada: usar Anexo V (conservador)
            nome_anexo = "V"
            folha_min = fat * FATOR_R_THRESHOLD / 12
            aviso = (
                "Folha de pagamento não informada. Usando Anexo V (mais conservador). "
                f"Se sua folha mensal for ≥ R$ {folha_min:,.0f}, o Fator R atingiria 28% "
                f"e o Anexo III seria aplicável (alíquota menor)."
            )
    elif anexo_id in _TABELAS:
        nome_anexo = _anexo_para_ano(anexo_id, ano)
        if anexo_id == "IV":
            aviso = (
                "Atenção (Anexo IV): o CPP (Contribuição Patronal Previdenciária) NÃO está "
                "incluso no DAS e deve ser recolhido separadamente via GPS, à alíquota de 20% "
                "sobre a folha de pagamento."
            )
        elif nome_anexo != anexo_id:
            aviso = (
                "A partir de 2027 a indústria optante pelo Simples usa o Anexo I (LC 123, Art. 18, §§ 4º e 5º, "
                "redação da LC 214/2025); só a venda de mercadorias com IPI mantido (ZFM) segue no Anexo II."
            )
    else:
        # Fallback para Anexo III
        nome_anexo = "III"

    aliq, descricao = _aliq_efetiva(fat, _tabela_do_ano(nome_anexo, ano))
    if ano is not None and ano >= 2027:
        base_legal = f"LC 123/2006, Anexo {nome_anexo} (LC 214/2025, Anexos XVIII a XXII), {descricao}"
    else:
        base_legal = f"LC 123/2006, Anexo {nome_anexo}, {descricao}"
    return aliq, base_legal, aviso


def get_aliquota_simples_por_anexo(
    faturamento_anual: float,
    anexo_id: str,
    ano: int | None = None,
) -> tuple[float, str]:
    """
    Retorna (alíquota_efetiva, descrição_faixa) para um Anexo específico.
    Usado internamente para calcular ambos os cenários do Fator R.
    """
    return _aliq_efetiva(faturamento_anual, _tabela_do_ano(anexo_id, ano))


def get_simples_composicao(
    setor: dict,
    faturamento_anual: float | None,
    folha_pagamento_mensal: float | None = None,
    ano: int | None = 2027,
) -> dict:
    """
    Composição do DAS por tributo, conforme a partilha dos Anexos XVIII a XXII da LC 214/2025.

    As parcelas vêm como fração da RECEITA (alíquota efetiva x percentual de repartição da faixa).
    Antes de 2027 não há CBS/IBS no DAS (Art. 348, III, c) e `disponivel` é False.

    Regras aplicadas:
    - acima de R$ 3,6 milhões (6ª faixa) ICMS, ISS e IBS são recolhidos fora do DAS (LC 123, Art. 13-A);
    - Anexos III e IV, 5ª faixa: teto de ISS (5%, 4,5%, 4%, 3,5% e 3% de 2027 a 2032) e repartição do
      excedente entre os demais tributos pelos coeficientes da lei.
    """
    fat = faturamento_anual or 360_000.0
    nome = _anexo_efetivo(setor, fat, folha_pagamento_mensal, ano)
    tabela = _tabela_do_ano(nome, ano)
    aliq, _ = _aliq_efetiva(fat, tabela)
    faixa = 6
    for k, (limite, _n, _d) in enumerate(tabela, start=1):
        if fat <= limite:
            faixa = k
            break
    comp = {
        "anexo": nome,
        "faixa": faixa,
        "ano": ano,
        "aliquota_efetiva": aliq,
        "disponivel": False,
        "partilha": None,
        "cbs": 0.0,
        "ibs": 0.0,
        "cbs_ibs": 0.0,
        "fora_do_das": [],
        "teto_iss_aplicado": False,
        "acima_do_sublimite": fat > SUBLIMITE_SIMPLES,
        "acima_do_teto": fat > LIMITE_SIMPLES,
    }
    if ano is None or ano < 2027:
        return comp

    dados = _simples_lc123()["anexos"][nome]
    part = _entrada_do_ano(dados["partilhas"], ano)
    if part is None:
        return comp
    linha = part["faixas"][str(faixa)]
    partes = {c: aliq * v for c, v in linha.items()}

    teto = _entrada_do_ano(dados.get("teto_iss", []), ano)
    if teto and faixa == teto["faixa"] and aliq > teto["aliquota_efetiva_acima_de"]:
        t = teto["teto_iss"]
        partes = {c: 0.0 for c in linha}
        for c, v in teto["coeficientes"].items():
            partes[c] = t if v == "FIXO" else (aliq - t) * v
        comp["teto_iss_aplicado"] = True

    comp["partilha"] = {c: round(v, 6) for c, v in partes.items()}
    comp["cbs"] = round(partes.get("CBS", 0.0), 6)
    comp["ibs"] = round(partes.get("IBS", 0.0), 6)
    comp["cbs_ibs"] = round(comp["cbs"] + comp["ibs"], 6)
    comp["fora_do_das"] = [c for c in _SUBNACIONAIS if c in linha] if faixa == 6 else []
    comp["disponivel"] = True
    return comp


def calcular_simples_hibrido(
    valor: float,
    setor: dict,
    cron: dict,
    ano: int,
    faturamento_anual: float | None,
    folha_pagamento_mensal: float | None,
    percentual_credito: float,
) -> dict:
    """
    DAS comum x opção pelo regime regular de IBS e CBS (Simples Híbrido), em reais sobre `valor`.

    Base legal: LC 123, Art. 13, §§ 9º a 11 (LC 214/2025, Art. 517; LC 227/2026): quem opta apura IBS e
    CBS pelo regime regular e "as parcelas a eles relativas não serão cobradas pelo regime único", ou seja,
    sai do DAS a parcela de CBS e IBS da partilha. O adquirente do regime regular se credita, na compra de
    optante que não aderiu, em montante equivalente ao devido no regime único (LC 214/2025, Art. 47, § 9º,
    II; LC 123, Art. 23, §§ 1º-A e 2º); na compra de quem aderiu, credita-se do IBS e da CBS destacados.

    Acima do sublimite (6ª faixa) o IBS já é recolhido fora do DAS pelo regime regular nas duas opções.
    """
    comp = get_simples_composicao(setor, faturamento_anual, folha_pagamento_mensal, ano)
    aliq = comp["aliquota_efetiva"]
    das = valor * aliq
    fator = 1.0 - setor.get("reducao_aliquota", 0.0)

    cbs_ref = cron.get("cbs_percentual", 0.0) - cron.get("cbs_reducao_transicao_pp", 0.0)
    cbs_bruto = valor * cbs_ref * fator
    ibs_bruto = valor * cron.get("ibs_percentual", 0.0) * fator
    cbs_regular = cbs_bruto * (1.0 - percentual_credito)
    ibs_regular = ibs_bruto * (1.0 - percentual_credito)

    if not comp["disponivel"]:
        return {
            "composicao": comp, "das": das, "cbs_ibs_no_das": 0.0, "das_hibrido": das,
            "cbs_bruto": 0.0, "ibs_bruto": 0.0, "cbs_regular": 0.0, "ibs_regular": 0.0,
            "ibs_fora_do_das": 0.0, "total_normal": das, "total_hibrido": das,
            "credito_normal": 0.0, "credito_hibrido": 0.0,
        }

    cbs_ibs_das = valor * comp["cbs_ibs"]
    das_hibrido = das - cbs_ibs_das
    ibs_fora = ibs_regular if "IBS" in comp["fora_do_das"] else 0.0
    ibs_bruto_fora = ibs_bruto if "IBS" in comp["fora_do_das"] else 0.0

    return {
        "composicao": comp,
        "das": das,
        "cbs_ibs_no_das": cbs_ibs_das,
        "das_hibrido": das_hibrido,
        "cbs_bruto": cbs_bruto,
        "ibs_bruto": ibs_bruto,
        "cbs_regular": cbs_regular,
        "ibs_regular": ibs_regular,
        "ibs_fora_do_das": ibs_fora,
        "total_normal": das + ibs_fora,
        "total_hibrido": das_hibrido + cbs_regular + ibs_regular,
        "credito_normal": cbs_ibs_das + ibs_bruto_fora,
        "credito_hibrido": cbs_bruto + ibs_bruto,
    }


def get_mei_tributos_mensais(setor: dict, ano: int | None = None) -> dict:
    """
    Valores fixos mensais do MEI, em reais:
      - INSS: 5% do salário mínimo;
      - ICMS (produto) ou ISS (serviço);
      - CBS e IBS a partir de 2027 (LC 123, Art. 18-A, § 3º, V, e Anexo VII, LC 214/2025 Anexo XXIII).
    Antes de 2027: ICMS R$ 1,00 ou ISS R$ 5,00. De 2027 a 2032 os valores de ICMS e ISS caem e o IBS
    sobe (Anexo VII); em 2033 restam CBS R$ 1,00 e IBS R$ 2,00.
    """
    inss = _SALARIO_MINIMO_2026 * 0.05
    produto = setor.get("tipo", "servico") == "produto"
    icms = iss = cbs = ibs = 0.0
    ent = _entrada_do_ano(_simples_lc123()["mei"], ano) if (ano is not None and ano >= 2027) else None
    if ent is None:
        icms = 1.0 if produto else 0.0
        iss = 0.0 if produto else 5.0
    else:
        icms = ent.get("ICMS", 0.0) if produto else 0.0
        iss = 0.0 if produto else ent.get("ISS", 0.0)
        cbs = ent.get("CBS", 0.0)
        ibs = ent.get("IBS", 0.0)
    total = round(inss + icms + iss + cbs + ibs, 2)
    return {"inss": round(inss, 2), "icms": icms, "iss": iss, "cbs": cbs, "ibs": ibs, "total": total}


def get_mei_das_mensal(setor: dict, ano: int | None = None) -> float:
    """DAS fixo mensal do MEI (INSS + ICMS/ISS + CBS/IBS). Ver get_mei_tributos_mensais."""
    return get_mei_tributos_mensais(setor, ano)["total"]


def get_mei_aliquota_efetiva(setor: dict, faturamento_anual: float | None, ano: int | None = None) -> float:
    """Alíquota efetiva MEI = (DAS mensal × 12) / faturamento anual."""
    das_mensal = get_mei_das_mensal(setor, ano)
    fat = faturamento_anual or (_LIMITE_MEI / 2)  # default: metade do teto MEI
    aliq = (das_mensal * 12) / fat
    return round(aliq, 6)


def validar_simples(setor: dict, faturamento_anual: float | None, cooperativa: bool = False) -> tuple[bool, str | None]:
    """
    Verifica se a atividade pode optar pelo Simples Nacional.
    Retorna (permitido: bool, motivo_bloqueio: str | None).

    Vedação por atividade: campo `simples_vedado` do setor (por exemplo a locação de imóveis próprios,
    LC 123, Art. 17, XV, redação da LC 214/2025, Art. 516).
    """
    if setor.get("simples_vedado"):
        return False, setor.get("simples_vedado_motivo") or "Atividade vedada ao Simples Nacional (LC 123, Art. 17)."
    if cooperativa and setor.get("permite_cooperativa"):
        return False, MOTIVO_SIMPLES_COOPERATIVA
    if faturamento_anual is not None and faturamento_anual > LIMITE_SIMPLES:
        return False, (
            f"Faturamento anual informado (R$ {faturamento_anual:,.0f}) acima do limite do Simples Nacional "
            f"(R$ {LIMITE_SIMPLES:,.0f}/ano). (LC 123, Art. 3º, II)"
        )
    return True, None


def validar_mei(setor: dict, faturamento_anual: float | None) -> tuple[bool, str | None]:
    """
    Verifica se a atividade pode se enquadrar no regime MEI.
    Retorna (permitido: bool, motivo_bloqueio: str | None).
    """
    if not setor.get("mei_permitido", True):
        restricao = setor.get("mei_restricao", "atividade_vedada")
        conselho = setor.get("mei_conselho")

        if restricao == "profissao_regulamentada" and conselho:
            return False, (
                f"Profissão regulamentada pelo {conselho}, MEI é expressamente vedado para "
                f"esta atividade. Os profissionais devem se registrar como autônomos (RPA) "
                f"ou constituir pessoa jurídica em outro regime. (LC 128/2008, Art. 18-A, § 4º)"
            )
        elif restricao == "profissao_regulamentada":
            return False, (
                "Profissão intelectual/técnica regulamentada, MEI não é permitido para esta "
                "atividade conforme CGSN 140/2018 e LC 128/2008, Art. 18-A, § 4º, inciso XI."
            )
        elif restricao == "escala_industrial":
            return False, (
                "Esta atividade requer escala operacional incompatível com o regime MEI "
                "(estrutura industrial, equipamentos, alvará específico). MEI não é permitido."
            )
        elif restricao == "atividade_vedada":
            return False, (
                "Esta atividade não consta na lista de atividades permitidas para MEI "
                "conforme CGSN 140/2018 e LC 123/2006, Art. 18-A, § 4º."
            )
        else:
            return False, (
                "MEI não permitido para esta atividade (CGSN 140/2018)."
            )

    # Verifica limite de faturamento
    if faturamento_anual is not None and faturamento_anual > _LIMITE_MEI:
        return False, (
            f"Faturamento anual informado (R$ {faturamento_anual:,.0f}) excede o limite MEI "
            f"de R$ {_LIMITE_MEI:,.0f}/ano. Acima desse limite o MEI é automaticamente "
            f"desenquadrado. (LC 123/2006, Art. 18-A, § 1º)"
        )

    return True, None


def get_iss_padrao(setor: dict) -> float:
    v = setor.get("iss_padrao")
    return 0.03 if v is None else float(v)
