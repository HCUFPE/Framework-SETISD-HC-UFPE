"""Lacunas das máscaras de texto: `{{nome}}` para digitar e `{{nome: opção 1 | opção 2}}` para escolher."""

import re
from typing import Any


LACUNA = re.compile(r"\{\{\s*(?P<nome>[^{}:|]+?)\s*(?::(?P<opcoes>[^{}]*))?\}\}")


def lacunas(texto: str) -> list[dict[str, Any]]:
    """Lacunas na ordem em que aparecem; o mesmo nome repetido gera um campo só."""
    vistas: dict[str, dict[str, Any]] = {}
    for marca in LACUNA.finditer(texto):
        nome = marca["nome"].strip()
        opcoes = [item.strip() for item in (marca["opcoes"] or "").split("|") if item.strip()]
        if nome not in vistas:
            vistas[nome] = {"nome": nome, "opcoes": opcoes}
        elif opcoes and not vistas[nome]["opcoes"]:
            vistas[nome]["opcoes"] = opcoes
    return list(vistas.values())


def erros_marcacao(texto: str) -> list[str]:
    """Marcações mal escritas (chaves sem par, lacuna sem nome ou lista de opções vazia)."""
    erros: list[str] = []
    sem_lacunas = LACUNA.sub("", texto)
    if "{{" in sem_lacunas or "}}" in sem_lacunas:
        erros.append("Há uma lacuna mal escrita: use {{nome}} ou {{nome: opção 1 | opção 2}}.")
    for marca in LACUNA.finditer(texto):
        if marca["opcoes"] is not None and not [item for item in marca["opcoes"].split("|") if item.strip()]:
            erros.append(f"A lacuna “{marca['nome'].strip()}” tem “:” mas nenhuma opção.")
    return erros


def tem_lacuna_pendente(texto: str) -> bool:
    """Texto aplicado na amostra que ainda contém lacunas sem valor."""
    return bool(LACUNA.search(texto or ""))
