"""Sequência de etapas por tipo de exame (HC4/HC6) e status operacional de cada etapa.

Ponto único para decidir o encaminhamento ao concluir uma etapa. A Recepção ainda usa
o próprio mapa de entrada; quando ela migrar para cá, as duas regras ficam numa só.
"""

FLUXO_POR_TIPO: dict[str, tuple[str, ...]] = {
    "HP": ("RECEPCAO", "MACROSCOPIA", "PROCESSAMENTO", "MICROSCOPIA", "APROVACAO", "ARQUIVO"),
    "CG": ("RECEPCAO", "PROCESSAMENTO", "MICROSCOPIA", "APROVACAO", "ARQUIVO"),
    "CCV": ("RECEPCAO", "PROCESSAMENTO", "TRIAGEM_CITO", "MICROSCOPIA", "APROVACAO", "ARQUIVO"),
    "CO": ("RECEPCAO", "CONGELACAO", "MICROSCOPIA", "APROVACAO", "ARQUIVO"),
    "REVISAO": ("RECEPCAO", "MICROSCOPIA", "APROVACAO", "ARQUIVO"),
}

STATUS_CASO_POR_ETAPA: dict[str, str] = {
    "MACROSCOPIA": "EM_MACROSCOPIA",
    "CONGELACAO": "EM_CONGELACAO",
    "PROCESSAMENTO": "EM_PROCESSAMENTO",
    "IHQ": "EM_IHQ",
    "TRIAGEM_CITO": "EM_MICROSCOPIA",
    "MICROSCOPIA": "EM_MICROSCOPIA",
    "APROVACAO": "AGUARDANDO_APROVACAO",
    "ARQUIVO": "EM_ARQUIVAMENTO",
}


def proxima_etapa(tipo_exame: str, etapa_atual: str) -> str | None:
    """Retorna a etapa seguinte do fluxo do tipo de exame, ou None no fim do fluxo."""
    fluxo = FLUXO_POR_TIPO.get(tipo_exame, ())
    if etapa_atual not in fluxo:
        return None
    indice = fluxo.index(etapa_atual)
    return fluxo[indice + 1] if indice + 1 < len(fluxo) else None
