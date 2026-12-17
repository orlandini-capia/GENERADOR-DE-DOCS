"""
Endpoints REST v1 para el Sistema de Generación Automática de Documentos Jurídicos con IA-NLP.
"""

from __future__ import annotations

from datetime import datetime
import asyncio
import json
import logging
import time
import zipfile
from pathlib import Path
from typing import AsyncGenerator

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT, settings
from app.db.database import SessionLocal, check_db_connection, get_db
from app.repositories.documento_repo import (
    listar_documentos,
    listar_historial,
    obtener_documento_con_plantilla,
    obtener_estadisticas_dashboard,
    registrar_historial,
    upsert_documento,
)
from app.schemas.documento import (
    DashboardStats,
    DocumentoPreview,
    DocumentoResumen,
    GenerarDirectoRequest,
    GenerarStreamResult,
    HealthResponse,
    HistorialItem,
    LoteDocumentoItem,
    LoteExcelResponse,
    PlantillaDinamicaOut,
    TipoPlantillaOut,
)
from app.services.docx_service import DocxRenderError, renderizar_docx
from app.services.excel_service import (
    ARCHIVO_DOCX_POR_CLAVE,
    ARCHIVO_EXCEL_POR_CLAVE,
    CATALOGO_PLANTILLAS_DINAMICAS,
    NOMBRE_PLANTILLA_POR_CLAVE,
    ExcelImportError,
    extraer_metadatos_desde_contexto,
    parsear_excel_bytes,
)
from app.services.llm_service import (
    LLMGenerationError,
    PROMPT_SPECS,
    generar_secciones_base,
    llm_service,
)
from app.services.txt_reader import (
    TxtEmptyError,
    TxtEncodingError,
    TxtError,
    TxtInvalidCodeError,
    TxtNotFoundError,
    leer_txt,
    validar_codigo,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Documentos Jurídicos v1"])

DOCX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PLANTILLAS_ESPERADAS = [
    "01_plantilla_minuta_compraventa_vehicular.docx",
    "02_plantilla_carta_notarial_requerimiento.docx",
    "03_plantilla_escrito_judicial_apelacion.docx",
    "04_plantilla_contrato_arrendamiento_inmueble.docx",
    "05_plantilla_solicitud_administrativa_entidad.docx",
]


def _mapear_error(exc: Exception) -> HTTPException:
    if isinstance(exc, (TxtInvalidCodeError, ExcelImportError)):
        return HTTPException(status_code=400, detail=str(exc))
    if isinstance(exc, (TxtNotFoundError, TxtEmptyError, TxtEncodingError, TxtError)):
        return HTTPException(status_code=422, detail=str(exc))
    if isinstance(exc, DocxRenderError):
        return HTTPException(status_code=422, detail=str(exc))
    if isinstance(exc, LLMGenerationError):
        return HTTPException(status_code=500, detail=str(exc))
    return HTTPException(status_code=500, detail=f"Error interno inesperado: {exc}")


@router.get("/plantillas", response_model=list[PlantillaDinamicaOut], tags=["Plantillas"])
def listar_plantillas_dinamicas() -> list[PlantillaDinamicaOut]:
    """Devuelve las 5 plantillas oficiales con sus grupos de campos dinámicos exactos."""
    return [PlantillaDinamicaOut(**item) for item in CATALOGO_PLANTILLAS_DINAMICAS]


@router.get("/plantillas/{tipo_clave}/excel-modelo", tags=["Plantillas"])
def descargar_excel_modelo(tipo_clave: str) -> FileResponse:
    """Descarga el archivo Excel modelo (.xlsx) correspondiente a la plantilla seleccionada."""
    clave = tipo_clave.strip().upper()
    filename = ARCHIVO_EXCEL_POR_CLAVE.get(clave)
    if not filename:
        raise HTTPException(status_code=404, detail=f"Tipo de plantilla '{clave}' no existe.")
    ruta = (PROJECT_ROOT / "plantillas" / "datos_excel" / filename).resolve()
    if not ruta.exists():
        raise HTTPException(status_code=404, detail=f"Archivo Excel modelo '{filename}' no encontrado.")
    return FileResponse(
        path=str(ruta),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=filename,
    )


@router.get("/health", response_model=HealthResponse, tags=["Sistema"])
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """Estado de la API, PostgreSQL, plantillas oficiales, .txt y modelo Qwen3-1.7B."""
    db_ok, db_detail = check_db_connection(db)
    plantillas_presentes = sum(
        1 for p in PLANTILLAS_ESPERADAS if (settings.PLANTILLAS_DIR / p).exists()
    )
    plantillas_ok = plantillas_presentes == len(PLANTILLAS_ESPERADAS)
    textos_count = (
        len(list(settings.TEXTOS_DIR.glob("*.txt")))
        if settings.TEXTOS_DIR.exists()
        else 0
    )
    return HealthResponse(
        status="ok" if db_ok and plantillas_ok else "degraded",
        database_ok=db_ok,
        database_detail=db_detail,
        use_ai=settings.USE_AI,
        model_name=settings.MODEL_NAME,
        model_loaded=llm_service.is_loaded,
        device=llm_service.device,
        plantillas_ok=plantillas_ok,
        plantillas_disponibles=plantillas_presentes,
        textos_disponibles=textos_count,
    )


@router.get("/documentos", response_model=list[DocumentoResumen], tags=["Documentos"])
def get_documentos(db: Session = Depends(get_db)) -> list[DocumentoResumen]:
    """Lista los documentos registrados en PostgreSQL con su plantilla asignada."""
    try:
        items = listar_documentos(db, textos_dir=settings.TEXTOS_DIR)
        return [DocumentoResumen(**item) for item in items]
    except Exception as exc:
        logger.exception("Error listando documentos")
        raise HTTPException(status_code=503, detail=f"Error consultando PostgreSQL: {exc}") from exc


@router.get("/documentos/{codigo}", response_model=DocumentoPreview, tags=["Documentos"])
def get_documento_preview(codigo: str, db: Session = Depends(get_db)) -> DocumentoPreview:
    """Vista previa de metadatos de PostgreSQL + contenido validado del archivo .txt."""
    try:
        codigo_norm = validar_codigo(codigo)
    except TxtInvalidCodeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    row = obtener_documento_con_plantilla(db, codigo_norm)
    if row is None:
        raise HTTPException(
            status_code=404,
            detail=f"El código de documento '{codigo_norm}' no existe en PostgreSQL.",
        )

    doc, tpl = row
    try:
        txt = leer_txt(doc.codigo, textos_dir=settings.TEXTOS_DIR)
    except TxtError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return DocumentoPreview(
        codigo=doc.codigo,
        tipo_plantilla=TipoPlantillaOut.model_validate(tpl),
        titulo_asunto=doc.titulo_asunto,
        solicitante=doc.solicitante,
        contraparte_destinatario=doc.contraparte_destinatario,
        abogado_responsable=doc.abogado_responsable,
        colegiatura=doc.colegiatura,
        lugar_fecha=doc.lugar_fecha,
        datos_especificos=doc.datos_especificos or {},
        archivo_txt=txt.ruta.name,
        contenido_txt=txt.contenido,
        caracteres_txt=txt.caracteres,
        palabras_txt=txt.palabras,
    )


def _ejecutar_pipeline(
    db: Session,
    codigo: str,
    usar_ia: bool,
) -> tuple[Path, str, str, float, str, str]:
    """Ejecuta el pipeline completo: PostgreSQL -> .txt -> Qwen3-1.7B/Base -> docxtpl -> Auditoría."""
    inicio = time.perf_counter()
    codigo_norm = validar_codigo(codigo)

    row = obtener_documento_con_plantilla(db, codigo_norm)
    if row is None:
        raise HTTPException(
            status_code=404,
            detail=f"El código de documento '{codigo_norm}' no existe en PostgreSQL.",
        )

    doc, tpl = row
    try:
        txt = leer_txt(doc.codigo, textos_dir=settings.TEXTOS_DIR)

        doc_ctx = {
            "codigo": doc.codigo,
            "tipo_clave": tpl.clave,
            "tipo_nombre": tpl.nombre,
            "titulo_asunto": doc.titulo_asunto,
            "solicitante": doc.solicitante,
            "contraparte_destinatario": doc.contraparte_destinatario,
            "abogado_responsable": doc.abogado_responsable,
            "colegiatura": doc.colegiatura,
            "lugar_fecha": doc.lugar_fecha,
        }

        if usar_ia:
            texto1, texto2 = llm_service.generar_dos_secciones(
                doc_ctx=doc_ctx,
                tipo_clave=tpl.clave,
                cuerpo_txt=txt.contenido,
            )
        else:
            texto1, texto2 = generar_secciones_base(
                doc_ctx=doc_ctx,
                tipo_clave=tpl.clave,
                cuerpo_txt=txt.contenido,
            )

        sufijo = "IA" if usar_ia else "BASE"
        nombre_salida = f"{doc.codigo}_{sufijo}.docx"
        ruta_docx = renderizar_docx(
            codigo=doc.codigo,
            tipo_clave=tpl.clave,
            archivo_docx=tpl.archivo_docx,
            datos_especificos=doc.datos_especificos or {},
            lugar_fecha=doc.lugar_fecha,
            abogado_responsable=doc.abogado_responsable,
            colegiatura=doc.colegiatura,
            texto1=texto1,
            texto2=texto2,
            plantillas_dir=settings.PLANTILLAS_DIR,
            output_dir=settings.OUTPUT_DIR,
            nombre_archivo=nombre_salida,
        )

        duracion = round(time.perf_counter() - inicio, 2)
        registrar_historial(
            db=db,
            documento_codigo=doc.codigo,
            modo_ia=usar_ia,
            tiempo_segundos=duracion,
            estado="EXITOSO",
            archivo_salida=ruta_docx.name,
        )
        return ruta_docx, texto1, texto2, duracion, tpl.clave, tpl.nombre
    except HTTPException:
        raise
    except Exception as exc:
        duracion = round(time.perf_counter() - inicio, 2)
        try:
            registrar_historial(
                db=db,
                documento_codigo=doc.codigo,
                modo_ia=usar_ia,
                tiempo_segundos=duracion,
                estado="ERROR",
                mensaje_error=str(exc),
            )
        except Exception:
            logger.exception("No se pudo registrar el error en historial_generaciones")
        raise _mapear_error(exc) from exc


@router.post("/documentos/{codigo}/generar", tags=["Documentos"])
def generar_documento_docx(
    codigo: str,
    usar_ia: bool | None = Query(
        default=None,
        description="Sobrescribe USE_AI del entorno (.env) si se especifica.",
    ),
    db: Session = Depends(get_db),
) -> FileResponse:
    """
    Pipeline obligatorio:
      1. PostgreSQL (JOIN documentos + tipos_plantilla)
      2. Archivo data/textos/{codigo}.txt
      3. Qwen/Qwen3-1.7B (2 prompts independientes) o modo base (USE_AI=false)
      4. Renderizado docxtpl con Listing()
      5. Auditoría + descarga directa .docx
    """
    modo_ia = settings.USE_AI if usar_ia is None else usar_ia
    ruta_docx, _, _, duracion, _, _ = _ejecutar_pipeline(db, codigo, usar_ia=modo_ia)
    return FileResponse(
        path=str(ruta_docx),
        media_type=DOCX_MEDIA_TYPE,
        filename=ruta_docx.name,
        headers={
            "X-Modo-IA": str(modo_ia).lower(),
            "X-Tiempo-Segundos": str(duracion),
            "X-Archivo-Salida": ruta_docx.name,
        },
    )


@router.get("/documentos/{codigo}/generar-stream", tags=["Documentos"])
async def generar_documento_stream(
    codigo: str,
    usar_ia: bool | None = Query(default=None),
) -> StreamingResponse:
    """Stream SSE de 4 etapas para el indicador visual de progreso en el Dashboard."""
    modo_ia = settings.USE_AI if usar_ia is None else usar_ia

    def _sse(event: str, payload: dict) -> str:
        return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"

    async def event_generator() -> AsyncGenerator[str, None]:
        inicio = time.perf_counter()
        db = SessionLocal()
        doc_codigo_registrable: str | None = None
        try:
            yield _sse(
                "progreso",
                {
                    "paso": 1,
                    "total": 4,
                    "etapa": "bd",
                    "mensaje": "Consultando metadatos y plantilla en PostgreSQL...",
                },
            )
            codigo_norm = validar_codigo(codigo)
            row = await asyncio.to_thread(obtener_documento_con_plantilla, db, codigo_norm)
            if row is None:
                yield _sse(
                    "error_proceso",
                    {
                        "status": 404,
                        "detail": f"El código '{codigo_norm}' no existe en PostgreSQL.",
                    },
                )
                return

            doc, tpl = row
            doc_codigo_registrable = doc.codigo

            yield _sse(
                "progreso",
                {
                    "paso": 2,
                    "total": 4,
                    "etapa": "txt",
                    "mensaje": f"Leyendo y validando archivo data/textos/{doc.codigo}.txt...",
                },
            )
            txt = await asyncio.to_thread(leer_txt, doc.codigo, settings.TEXTOS_DIR)

            doc_ctx = {
                "codigo": doc.codigo,
                "tipo_clave": tpl.clave,
                "tipo_nombre": tpl.nombre,
                "titulo_asunto": doc.titulo_asunto,
                "solicitante": doc.solicitante,
                "contraparte_destinatario": doc.contraparte_destinatario,
                "abogado_responsable": doc.abogado_responsable,
                "colegiatura": doc.colegiatura,
                "lugar_fecha": doc.lugar_fecha,
            }

            if modo_ia:
                yield _sse(
                    "progreso",
                    {
                        "paso": 3,
                        "total": 4,
                        "etapa": "ia",
                        "mensaje": f"Generando Sección 1 y 2 con {settings.MODEL_NAME} (2 prompts independientes)...",
                    },
                )
                texto1, texto2 = await asyncio.to_thread(
                    llm_service.generar_dos_secciones,
                    doc_ctx,
                    tpl.clave,
                    txt.contenido,
                )
            else:
                yield _sse(
                    "progreso",
                    {
                        "paso": 3,
                        "total": 4,
                        "etapa": "ia",
                        "mensaje": "Estructurando Sección 1 y 2 en modo base (Entregable 1 sin IA)...",
                    },
                )
                texto1, texto2 = generar_secciones_base(doc_ctx, tpl.clave, txt.contenido)

            yield _sse(
                "progreso",
                {
                    "paso": 4,
                    "total": 4,
                    "etapa": "word",
                    "mensaje": f"Renderizando plantilla {tpl.archivo_docx} con docxtpl + Listing()...",
                },
            )
            nombre_salida = f"{doc.codigo}_{'IA' if modo_ia else 'BASE'}.docx"
            ruta_docx = await asyncio.to_thread(
                renderizar_docx,
                codigo=doc.codigo,
                tipo_clave=tpl.clave,
                archivo_docx=tpl.archivo_docx,
                datos_especificos=doc.datos_especificos or {},
                lugar_fecha=doc.lugar_fecha,
                abogado_responsable=doc.abogado_responsable,
                colegiatura=doc.colegiatura,
                texto1=texto1,
                texto2=texto2,
                plantillas_dir=settings.PLANTILLAS_DIR,
                output_dir=settings.OUTPUT_DIR,
                nombre_archivo=nombre_salida,
            )

            duracion = round(time.perf_counter() - inicio, 2)
            await asyncio.to_thread(
                registrar_historial,
                db,
                doc.codigo,
                modo_ia,
                duracion,
                "EXITOSO",
                ruta_docx.name,
            )

            spec = PROMPT_SPECS[tpl.clave]
            resultado = GenerarStreamResult(
                codigo=doc.codigo,
                tipo_clave=tpl.clave,
                tipo_nombre=tpl.nombre,
                archivo_salida=ruta_docx.name,
                download_url=f"/api/v1/descargas/{ruta_docx.name}",
                modo_ia=modo_ia,
                modelo=settings.MODEL_NAME if modo_ia else "Modo Base (USE_AI=false)",
                tiempo_segundos=duracion,
                texto1=texto1,
                texto2=texto2,
                etiqueta_seccion1=spec.etiqueta_sec1,
                etiqueta_seccion2=spec.etiqueta_sec2,
            )
            yield _sse("completado", resultado.model_dump())
        except Exception as exc:
            duracion = round(time.perf_counter() - inicio, 2)
            http_exc = _mapear_error(exc)
            if doc_codigo_registrable:
                try:
                    await asyncio.to_thread(
                        registrar_historial,
                        db,
                        doc_codigo_registrable,
                        modo_ia,
                        duracion,
                        "ERROR",
                        None,
                        str(http_exc.detail),
                    )
                except Exception:
                    pass
            yield _sse(
                "error_proceso",
                {"status": http_exc.status_code, "detail": http_exc.detail},
            )
        finally:
            db.close()

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/documentos/generar-directo", response_model=GenerarStreamResult, tags=["Documentos"])
def generar_documento_directo(
    req: GenerarDirectoRequest,
    db: Session = Depends(get_db),
) -> GenerarStreamResult:
    """
    Generación directa en Python (docxtpl) desde el formulario dinámico de cualquiera de las 5 plantillas.
    - Cuando usar_ia=false (por defecto): reemplaza las variables Jinja2 instantáneamente (< 0.1 s).
    - Cuando usar_ia=true: redacta texto1 y texto2 con Qwen/Qwen3-1.7B a partir de las instrucciones ingresadas.
    """
    inicio = time.perf_counter()
    clave = req.tipo_clave.strip().upper()
    if clave not in ARCHIVO_DOCX_POR_CLAVE:
        raise HTTPException(status_code=400, detail=f"Tipo de plantilla '{clave}' inválido.")

    codigo_raw = (req.codigo or "").strip()
    if codigo_raw:
        codigo_norm = validar_codigo(codigo_raw)
    else:
        codigo_norm = f"{clave}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"

    meta = extraer_metadatos_desde_contexto(
        tipo_clave=clave,
        codigo=codigo_norm,
        datos_especificos=req.datos_especificos,
        lugar_fecha=req.lugar_fecha,
    )

    t1_in = req.texto1.strip()
    t2_in = req.texto2.strip()
    txt_body = (
        f"DOCUMENTO: {codigo_norm} ({meta['tipo_nombre']})\n"
        f"Asunto: {meta['titulo_asunto']}\n"
        f"Solicitante: {meta['solicitante']} | Contraparte: {meta['contraparte_destinatario']}\n"
        f"Lugar y Fecha: {meta['lugar_fecha']}\n\n"
        f"DIRECTRIZ SECCIÓN 1:\n{t1_in or 'Redacción formal de la primera sección.'}\n\n"
        f"DIRECTRIZ SECCIÓN 2:\n{t2_in or 'Redacción formal de la segunda sección.'}\n"
    )

    try:
        if req.guardar_en_bd:
            settings.TEXTOS_DIR.mkdir(parents=True, exist_ok=True)
            (settings.TEXTOS_DIR / f"{codigo_norm}.txt").write_text(txt_body, encoding="utf-8")
            upsert_documento(db, clave, meta)

        if req.usar_ia:
            texto1, texto2 = llm_service.generar_dos_secciones(
                doc_ctx=meta,
                tipo_clave=clave,
                cuerpo_txt=txt_body,
            )
        else:
            if t1_in and t2_in:
                texto1, texto2 = t1_in, t2_in
            else:
                b1, b2 = generar_secciones_base(meta, clave, txt_body)
                texto1 = t1_in or b1
                texto2 = t2_in or b2

        sufijo = "IA" if req.usar_ia else "DIRECTO"
        nombre_salida = f"{codigo_norm}_{sufijo}.docx"
        ruta_docx = renderizar_docx(
            codigo=codigo_norm,
            tipo_clave=clave,
            archivo_docx=meta["archivo_docx"],
            datos_especificos=meta["datos_especificos"],
            lugar_fecha=meta["lugar_fecha"],
            abogado_responsable=meta["abogado_responsable"],
            colegiatura=meta["colegiatura"],
            texto1=texto1,
            texto2=texto2,
            plantillas_dir=settings.PLANTILLAS_DIR,
            output_dir=settings.OUTPUT_DIR,
            nombre_archivo=nombre_salida,
        )

        duracion = round(time.perf_counter() - inicio, 2)
        if req.guardar_en_bd:
            registrar_historial(
                db=db,
                documento_codigo=codigo_norm,
                modo_ia=req.usar_ia,
                tiempo_segundos=duracion,
                estado="EXITOSO",
                archivo_salida=ruta_docx.name,
            )

        spec = PROMPT_SPECS[clave]
        return GenerarStreamResult(
            codigo=codigo_norm,
            tipo_clave=clave,
            tipo_nombre=meta["tipo_nombre"],
            archivo_salida=ruta_docx.name,
            download_url=f"/api/v1/descargas/{ruta_docx.name}",
            modo_ia=req.usar_ia,
            modelo=settings.MODEL_NAME if req.usar_ia else "Python docxtpl Instantáneo",
            tiempo_segundos=duracion,
            texto1=texto1,
            texto2=texto2,
            etiqueta_seccion1=spec.etiqueta_sec1,
            etiqueta_seccion2=spec.etiqueta_sec2,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise _mapear_error(exc) from exc


@router.post("/lotes/generar-excel", response_model=LoteExcelResponse, tags=["Lotes Excel"])
async def generar_lote_desde_excel(
    archivo: UploadFile = File(..., description="Archivo Excel (.xlsx) con N filas (ej. 10 registros)"),
    tipo_clave: str = Form(default="AUTO"),
    usar_ia: bool = Form(default=False),
    guardar_en_bd: bool = Form(default=True),
    db: Session = Depends(get_db),
) -> LoteExcelResponse:
    """
    Recibe un archivo Excel (.xlsx) con N filas (ej. 10 documentos), completa automáticamente
    los campos de la plantilla Word oficial correspondiente en Python (docxtpl) y devuelve
    tanto el archivo .zip con todos los .docx como los enlaces individuales.
    """
    inicio = time.perf_counter()
    try:
        contenido_bytes = await archivo.read()
        clave_detectada, registros = parsear_excel_bytes(
            contenido_bytes, tipo_clave_forzado=tipo_clave
        )

        settings.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        if guardar_en_bd:
            settings.TEXTOS_DIR.mkdir(parents=True, exist_ok=True)

        items_generados: list[LoteDocumentoItem] = []
        rutas_generadas: list[Path] = []

        for reg in registros:
            t_fila = time.perf_counter()
            codigo_doc = validar_codigo(reg["codigo"])
            reg["codigo"] = codigo_doc

            if guardar_en_bd:
                (settings.TEXTOS_DIR / f"{codigo_doc}.txt").write_text(
                    reg["txt_body"], encoding="utf-8"
                )
                upsert_documento(db, clave_detectada, reg)

            if usar_ia:
                texto1, texto2 = await asyncio.to_thread(
                    llm_service.generar_dos_secciones,
                    reg,
                    clave_detectada,
                    reg["txt_body"],
                )
            else:
                b1, b2 = generar_secciones_base(reg, clave_detectada, reg["txt_body"])
                texto1 = reg["texto1_input"] if len(reg["texto1_input"]) >= 60 else b1
                texto2 = reg["texto2_input"] if len(reg["texto2_input"]) >= 60 else b2

            nombre_docx = f"{codigo_doc}_{clave_detectada}.docx"
            ruta_docx = renderizar_docx(
                codigo=codigo_doc,
                tipo_clave=clave_detectada,
                archivo_docx=reg["archivo_docx"],
                datos_especificos=reg["datos_especificos"],
                lugar_fecha=reg["lugar_fecha"],
                abogado_responsable=reg["abogado_responsable"],
                colegiatura=reg["colegiatura"],
                texto1=texto1,
                texto2=texto2,
                plantillas_dir=settings.PLANTILLAS_DIR,
                output_dir=settings.OUTPUT_DIR,
                nombre_archivo=nombre_docx,
            )
            rutas_generadas.append(ruta_docx)

            if guardar_en_bd:
                registrar_historial(
                    db=db,
                    documento_codigo=codigo_doc,
                    modo_ia=usar_ia,
                    tiempo_segundos=round(time.perf_counter() - t_fila, 2),
                    estado="EXITOSO",
                    archivo_salida=ruta_docx.name,
                )

            items_generados.append(
                LoteDocumentoItem(
                    fila=reg["fila_excel"],
                    codigo=codigo_doc,
                    solicitante=reg["solicitante"],
                    titulo_asunto=reg["titulo_asunto"],
                    archivo_salida=ruta_docx.name,
                    download_url=f"/api/v1/descargas/{ruta_docx.name}",
                )
            )

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        zip_name = f"lote_{clave_detectada}_{len(rutas_generadas)}_documentos_{stamp}.zip"
        ruta_zip = (settings.OUTPUT_DIR / zip_name).resolve()
        with zipfile.ZipFile(ruta_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for r_docx in rutas_generadas:
                zf.write(r_docx, arcname=r_docx.name)

        duracion_total = round(time.perf_counter() - inicio, 2)
        return LoteExcelResponse(
            tipo_clave=clave_detectada,
            tipo_nombre=NOMBRE_PLANTILLA_POR_CLAVE[clave_detectada],
            total_filas=len(registros),
            generados_exitosos=len(items_generados),
            modo_ia=usar_ia,
            tiempo_total_segundos=duracion_total,
            archivo_zip=zip_name,
            zip_download_url=f"/api/v1/descargas/{zip_name}",
            documentos=items_generados,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise _mapear_error(exc) from exc


@router.get("/descargas/{filename}", tags=["Documentos"])
def descargar_documento_generado(filename: str) -> FileResponse:
    """Descarga un archivo .docx o paquete .zip previamente generado en OUTPUT_DIR."""
    nombre = Path(filename).name
    ext = nombre.lower()
    if nombre != filename or not (ext.endswith(".docx") or ext.endswith(".zip")):
        raise HTTPException(status_code=400, detail="Nombre de archivo inválido.")
    ruta = (settings.OUTPUT_DIR / nombre).resolve()
    if ruta.parent != settings.OUTPUT_DIR.resolve() or not ruta.exists():
        raise HTTPException(
            status_code=404, detail=f"El archivo '{nombre}' no existe en el servidor."
        )
    media = "application/zip" if ext.endswith(".zip") else DOCX_MEDIA_TYPE
    return FileResponse(path=str(ruta), media_type=media, filename=nombre)


@router.get("/dashboard/stats", response_model=DashboardStats, tags=["Dashboard"])
def get_dashboard_stats(db: Session = Depends(get_db)) -> DashboardStats:
    """Devuelve KPIs, distribución por tipo de documento e historial reciente."""
    try:
        stats = obtener_estadisticas_dashboard(db)
        return DashboardStats(**stats)
    except Exception as exc:
        logger.exception("Error consultando estadísticas del dashboard")
        raise HTTPException(status_code=503, detail=f"Error consultando PostgreSQL: {exc}") from exc


@router.get("/historial", response_model=list[HistorialItem], tags=["Dashboard"])
def get_historial(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[HistorialItem]:
    """Lista la bitácora de auditoría en historial_generaciones."""
    try:
        rows = listar_historial(db, limit=limit)
        return [HistorialItem(**r) for r in rows]
    except Exception as exc:
        logger.exception("Error consultando historial de generaciones")
        raise HTTPException(status_code=503, detail=f"Error consultando PostgreSQL: {exc}") from exc
