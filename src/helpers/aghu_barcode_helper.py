"""Leitura das etiquetas AGHU compartilhada entre Recepção e bancadas setoriais."""


def extrair_codigo_e_amostra(codigo: str) -> tuple[str, str | None]:
    """Decompõe leitura de etiqueta em (codigo_solicitacao, numero_amostra | None).

    Formatos aceitos, nesta ordem de precedência:
    1. ``<solicitação>:<tipo>``  → amostra = None
    2. ``<solicitação>-<amostra>``  (sufixo numérico)
    3. Código contínuo de 9 ou 10 dígitos → prefixo sem zeros à esquerda = solicitação, últimos 3 = amostra
    4. Qualquer outro valor → amostra = None
    """
    leitura = codigo.strip().upper()
    if ":" in leitura:
        return leitura.split(":", 1)[0], None
    partes = leitura.rsplit("-", 1)
    if len(partes) == 2 and partes[1].isdigit():
        return partes[0], partes[1]
    if leitura.isdigit() and len(leitura) in (9, 10):
        prefixo = leitura[:-3]
        return prefixo.lstrip("0") or prefixo, leitura[-3:]
    return leitura, None


def prefixo_literal_alternativo(codigo: str, codigo_solicitacao: str) -> str | None:
    """Retorna os 7 primeiros dígitos de uma etiqueta de 10 dígitos iniciada por zero.

    É a segunda tentativa quando a solicitação sem zeros à esquerda não existe: a pistola
    do AGHU lê os 7 primeiros dígitos como número da solicitação (reunião de 11/11).
    """
    leitura = codigo.strip().upper()
    if leitura.isdigit() and len(leitura) == 10 and leitura.startswith("0"):
        prefixo = leitura[:7]
        if prefixo != codigo_solicitacao:
            return prefixo
    return None
