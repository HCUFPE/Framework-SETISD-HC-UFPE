"""Códigos opacos dos itens de material, comuns à Macroscopia (cassetes) e ao Processamento (lâminas).

O código é único no caso, sem dado pessoal (04-modelo-dados.md) e nunca reaproveitado, mesmo
depois de uma remoção lógica: o próximo número parte do maior sufixo já usado, e não da
contagem de itens. Itens da carga de demonstração gravados antes dessa convenção (ex.:
`HP-0005/26-A`, `HP-0005/26-A-01`) não seguem o padrão e ficam fora da conta, sem colidir
com os novos códigos.
"""

import re

PREFIXO_CASSETE = "C"
PREFIXO_LAMINA = "L"

# Tentativas quando duas gravações simultâneas calculam o mesmo código (HC5 RNF005).
TENTATIVAS_CODIGO_UNICO = 5


def sufixo_sequencial(codigo: str, caso_numero: str, prefixo: str) -> int | None:
    """Número do código `{caso}-{prefixo}{n}`, ou None se o código não seguir a convenção."""
    correspondencia = re.fullmatch(rf"{re.escape(caso_numero)}-{prefixo}(\d+)", codigo)
    return int(correspondencia.group(1)) if correspondencia else None


def proximo_codigo(caso_numero: str, prefixo: str, codigos_existentes: list[str]) -> str:
    """Próximo código do caso: maior sufixo em uso mais um (removidos incluídos)."""
    usados = [
        numero for codigo in codigos_existentes
        if (numero := sufixo_sequencial(codigo, caso_numero, prefixo)) is not None
    ]
    return f"{caso_numero}-{prefixo}{max(usados, default=0) + 1}"
