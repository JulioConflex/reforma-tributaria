"""
Consulta tributária por NCM (LC 214/2025).

A classificação vem dos Anexos da lei (engine/anexos_lc214.py e dados/anexos_lc214.json) e do
Anexo XVII (Imposto Seletivo). As alíquotas de referência de CBS e IBS vêm do cronograma.json
(ano de 2033), a mesma fonte usada pelos cálculos.
"""

from functools import lru_cache

from . import anexos_lc214 as anexos
from .cst_data import CCLASS_TRIB
from .regras import get_cronograma

ANO_REFERENCIA = 2033


def _referencia() -> dict:
    cron = get_cronograma(ANO_REFERENCIA)
    return {
        "ano": ANO_REFERENCIA,
        "cbs": float(cron["cbs_percentual"]),
        "ibs": float(cron["ibs_percentual"]),
        "provisoria": bool(cron.get("aliquotas_provisorias")),
    }


_REF = _referencia()
CBS_REFERENCIA = _REF["cbs"]
IBS_REFERENCIA = _REF["ibs"]


def _pct_exato(x: float) -> str:
    """Alíquota em % sem arredondar: até quatro casas, sem zeros sobrando, vírgula decimal (10.5 -> 10,5)."""
    return f"{x:.4f}".rstrip("0").rstrip(".").replace(".", ",")


def aliquotas_referencia() -> dict:
    return {
        "ano": _REF["ano"],
        "cbs_pct": round(CBS_REFERENCIA * 100, 6),   # alíquotas de referência sem arredondar (só tira o ruído do ponto flutuante)
        "ibs_pct": round(IBS_REFERENCIA * 100, 6),
        "total_pct": round((CBS_REFERENCIA + IBS_REFERENCIA) * 100, 6),
        "provisoria": _REF["provisoria"],
        "fonte": "cronograma.json do sistema",
    }


_IS_NOTA = "A lei só define a incidência (Anexo XVII); as alíquotas vêm de lei ordinária (Art. 422)."

CATEGORIAS: dict[str, dict] = {
    "INTEGRAL": {
        "nome": "Tributado integralmente",
        "descricao": "Alíquota padrão de CBS e IBS, sem redução: nenhum anexo de redução da LC 214/2025 lista este código.",
        "reducao_pct": 0.0, "cst": "000", "cclasstrib": "000001", "is_aliquota": 0.0, "is_descricao": None,
    },
    "REDUZIDO_60": {
        "nome": "Redução de 60%",
        "descricao": "Redução de 60% das alíquotas de CBS e IBS (Arts. 128 a 142 e Anexos II a XI da LC 214/2025).",
        "reducao_pct": 0.60, "cst": "200", "cclasstrib": "200034", "is_aliquota": 0.0, "is_descricao": None,
    },
    "AGRO_INPUT": {
        "nome": "Insumo agropecuário, redução de 60%",
        "descricao": "Insumos agropecuários e aquícolas do Anexo IX (Art. 138), com registro no Ministério da Agricultura quando exigido.",
        "reducao_pct": 0.60, "cst": "200", "cclasstrib": "200038", "is_aliquota": 0.0, "is_descricao": None,
    },
    "ISENTO_CBN": {
        "nome": "Cesta Básica Nacional, alíquota zero",
        "descricao": "Alimentos do Anexo I da LC 214/2025 (Art. 125), com alíquota zero de CBS e IBS.",
        "reducao_pct": 1.0, "cst": "200", "cclasstrib": "200003", "is_aliquota": 0.0, "is_descricao": None,
    },
    "ZERO_HORTIFRUTI": {
        "nome": "Hortícolas, frutas e ovos, alíquota zero",
        "descricao": "Produtos do Anexo XV (Art. 148), com alíquota zero de CBS e IBS.",
        "reducao_pct": 1.0, "cst": "200", "cclasstrib": "200014", "is_aliquota": 0.0, "is_descricao": None,
    },
    "ZERO_SAUDE": {
        "nome": "Alíquota zero, saúde e acessibilidade",
        "descricao": "Dispositivos médicos (Anexo XII), dispositivos de acessibilidade (Anexo XIII) e produtos de saúde menstrual (Art. 147), com alíquota zero.",
        "reducao_pct": 1.0, "cst": "200", "cclasstrib": "200004", "is_aliquota": 0.0, "is_descricao": None,
    },
    "IMUNE": {
        "nome": "Imune",
        "descricao": "Imunidade do Art. 9º da LC 214/2025: livros, jornais, periódicos e o papel destinado à sua impressão.",
        "reducao_pct": 1.0, "cst": "410", "cclasstrib": "410008", "is_aliquota": 0.0, "is_descricao": None,
    },
    "VARIAVEL": {
        "nome": "Varia conforme o código completo",
        "descricao": "Há mais de um tratamento sob este código: informe o NCM de 8 dígitos para ver o enquadramento exato.",
        "reducao_pct": 0.0, "cst": "000", "cclasstrib": "000001", "is_aliquota": 0.0, "is_descricao": None,
    },
    "IS_ALCOOL": {
        "nome": "Tributado + IS bebidas alcoólicas",
        "descricao": "CBS e IBS integrais mais Imposto Seletivo sobre bebidas alcoólicas (posições 22.03, 22.04, 22.05, 22.06 e 22.08), quando acondicionadas em embalagem primária (Art. 409, §2º).",
        "reducao_pct": 0.0, "cst": "000", "cclasstrib": "000001", "cst_is": "000", "cclasstrib_is": "000001",
        "is_aliquota": 0.20,
        "is_descricao": "IS sobre bebidas alcoólicas (Art. 409, §1º, IV). " + _IS_NOTA + " O valor exibido, 20%, é uma estimativa do sistema (ad valorem mais alíquota específica pelo teor alcoólico).",
    },
    "IS_TABACO": {
        "nome": "Tributado + IS tabaco",
        "descricao": "CBS e IBS integrais mais Imposto Seletivo sobre produtos fumígenos (posições 24.01 a 24.04), quando acondicionados em embalagem primária (Art. 409, §2º).",
        "reducao_pct": 0.0, "cst": "000", "cclasstrib": "000001", "cst_is": "000", "cclasstrib_is": "000001",
        "is_aliquota": 0.15,
        "is_descricao": "IS sobre produtos fumígenos (Art. 409, §1º, III). " + _IS_NOTA + " O valor exibido, 15%, é uma estimativa do sistema; cigarros (posição 24.02) têm também alíquota específica (Art. 422, §1º).",
    },
    "IS_VEICULO": {
        "nome": "Tributado + IS veículos",
        "descricao": "CBS e IBS integrais mais Imposto Seletivo sobre veículos (posição 87.03 e 8704 exceto caminhões).",
        "reducao_pct": 0.0, "cst": "000", "cclasstrib": "000001", "cst_is": "000", "cclasstrib_is": "000001",
        "is_aliquota": 0.10,
        "is_descricao": "IS sobre veículos (Art. 409, §1º, I). " + _IS_NOTA + " O valor exibido, 10%, é uma estimativa do sistema. Alíquota zero do IS para táxi e pessoas com deficiência (Art. 420).",
    },
    "IS_MINERAL": {
        "nome": "Tributado + IS bens minerais",
        "descricao": "CBS e IBS integrais mais Imposto Seletivo sobre bens minerais extraídos (2601, 2709.00.10, 2711.11.00 e 2711.21.00).",
        "reducao_pct": 0.0, "cst": "000", "cclasstrib": "000001", "cst_is": "000", "cclasstrib_is": "000010",
        "is_aliquota": 0.0025,
        "is_descricao": "IS sobre bens minerais extraídos: alíquota máxima de 0,25% (Art. 422, §2º). Gás natural usado como insumo industrial ou combustível de transporte tem alíquota zero (Art. 423).",
    },
    "IS_ACUCARADA": {
        "nome": "Tributado + IS bebidas açucaradas",
        "descricao": "CBS e IBS integrais mais Imposto Seletivo sobre bebidas açucaradas (2202.10.00).",
        "reducao_pct": 0.0, "cst": "000", "cclasstrib": "000001", "cst_is": "000", "cclasstrib_is": "000001",
        "is_aliquota": 0.0,
        "is_descricao": "IS sobre bebidas açucaradas (Art. 409, §1º, V). " + _IS_NOTA + " O sistema não traz estimativa de alíquota para este grupo.",
    },
    "IS_AERONAVE": {
        "nome": "Tributado + IS aeronaves e embarcações",
        "descricao": "CBS e IBS integrais mais Imposto Seletivo sobre aeronaves (8802, exceto 8802.60.00) e embarcações com motor (8903).",
        "reducao_pct": 0.0, "cst": "000", "cclasstrib": "000001", "cst_is": "000", "cclasstrib_is": "000001",
        "is_aliquota": 0.0,
        "is_descricao": "IS sobre aeronaves e embarcações (Art. 409, §1º, II). Alíquotas por lei ordinária, podendo ser graduadas pela sustentabilidade ambiental e zero para zero emissão (Art. 421). O sistema não traz estimativa de alíquota.",
    },
}

CAPITULOS: dict[str, dict] = {  # só a descrição: o tratamento vem dos anexos da lei
    # Seção I, Animais vivos e produtos do reino animal
    "01": {"descricao": "Animais vivos"},
    "02": {"descricao": "Carnes e miudezas comestíveis"},
    "03": {"descricao": "Peixes, crustáceos e moluscos"},
    "04": {"descricao": "Leite, ovos, mel e produtos de origem animal"},
    "05": {"descricao": "Produtos de origem animal (outros)"},
    # Seção II, Produtos do reino vegetal
    "06": {"descricao": "Plantas vivas e produtos de floricultura"},
    "07": {"descricao": "Produtos hortícolas (legumes, tubérculos)"},
    "08": {"descricao": "Frutas e cascas de frutas cítricas"},
    "09": {"descricao": "Café, chá, mate e especiarias"},
    "10": {"descricao": "Cereais (trigo, milho, arroz, etc.)"},
    "11": {"descricao": "Farinhas, amidos e féculas de cereais"},
    "12": {"descricao": "Sementes e frutos oleaginosos"},
    "13": {"descricao": "Gomas, resinas e outros sucos vegetais"},
    "14": {"descricao": "Matérias para entrançar e outros produtos vegetais"},
    # Seção III, Gorduras e óleos
    "15": {"descricao": "Gorduras e óleos animais/vegetais (incluindo óleo de soja, girassol)"},
    # Seção IV, Preparações alimentícias
    "16": {"descricao": "Preparações de carne, peixe ou crustáceos"},
    "17": {"descricao": "Açúcares e produtos de confeitaria"},
    "18": {"descricao": "Cacau e suas preparações (chocolate)"},
    "19": {"descricao": "Preparações de cereais (pães, massas, biscoitos)"},
    "20": {"descricao": "Preparações de legumes/frutas (conservas, sucos)"},
    "21": {"descricao": "Preparações alimentícias diversas (molhos, caldos, sorvetes)"},
    "22": {"descricao": "Bebidas (água, sucos, cervejas, vinhos, destilados)"},
    "23": {"descricao": "Resíduos de indústrias alimentares, rações animais"},
    "24": {"descricao": "Tabaco e sucedâneos do tabaco"},
    # Seção V, Produtos minerais
    "25": {"descricao": "Sal, enxofre, terras e pedras, cimento"},
    "26": {"descricao": "Minérios, escórias e cinzas"},
    "27": {"descricao": "Combustíveis minerais, óleos minerais (petróleo)"},
    # Seção VI, Produtos da indústria química
    "28": {"descricao": "Produtos químicos inorgânicos"},
    "29": {"descricao": "Produtos químicos orgânicos"},
    "30": {"descricao": "Produtos farmacêuticos (medicamentos)"},
    "31": {"descricao": "Adubos e fertilizantes"},
    "32": {"descricao": "Extratos tanantes, tintas e vernizes"},
    "33": {"descricao": "Perfumes, cosméticos e preparações de toucador"},
    "34": {"descricao": "Sabões, agentes orgânicos de superfície, ceras"},
    "35": {"descricao": "Matérias albuminóides, amidos modificados, colas"},
    "36": {"descricao": "Pólvoras, explosivos e fósforos"},
    "37": {"descricao": "Produtos para fotografia e cinematografia"},
    "38": {"descricao": "Produtos químicos diversos (saneantes, agrotóxicos)"},
    # Seção VII, Plásticos e borracha
    "39": {"descricao": "Plásticos e suas obras"},
    "40": {"descricao": "Borracha e suas obras"},
    # Seção VIII, Couro e peles
    "41": {"descricao": "Peles e couros"},
    "42": {"descricao": "Obras de couro, artigos de viagem e bolsas"},
    "43": {"descricao": "Peleteria (peles com pelo) e suas obras"},
    # Seção IX, Madeira, cortiça e cestaria
    "44": {"descricao": "Madeira, carvão vegetal e obras de madeira"},
    "45": {"descricao": "Cortiça e suas obras"},
    "46": {"descricao": "Obras de espartaria (palha, bambu, vime)"},
    # Seção X, Papel e cartão
    "47": {"descricao": "Pastas de madeira e papel para reciclagem"},
    "48": {"descricao": "Papel e cartão e suas obras"},
    "49": {"descricao": "Produtos da indústria gráfica, livros, jornais, periódicos"},
    # Seção XI, Matérias têxteis
    "50": {"descricao": "Seda"},
    "51": {"descricao": "Lã e pelos finos"},
    "52": {"descricao": "Algodão"},
    "53": {"descricao": "Outras fibras têxteis vegetais (linho, juta)"},
    "54": {"descricao": "Filamentos sintéticos ou artificiais"},
    "55": {"descricao": "Fibras sintéticas ou artificiais descontínuas"},
    "56": {"descricao": "Pastas, feltros e falsos tecidos"},
    "57": {"descricao": "Tapetes e outros revestimentos para pavimentos"},
    "58": {"descricao": "Tecidos especiais, tufados e rendas"},
    "59": {"descricao": "Tecidos impregnados, revestidos ou plastificados"},
    "60": {"descricao": "Tecidos de malha"},
    "61": {"descricao": "Vestuário e acessórios, de malha"},
    "62": {"descricao": "Vestuário e acessórios, exceto malha"},
    "63": {"descricao": "Outros artefatos têxteis, conjuntos sortidos"},
    # Seção XII, Calçados e chapéus
    "64": {"descricao": "Calçados, polainas e artefatos semelhantes"},
    "65": {"descricao": "Chapéus e artefatos de uso semelhante"},
    "66": {"descricao": "Guarda-chuvas, bengalas e artigos afins"},
    "67": {"descricao": "Penas preparadas, flores artificiais, cabelos"},
    # Seção XIII, Obras de pedra, cerâmica e vidro
    "68": {"descricao": "Obras de pedra, gesso, cimento e materiais similares"},
    "69": {"descricao": "Produtos cerâmicos (tijolos, telhas, porcelana)"},
    "70": {"descricao": "Vidro e obras de vidro"},
    # Seção XIV, Jóias e metais preciosos
    "71": {"descricao": "Pérolas, pedras preciosas, joalheria e metais preciosos"},
    # Seção XV, Metais comuns
    "72": {"descricao": "Ferro fundido, ferro e aço"},
    "73": {"descricao": "Obras de ferro fundido, ferro ou aço"},
    "74": {"descricao": "Cobre e suas obras"},
    "75": {"descricao": "Níquel e suas obras"},
    "76": {"descricao": "Alumínio e suas obras"},
    "78": {"descricao": "Chumbo e suas obras"},
    "79": {"descricao": "Zinco e suas obras"},
    "80": {"descricao": "Estanho e suas obras"},
    "81": {"descricao": "Outros metais comuns; metal cermet e obras"},
    "82": {"descricao": "Ferramentas e cutelaria de metais comuns"},
    "83": {"descricao": "Obras diversas de metais comuns"},
    # Seção XVI, Máquinas e equipamentos
    "84": {"descricao": "Máquinas, reatores nucleares, caldeiras, equipamentos mecânicos"},
    "85": {"descricao": "Máquinas e aparelhos elétricos e eletrônicos"},
    # Seção XVII, Material de transporte
    "86": {"descricao": "Veículos e material para ferrovias, bondes"},
    "87": {"descricao": "Veículos automóveis, tratores e ciclos (incluindo automóveis de passeio)"},
    "88": {"descricao": "Aeronaves e aparelhos espaciais"},
    "89": {"descricao": "Embarcações e estruturas flutuantes"},
    # Seção XVIII, Instrumentos de precisão
    "90": {"descricao": "Instrumentos ópticos, fotográficos, médicos e de medida"},
    "91": {"descricao": "Aparelhos de relojoaria"},
    "92": {"descricao": "Instrumentos musicais"},
    # Seção XIX, Armas e munições
    "93": {"descricao": "Armas, munições e suas partes e acessórios"},
    # Seção XX, Diversas
    "94": {"descricao": "Móveis, iluminação, construção pré-fabricada e colchões"},
    "95": {"descricao": "Brinquedos, jogos, artigos esportivos e suas partes"},
    "96": {"descricao": "Obras diversas (esferográficas, pentes, vassouras, etc.)"},
    # Seção XXI, Arte e antiguidades
    "97": {"descricao": "Objetos de arte, coleções e antiguidades"},
}


def _nome_cclasstrib(codigo: str | None) -> str | None:
    for item in CCLASS_TRIB:
        if item["codigo"] == codigo:
            return item["nome"]
    return None


def _cst_do_cclasstrib(codigo: str | None) -> str | None:
    for item in CCLASS_TRIB:
        if item["codigo"] == codigo:
            return item["cst"]
    return None


def _categoria(cl: dict) -> str:
    p = cl["principal"]
    if p is not None:
        if p["tratamento"] == "imune":
            base = "IMUNE"
        elif p["reducao_pct"] >= 100:
            base = "ISENTO_CBN" if p["anexo"] == "I" else "ZERO_HORTIFRUTI" if p["anexo"] == "XV" else "ZERO_SAUDE"
        else:
            base = "AGRO_INPUT" if p["anexo"] == "IX" else "REDUZIDO_60"
        if any(h["reducao_pct"] != p["reducao_pct"] for h in cl["parciais"]):
            return "VARIAVEL"
        return base
    if cl["is_total"]:
        return cl["is_total"]["categoria"]
    if cl["parciais"] or cl["is_parciais"]:
        return "VARIAVEL"
    return "INTEGRAL"


def _base_legal(h: dict) -> str:
    if h["origem"] == "anexo":
        return f"LC 214/2025, {h['artigo']} e Anexo {h['anexo']}, item {h['item']}"
    return f"LC 214/2025, {h['artigo']}"


def _resumo_hit(h: dict, limite: int = 150) -> dict:
    desc = h["descricao"]
    return {
        "anexo": h["anexo"], "item": h["item"],
        "descricao": desc if len(desc) <= limite else desc[:limite].rstrip() + "...",
        "tratamento": h["tratamento"], "reducao_pct": h["reducao_pct"], "artigo": h["artigo"],
        "cclasstrib": h["cclasstrib"], "cobertura": h["cobertura"],
    }


def buscar_ncm(codigo: str) -> dict:
    """Retorna dados tributários para um código NCM (2 a 10 dígitos), pelos anexos da LC 214/2025."""
    q = anexos.digitos(codigo)

    if len(q) < 2:
        return {"erro": "Código NCM inválido (mínimo 2 dígitos)."}

    capitulo = q[:2].zfill(2)
    dados_cap = CAPITULOS.get(capitulo)

    if not dados_cap:
        return {
            "codigo": q,
            "capitulo": capitulo,
            "encontrado": False,
            "mensagem": f"Capítulo {capitulo} não mapeado. Consulte a Tabela NCM da Receita Federal.",
        }

    cl = anexos.classificar(q)
    cat_key = _categoria(cl)
    cat = CATEGORIAS[cat_key]
    p = cl["principal"]
    grupo_is = cl["is_total"]
    cat_is = CATEGORIAS[grupo_is["categoria"]] if grupo_is else None

    reducao = (p["reducao_pct"] / 100) if p else cat["reducao_pct"]
    cbs_efetiva = CBS_REFERENCIA * (1 - reducao)
    ibs_efetiva = IBS_REFERENCIA * (1 - reducao)
    is_aliquota = cat_is["is_aliquota"] if cat_is else 0.0
    is_descricao = cat_is["is_descricao"] if cat_is else None
    total_efetivo = cbs_efetiva + ibs_efetiva + is_aliquota

    cclasstrib = (p["cclasstrib"] if p and p["cclasstrib"] else cat["cclasstrib"])
    cst = _cst_do_cclasstrib(cclasstrib) or cat["cst"]

    relacionados = [_resumo_hit(h) for h in cl["parciais"]]
    resultado = {
        "codigo": q,
        "capitulo": capitulo,
        "encontrado": True,
        "descricao_capitulo": dados_cap["descricao"],
        "categoria": cat_key,
        "categoria_nome": cat["nome"],
        "categoria_descricao": cat["descricao"],
        "reducao_pct": reducao * 100,
        "cbs_referencia": CBS_REFERENCIA * 100,
        "ibs_referencia": IBS_REFERENCIA * 100,
        "cbs_efetiva": round(cbs_efetiva * 100, 4),
        "ibs_efetiva": round(ibs_efetiva * 100, 4),
        "is_aliquota": is_aliquota * 100,
        "is_descricao": is_descricao,
        "total_efetivo": round(total_efetivo * 100, 4),
        "cst_sugerido": cst,
        "cclasstrib_sugerido": cclasstrib,
        "cclasstrib_nome": _nome_cclasstrib(cclasstrib),
        "cst_is_sugerido": cat_is.get("cst_is") if cat_is else None,
        "cclasstrib_is_sugerido": cat_is.get("cclasstrib_is") if cat_is else None,
        "observacao": (
            f"Alíquotas de referência plenas de {_REF['ano']}: CBS {_pct_exato(CBS_REFERENCIA * 100)}% e IBS "
            f"{_pct_exato(IBS_REFERENCIA * 100)}% (cronograma do sistema"
            f"{', valores projetados' if _REF['provisoria'] else ''}). "
            "Sujeitas a ajuste por lei complementar de cada ente federativo. "
            "Taxas transitórias se aplicam de 2026 a 2032."
        ),
        "digitos": len(q),
        "cobertura": "total" if (p or grupo_is) else ("parcial" if relacionados or cl["is_parciais"] else "nenhuma"),
        "ambiguo": cl["ambiguo"],
    }
    if p:
        resultado.update({
            "anexo": p["anexo"],
            "anexo_titulo": p["anexo_titulo"],
            "item_anexo": p["item"],
            "descricao_item": p["descricao"],
            "artigo": p["artigo"],
            "base_legal": _base_legal(p),
            "condicao": p["condicao"],
        })
    alt = anexos.alternativas(cl)
    if alt:
        resultado["tratamentos_alternativos"] = alt
    if cl["mesmo_anexo"]:
        resultado["itens_mesmo_codigo"] = [
            {"item": h["item"], "descricao": h["descricao"]} for h in cl["mesmo_anexo"][:8]
        ]
    if relacionados:
        resultado["itens_relacionados"] = relacionados[:12]
        resultado["total_itens_relacionados"] = len(relacionados)
    if grupo_is:
        resultado["imposto_seletivo"] = {
            "grupo": grupo_is["grupo"],
            "condicoes": grupo_is.get("condicionais") or [],
            "base_legal": "LC 214/2025, Art. 409 e Anexo XVII",
        }
    if cat_key == "VARIAVEL":
        resultado["aviso"] = (
            "Este código reúne mais de um tratamento nos anexos da lei. "
            "Informe o NCM de 8 dígitos para ver o enquadramento exato."
        )
    return resultado


@lru_cache(maxsize=None)
def _resumo_capitulo(cap: str) -> dict:
    cl = anexos.classificar(cap)
    chave = _categoria(cl)
    p = cl["principal"]
    reducao = (p["reducao_pct"] / 100) if p else CATEGORIAS[chave]["reducao_pct"]
    return {"categoria": chave, "reducao": reducao}


def listar_capitulos(q: str = "") -> list[dict]:
    """Lista capítulos da NCM (filtro por descrição ou número) com o tratamento predominante."""
    q_lower = q.lower().strip()
    resultados = []
    for cap, dados in CAPITULOS.items():
        if q_lower and q_lower not in dados["descricao"].lower() and q_lower != cap:
            continue
        resumo = _resumo_capitulo(cap)
        cat = CATEGORIAS[resumo["categoria"]]
        reducao = resumo["reducao"]
        cbs_ef = CBS_REFERENCIA * (1 - reducao)
        ibs_ef = IBS_REFERENCIA * (1 - reducao)
        resultados.append({
            "capitulo": cap,
            "descricao": dados["descricao"],
            "categoria": resumo["categoria"],
            "categoria_nome": cat["nome"],
            "cbs_efetiva": round(cbs_ef * 100, 2),
            "ibs_efetiva": round(ibs_ef * 100, 2),
            "total": round((cbs_ef + ibs_ef) * 100, 2),
            "reducao_pct": reducao * 100,
        })
    return resultados
