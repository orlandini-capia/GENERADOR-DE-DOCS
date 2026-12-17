"""Pruebas de integración de los endpoints FastAPI /api/v1/* con BD en memoria y TestClient."""

from __future__ import annotations

from pathlib import Path
import sys
import zipfile
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import PROJECT_ROOT
from app.db.database import Base, get_db
from app.db.models import Documento, TipoPlantilla
from app.main import app
import app.api.v1.routes as routes_mod

SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from seed_from_excel import PLANTILLAS_SEED, cargar_desde_excels  # noqa: E402


@pytest.fixture()
def test_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    textos_dir = tmp_path / "textos"
    outputs_dir = tmp_path / "outputs"
    textos_dir.mkdir(parents=True, exist_ok=True)
    outputs_dir.mkdir(parents=True, exist_ok=True)

    registros = cargar_desde_excels()
    db = TestingSessionLocal()
    try:
        for tid, clave, nombre, archivo_docx, p1, p2 in PLANTILLAS_SEED:
            db.add(
                TipoPlantilla(
                    id=tid,
                    clave=clave,
                    nombre=nombre,
                    archivo_docx=archivo_docx,
                    prompt_seccion1_rol=p1,
                    prompt_seccion2_rol=p2,
                )
            )
        for meta, txt_body in registros:
            db.add(
                Documento(
                    codigo=meta["codigo"],
                    tipo_plantilla_id=meta["tipo_plantilla_id"],
                    titulo_asunto=meta["titulo_asunto"],
                    solicitante=meta["solicitante"],
                    contraparte_destinatario=meta["contraparte_destinatario"],
                    abogado_responsable=meta["abogado_responsable"],
                    colegiatura=meta["colegiatura"],
                    lugar_fecha=meta["lugar_fecha"],
                    datos_especificos=meta["datos_especificos"],
                )
            )
            (textos_dir / f"{meta['codigo']}.txt").write_text(txt_body, encoding="utf-8")
        db.commit()
    finally:
        db.close()

    def override_get_db():
        s = TestingSessionLocal()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(routes_mod, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(routes_mod.settings, "TEXTOS_DIR", textos_dir)
    monkeypatch.setattr(routes_mod.settings, "OUTPUT_DIR", outputs_dir)
    monkeypatch.setattr(routes_mod.settings, "USE_AI", False)

    with TestClient(app) as client:
        yield client, textos_dir, outputs_dir

    app.dependency_overrides.clear()


def test_health_y_listado_documentos(test_env) -> None:
    client, _, _ = test_env
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    hdata = h.json()
    assert hdata["database_ok"] is True
    assert hdata["plantillas_ok"] is True
    assert hdata["textos_disponibles"] == 15

    docs = client.get("/api/v1/documentos")
    assert docs.status_code == 200
    assert len(docs.json()) == 15


def test_codigo_inexistente_devuelve_404(test_env) -> None:
    client, _, _ = test_env
    prev = client.get("/api/v1/documentos/NO-EXISTE-999")
    assert prev.status_code == 404

    gen = client.post("/api/v1/documentos/NO-EXISTE-999/generar")
    assert gen.status_code == 404


def test_txt_faltante_y_vacio_devuelven_422(test_env) -> None:
    client, textos_dir, _ = test_env
    txt_path = textos_dir / "VEH-2026-001.txt"
    txt_path.unlink()

    prev = client.get("/api/v1/documentos/VEH-2026-001")
    assert prev.status_code == 422

    gen = client.post("/api/v1/documentos/VEH-2026-001/generar")
    assert gen.status_code == 422

    # Archivo vacío también debe devolver 422
    txt_path.write_text("   \n  ", encoding="utf-8")
    gen_empty = client.post("/api/v1/documentos/VEH-2026-001/generar")
    assert gen_empty.status_code == 422


def test_generar_docx_valido_sin_etiquetas_y_registra_historial(test_env, tmp_path: Path) -> None:
    client, _, _ = test_env
    prev = client.get("/api/v1/documentos/JUD-2026-001")
    assert prev.status_code == 200
    assert "LESIONES GRAVES" in prev.json()["contenido_txt"].upper()

    resp = client.post("/api/v1/documentos/JUD-2026-001/generar")
    assert resp.status_code == 200
    assert "attachment" in resp.headers.get("content-disposition", "").lower()
    assert resp.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )

    out_docx = tmp_path / "descargado.docx"
    out_docx.write_bytes(resp.content)
    with zipfile.ZipFile(out_docx, "r") as zf:
        doc_xml = zf.read("word/document.xml").decode("utf-8")
    assert "{{" not in doc_xml
    assert "}}" not in doc_xml

    stats = client.get("/api/v1/dashboard/stats")
    assert stats.status_code == 200
    sdata = stats.json()
    assert sdata["total_documentos"] == 15
    assert sdata["total_generaciones"] >= 1
    assert sdata["generaciones_exitosas"] >= 1


def test_plantillas_dinamicas_y_generar_directo_instantaneo(test_env) -> None:
    client, _, _ = test_env
    pl = client.get("/api/v1/plantillas")
    assert pl.status_code == 200
    plantillas = pl.json()
    assert len(plantillas) == 5
    claves = {p["clave"] for p in plantillas}
    assert claves == {"VEH", "CN", "JUD", "ARR", "ADM"}

    # Generar directamente desde formulario dinámico (modo instantáneo Python docxtpl)
    resp = client.post(
        "/api/v1/documentos/generar-directo",
        json={
            "tipo_clave": "CN",
            "codigo": "CN-2026-099",
            "lugar_fecha": "Puno, 16 de diciembre de 2026",
            "datos_especificos": {
                "destinatario": {
                    "nombre": "EMPRESA DEUDORA S.A.C.",
                    "direccion": "Av. El Sol N.° 450, Puno",
                },
                "remitente": {
                    "nombre": "Persona de prueba",
                    "documento": "DNI de prueba",
                    "domicilio": "Dirección de prueba",
                },
                "carta": {
                    "asunto": "REQUERIMIENTO NOTARIAL DE PAGO",
                    "referencia": "Factura N.° F001-294",
                    "monto_obligacion": "S/ 9,800.00",
                    "plazo_dias": "72 horas",
                    "lugar_pago": "Cuenta de prueba",
                },
                "abogado": {
                    "nombre": "Abogado de prueba",
                    "colegiatura": "Colegiatura de prueba",
                },
            },
            "texto1": "Por medio de la presente le requerimos el pago inmediato de la factura vencida.",
            "texto2": "De persistir el incumplimiento iniciaremos proceso judicial ejecutivo más costas y costos.",
            "usar_ia": False,
            "guardar_en_bd": True,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["codigo"] == "CN-2026-099"
    assert data["tiempo_segundos"] < 2.0

    dl = client.get(data["download_url"])
    assert dl.status_code == 200
    assert len(dl.content) > 10000


def test_lote_excel_10_filas_genera_10_words_y_zip_instantaneo(test_env) -> None:
    import io
    import openpyxl

    client, _, _ = test_env
    ruta_base_xlsx = PROJECT_ROOT / "plantillas" / "datos_excel" / "01_datos_minuta_compraventa_vehicular.xlsx"
    wb_src = openpyxl.load_workbook(ruta_base_xlsx, data_only=True)
    ws_src = wb_src["Datos"]
    src_rows = list(ws_src.iter_rows(values_only=True))
    headers = list(src_rows[0])
    fila_modelo = list(src_rows[1])

    wb_10 = openpyxl.Workbook()
    ws_10 = wb_10.active
    ws_10.title = "Datos"
    ws_10.append(headers)
    for i in range(1, 11):
        nueva = list(fila_modelo)
        nueva[0] = f"VEH-LOTE-{i:03d}"
        nueva[9] = f"Z9X-{100 + i}"  # Placa distinta por fila
        ws_10.append(nueva)

    buf = io.BytesIO()
    wb_10.save(buf)
    buf.seek(0)

    resp = client.post(
        "/api/v1/lotes/generar-excel",
        files={
            "archivo": (
                "lote_10_vehiculos.xlsx",
                buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        data={"tipo_clave": "AUTO", "usar_ia": "false", "guardar_en_bd": "true"},
    )
    assert resp.status_code == 200, resp.text
    res = resp.json()
    assert res["tipo_clave"] == "VEH"
    assert res["total_filas"] == 10
    assert res["generados_exitosos"] == 10
    assert len(res["documentos"]) == 10

    # Verificar que el .zip descargado contiene exactamente los 10 .docx sin etiquetas {{ pendientes
    zip_dl = client.get(res["zip_download_url"])
    assert zip_dl.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_dl.content), "r") as z_lote:
        nombres = z_lote.namelist()
        assert len(nombres) == 10
        for nombre_docx in nombres:
            with zipfile.ZipFile(io.BytesIO(z_lote.read(nombre_docx)), "r") as z_doc:
                doc_xml = z_doc.read("word/document.xml").decode("utf-8")
                assert "{{" not in doc_xml
                assert "}}" not in doc_xml
