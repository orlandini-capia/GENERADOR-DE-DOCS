"""Repositorio con consultas SQLAlchemy parametrizadas y JOIN explícito."""

from __future__ import annotations

from pathlib import Path
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Documento, HistorialGeneracion, TipoPlantilla


def obtener_documento_con_plantilla(
    db: Session, codigo: str
) -> tuple[Documento, TipoPlantilla] | None:
    """Consulta un documento por código realizando JOIN con tipos_plantilla."""
    codigo_norm = codigo.strip().upper()
    stmt = (
        select(Documento, TipoPlantilla)
        .join(TipoPlantilla, Documento.tipo_plantilla_id == TipoPlantilla.id)
        .where(func.upper(Documento.codigo) == codigo_norm)
        .limit(1)
    )
    row = db.execute(stmt).first()
    if row is None:
        return None
    return row[0], row[1]


def obtener_tipo_por_clave(db: Session, clave: str) -> TipoPlantilla | None:
    """Obtiene el registro de tipos_plantilla por su clave (VEH, CN, JUD, ARR, ADM)."""
    stmt = select(TipoPlantilla).where(func.upper(TipoPlantilla.clave) == clave.strip().upper())
    return db.execute(stmt).scalar_one_or_none()


def upsert_documento(db: Session, tipo_clave: str, meta: dict) -> tuple[Documento, TipoPlantilla]:
    """Inserta o actualiza un documento en PostgreSQL/SQLite vinculado a su tipo_plantilla."""
    tpl = obtener_tipo_por_clave(db, tipo_clave)
    if tpl is None:
        raise ValueError(f"No existe el tipo de plantilla '{tipo_clave}' en la base de datos.")

    codigo_norm = meta["codigo"].strip().upper()
    existente = db.get(Documento, codigo_norm)
    if existente is None:
        doc = Documento(
            codigo=codigo_norm,
            tipo_plantilla_id=tpl.id,
            titulo_asunto=meta["titulo_asunto"],
            solicitante=meta["solicitante"],
            contraparte_destinatario=meta["contraparte_destinatario"],
            abogado_responsable=meta["abogado_responsable"],
            colegiatura=meta["colegiatura"],
            lugar_fecha=meta["lugar_fecha"],
            datos_especificos=meta["datos_especificos"],
        )
        db.add(doc)
    else:
        existente.tipo_plantilla_id = tpl.id
        existente.titulo_asunto = meta["titulo_asunto"]
        existente.solicitante = meta["solicitante"]
        existente.contraparte_destinatario = meta["contraparte_destinatario"]
        existente.abogado_responsable = meta["abogado_responsable"]
        existente.colegiatura = meta["colegiatura"]
        existente.lugar_fecha = meta["lugar_fecha"]
        existente.datos_especificos = meta["datos_especificos"]
        doc = existente

    db.commit()
    db.refresh(doc)
    return doc, tpl


def listar_documentos(
    db: Session, textos_dir: Path | None = None
) -> list[dict]:
    """Lista los documentos con su plantilla asociada y resumen de historial."""
    tdir = (textos_dir or settings.TEXTOS_DIR).resolve()
    stmt = (
        select(Documento, TipoPlantilla)
        .join(TipoPlantilla, Documento.tipo_plantilla_id == TipoPlantilla.id)
        .order_by(Documento.codigo.asc())
    )
    rows = db.execute(stmt).all()

    # Estadísticas por documento desde historial_generaciones
    agg_stmt = (
        select(
            HistorialGeneracion.documento_codigo,
            func.count(HistorialGeneracion.id).label("total"),
            func.max(HistorialGeneracion.created_at).label("ultima_fecha"),
        )
        .group_by(HistorialGeneracion.documento_codigo)
    )
    agg_map = {
        r.documento_codigo: {"total": r.total, "ultima_fecha": r.ultima_fecha}
        for r in db.execute(agg_stmt).all()
    }

    last_states: dict[str, str] = {}
    recent_stmt = select(
        HistorialGeneracion.documento_codigo,
        HistorialGeneracion.estado,
    ).order_by(HistorialGeneracion.created_at.desc(), HistorialGeneracion.id.desc())
    for r in db.execute(recent_stmt).all():
        if r.documento_codigo not in last_states:
            last_states[r.documento_codigo] = r.estado

    resultado: list[dict] = []
    for doc, tpl in rows:
        txt_path = tdir / f"{doc.codigo}.txt"
        agg = agg_map.get(doc.codigo, {"total": 0, "ultima_fecha": None})
        resultado.append(
            {
                "codigo": doc.codigo,
                "tipo_clave": tpl.clave,
                "tipo_nombre": tpl.nombre,
                "archivo_docx": tpl.archivo_docx,
                "titulo_asunto": doc.titulo_asunto,
                "solicitante": doc.solicitante,
                "contraparte_destinatario": doc.contraparte_destinatario,
                "abogado_responsable": doc.abogado_responsable,
                "colegiatura": doc.colegiatura,
                "lugar_fecha": doc.lugar_fecha,
                "tiene_txt": txt_path.exists() and txt_path.is_file(),
                "total_generaciones": agg["total"],
                "ultimo_estado": last_states.get(doc.codigo),
                "ultima_fecha": agg["ultima_fecha"],
            }
        )
    return resultado


def registrar_historial(
    db: Session,
    documento_codigo: str,
    modo_ia: bool,
    tiempo_segundos: float,
    estado: str,
    archivo_salida: str | None = None,
    mensaje_error: str | None = None,
) -> HistorialGeneracion:
    """Registra una ejecución (EXITOSO o ERROR) en historial_generaciones."""
    registro = HistorialGeneracion(
        documento_codigo=documento_codigo,
        modo_ia=modo_ia,
        tiempo_segundos=round(float(tiempo_segundos), 2),
        estado=estado,
        archivo_salida=archivo_salida,
        mensaje_error=mensaje_error,
    )
    db.add(registro)
    db.commit()
    db.refresh(registro)
    return registro


def listar_historial(db: Session, limit: int = 50) -> list[dict]:
    """Devuelve las últimas generaciones con información del tipo de plantilla."""
    stmt = (
        select(HistorialGeneracion, TipoPlantilla.clave, TipoPlantilla.nombre)
        .join(Documento, HistorialGeneracion.documento_codigo == Documento.codigo)
        .join(TipoPlantilla, Documento.tipo_plantilla_id == TipoPlantilla.id)
        .order_by(HistorialGeneracion.created_at.desc(), HistorialGeneracion.id.desc())
        .limit(limit)
    )
    rows = db.execute(stmt).all()
    return [
        {
            "id": h.id,
            "documento_codigo": h.documento_codigo,
            "tipo_clave": clave,
            "tipo_nombre": nombre,
            "modo_ia": h.modo_ia,
            "tiempo_segundos": float(h.tiempo_segundos),
            "estado": h.estado,
            "mensaje_error": h.mensaje_error,
            "archivo_salida": h.archivo_salida,
            "created_at": h.created_at,
        }
        for h, clave, nombre in rows
    ]


def obtener_estadisticas_dashboard(db: Session) -> dict:
    """Calcula KPIs, distribución por plantilla y últimas generaciones para el Dashboard."""
    total_documentos = db.execute(select(func.count(Documento.codigo))).scalar_one()
    total_plantillas = db.execute(select(func.count(TipoPlantilla.id))).scalar_one()
    total_generaciones = db.execute(select(func.count(HistorialGeneracion.id))).scalar_one()

    generaciones_exitosas = db.execute(
        select(func.count(HistorialGeneracion.id)).where(
            HistorialGeneracion.estado == "EXITOSO"
        )
    ).scalar_one()
    generaciones_error = db.execute(
        select(func.count(HistorialGeneracion.id)).where(
            HistorialGeneracion.estado == "ERROR"
        )
    ).scalar_one()
    generaciones_con_ia = db.execute(
        select(func.count(HistorialGeneracion.id)).where(
            HistorialGeneracion.modo_ia.is_(True)
        )
    ).scalar_one()

    avg_time = db.execute(
        select(func.avg(HistorialGeneracion.tiempo_segundos)).where(
            HistorialGeneracion.estado == "EXITOSO"
        )
    ).scalar_one()
    tiempo_promedio_seg = round(float(avg_time or 0.0), 2)
    tasa_exito_pct = (
        round((generaciones_exitosas / total_generaciones) * 100.0, 1)
        if total_generaciones > 0
        else 100.0
    )

    # Distribución por tipo de plantilla
    tipos = db.execute(select(TipoPlantilla).order_by(TipoPlantilla.id.asc())).scalars().all()
    docs_por_tipo = dict(
        db.execute(
            select(Documento.tipo_plantilla_id, func.count(Documento.codigo)).group_by(
                Documento.tipo_plantilla_id
            )
        ).all()
    )
    gens_por_tipo = dict(
        db.execute(
            select(Documento.tipo_plantilla_id, func.count(HistorialGeneracion.id))
            .join(HistorialGeneracion, HistorialGeneracion.documento_codigo == Documento.codigo)
            .group_by(Documento.tipo_plantilla_id)
        ).all()
    )

    distribucion_tipos = [
        {
            "clave": t.clave,
            "nombre": t.nombre,
            "total_documentos": int(docs_por_tipo.get(t.id, 0)),
            "total_generaciones": int(gens_por_tipo.get(t.id, 0)),
        }
        for t in tipos
    ]

    ultimas_generaciones = listar_historial(db, limit=15)

    return {
        "total_documentos": int(total_documentos),
        "total_plantillas": int(total_plantillas),
        "total_generaciones": int(total_generaciones),
        "generaciones_exitosas": int(generaciones_exitosas),
        "generaciones_error": int(generaciones_error),
        "generaciones_con_ia": int(generaciones_con_ia),
        "tasa_exito_pct": tasa_exito_pct,
        "tiempo_promedio_seg": tiempo_promedio_seg,
        "distribucion_tipos": distribucion_tipos,
        "ultimas_generaciones": ultimas_generaciones,
    }
