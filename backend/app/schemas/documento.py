"""Modelos Pydantic v2 para respuestas, vista previa, auditoría, dashboard y errores."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class ErrorResponse(BaseModel):
    codigo: str
    detalle: str
    etapa: str | None = None


class TipoPlantillaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clave: str
    nombre: str
    archivo_docx: str
    prompt_seccion1_rol: str
    prompt_seccion2_rol: str


class DocumentoResumen(BaseModel):
    codigo: str
    tipo_clave: str
    tipo_nombre: str
    archivo_docx: str
    titulo_asunto: str
    solicitante: str
    contraparte_destinatario: str
    abogado_responsable: str
    colegiatura: str
    lugar_fecha: str
    tiene_txt: bool
    total_generaciones: int = 0
    ultimo_estado: str | None = None
    ultima_fecha: datetime | None = None


class DocumentoPreview(BaseModel):
    codigo: str
    tipo_plantilla: TipoPlantillaOut
    titulo_asunto: str
    solicitante: str
    contraparte_destinatario: str
    abogado_responsable: str
    colegiatura: str
    lugar_fecha: str
    datos_especificos: dict[str, Any]
    archivo_txt: str
    contenido_txt: str
    caracteres_txt: int
    palabras_txt: int


class HistorialItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    documento_codigo: str
    tipo_clave: str | None = None
    tipo_nombre: str | None = None
    modo_ia: bool
    tiempo_segundos: float
    estado: str
    mensaje_error: str | None = None
    archivo_salida: str | None = None
    created_at: datetime


class TipoDistribucionItem(BaseModel):
    clave: str
    nombre: str
    total_documentos: int
    total_generaciones: int


class DashboardStats(BaseModel):
    total_documentos: int
    total_plantillas: int
    total_generaciones: int
    generaciones_exitosas: int
    generaciones_error: int
    generaciones_con_ia: int
    tasa_exito_pct: float
    tiempo_promedio_seg: float
    distribucion_tipos: list[TipoDistribucionItem]
    ultimas_generaciones: list[HistorialItem]


class HealthResponse(BaseModel):
    status: str
    database_ok: bool
    database_detail: str
    use_ai: bool
    model_name: str
    model_loaded: bool
    device: str
    plantillas_ok: bool
    plantillas_disponibles: int
    textos_disponibles: int


class GenerarStreamResult(BaseModel):
    codigo: str
    tipo_clave: str
    tipo_nombre: str
    archivo_salida: str
    download_url: str
    modo_ia: bool
    modelo: str
    tiempo_segundos: float
    texto1: str
    texto2: str
    etiqueta_seccion1: str = Field(default="Sección 1")
    etiqueta_seccion2: str = Field(default="Sección 2")


class CampoPlantillaSchema(BaseModel):
    key: str
    label: str
    placeholder: str = ""


class GrupoCamposSchema(BaseModel):
    grupo: str
    titulo: str
    campos: list[CampoPlantillaSchema]


class PlantillaDinamicaOut(BaseModel):
    clave: str
    nombre: str
    prefijo: str
    archivo_docx: str
    archivo_excel_ejemplo: str
    etiqueta_seccion1: str
    etiqueta_seccion2: str
    placeholder_seccion1: str
    placeholder_seccion2: str
    grupos: list[GrupoCamposSchema]


class GenerarDirectoRequest(BaseModel):
    tipo_clave: str
    codigo: str | None = None
    lugar_fecha: str
    datos_especificos: dict[str, Any]
    texto1: str = ""
    texto2: str = ""
    usar_ia: bool = False
    guardar_en_bd: bool = True


class LoteDocumentoItem(BaseModel):
    fila: int
    codigo: str
    solicitante: str
    titulo_asunto: str
    archivo_salida: str
    download_url: str


class LoteExcelResponse(BaseModel):
    tipo_clave: str
    tipo_nombre: str
    total_filas: int
    generados_exitosos: int
    modo_ia: bool
    tiempo_total_segundos: float
    archivo_zip: str
    zip_download_url: str
    documentos: list[LoteDocumentoItem]
