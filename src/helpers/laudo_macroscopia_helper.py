"""Texto do laudo da macroscopia e sua exibição no detalhe do caso (sem acesso a banco)."""

from typing import Any

from .clivagem_helper import resumo_clivagem_amostra, totais_clivagem


ROTULOS_ROTA = {"HISTOTECNICO": "Histotécnico", "MANUAL": "Manual"}


def rotulo_amostra(amostra: dict[str, Any]) -> str:
    """`Amostra 2 (LESÃO DE PELE – DORSO)`: número e descrição vindos do AGHU, para evitar troca."""
    descricao = (amostra.get("descricaoMaterial") or "").strip()
    return f"Amostra {amostra['numeroAmostra']}" + (f" ({descricao})" if descricao else "")


def texto_consolidado(numero_interno: str, descricoes: list[dict[str, Any]]) -> str:
    """Número interno no topo e um parágrafo por amostra (guardado no sistema, decisão D1 de 08/12).

    Com a clivagem registrada, cada parágrafo termina com os cassetes da amostra (ou a justificativa).
    """
    paragrafos = []
    for item in descricoes:
        paragrafo = f"{rotulo_amostra(item)}: {(item.get('texto') or '').strip()}"
        if clivagem := resumo_clivagem_amostra(item):
            paragrafo += f"\n{clivagem}"
        paragrafos.append(paragrafo)
    return "\n\n".join([numero_interno, *paragrafos])


def _sim_nao(valor: bool | None) -> str:
    return "Não informado" if valor is None else ("Sim" if valor else "Não")


def registro_etapa(registro: dict[str, Any], texto_laudo: str | None = None) -> dict[str, Any]:
    """Converte um registro concluído no formato `RegistroEtapa` já exibido pelo detalhe do caso.

    `texto_laudo` é a versão mais recente do laudo ligada ao registro (add-macroscopy-report).
    """
    campos = [
        {"rotulo": "Tipo de material", "valor": registro.get("tipoMaterial") or "Não informado"},
        {"rotulo": "Sobra em fixador", "valor": _sim_nao(registro.get("sobraEmFixador"))},
        {"rotulo": "Rota de processamento", "valor": ROTULOS_ROTA.get(registro.get("rotaProcessamento") or "", "Não informada")},
    ]
    if registro.get("pesoGramas") is not None:
        campos.append({"rotulo": "Peso", "valor": f"{registro['pesoGramas']:g} g"})
    if registro.get("medidas"):
        campos.append({"rotulo": "Medidas", "valor": registro["medidas"]})
    amostras = registro.get("descricoesAmostras", [])
    cassetes = [cassete for item in amostras for cassete in item.get("cassetes") or []]
    if cassetes:
        campos.append({"rotulo": "Clivagem", "valor": totais_clivagem(cassetes)})
    for item in amostras:
        campos.append({"rotulo": rotulo_amostra(item), "valor": (item.get("texto") or "").strip()})
        if clivagem := resumo_clivagem_amostra(item):
            campos.append({"rotulo": f"Clivagem da amostra {item['numeroAmostra']}", "valor": clivagem})
    return {
        "etapa": "MACROSCOPIA",
        "titulo": "Descrição macroscópica",
        "campos": campos,
        "texto": texto_laudo if texto_laudo is not None else registro.get("descricaoMacroscopica"),
        "responsavel": registro.get("responsavel"),
        "registradoEm": registro.get("registradoEm"),
        "registroMacroscopiaId": registro["id"],
    }
