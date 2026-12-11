"""Schemas HTTP do parecer preliminar e da revisão (aliases camelCase como na Recepção)."""

from pydantic import Field

from .reception import PayloadRecepcao


class CasoParecerInput(PayloadRecepcao):
    """Caso da ação; o número interno tem barra e vai no corpo."""

    numero_interno: str = Field(min_length=1, max_length=40)


class ParecerRascunhoInput(CasoParecerInput):
    """Rascunho do parecer: pode ser vazio ou incompleto (D-001)."""

    texto: str = Field(default="", max_length=20000)


class ParecerEnvioInput(CasoParecerInput):
    """Envio à revisão; `texto`, se informado, é gravado antes do envio."""

    texto: str | None = Field(default=None, max_length=20000)


class DevolucaoParecerInput(CasoParecerInput):
    """Devolução ao residente; o motivo em branco é recusado no controller (422)."""

    motivo: str = Field(default="", max_length=4000)
