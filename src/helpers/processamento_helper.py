"""Regras puras do Processamento técnico: colorações de lâmina, sugestão e registro da etapa."""

from typing import Any

from .clivagem_helper import CATALOGO_COLORACOES, COLORACAO_IMPLICITA, NOMES_COLORACOES
from .laudo_macroscopia_helper import ROTULOS_ROTA


# A lâmina guarda a coloração em código (card M10): a H&E de rotina e as especiais do catálogo.
COLORACOES_LAMINA: list[dict[str, str]] = [{"codigo": COLORACAO_IMPLICITA, "nome": "H&E"}, *CATALOGO_COLORACOES]
NOMES_COLORACOES_LAMINA = {COLORACAO_IMPLICITA: "H&E", **NOMES_COLORACOES}


def coloracoes_sugeridas(cassete: dict[str, Any]) -> list[str]:
    """Uma H&E por cassete e uma lâmina a mais por coloração especial anotada na macro (18/11)."""
    return [COLORACAO_IMPLICITA, *(cassete.get("coloracoesEspeciais") or [])]


def rotulo_lamina(rotulo_cassete: str, sequencia: int) -> str:
    """`A.1`, `A.2`, `B1.1`: cassete de origem e ordem da lâmina no cassete."""
    return f"{rotulo_cassete}.{sequencia}"


def resumo_laminas(laminas: list[dict[str, Any]]) -> str:
    """`A.1 (H&E), A.2 (Giemsa)` para o registro da etapa."""
    return ", ".join(
        f"{item['rotulo']} ({NOMES_COLORACOES_LAMINA.get(item['coloracao'], item['coloracao'])})" for item in laminas
    )


def totais_laminas(cassetes: list[dict[str, Any]], laminas: list[dict[str, Any]]) -> str:
    """`3 lâminas · 2 cassetes`."""
    return (
        f"{len(laminas)} lâmina{'s' if len(laminas) != 1 else ''} · "
        f"{len(cassetes)} cassete{'s' if len(cassetes) != 1 else ''}"
    )


def registro_etapa_processamento(
    cassetes: list[dict[str, Any]],
    laminas: list[dict[str, Any]],
    rota: str | None,
    responsavel: dict[str, str],
    registrado_em: str,
) -> dict[str, Any]:
    """Registro concluído no formato `RegistroEtapa` exibido na aba Processamento do detalhe."""
    campos = [
        {"rotulo": "Rota de processamento", "valor": ROTULOS_ROTA.get(rota or "", "Não informada")},
        {"rotulo": "Lâminas", "valor": totais_laminas(cassetes, laminas)},
    ]
    for cassete in cassetes:
        do_cassete = [item for item in laminas if item["codigoCassete"] == cassete["codigo"]]
        campos.append({"rotulo": f"Cassete {cassete['rotulo']}", "valor": resumo_laminas(do_cassete)})
    return {
        "etapa": "PROCESSAMENTO",
        "titulo": "Processamento técnico",
        "campos": campos,
        "responsavel": responsavel,
        "registradoEm": registrado_em,
    }
