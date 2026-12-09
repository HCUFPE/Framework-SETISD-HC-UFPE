"""Regras puras da clivagem em cassetes (rótulos, fragmentos, colorações), sem acesso a banco."""

import re
from typing import Any


# Catálogo PROVISÓRIO de colorações especiais, até a Jaque e a Silvana enviarem a lista
# oficial com nome e código (18/11). A H&E é implícita e não entra no catálogo.
# Os códigos são os mesmos que o Processamento grava em `coloracao` da lâmina (M10).
CATALOGO_COLORACOES: list[dict[str, str]] = [
    {"codigo": "PAS", "nome": "PAS"},
    {"codigo": "PAS_DIASTASE", "nome": "PAS com diastase"},
    {"codigo": "GIEMSA", "nome": "Giemsa"},
    {"codigo": "ZIEHL_NEELSEN", "nome": "Ziehl-Neelsen"},
    {"codigo": "GROCOTT", "nome": "Grocott"},
    {"codigo": "TRICROMICO_MASSON", "nome": "Tricrômico de Masson"},
    {"codigo": "RETICULINA", "nome": "Reticulina"},
    {"codigo": "AZUL_ALCIAN", "nome": "Azul de Alcian"},
    {"codigo": "PERLS", "nome": "Perls (ferro)"},
    {"codigo": "VERMELHO_CONGO", "nome": "Vermelho Congo"},
    {"codigo": "MUCICARMIM", "nome": "Mucicarmim"},
    {"codigo": "FONTANA_MASSON", "nome": "Fontana-Masson"},
    {"codigo": "WARTHIN_STARRY", "nome": "Warthin-Starry"},
    {"codigo": "GRAM", "nome": "Gram"},
    {"codigo": "VERHOEFF", "nome": "Verhoeff (fibras elásticas)"},
]
NOMES_COLORACOES = {item["codigo"]: item["nome"] for item in CATALOGO_COLORACOES}
COLORACAO_IMPLICITA = "HE"

# Amostra sem cassete precisa de justificativa para concluir a macroscopia.
JUSTIFICATIVAS_SEM_CASSETE = {
    "MATERIAL_EM_FIXADOR": "material todo em fixador",
    "MATERIAL_INSUFICIENTE": "material insuficiente",
}

FRAGMENTOS_MAXIMO = 10
# Letra(s) do cassete, com subdivisão opcional: A, B, B1, B12, AA.
ROTULO_CASSETE = re.compile(r"^(?P<base>[A-Z]{1,2})(?P<sub>[1-9][0-9]?)?$")


def normalizar_rotulo(rotulo: str) -> str:
    return re.sub(r"\s+", "", rotulo or "").upper()


def base_do_rotulo(rotulo: str) -> str:
    """`B3` → `B`; o rótulo já deve ter passado por `ROTULO_CASSETE`."""
    correspondencia = ROTULO_CASSETE.match(rotulo)
    return correspondencia.group("base") if correspondencia else rotulo


def _indice_da_letra(base: str) -> int:
    """A=0 … Z=25, AA=26 … (como colunas de planilha)."""
    indice = 0
    for letra in base:
        indice = indice * 26 + (ord(letra) - 64)
    return indice - 1


def _letra_do_indice(indice: int) -> str:
    letras = ""
    indice += 1
    while indice:
        indice, resto = divmod(indice - 1, 26)
        letras = chr(65 + resto) + letras
    return letras


def proximo_rotulo(cassetes: list[dict[str, Any]]) -> str:
    """Próxima letra do caso inteiro (18/11): se a amostra 1 usou A e B, a próxima é C."""
    usados = [_indice_da_letra(base_do_rotulo(item["rotulo"])) for item in cassetes]
    return _letra_do_indice(max(usados) + 1 if usados else 0)


def texto_fragmentos(cassete: dict[str, Any]) -> str | None:
    """`1 fragmento`, `3 fragmentos` ou `Vários`; None quando ainda não informado."""
    if cassete.get("fragmentosVarios"):
        return "Vários"
    quantidade = cassete.get("quantidadeFragmentos")
    if not quantidade:
        return None
    return f"{quantidade} fragmento{'s' if quantidade > 1 else ''}"


def resumo_cassete(cassete: dict[str, Any]) -> str:
    """`A (2 fragmentos; Giemsa)` para o texto do laudo e o detalhe do caso."""
    partes = [texto_fragmentos(cassete) or "fragmentos não informados"]
    partes.extend(NOMES_COLORACOES.get(codigo, codigo) for codigo in cassete.get("coloracoesEspeciais") or [])
    return f"{cassete['rotulo']} ({'; '.join(partes)})"


def resumo_clivagem_amostra(amostra: dict[str, Any]) -> str | None:
    """Linha da clivagem de uma amostra no laudo: cassetes ou a justificativa da ausência."""
    cassetes = amostra.get("cassetes") or []
    if cassetes:
        return "Cassetes: " + ", ".join(resumo_cassete(item) for item in cassetes) + "."
    justificativa = JUSTIFICATIVAS_SEM_CASSETE.get(amostra.get("justificativaSemCassete") or "")
    return f"Sem cassete: {justificativa}." if justificativa else None


def totais_clivagem(cassetes: list[dict[str, Any]]) -> str:
    """`3 cassetes · 5 fragmentos`, ou `5 fragmentos + vários` quando algum cassete tem “Vários” (nunca inventa número)."""
    contados = sum(item.get("quantidadeFragmentos") or 0 for item in cassetes if not item.get("fragmentosVarios"))
    varios = any(item.get("fragmentosVarios") for item in cassetes)
    if varios:
        fragmentos = f"{contados} fragmento{'s' if contados != 1 else ''} + vários" if contados else "vários"
    else:
        fragmentos = f"{contados} fragmento{'s' if contados != 1 else ''}"
    return f"{len(cassetes)} cassete{'s' if len(cassetes) != 1 else ''} · {fragmentos}"


def ordem_rotulo(rotulo: str) -> tuple[int, int]:
    """Ordena A, B, B1, B2, C, …, Z, AA (a subdivisão vem logo depois da letra)."""
    correspondencia = ROTULO_CASSETE.match(rotulo)
    if not correspondencia:
        return (10**6, 0)
    return (_indice_da_letra(correspondencia.group("base")), int(correspondencia.group("sub") or 0))
