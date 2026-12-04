"""
Classificação tributária por NCM a partir dos Anexos da LC 214/2025 (texto vigente,
com as alterações da LC 227/2026). Os dados vêm de dados/anexos_lc214.json, transcrito
da lei: cada item lista prefixos de NCM (2, 4, 6 ou 8 dígitos) e exceções.

Regras de decisão:
- Um item cobre o código consultado quando o prefixo do item é prefixo do código
  (cobertura total) ou quando o código consultado é mais curto que o prefixo do item
  (cobertura parcial: só alguns subcódigos). Exceções do item retiram subcódigos.
- Alíquota zero prevalece sobre redução de 60% (Art. 7º-A), salvo itens que dependem do
  produto concreto (ex.: 9619.00.00 serve a absorventes e a fraldas), que ficam ambíguos.
- O Imposto Seletivo (Anexo XVII) incide à parte, sobre os bens listados.
"""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

_ARQUIVO = Path(__file__).parent.parent.parent / "dados" / "anexos_lc214.json"

# Ordem de desempate entre itens de mesmo percentual (zero e 60%).
_PRIORIDADE = ["I", "XV", "XII", "XIII", "ART9_IV", "ART147", "MEDICAMENTOS", "SOROS_VACINAS", "IV", "V", "VI",
               "VII", "VIII", "IX", "X", "XI", "ART137"]


@lru_cache(maxsize=1)
def carregar() -> dict:
    with open(_ARQUIVO, encoding="utf-8") as f:
        return json.load(f)


def digitos(codigo: str) -> str:
    return re.sub(r"\D", "", codigo or "")


def _melhor(a: str | None, b: str | None) -> str | None:
    ordem = {None: 0, "parcial": 1, "total": 2}
    return a if ordem[a] >= ordem[b] else b


def _cobertura(q: str, incluidos: list[str], excecoes: list[str]) -> str | None:
    """'total' se todo o código q está coberto, 'parcial' se só parte dos subcódigos, None se não cobre."""
    resultado = None
    for c in incluidos:
        if q.startswith(c):
            if any(q.startswith(e) for e in excecoes):
                continue
            if any(len(e) > len(q) and e.startswith(q) for e in excecoes):
                resultado = _melhor(resultado, "parcial")
            else:
                resultado = _melhor(resultado, "total")
        elif c.startswith(q):
            resultado = _melhor(resultado, "parcial")
    return resultado


def _condicao(anexo: dict, item: dict | None) -> str | None:
    partes = []
    if anexo.get("condicao"):
        partes.append(anexo["condicao"])
    if item:
        partes.extend(item.get("observacoes") or [])
    return " ".join(p.rstrip() for p in partes) or None


def _hit_anexo(anexo: dict, item: dict, cobertura: str) -> dict:
    return {
        "origem": "anexo",
        "anexo": anexo["id"],
        "anexo_titulo": anexo["titulo"],
        "item": item["item"],
        "descricao": item["descricao"],
        "tratamento": anexo["tratamento"],
        "reducao_pct": anexo["reducao_pct"],
        "artigo": anexo["artigo"],
        "cclasstrib": anexo.get("cclasstrib"),
        "condicao": _condicao(anexo, item),
        "cobertura": cobertura,
        "ressalva_anexos": item.get("ressalva_anexos") or [],
        "por_produto": False,
        "alternativa": anexo.get("alternativa_zero") or anexo.get("alternativa"),
        "ncm": item.get("ncm") or [],
    }


def _hit_regra(regra: dict, cobertura: str) -> dict:
    return {
        "origem": "regra",
        "anexo": regra["id"],
        "anexo_titulo": regra["titulo"],
        "item": None,
        "descricao": regra["descricao"],
        "tratamento": regra["tratamento"],
        "reducao_pct": regra["reducao_pct"],
        "artigo": regra["artigo"],
        "cclasstrib": regra.get("cclasstrib"),
        "condicao": regra.get("condicao"),
        "cobertura": cobertura,
        "ressalva_anexos": [],
        "por_produto": bool(regra.get("por_produto")),
        "fallback": bool(regra.get("fallback")),
        "alternativa": regra.get("alternativa_zero"),
        "ncm": regra.get("ncm") or [],
    }


def _hits(q: str) -> list[dict]:
    dados = carregar()
    hits: list[dict] = []
    for anexo in dados["anexos"]:
        if anexo["tipo"] == "NBS":
            continue
        for item in anexo["itens"]:
            if item.get("vetado") or item.get("grupo"):
                continue
            cob = _cobertura(q, item.get("ncm") or [], item.get("ncm_excecoes") or [])
            if cob:
                hits.append(_hit_anexo(anexo, item, cob))
    for regra in dados.get("regras_adicionais", []):
        cob = _cobertura(q, regra["ncm"], regra.get("ncm_excecoes") or [])
        if cob:
            hits.append(_hit_regra(regra, cob))
    return hits


def _chave_ordem(h: dict) -> tuple:
    try:
        pos = _PRIORIDADE.index(h["anexo"])
    except ValueError:
        pos = 99
    return (-h["reducao_pct"], pos)


def _decidir(totais: list[dict]) -> tuple[dict | None, list[dict], bool]:
    """Escolhe o tratamento principal entre os itens que cobrem todo o código."""
    if not totais:
        return None, [], False
    # Regras de reserva (ex.: produto in natura, Art. 137) só valem quando nenhum anexo cobre o código.
    base = [h for h in totais if not h.get("fallback")] or totais
    imunes = [h for h in base if h["tratamento"] == "imune"]
    if imunes:
        principal = sorted(imunes, key=_chave_ordem)[0]
        return principal, [h for h in base if h is not principal], False
    reducoes = {h["reducao_pct"] for h in base}
    if any(h["por_produto"] for h in base) and len(reducoes) > 1:
        principal = sorted(base, key=_chave_ordem)[-1]   # conservador: menor benefício
        return principal, [h for h in base if h is not principal], True
    ordenados = sorted(base, key=_chave_ordem)
    return ordenados[0], ordenados[1:], False


def _imposto_seletivo(q: str) -> dict:
    total, parciais = None, []
    for g in carregar()["imposto_seletivo"]["grupos"]:
        if not g.get("ncm"):
            continue
        cob = _cobertura(q, g["ncm"], g.get("ncm_excecoes") or [])
        if cob == "total" and total is None:
            total = g
        elif cob == "parcial":
            parciais.append(g)
    return {"total": total, "parciais": parciais}


def classificar(codigo: str) -> dict:
    """Classifica um código NCM (2 a 10 dígitos) pelos anexos e pelo Anexo XVII (IS)."""
    q = digitos(codigo)[:8]
    hits = _hits(q)
    totais = [h for h in hits if h["cobertura"] == "total"]
    parciais = [h for h in hits if h["cobertura"] == "parcial"]
    principal, sobrepostos, ambiguo = _decidir(totais)
    mesmo_anexo: list[dict] = []
    if principal is not None:
        # Itens do mesmo anexo com o mesmo NCM descrevem produtos diferentes: não são sobreposição.
        mesmo_anexo = [h for h in sobrepostos if h["anexo"] == principal["anexo"]]
        vistos = {principal["anexo"]}
        unicos = []
        for h in sobrepostos:
            if h["anexo"] in vistos:
                continue
            vistos.add(h["anexo"])
            unicos.append(h)
        sobrepostos = unicos
    is_ = _imposto_seletivo(q)
    return {
        "codigo": q,
        "principal": principal,
        "sobrepostos": sobrepostos,
        "mesmo_anexo": mesmo_anexo,
        "ambiguo": ambiguo,
        "parciais": parciais,
        "is_total": is_["total"],
        "is_parciais": is_["parciais"],
    }


def alternativas(cl: dict) -> list[dict]:
    """Tratamentos alternativos para exibição: itens sobrepostos/ambíguos e condições de alíquota zero."""
    p = cl["principal"]
    saida: list[dict] = []
    if p is None:
        return saida
    for h in cl["sobrepostos"]:
        saida.append({
            "anexo": h["anexo"], "item": h["item"], "artigo": h["artigo"],
            "reducao_pct": h["reducao_pct"], "cclasstrib": h["cclasstrib"],
            "condicao": h["condicao"], "motivo": "ambiguo" if cl["ambiguo"] else "sobreposto",
        })
    alt = p.get("alternativa")
    if alt:
        saida.append({
            "anexo": p["anexo"], "item": p["item"], "artigo": alt.get("artigo"),
            "reducao_pct": alt.get("reducao_pct", p["reducao_pct"]),
            "cclasstrib": alt.get("cclasstrib"), "condicao": alt.get("condicao"), "motivo": "condicional",
        })
    return saida


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn").lower()


def buscar_itens(texto: str, limite: int = 30) -> list[dict]:
    """Busca itens dos anexos (bens) pela descrição, sem diferenciar acentos."""
    alvo = _sem_acento(texto.strip())
    if len(alvo) < 3:
        return []
    encontrados: list[dict] = []
    for anexo in carregar()["anexos"]:
        if anexo["tipo"] == "NBS":
            continue
        for item in anexo["itens"]:
            if item.get("vetado") or item.get("grupo") or not item.get("ncm"):
                continue
            if alvo in _sem_acento(item["descricao"]):
                encontrados.append({
                    "anexo": anexo["id"], "item": item["item"], "descricao": item["descricao"],
                    "tratamento": anexo["tratamento"], "reducao_pct": anexo["reducao_pct"],
                    "artigo": anexo["artigo"], "cclasstrib": anexo.get("cclasstrib"),
                    "ncm": item["ncm"][:8],
                })
                if len(encontrados) >= limite:
                    return encontrados
    return encontrados
