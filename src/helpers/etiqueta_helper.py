"""Interpretação do código lido na etiqueta do AGHU ou digitado na Recepção."""
import re
from typing import Optional, Tuple

# O código da solicitação tem 6 ou 7 dígitos, e o número da amostra vem de três formas.
_SO_CODIGO = re.compile(r"^(\d{6,7})$")
_CODIGO_E_AMOSTRA_EM_3_DIGITOS = re.compile(r"^(\d{6,7})(\d{3})$")
_CODIGO_HIFEN_AMOSTRA = re.compile(r"^(\d{6,7})-(\d{1,3})$")


def interpretar_codigo_lido(texto: str) -> Optional[Tuple[str, Optional[int]]]:
    """
    Separa o código da solicitação e o número da amostra.

    Aceita `CODIGO`, `CODIGO` + 3 dígitos da amostra e `CODIGO-N`. Retorna None em qualquer
    outro formato ou com amostra zero. Oito dígitos são recusados por serem ambíguos e por
    terem o tamanho do prontuário, que pode ser bipado por engano.
    """
    limpo = texto.strip()

    so_codigo = _SO_CODIGO.match(limpo)
    if so_codigo:
        return so_codigo.group(1), None

    com_amostra = _CODIGO_E_AMOSTRA_EM_3_DIGITOS.match(limpo) or _CODIGO_HIFEN_AMOSTRA.match(limpo)
    if com_amostra and int(com_amostra.group(2)) >= 1:
        return com_amostra.group(1), int(com_amostra.group(2))

    return None


# Etiqueta impressa pelo sistema (RF005): nº interno `SIGLA-0000/AA` e, por frasco, `-N`.
_ETIQUETA_INTERNA = re.compile(r"^([A-Z]{2})-(\d{4,5})/(\d{2})(?:-(\d{1,3}))?$")


def montar_codigo_etiqueta(numero_interno: str, numero_amostra: Optional[int] = None) -> str:
    """Monta o texto do código de barras da etiqueta interna: `HP-0001/26` ou `HP-0001/26-2`."""
    return numero_interno if numero_amostra is None else f"{numero_interno}-{numero_amostra}"


def interpretar_etiqueta_interna(texto: str) -> Optional[Tuple[str, Optional[int]]]:
    """
    Separa o nº interno e o número da amostra da etiqueta impressa pelo sistema.

    Aceita `HP-0001/26` e `HP-0001/26-2`, sem diferenciar maiúsculas. Retorna None em qualquer
    outro formato ou com amostra zero.
    """
    encontrado = _ETIQUETA_INTERNA.match(texto.strip().upper())
    if not encontrado:
        return None
    prefixo, sequencial, ano, amostra = encontrado.groups()
    if amostra is not None and int(amostra) < 1:
        return None
    return f"{prefixo}-{sequencial}/{ano}", int(amostra) if amostra is not None else None
