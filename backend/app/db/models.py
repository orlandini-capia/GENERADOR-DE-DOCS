"""Modelos ORM SQLAlchemy para tipos_plantilla, documentos e historial_generaciones."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base

JSONBCompatible = JSON().with_variant(JSONB, "postgresql")


class TipoPlantilla(Base):
    __tablename__ = "tipos_plantilla"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    clave: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    nombre: Mapped[str] = mapped_column(String(120), nullable=False)
    archivo_docx: Mapped[str] = mapped_column(String(160), nullable=False)
    prompt_seccion1_rol: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_seccion2_rol: Mapped[str] = mapped_column(Text, nullable=False)

    documentos: Mapped[list["Documento"]] = relationship(
        "Documento", back_populates="tipo_plantilla"
    )


class Documento(Base):
    __tablename__ = "documentos"

    codigo: Mapped[str] = mapped_column(String(30), primary_key=True)
    tipo_plantilla_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("tipos_plantilla.id", ondelete="RESTRICT"), nullable=False
    )
    titulo_asunto: Mapped[str] = mapped_column(String(250), nullable=False)
    solicitante: Mapped[str] = mapped_column(String(200), nullable=False)
    contraparte_destinatario: Mapped[str] = mapped_column(String(200), nullable=False)
    abogado_responsable: Mapped[str] = mapped_column(String(160), nullable=False)
    colegiatura: Mapped[str] = mapped_column(String(40), nullable=False)
    lugar_fecha: Mapped[str] = mapped_column(String(120), nullable=False)
    datos_especificos: Mapped[dict[str, Any]] = mapped_column(
        JSONBCompatible, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )

    tipo_plantilla: Mapped[TipoPlantilla] = relationship(
        "TipoPlantilla", back_populates="documentos"
    )
    historial: Mapped[list["HistorialGeneracion"]] = relationship(
        "HistorialGeneracion",
        back_populates="documento",
        cascade="all, delete-orphan",
    )


class HistorialGeneracion(Base):
    __tablename__ = "historial_generaciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    documento_codigo: Mapped[str] = mapped_column(
        String(30), ForeignKey("documentos.codigo", ondelete="CASCADE"), nullable=False
    )
    modo_ia: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    tiempo_segundos: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False, default=0.0)
    estado: Mapped[str] = mapped_column(String(20), nullable=False)
    mensaje_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    archivo_salida: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )

    documento: Mapped[Documento] = relationship("Documento", back_populates="historial")
