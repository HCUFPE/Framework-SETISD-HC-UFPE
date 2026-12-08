"""Schemas HTTP da bancada de Macroscopia (aliases camelCase como na Recepção)."""

from typing import Literal

from pydantic import Field

from .reception import PayloadRecepcao


class RegistrarChegadaInput(PayloadRecepcao):
    """Código lido na bancada: número interno, item material ou etiqueta AGHU."""

    codigo: str = Field(min_length=1, max_length=80)


class DescricaoAmostraInput(PayloadRecepcao):
    """Descrição de uma amostra, pelo `codigo` do item da amostra; número e descrição do AGHU vêm do caso."""

    codigo_amostra: str = Field(min_length=1, max_length=80)
    texto: str = Field(default="", max_length=20000)
    # Só para amostra sem cassete: a conclusão exige cassete ou justificativa (M5).
    justificativa_sem_cassete: Literal["MATERIAL_EM_FIXADOR", "MATERIAL_INSUFICIENTE"] | None = None
    # Referência à máscara aplicada (M8); o texto é copiado, sem vínculo vivo.
    mascara_texto_id: int | None = Field(default=None, ge=1)


class RegistroMacroscopiaInput(PayloadRecepcao):
    """Rascunho do registro; `versao = 0` indica que ainda não existe registro para a ocorrência."""

    numero_interno: str = Field(min_length=1, max_length=40)
    versao: int = Field(ge=0)
    tipo_material: str | None = Field(default=None, max_length=120)
    descricoes_amostras: list[DescricaoAmostraInput] = Field(default_factory=list)
    sobra_em_fixador: bool | None = None
    peso_gramas: float | None = Field(default=None, ge=0)
    medidas: str | None = Field(default=None, max_length=500)
    rota_processamento: Literal["HISTOTECNICO", "MANUAL"] | None = None


class ConcluirMacroscopiaInput(RegistroMacroscopiaInput):
    """Conclusão: grava o formulário e o texto do laudo confirmado (ajustável pelo responsável)."""

    texto_laudo: str | None = Field(default=None, max_length=50000)


class CasseteCampos(PayloadRecepcao):
    """Campos editáveis do cassete; fragmentos de 1 a 10 ou “Vários” (mais de 10), nunca os dois."""

    rotulo: str | None = Field(default=None, max_length=6)
    quantidade_fragmentos: int | None = Field(default=None, ge=1, le=10)
    fragmentos_varios: bool = False
    descricao: str | None = Field(default=None, max_length=2000)
    coloracoes_especiais: list[str] = Field(default_factory=list, max_length=20)


class NovoCasseteInput(CasseteCampos):
    """Novo cassete sob a amostra; sem rótulo, o sistema sugere a próxima letra do caso."""

    numero_interno: str = Field(min_length=1, max_length=40)
    codigo_amostra: str = Field(min_length=1, max_length=80)


class AlterarCasseteInput(CasseteCampos):
    """Alteração de um cassete existente (rótulo obrigatório, para subdividir ou corrigir)."""

    numero_interno: str = Field(min_length=1, max_length=40)
    codigo: str = Field(min_length=1, max_length=80)
    rotulo: str = Field(min_length=1, max_length=6)


class ClivagemPorAmostraInput(PayloadRecepcao):
    """Atalho “um cassete por amostra” (biópsias: cada frasco costuma gerar um bloco)."""

    numero_interno: str = Field(min_length=1, max_length=40)


class NaoConformidadeMacroscopiaInput(PayloadRecepcao):
    """Não conformidade na bancada; a resposta sobre o AGHU decide o desfecho (18/11)."""

    numero_interno: str = Field(min_length=1, max_length=40)
    tipo: str = Field(min_length=1, max_length=60)
    descricao: str | None = Field(default=None, max_length=2000)
    observacao: str | None = Field(default=None, max_length=2000)
    # Sim: o exame é cancelado (nova solicitação). Não: devolução à Recepção (mesma solicitação).
    macro_salva_no_aghu: bool


class RevisaoPecaInput(PayloadRecepcao):
    """Retorno da Microscopia para revisão da peça na Macroscopia."""

    numero_interno: str = Field(min_length=1, max_length=40)
    motivo: str = Field(min_length=1, max_length=2000)


class CorrecaoLaudoInput(PayloadRecepcao):
    """Correção do laudo macroscópico: nova versão com motivo, a partir da versão vigente lida."""

    numero_interno: str = Field(min_length=1, max_length=40)
    texto: str = Field(max_length=50000)
    motivo: str = Field(max_length=2000)
    versao_vigente: int = Field(ge=1)

