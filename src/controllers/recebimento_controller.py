"""
Regras da Recepção: lista de solicitações, conferência, recebimento, não conformidade e impressões.

Segue os casos de uso UC001 a UC008 de docs/especificacao/03-casos-uso.md:
- cada tipo de exame da solicitação (HP, CO, IHQ, CG, CCV) é recebido inteiro, com todas as
  suas amostras e o checklist único completo; não há recebimento parcial de amostras;
- a não conformidade antes do recebimento vale para os exames ainda não recebidos da
  solicitação e não gera nº interno;
- o nº interno segue o padrão da planilha, `SIGLA-0000/AA` (RF005).
"""
import logging
import re
from datetime import date, datetime, timezone
from math import ceil
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..helpers.audit_helper import registrar_auditoria
from ..helpers.etiqueta_helper import interpretar_codigo_lido, interpretar_etiqueta_interna
from ..models.exame import (
    ACAO_DEVOLUCAO,
    CAMINHO_FRASCO,
    CAMINHO_IHQ_EXTERNA,
    CAMINHO_REVISAO,
    ETAPA_CONGELACAO,
    ETAPA_IHQ,
    ETAPA_MACROSCOPIA,
    ETAPA_MICROSCOPIA,
    ETAPA_PROCESSAMENTO,
    IMPRESSAO_ETIQUETA,
    IMPRESSAO_FICHA,
    IMPRESSAO_TERMO_NC,
    MOMENTO_ANTES_RECEBIMENTO,
    SITUACAO_NC_AGUARDANDO,
)
from ..providers.interfaces.recebimento_provider_interface import RecebimentoProviderInterface
from ..providers.interfaces.solicitacao_provider_interface import SolicitacaoProviderInterface

logger = logging.getLogger("recebimento")

TIPO_HP = "HP"
TIPO_CO = "CO"
TIPO_IHQ = "IHQ"
ORDEM_DOS_TIPOS = ("CO", "HP", "IHQ", "CG", "CCV")
ORIGEM_PACIENTE_EXTERNO = "Paciente Externo"
# Caminho do externo: tipo de exame aceito e etapa em que ele começa (RF022). O frasco segue o fluxo normal.
CAMINHOS_EXTERNOS = {
    CAMINHO_FRASCO: (None, None),
    CAMINHO_REVISAO: (TIPO_HP, ETAPA_MICROSCOPIA),
    CAMINHO_IHQ_EXTERNA: (TIPO_IHQ, ETAPA_IHQ),
}
ETAPAS_FEITAS_FORA = (ETAPA_MACROSCOPIA, ETAPA_PROCESSAMENTO)
CAMPOS_DO_EXTERNO = ("caminho_externo", "etapas_realizadas_fora", "referencia_externa", "numero_cmce")
CATEGORIA_AUDITORIA = "NEGOCIO_CLINICO"
# O ano do nº interno segue o calendário do hospital, não o UTC.
FUSO_HOSPITAL = ZoneInfo("America/Recife")
ITENS_CHECKLIST = ("sigla_confere", "descricao_confere", "recipientes_confere")
PADRAO_REFERENCIA_HP = re.compile(r"^HP-\d{4}/[1-9]\d*$")
# Exame de origem de cada tipo, em ordem de preferência (RF013, RF024).
# Vínculo automático com o exame de origem da mesma solicitação: IHQ → HP (RF013).
# O HP da sobra da congelação é um exame independente, sem vínculo com o CO (pendência P14, RF024).
TIPOS_DE_ORIGEM = {TIPO_IHQ: (TIPO_HP,)}

SITUACAO_AGUARDANDO = "AGUARDANDO"
SITUACAO_PARCIAL = "PARCIAL"
SITUACAO_RECEBIDA = "RECEBIDA"
SITUACAO_DEVOLVIDA = "DEVOLVIDA"
SITUACAO_BLOQUEADA = "BLOQUEADA"


def _erro(codigo_http: int, detalhe: str) -> HTTPException:
    """Cria a HTTPException no formato padrão `{"detail": ...}`."""
    return HTTPException(status_code=codigo_http, detail=detalhe)


def _agora() -> datetime:
    """Retorna a data e a hora atuais em UTC. Isolada para os testes controlarem o relógio."""
    return datetime.now(timezone.utc)


def _ano_do_hospital(momento: datetime) -> int:
    """Retorna o ano do momento informado no fuso do hospital."""
    return momento.astimezone(FUSO_HOSPITAL).year


def _hoje() -> date:
    """Retorna a data de hoje no fuso do hospital."""
    return _agora().astimezone(FUSO_HOSPITAL).date()


def _calcular_idade(data_nascimento: Optional[str], hoje: date) -> Optional[int]:
    """Calcula a idade em anos; retorna None se a data estiver ausente ou inválida."""
    if not data_nascimento:
        return None
    try:
        nascimento = date.fromisoformat(data_nascimento)
    except ValueError:
        return None
    return hoje.year - nascimento.year - ((hoje.month, hoje.day) < (nascimento.month, nascimento.day))


def _formatar_momento(momento: Optional[datetime]) -> Optional[str]:
    """Formata o momento em ISO 8601 UTC. O SQLite devolve datas sem fuso, sempre em UTC."""
    if momento is None:
        return None
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    return momento.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _paciente(solicitacao: Dict[str, Any]) -> Dict[str, Any]:
    """Dados do paciente lidos do AGHU. Nunca são gravados no banco local."""
    return {
        "nome": solicitacao["nome_paciente"],
        "prontuario": solicitacao["prontuario"],
        "data_nascimento": solicitacao["data_nascimento"],
        "idade": _calcular_idade(solicitacao["data_nascimento"], _hoje()),
    }


def _ordem_do_tipo(tipo: str) -> int:
    """Posição do tipo na tela: CO primeiro (urgente), depois HP, IHQ, CG e CCV."""
    return ORDEM_DOS_TIPOS.index(tipo) if tipo in ORDEM_DOS_TIPOS else len(ORDEM_DOS_TIPOS)


# ---------------------------------------------------------------------------
# Leitura da solicitação
# ---------------------------------------------------------------------------


def _itens_das_bancadas(
    solicitacao: Dict[str, Any], bancadas: Dict[str, Dict[str, str]]
) -> List[Dict[str, Any]]:
    """Mantém só os itens de laboratórios mapeados, acrescentando tipo (`bancada`) e prefixo."""
    return [
        {**item, **bancadas[item["codigo_lab"]]}
        for item in solicitacao["itens"]
        if item["codigo_lab"] in bancadas
    ]


def _itens_por_tipo(itens: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """Agrupa os itens por tipo de exame, na ordem de exibição."""
    grupos: Dict[str, List[Dict[str, Any]]] = {}
    for item in sorted(itens, key=lambda item: (_ordem_do_tipo(item["bancada"]), item["numero_amostra"])):
        grupos.setdefault(item["bancada"], []).append(item)
    return grupos


def _prefixo_do_exame(itens: List[Dict[str, Any]], siglas: Dict[str, Dict[str, Any]]) -> str:
    """
    Prefixo da sequência do exame: o da sigla, quando todas as amostras usam a mesma sigla com
    prefixo próprio (ex.: `HD` para `HPDER`); senão, o do laboratório.
    """
    proprios = {(siglas.get(item["sigla_exame"]) or {}).get("prefixo") for item in itens}
    if len(proprios) == 1 and None not in proprios:
        return proprios.pop()
    return itens[0]["prefixo"]


def _procedimento_sugerido(itens: List[Dict[str, Any]], siglas: Dict[str, Dict[str, Any]]) -> Optional[int]:
    """Procedimento que sai da sigla (UC002), quando todas as amostras levam ao mesmo."""
    procedimentos = {(siglas.get(item["sigla_exame"]) or {}).get("procedimento_id") for item in itens}
    if len(procedimentos) == 1 and None not in procedimentos:
        return procedimentos.pop()
    return None


def _motivo_de_bloqueio(
    item: Dict[str, Any],
    solicitacao: Dict[str, Any],
    status_item: Dict[str, Dict[str, Any]],
) -> Optional[str]:
    """Retorna por que a amostra não pode ser recebida, ou None se ela puder."""
    configuracao = status_item.get(item["cod_status_item"])
    if configuracao is None:
        return f"Status {item['cod_status_item']} não configurado no sistema."
    if not configuracao["permite_recebimento"]:
        return f"Item {configuracao['descricao']} no AGHU não pode ser recebido."
    if not solicitacao["prontuario"] and solicitacao["origem"] != ORIGEM_PACIENTE_EXTERNO:
        return "Prontuário ausente no AGHU."
    return None


def _bloqueio_do_exame(
    itens: List[Dict[str, Any]],
    solicitacao: Dict[str, Any],
    status_item: Dict[str, Dict[str, Any]],
) -> Optional[str]:
    """Primeira amostra que impede o recebimento do exame inteiro, ou None se todas puderem."""
    for item in itens:
        motivo = _motivo_de_bloqueio(item, solicitacao, status_item)
        if motivo:
            return f"Amostra {item['numero_amostra']}: {motivo} Registre a não conformidade."
    return None


async def _resolver_solicitacao(
    codigo: str,
    solicitacao_provider: SolicitacaoProviderInterface,
    recebimento_provider: RecebimentoProviderInterface,
) -> Tuple[Dict[str, Any], Optional[int]]:
    """
    Interpreta o código lido (etiqueta do AGHU ou etiqueta interna) e busca a solicitação.

    Retorna a solicitação e o número da amostra lida. Responde 422 se o formato for inválido
    e 404 se a solicitação, o exame ou a amostra não existirem.
    """
    interna = interpretar_etiqueta_interna(codigo)
    if interna is not None:
        numero_interno, numero_amostra = interna
        exame = await recebimento_provider.obter_exame_por_numero_interno(numero_interno)
        if exame is None:
            raise _erro(status.HTTP_404_NOT_FOUND, f"Exame {numero_interno} não encontrado.")
        codigo_solicitacao = exame["codigo_solicitacao"]
    else:
        interpretado = interpretar_codigo_lido(codigo)
        if interpretado is None:
            raise _erro(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                f"Código lido inválido: {codigo.strip()}. Bipe a etiqueta da solicitação.",
            )
        codigo_solicitacao, numero_amostra = interpretado

    # Só `None` significa que a solicitação não existe. Falhas de leitura chegam como
    # HTTPException (503) levantada pelo provider e seguem direto para o cliente.
    solicitacao = await solicitacao_provider.obter_solicitacao_por_codigo(codigo_solicitacao)
    if solicitacao is None:
        raise _erro(status.HTTP_404_NOT_FOUND, f"Solicitação {codigo_solicitacao} não encontrada no AGHU.")
    if numero_amostra is not None and not any(
        item["numero_amostra"] == numero_amostra for item in solicitacao["itens"]
    ):
        raise _erro(
            status.HTTP_404_NOT_FOUND,
            f"Amostra {numero_amostra} não encontrada na solicitação {codigo_solicitacao}.",
        )
    return solicitacao, numero_amostra


async def _exigir_itens_das_bancadas(
    solicitacao: Dict[str, Any], recebimento_provider: RecebimentoProviderInterface
) -> List[Dict[str, Any]]:
    """Retorna os itens dos tipos configurados ou responde 422 se não houver nenhum."""
    itens = _itens_das_bancadas(solicitacao, await recebimento_provider.listar_bancadas())
    if not itens:
        raise _erro(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"A solicitação {solicitacao['codigo']} não tem exames da Anatomia Patológica "
            "(HP, CO, IHQ, CG ou CCV).",
        )
    return itens


def _situacao(
    tipos: Dict[str, List[Dict[str, Any]]],
    recebidos: Dict[str, Dict[str, Any]],
    pendencias: List[Dict[str, Any]],
    solicitacao: Dict[str, Any],
    status_item: Dict[str, Dict[str, Any]],
) -> str:
    """Resume em que ponto a solicitação está (seção 3.10 do modelo de dados)."""
    if recebidos and all(tipo in recebidos for tipo in tipos):
        return SITUACAO_RECEBIDA
    if recebidos:
        return SITUACAO_PARCIAL
    if pendencias:
        return SITUACAO_DEVOLVIDA
    if all(_bloqueio_do_exame(itens, solicitacao, status_item) for itens in tipos.values()):
        return SITUACAO_BLOQUEADA
    return SITUACAO_AGUARDANDO


def _situacao_na_lista(
    recebidos: Dict[str, Dict[str, Any]],
    pendencias: List[Dict[str, Any]],
) -> str:
    """
    Situação na lista padrão, que só traz solicitações com amostra ainda recebível: Recebida em
    parte (algum exame já recebido), Devolvida à origem (não conformidade pendente) ou Aguardando
    recebimento. Recebida e Sem exame recebível ficam só no detalhe (ver `_situacao`).
    """
    if recebidos:
        return SITUACAO_PARCIAL
    if pendencias:
        return SITUACAO_DEVOLVIDA
    return SITUACAO_AGUARDANDO


def _solicitacao_urgente(exames: List[Dict[str, Any]], tipos: Dict[str, Any]) -> bool:
    """Regra única de urgência: exame gravado como urgente ou exame de CO (RF021)."""
    return any(exame["urgente"] for exame in exames) or TIPO_CO in tipos


# ---------------------------------------------------------------------------
# Listas controladas
# ---------------------------------------------------------------------------


async def listar_motivos(provider: RecebimentoProviderInterface) -> List[Dict[str, Any]]:
    """Lista os motivos de não conformidade ativos."""
    return await provider.listar_motivos()


async def listar_procedimentos_hp(provider: RecebimentoProviderInterface) -> List[Dict[str, Any]]:
    """Lista os procedimentos de HP ativos."""
    return await provider.listar_procedimentos_hp()


# ---------------------------------------------------------------------------
# Lista inicial (UC001)
# ---------------------------------------------------------------------------


def _resumo_para_lista(
    solicitacao: Dict[str, Any],
    exames: List[Dict[str, Any]],
    pendencias: List[Dict[str, Any]],
    bancadas: Dict[str, Dict[str, str]],
    status_item: Dict[str, Dict[str, Any]],
    hoje: date,
    somente_recebiveis: bool = True,
) -> Dict[str, Any]:
    """
    Monta a linha de uma solicitação na lista inicial da Recepção. Na lista padrão
    (`somente_recebiveis`), a situação é uma das três da lista; na completa, a do detalhe.
    """
    tipos = _itens_por_tipo(_itens_das_bancadas(solicitacao, bancadas))
    recebidos = {exame["tipo"]: exame for exame in exames}
    recebiveis = sum(
        len(itens)
        for tipo, itens in tipos.items()
        if tipo not in recebidos and _bloqueio_do_exame(itens, solicitacao, status_item) is None
    )
    return {
        "codigo": solicitacao["codigo"],
        "data_solicitacao": solicitacao["data_solicitacao"],
        "paciente": {
            "nome": solicitacao["nome_paciente"],
            "prontuario": solicitacao["prontuario"],
            "idade": _calcular_idade(solicitacao["data_nascimento"], hoje),
        },
        "urgente": _solicitacao_urgente(exames, tipos),
        "origem": solicitacao["origem"],
        "especialidade": solicitacao["especialidade"],
        "unidade": solicitacao["unidade"],
        "bancadas": list(tipos),
        "total_amostras": sum(len(itens) for itens in tipos.values()),
        "amostras_recebiveis": recebiveis,
        "numeros_internos": [exame["numero_interno"] for exame in exames],
        "motivo_devolucao": pendencias[-1]["motivo"] if pendencias else None,
        "situacao": (
            _situacao_na_lista(recebidos, pendencias)
            if somente_recebiveis
            else _situacao(tipos, recebidos, pendencias, solicitacao, status_item)
        ),
    }


async def listar_solicitacoes(
    pagina: int,
    por_pagina: int,
    somente_recebiveis: bool,
    solicitacao_provider: SolicitacaoProviderInterface,
    recebimento_provider: RecebimentoProviderInterface,
    filtros: Optional[Dict[str, Optional[str]]] = None,
    ordenar_por: Optional[str] = None,
    direcao: str = "asc",
) -> Dict[str, Any]:
    """
    Monta uma página da lista inicial, com a situação de cada solicitação.

    Os filtros por coluna e a ordenação são aplicados no provider, antes da paginação, para
    valerem sobre todas as solicitações e não só sobre a página visível.

    Com `somente_recebiveis` (padrão da tela), só entram solicitações com pelo menos uma amostra
    recebível: status do AGHU que permite o recebimento e exame ainda não recebido no sistema.
    As já recebidas e as só com EX, LI ou CA saem da lista e são encontradas pela Consulta.
    """
    bancadas = await recebimento_provider.listar_bancadas()
    status_item = await recebimento_provider.listar_status_item()
    codigos_status = (
        [codigo for codigo, dados in status_item.items() if dados["permite_recebimento"]]
        if somente_recebiveis
        else None
    )
    # O filtro de tipo vira os códigos de laboratório daquele tipo (vazio se ele não existir).
    filtros_por_coluna = {
        coluna: valor.strip() for coluna, valor in (filtros or {}).items() if valor and valor.strip()
    }
    bancada_filtrada = filtros_por_coluna.pop("bancada", None)
    codigos_lab_filtro = (
        None
        if bancada_filtrada is None
        else [codigo for codigo, dados in bancadas.items() if dados["bancada"] == bancada_filtrada.upper()]
    )
    # Amostras dos exames já recebidos ("codigo:codigo_lab"), descontadas antes da paginação.
    itens_recebidos: List[str] = []
    if somente_recebiveis:
        laboratorio_do_tipo = {dados["bancada"]: codigo for codigo, dados in bancadas.items()}
        itens_recebidos = [
            f"{codigo}:{laboratorio_do_tipo[tipo]}"
            for codigo, tipo in await recebimento_provider.listar_tipos_recebidos()
            if tipo in laboratorio_do_tipo
        ]
    consulta = {
        "filtros": filtros_por_coluna,
        "itens_recebidos": itens_recebidos,
        "codigos_lab_filtro": codigos_lab_filtro,
        "ordenar_por": ordenar_por,
        "direcao": direcao,
    }
    # UC001: Congelação ainda não recebida no topo. Com uma ordenação escolhida, ela vale no lugar.
    codigos_lab_urgentes: List[str] = []
    ja_recebidas: List[str] = []
    if not ordenar_por:
        codigos_lab_urgentes = [codigo for codigo, dados in bancadas.items() if dados["bancada"] == TIPO_CO]
        ja_recebidas = await recebimento_provider.listar_codigos_com_exame_recebido(TIPO_CO)
    resultado = await solicitacao_provider.listar_solicitacoes(
        pagina,
        por_pagina,
        codigos_status,
        list(bancadas),
        codigos_lab_urgentes,
        ja_recebidas,
        consulta,
    )

    codigos = [solicitacao["codigo"] for solicitacao in resultado["solicitacoes"]]
    exames_por_codigo: Dict[str, List[Dict[str, Any]]] = {}
    for exame in await recebimento_provider.listar_exames_das_solicitacoes(codigos):
        exames_por_codigo.setdefault(exame["codigo_solicitacao"], []).append(exame)
    pendencias_por_codigo: Dict[str, List[Dict[str, Any]]] = {}
    for registro in await recebimento_provider.listar_nao_conformidades_pendentes_das_solicitacoes(codigos):
        pendencias_por_codigo.setdefault(registro["codigo_solicitacao"], []).append(registro)

    hoje = _hoje()
    return {
        "pagina": pagina,
        "por_pagina": por_pagina,
        "total": resultado["total"],
        "total_paginas": ceil(resultado["total"] / por_pagina),
        "solicitacoes": [
            _resumo_para_lista(
                solicitacao,
                exames_por_codigo.get(solicitacao["codigo"], []),
                pendencias_por_codigo.get(solicitacao["codigo"], []),
                bancadas,
                status_item,
                hoje,
                somente_recebiveis,
            )
            for solicitacao in resultado["solicitacoes"]
        ],
    }


# ---------------------------------------------------------------------------
# Conferência (UC002, UC003, UC006)
# ---------------------------------------------------------------------------


def _exame_recebido_para_resposta(exame: Dict[str, Any]) -> Dict[str, Any]:
    """Formata um exame recebido para as respostas da API."""
    resposta = {
        "id": exame["id"],
        "numero_interno": exame["numero_interno"],
        "tipo": exame["tipo"],
        "urgente": exame["urgente"],
        "etapa_atual": exame["etapa_atual"],
        "quantidade_pecas": exame["quantidade_pecas"],
        "referencia_hp": exame["referencia_hp"],
        "externo": exame.get("externo", False),
        "caminho_externo": exame.get("caminho_externo"),
        "etapa_inicial": exame.get("etapa_inicial"),
        "etapas_realizadas_fora": exame.get("etapas_realizadas_fora") or [],
        "referencia_externa": exame.get("referencia_externa"),
        "numero_cmce": exame.get("numero_cmce"),
        "recebido_por": exame["recebido_por"],
        "recebido_em": _formatar_momento(exame["recebido_em"]),
    }
    if "procedimento" in exame:
        resposta["procedimento"] = exame["procedimento"]
        resposta["numero_exame_origem"] = exame["numero_exame_origem"]
    if "amostras" in exame:
        resposta["amostras"] = [
            {
                **{chave: valor for chave, valor in amostra.items() if chave != "conferencia"},
                "conferencia": (
                    {
                        "conferido_por": amostra["conferencia"]["conferido_por"],
                        "conferido_em": _formatar_momento(amostra["conferencia"]["conferido_em"]),
                    }
                    if amostra.get("conferencia")
                    else None
                ),
            }
            for amostra in exame["amostras"]
        ]
    return resposta


def _nao_conformidade_para_resposta(registro: Dict[str, Any]) -> Dict[str, Any]:
    """Formata uma não conformidade para as respostas da API."""
    return {
        "id": registro["id"],
        "codigo_solicitacao": registro["codigo_solicitacao"],
        "identificacao_material": registro["identificacao_material"],
        "tipo_exame": registro["tipo_exame"],
        "momento": registro["momento"],
        "acao": registro["acao"],
        "motivo": registro["motivo"],
        "detalhamento": registro["detalhamento"],
        "numero_cmce": registro["numero_cmce"],
        "medico_solicitante": registro["medico_solicitante"],
        "situacao": registro["situacao"],
        "resolvida_por": registro["resolvida_por"],
        "resolvida_em": _formatar_momento(registro["resolvida_em"]),
        "registrado_por": registro["registrado_por"],
        "registrado_em": _formatar_momento(registro["registrado_em"]),
    }


def _exame_para_conferencia(
    tipo: str,
    itens: List[Dict[str, Any]],
    recebido: Optional[Dict[str, Any]],
    solicitacao: Dict[str, Any],
    status_item: Dict[str, Dict[str, Any]],
    siglas: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """Monta o bloco de um exame (tipo) na tela de conferência."""
    gravadas = {amostra["numero_amostra"]: amostra for amostra in (recebido or {}).get("amostras", [])}
    bloqueio = None if recebido else _bloqueio_do_exame(itens, solicitacao, status_item)
    siglas_do_exame = sorted({item["sigla_exame"] for item in itens})
    return {
        "tipo": tipo,
        "prefixo": _prefixo_do_exame(itens, siglas),
        "codigo_lab": itens[0]["codigo_lab"],
        "nome_exame": itens[0]["nome_exame"],
        "siglas": siglas_do_exame,
        "recebivel": recebido is None and bloqueio is None,
        "motivo_bloqueio": bloqueio,
        "recebido": _exame_recebido_para_resposta(recebido) if recebido else None,
        "procedimento_sugerido_id": _procedimento_sugerido(itens, siglas),
        "amostras": [
            {
                "numero_amostra": item["numero_amostra"],
                "sigla_exame": item["sigla_exame"],
                "nome_exame": item["nome_exame"],
                "descricao_material": item["descricao_material"],
                "exige_descricao": not item["descricao_material"],
                "material_informado": (gravadas.get(item["numero_amostra"]) or {}).get("descricao_informada"),
                "cod_status_item": item["cod_status_item"],
                "status_item_exame": item["status_item_exame"],
                "motivo_bloqueio": _motivo_de_bloqueio(item, solicitacao, status_item),
            }
            for item in itens
        ],
    }


async def obter_solicitacao(
    codigo: str,
    solicitacao_provider: SolicitacaoProviderInterface,
    recebimento_provider: RecebimentoProviderInterface,
) -> Dict[str, Any]:
    """Monta a tela de conferência: paciente, clínica, um bloco por exame e o histórico."""
    solicitacao, numero_amostra_lida = await _resolver_solicitacao(
        codigo, solicitacao_provider, recebimento_provider
    )
    tipos = _itens_por_tipo(await _exigir_itens_das_bancadas(solicitacao, recebimento_provider))
    status_item = await recebimento_provider.listar_status_item()
    siglas = await recebimento_provider.listar_siglas()
    historico = await recebimento_provider.listar_historico_da_solicitacao(solicitacao["codigo"])
    nao_conformidades = await recebimento_provider.listar_nao_conformidades_da_solicitacao(
        solicitacao["codigo"]
    )
    recebidos = {exame["tipo"]: exame for exame in historico}
    pendencias = [registro for registro in nao_conformidades if registro["situacao"] == SITUACAO_NC_AGUARDANDO]
    exames = [
        _exame_para_conferencia(tipo, itens, recebidos.get(tipo), solicitacao, status_item, siglas)
        for tipo, itens in tipos.items()
    ]
    # Prévia do nº interno na barra de ações; o estornado mantém o seu (UC004).
    previstos = await recebimento_provider.prever_numeros_internos(
        solicitacao["codigo"],
        {exame["tipo"]: exame["prefixo"] for exame in exames if exame["recebivel"]},
        _ano_do_hospital(_agora()),
    )
    for exame in exames:
        exame["numero_interno_previsto"] = previstos.get(exame["tipo"])

    return {
        "codigo": solicitacao["codigo"],
        "situacao": _situacao(tipos, recebidos, pendencias, solicitacao, status_item),
        "urgente": _solicitacao_urgente(historico, tipos),
        "numero_amostra_lida": numero_amostra_lida,
        "data_solicitacao": solicitacao["data_solicitacao"],
        "paciente": _paciente(solicitacao),
        "origem": solicitacao["origem"],
        "especialidade": solicitacao["especialidade"],
        "convenio": solicitacao["convenio"],
        "unidade": solicitacao["unidade"],
        "informacoes_clinica": solicitacao["informacoes_clinica"],
        "exames": exames,
        "nao_conformidades": [_nao_conformidade_para_resposta(registro) for registro in nao_conformidades],
    }


# ---------------------------------------------------------------------------
# Recebimento (UC005, UC006)
# ---------------------------------------------------------------------------


def _tipo_de_origem(
    tipo: str, tipos_no_pedido: List[str], recebidos: Dict[str, Dict[str, Any]]
) -> Optional[str]:
    """Tipo do exame de origem a vincular: recebido junto ou já recebido na solicitação."""
    for candidato in TIPOS_DE_ORIGEM.get(tipo, ()):
        if candidato in tipos_no_pedido or candidato in recebidos:
            return candidato
    return None


def _validar_descricoes(
    tipo: str, itens: List[Dict[str, Any]], descricoes: List[Dict[str, Any]]
) -> Dict[int, str]:
    """Exige o material do frasco nas amostras sem descrição no AGHU e retorna as informadas."""
    numeros = {item["numero_amostra"] for item in itens}
    informadas: Dict[int, str] = {}
    for descricao in descricoes:
        numero = descricao["numero_amostra"]
        if numero not in numeros:
            raise _erro(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                f"A amostra {numero} não pertence ao exame {tipo} desta solicitação.",
            )
        texto = (descricao.get("descricao") or "").strip()
        if texto:
            informadas[numero] = texto
    for item in itens:
        if not item["descricao_material"] and item["numero_amostra"] not in informadas:
            raise _erro(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                f"Exame {tipo}: a amostra {item['numero_amostra']} está sem descrição no AGHU. "
                "Informe o material do frasco.",
            )
    return informadas


async def _validar_dados_hp(
    pedido: Dict[str, Any], recebimento_provider: RecebimentoProviderInterface
) -> None:
    """Exige quantidade de peças e procedimento válidos no HP; respostas 422 não consomem número."""
    if pedido.get("quantidade_pecas") is None or pedido.get("procedimento_id") is None:
        raise _erro(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Informe a quantidade de peças e o procedimento do HP.",
        )
    if await recebimento_provider.obter_procedimento_hp(pedido["procedimento_id"]) is None:
        raise _erro(status.HTTP_422_UNPROCESSABLE_ENTITY, "Selecione um procedimento de HP válido.")


def _validar_referencia_hp(referencia_hp: Optional[str]) -> Optional[str]:
    """Confere o formato da referência a um HP anterior ao sistema, que é opcional."""
    limpa = (referencia_hp or "").strip()
    if not limpa:
        return None
    if not PADRAO_REFERENCIA_HP.match(limpa):
        raise _erro(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Informe a referência do HP no formato HP-AAAA/N.",
        )
    return limpa


def _dados_da_amostra(
    item: Dict[str, Any], informada: Optional[str], checklist: Optional[Dict[str, bool]]
) -> Dict[str, Any]:
    """Monta a amostra com os dados relidos do AGHU; do cliente vêm só checklist e material."""
    return {
        "numero_amostra": item["numero_amostra"],
        "bancada": item["bancada"],
        "sigla_exame": item["sigla_exame"],
        "nome_exame": item["nome_exame"],
        "descricao_material": item["descricao_material"],
        "descricao_informada": informada if not item["descricao_material"] else None,
        "cod_status_item": item["cod_status_item"],
        "conferencia": dict(checklist) if checklist else None,
    }


def _dados_do_externo(tipo: str, pedido: Dict[str, Any], origem: str) -> Dict[str, Any]:
    """
    Valida e monta os dados do exame externo (RF006, RF022).

    Os campos só valem para a origem Paciente Externo; sem escolha, o externo segue pelo frasco.
    A revisão é só do HP e começa na Microscopia; a IHQ externa é só da IHQ e começa no laboratório de IHQ.
    """
    informados = [campo for campo in CAMPOS_DO_EXTERNO if pedido.get(campo)]
    if origem != ORIGEM_PACIENTE_EXTERNO:
        if informados:
            raise _erro(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                f"Exame {tipo}: como o material chegou, etapas feitas fora, referência de origem e nº CMCE "
                f"só valem para a origem {ORIGEM_PACIENTE_EXTERNO}.",
            )
        return {}

    caminho = pedido.get("caminho_externo") or CAMINHO_FRASCO
    tipo_aceito, etapa_inicial = CAMINHOS_EXTERNOS[caminho]
    if tipo_aceito is not None and tipo != tipo_aceito:
        nome = "Bloco ou lâmina para revisão" if caminho == CAMINHO_REVISAO else "Bloco ou lâmina para IHQ"
        raise _erro(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Exame {tipo}: \"{nome}\" só vale para exame {tipo_aceito}.",
        )
    etapas_fora = [etapa for etapa in ETAPAS_FEITAS_FORA if etapa in (pedido.get("etapas_realizadas_fora") or [])]
    return {
        "externo": True,
        "caminho_externo": caminho,
        "etapa_inicial": etapa_inicial,
        "etapas_realizadas_fora": etapas_fora,
        "referencia_externa": (pedido.get("referencia_externa") or "").strip() or None,
        "numero_cmce": (pedido.get("numero_cmce") or "").strip() or None,
    }


async def receber_exames(
    codigo: str,
    pedidos: List[Dict[str, Any]],
    usuario: str,
    ip_origem: Optional[str],
    solicitacao_provider: SolicitacaoProviderInterface,
    recebimento_provider: RecebimentoProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    """
    Recebe os exames escolhidos da solicitação, cada um inteiro, em uma única transação.

    Valida tudo antes de gravar: nenhuma resposta de erro consome nº interno.
    """
    solicitacao, _ = await _resolver_solicitacao(codigo, solicitacao_provider, recebimento_provider)
    tipos = _itens_por_tipo(await _exigir_itens_das_bancadas(solicitacao, recebimento_provider))
    status_item = await recebimento_provider.listar_status_item()
    siglas = await recebimento_provider.listar_siglas()

    tipos_no_pedido = [pedido["tipo"] for pedido in pedidos]
    if len(tipos_no_pedido) != len(set(tipos_no_pedido)):
        raise _erro(status.HTTP_422_UNPROCESSABLE_ENTITY, "O mesmo exame foi enviado mais de uma vez.")
    for tipo in tipos_no_pedido:
        if tipo not in tipos:
            raise _erro(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                f"A solicitação {solicitacao['codigo']} não tem exame {tipo}.",
            )

    existentes = await recebimento_provider.listar_exames_da_solicitacao(solicitacao["codigo"])
    recebidos = {exame["tipo"]: exame for exame in existentes}
    ja_recebidos = [recebidos[tipo]["numero_interno"] for tipo in tipos_no_pedido if tipo in recebidos]
    if ja_recebidos:
        raise _erro(status.HTTP_409_CONFLICT, f"Solicitação já recebida: {', '.join(ja_recebidos)}.")

    momento = _agora()
    ano = _ano_do_hospital(momento)
    dados_exames: List[Dict[str, Any]] = []
    # O exame de origem é gravado antes do que aponta para ele.
    for pedido in sorted(pedidos, key=lambda pedido: _ordem_do_tipo(pedido["tipo"])):
        tipo = pedido["tipo"]
        itens = tipos[tipo]
        bloqueio = _bloqueio_do_exame(itens, solicitacao, status_item)
        if bloqueio:
            raise _erro(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Exame {tipo}: {bloqueio}")

        dados_externo = _dados_do_externo(tipo, pedido, solicitacao["origem"])
        # A IHQ externa chega com bloco e lâmina de outra instituição: não se vincula a HP do serviço.
        tipo_origem = (
            None
            if dados_externo.get("caminho_externo") == CAMINHO_IHQ_EXTERNA
            else _tipo_de_origem(tipo, tipos_no_pedido, recebidos)
        )
        # A IHQ recebida junto com o exame de origem não tem frasco próprio (UC006).
        sem_frasco_proprio = tipo == TIPO_IHQ and tipo_origem in tipos_no_pedido
        checklist = pedido.get("checklist")
        checklist_completo = bool(checklist) and all(checklist[campo] for campo in ITENS_CHECKLIST)
        if not checklist_completo and not sem_frasco_proprio:
            raise _erro(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                f"Conclua o checklist do exame {tipo} antes de receber.",
            )
        informadas = _validar_descricoes(tipo, itens, pedido.get("descricoes") or [])

        dados = {
            "tipo": tipo,
            "prefixo": _prefixo_do_exame(itens, siglas),
            "ano": ano,
            "codigo_solicitacao": solicitacao["codigo"],
            "prontuario": solicitacao["prontuario"],
            "origem": solicitacao["origem"],
            "especialidade": solicitacao["especialidade"],
            "unidade": solicitacao["unidade"],
            "urgente": True if tipo == TIPO_CO else bool(pedido.get("urgente")),
            "vincular_ao_tipo": tipo_origem,
            "amostras": [
                _dados_da_amostra(
                    item, informadas.get(item["numero_amostra"]), checklist if checklist_completo else None
                )
                for item in itens
            ],
            **dados_externo,
            # O CO entra direto na fila da Congelação, sem Macroscopia nem Processamento (RF024).
            "etapa_atual": ETAPA_CONGELACAO if tipo == TIPO_CO else dados_externo.get("etapa_inicial"),
            "criar_congelacao": tipo == TIPO_CO,
        }
        if tipo == TIPO_HP:
            await _validar_dados_hp(pedido, recebimento_provider)
            dados["quantidade_pecas"] = pedido["quantidade_pecas"]
            dados["procedimento_id"] = pedido["procedimento_id"]
        if tipo == TIPO_IHQ and tipo_origem is None:
            dados["referencia_hp"] = _validar_referencia_hp(pedido.get("referencia_hp"))
        dados_exames.append(dados)

    gravados = await recebimento_provider.registrar_recebimento(dados_exames, usuario, momento)

    # A auditoria faz commit próprio, por isso só roda depois da transação de negócio.
    for exame, pedido in zip(gravados, sorted(pedidos, key=lambda pedido: _ordem_do_tipo(pedido["tipo"]))):
        await registrar_auditoria(
            db=db,
            usuario=usuario,
            categoria=CATEGORIA_AUDITORIA,
            acao="RECEBER_EXAME",
            recurso=f"exame:{exame['id']}",
            dados_anteriores={
                "situacao": (
                    "ESTORNADO"
                    if exame.get("recebido_de_novo")
                    else "DEVOLVIDA" if exame["nao_conformidades_resolvidas"] else "AGUARDANDO"
                ),
                "nao_conformidades_pendentes": exame["nao_conformidades_resolvidas"],
            },
            dados_novos={
                "numero_interno": exame["numero_interno"],
                "tipo": exame["tipo"],
                "codigo_solicitacao": exame["codigo_solicitacao"],
                "urgente": exame["urgente"],
                "quantidade_pecas": exame["quantidade_pecas"],
                "procedimento_id": exame["procedimento_id"],
                "exame_origem_id": exame["exame_origem_id"],
                "referencia_hp": exame["referencia_hp"],
                "etapa_atual": exame["etapa_atual"],
                "externo": exame["externo"],
                "caminho_externo": exame["caminho_externo"],
                "etapa_inicial": exame["etapa_inicial"],
                "etapas_realizadas_fora": exame["etapas_realizadas_fora"],
                "referencia_externa": exame["referencia_externa"],
                "numero_cmce": exame["numero_cmce"],
                "checklist": pedido.get("checklist"),
                "amostras": [amostra["numero_amostra"] for amostra in exame["amostras"]],
            },
            ip_origem=ip_origem,
        )

    return {
        "codigo": solicitacao["codigo"],
        "exames": [_exame_recebido_para_resposta(exame) for exame in gravados],
    }


# ---------------------------------------------------------------------------
# Não conformidade (UC004)
# ---------------------------------------------------------------------------


async def _validar_motivo(
    motivo_id: int, detalhamento: Optional[str], recebimento_provider: RecebimentoProviderInterface
) -> Tuple[Dict[str, Any], Optional[str]]:
    """Confere o motivo e exige o detalhamento só quando o motivo pede ("Outra")."""
    motivo = await recebimento_provider.obter_motivo(motivo_id)
    if motivo is None:
        raise _erro(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Selecione um motivo de não conformidade válido.",
        )
    detalhamento_limpo = (detalhamento or "").strip() or None
    if motivo["exige_detalhamento"] and not detalhamento_limpo:
        raise _erro(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Descreva a não conformidade: o motivo \"{motivo['descricao']}\" exige detalhamento.",
        )
    return motivo, detalhamento_limpo


async def _auditar_nao_conformidades(
    gravadas: List[Dict[str, Any]],
    motivo: Dict[str, Any],
    usuario: str,
    ip_origem: Optional[str],
    db: AsyncSession,
) -> None:
    """Registra a auditoria de cada não conformidade gravada."""
    for registro in gravadas:
        await registrar_auditoria(
            db=db,
            usuario=usuario,
            categoria=CATEGORIA_AUDITORIA,
            acao="REGISTRAR_NAO_CONFORMIDADE",
            recurso=f"nao_conformidade:{registro['id']}",
            dados_anteriores=None,
            dados_novos={
                "codigo_solicitacao": registro["codigo_solicitacao"],
                "identificacao_material": registro["identificacao_material"],
                "tipo_exame": registro["tipo_exame"],
                "momento": registro["momento"],
                "acao": registro["acao"],
                "motivo": motivo["descricao"],
                "detalhamento": registro["detalhamento"],
                "numero_cmce": registro["numero_cmce"],
                "medico_solicitante": registro["medico_solicitante"],
                "situacao": registro["situacao"],
            },
            ip_origem=ip_origem,
        )


def _registro_nc(motivo_id: int, detalhamento: Optional[str], numero_cmce: Optional[str],
                 medico_solicitante: Optional[str], **campos: Any) -> Dict[str, Any]:
    """Monta uma não conformidade antes do recebimento, com devolução à origem."""
    return {
        "codigo_solicitacao": None,
        "identificacao_material": None,
        "tipo_exame": None,
        "exame_id": None,
        "momento": MOMENTO_ANTES_RECEBIMENTO,
        "acao": ACAO_DEVOLUCAO,
        "motivo_id": motivo_id,
        "detalhamento": detalhamento,
        "numero_cmce": (numero_cmce or "").strip() or None,
        "medico_solicitante": (medico_solicitante or "").strip() or None,
        "situacao": SITUACAO_NC_AGUARDANDO,
        **campos,
    }


async def registrar_nao_conformidade(
    codigo: str,
    motivo_id: int,
    detalhamento: Optional[str],
    numero_cmce: Optional[str],
    medico_solicitante: Optional[str],
    usuario: str,
    ip_origem: Optional[str],
    solicitacao_provider: SolicitacaoProviderInterface,
    recebimento_provider: RecebimentoProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    """
    Devolve à origem os exames ainda não recebidos da solicitação, sem consumir nº interno.

    Vale para qualquer status do AGHU, para que um frasco que chegou indevidamente
    (ex.: item cancelado) possa ser devolvido com registro. Nada é registrado no AGHU.
    """
    solicitacao, _ = await _resolver_solicitacao(codigo, solicitacao_provider, recebimento_provider)
    tipos = _itens_por_tipo(await _exigir_itens_das_bancadas(solicitacao, recebimento_provider))
    motivo, detalhamento_limpo = await _validar_motivo(motivo_id, detalhamento, recebimento_provider)

    existentes = await recebimento_provider.listar_exames_da_solicitacao(solicitacao["codigo"])
    recebidos = {exame["tipo"]: exame["numero_interno"] for exame in existentes}
    pendentes = [tipo for tipo in tipos if tipo not in recebidos]
    if not pendentes:
        raise _erro(
            status.HTTP_409_CONFLICT,
            f"Solicitação já recebida: {', '.join(recebidos.values())}. "
            "Depois do recebimento, use o estorno ou o cancelamento.",
        )

    registros = [
        _registro_nc(
            motivo_id,
            detalhamento_limpo,
            numero_cmce,
            medico_solicitante,
            codigo_solicitacao=solicitacao["codigo"],
            tipo_exame=tipo,
        )
        for tipo in pendentes
    ]
    gravadas = await recebimento_provider.registrar_nao_conformidades(registros, usuario, _agora())
    await _auditar_nao_conformidades(gravadas, motivo, usuario, ip_origem, db)
    return {
        "id": gravadas[0]["id"],
        "codigo": solicitacao["codigo"],
        "motivo": motivo["descricao"],
        "detalhamento": detalhamento_limpo,
        "tipos": pendentes,
        "ids": [registro["id"] for registro in gravadas],
    }


async def registrar_nao_conformidade_sem_solicitacao(
    identificacao_material: str,
    tipo_exame: Optional[str],
    motivo_id: int,
    detalhamento: Optional[str],
    numero_cmce: Optional[str],
    medico_solicitante: Optional[str],
    usuario: str,
    ip_origem: Optional[str],
    recebimento_provider: RecebimentoProviderInterface,
    db: AsyncSession,
) -> Dict[str, Any]:
    """Registra a ocorrência de material sem solicitação ou sem etiqueta do AGHU (UC004)."""
    identificacao = identificacao_material.strip()
    if not identificacao:
        raise _erro(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Informe a identificação do material como ele chegou (paciente, origem e material).",
        )
    tipos_validos = {dados["bancada"] for dados in (await recebimento_provider.listar_bancadas()).values()}
    if tipo_exame is not None and tipo_exame not in tipos_validos:
        raise _erro(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Tipo de exame inválido: {tipo_exame}.")
    motivo, detalhamento_limpo = await _validar_motivo(motivo_id, detalhamento, recebimento_provider)

    registro = _registro_nc(
        motivo_id,
        detalhamento_limpo,
        numero_cmce,
        medico_solicitante,
        identificacao_material=identificacao,
        tipo_exame=tipo_exame,
    )
    gravadas = await recebimento_provider.registrar_nao_conformidades([registro], usuario, _agora())
    await _auditar_nao_conformidades(gravadas, motivo, usuario, ip_origem, db)
    return {
        "id": gravadas[0]["id"],
        "codigo": None,
        "motivo": motivo["descricao"],
        "detalhamento": detalhamento_limpo,
        "tipos": [tipo_exame] if tipo_exame else [],
        "ids": [gravadas[0]["id"]],
    }


# ---------------------------------------------------------------------------
# Impressões: etiquetas, ficha de trabalho e termo (UC004, UC007, UC008)
# ---------------------------------------------------------------------------


async def _solicitacao_ou_none(
    codigo: Optional[str], solicitacao_provider: SolicitacaoProviderInterface
) -> Optional[Dict[str, Any]]:
    """Relê a solicitação no AGHU para a impressão; None se não houver código."""
    if not codigo:
        return None
    return await solicitacao_provider.obter_solicitacao_por_codigo(codigo)


async def _exigir_exame(exame_id: int, recebimento_provider: RecebimentoProviderInterface) -> Dict[str, Any]:
    """Retorna o exame ou responde 404."""
    exame = await recebimento_provider.obter_exame(exame_id)
    if exame is None:
        raise _erro(status.HTTP_404_NOT_FOUND, "Exame não encontrado.")
    return exame


async def obter_exame_para_impressao(
    exame_id: int,
    solicitacao_provider: SolicitacaoProviderInterface,
    recebimento_provider: RecebimentoProviderInterface,
) -> Dict[str, Any]:
    """
    Dados da etiqueta e da ficha de trabalho. O nome do paciente é lido do AGHU na hora da
    impressão e não é gravado (seção 1 do modelo de dados).
    """
    exame = await _exigir_exame(exame_id, recebimento_provider)
    solicitacao = await _solicitacao_ou_none(exame["codigo_solicitacao"], solicitacao_provider)
    fichas = await recebimento_provider.contar_impressoes(IMPRESSAO_FICHA, exame_id=exame_id)
    etiquetas = await recebimento_provider.contar_impressoes(IMPRESSAO_ETIQUETA, exame_id=exame_id)
    return {
        **_exame_recebido_para_resposta(exame),
        "codigo_solicitacao": exame["codigo_solicitacao"],
        "origem": exame["origem"],
        "especialidade": exame["especialidade"],
        "unidade": exame["unidade"],
        "paciente": _paciente(solicitacao) if solicitacao else {"nome": None, "prontuario": exame["prontuario"], "data_nascimento": None, "idade": None},
        "informacoes_clinica": solicitacao["informacoes_clinica"] if solicitacao else None,
        "ficha_impressa": fichas > 0,
        "etiquetas_impressas": etiquetas,
    }


async def registrar_impressao_do_exame(
    exame_id: int,
    tipo: str,
    numero_amostra: Optional[int],
    usuario: str,
    recebimento_provider: RecebimentoProviderInterface,
) -> Dict[str, Any]:
    """
    Registra a impressão das etiquetas (todas ou a de uma amostra) ou da ficha de trabalho.

    A ficha é impressa uma única vez (fluxo TO-BE, RF007); uma segunda tentativa responde 409.
    """
    exame = await _exigir_exame(exame_id, recebimento_provider)
    amostra_id = None
    if tipo == IMPRESSAO_FICHA:
        if numero_amostra is not None:
            raise _erro(status.HTTP_422_UNPROCESSABLE_ENTITY, "A ficha de trabalho é do exame inteiro.")
        if await recebimento_provider.contar_impressoes(IMPRESSAO_FICHA, exame_id=exame_id):
            raise _erro(
                status.HTTP_409_CONFLICT,
                f"A ficha de trabalho do exame {exame['numero_interno']} já foi impressa.",
            )
        reimpressao = False
    else:
        if numero_amostra is not None:
            amostra = next(
                (amostra for amostra in exame["amostras"] if amostra["numero_amostra"] == numero_amostra),
                None,
            )
            if amostra is None:
                raise _erro(
                    status.HTTP_404_NOT_FOUND,
                    f"Amostra {numero_amostra} não encontrada no exame {exame['numero_interno']}.",
                )
            amostra_id = amostra["id"]
        anteriores = await recebimento_provider.contar_impressoes(IMPRESSAO_ETIQUETA, exame_id=exame_id)
        reimpressao = anteriores > 0

    registro = await recebimento_provider.registrar_impressao(
        {
            "tipo": tipo,
            "exame_id": exame_id,
            "amostra_id": amostra_id,
            "nao_conformidade_id": None,
            "reimpressao": reimpressao,
        },
        usuario,
        _agora(),
    )
    return {
        "id": registro["id"],
        "tipo": tipo,
        "reimpressao": reimpressao,
        "registrado_em": _formatar_momento(registro["registrado_em"]),
    }


async def obter_termo_nao_conformidade(
    nao_conformidade_id: int,
    solicitacao_provider: SolicitacaoProviderInterface,
    recebimento_provider: RecebimentoProviderInterface,
) -> Dict[str, Any]:
    """
    Dados do termo de não conformidade. A devolução da solicitação gera um registro por exame;
    o termo reúne os registrados juntos.
    """
    registro = await recebimento_provider.obter_nao_conformidade(nao_conformidade_id)
    if registro is None:
        raise _erro(status.HTTP_404_NOT_FOUND, "Não conformidade não encontrada.")
    tipos = [registro["tipo_exame"]] if registro["tipo_exame"] else []
    solicitacao = None
    if registro["codigo_solicitacao"]:
        irmas = await recebimento_provider.listar_nao_conformidades_da_solicitacao(registro["codigo_solicitacao"])
        tipos = [
            irma["tipo_exame"]
            for irma in irmas
            if irma["registrado_em"] == registro["registrado_em"] and irma["tipo_exame"]
        ]
        solicitacao = await _solicitacao_ou_none(registro["codigo_solicitacao"], solicitacao_provider)
    termos = await recebimento_provider.contar_impressoes(
        IMPRESSAO_TERMO_NC, nao_conformidade_id=nao_conformidade_id
    )
    return {
        **_nao_conformidade_para_resposta(registro),
        "tipos": tipos,
        "paciente": _paciente(solicitacao) if solicitacao else None,
        "origem": solicitacao["origem"] if solicitacao else None,
        "especialidade": solicitacao["especialidade"] if solicitacao else None,
        "unidade": solicitacao["unidade"] if solicitacao else None,
        "termos_impressos": termos,
    }


async def registrar_impressao_do_termo(
    nao_conformidade_id: int,
    usuario: str,
    recebimento_provider: RecebimentoProviderInterface,
) -> Dict[str, Any]:
    """Registra a impressão do termo de não conformidade (pode ser reimpresso)."""
    if await recebimento_provider.obter_nao_conformidade(nao_conformidade_id) is None:
        raise _erro(status.HTTP_404_NOT_FOUND, "Não conformidade não encontrada.")
    anteriores = await recebimento_provider.contar_impressoes(
        IMPRESSAO_TERMO_NC, nao_conformidade_id=nao_conformidade_id
    )
    registro = await recebimento_provider.registrar_impressao(
        {
            "tipo": IMPRESSAO_TERMO_NC,
            "exame_id": None,
            "amostra_id": None,
            "nao_conformidade_id": nao_conformidade_id,
            "reimpressao": anteriores > 0,
        },
        usuario,
        _agora(),
    )
    return {
        "id": registro["id"],
        "tipo": IMPRESSAO_TERMO_NC,
        "reimpressao": anteriores > 0,
        "registrado_em": _formatar_momento(registro["registrado_em"]),
    }
