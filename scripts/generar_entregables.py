"""
Script ejecutor de extremo a extremo para generar:
  - Entregable 1: 3 informes .docx base (sin IA) en outputs/entregable1/
  - Entregable 2: 6 informes .docx completos con Qwen/Qwen3-1.7B en outputs/entregable2/
Guarda además las métricas reales observadas en outputs/metricas_ejecucion.json.
"""

import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.main import _ejecutar_pipeline_informe  # noqa: E402
from app.services.llm_service import llm_service  # noqa: E402

CODIGOS_ENTREGABLE_1 = ["INF-2026-001", "INF-2026-002", "INF-2026-003"]
CODIGOS_ENTREGABLE_2 = [
    "INF-2026-001",
    "INF-2026-002",
    "INF-2026-003",
    "INF-2026-004",
    "INF-2026-005",
    "INF-2026-006",
]


def main() -> None:
    out_e1 = PROJECT_ROOT / "outputs" / "entregable1"
    out_e2 = PROJECT_ROOT / "outputs" / "entregable2"
    out_e1.mkdir(parents=True, exist_ok=True)
    out_e2.mkdir(parents=True, exist_ok=True)

    metricas: dict = {"entregable1": [], "entregable2": []}

    print("=== ENTREGABLE 1: Generando 3 informes base (sin IA) ===")
    for cod in CODIGOS_ENTREGABLE_1:
        resp, path = _ejecutar_pipeline_informe(cod, usar_ia=False, output_dir=out_e1)
        print(f"  [E1] {cod} -> {path.name} ({resp.tiempo_segundos} s)")
        metricas["entregable1"].append(
            {
                "codigo": cod,
                "archivo": path.name,
                "tamano_bytes": path.stat().st_size,
                "tiempo_seg": resp.tiempo_segundos,
            }
        )

    print("\n=== ENTREGABLE 2: Cargando modelo Qwen/Qwen3-1.7B ===")
    t0 = time.perf_counter()
    llm_service.load_model()
    carga_seg = round(time.perf_counter() - t0, 2)
    print(f"  Modelo cargado en {carga_seg} s sobre dispositivo: {llm_service.device}")
    metricas["carga_modelo_seg"] = carga_seg
    metricas["dispositivo_ia"] = llm_service.device

    print("\n=== ENTREGABLE 2: Generando 6 informes completos con Qwen/Qwen3-1.7B ===")
    for cod in CODIGOS_ENTREGABLE_2:
        resp, path = _ejecutar_pipeline_informe(cod, usar_ia=True, output_dir=out_e2)
        print(f"  [E2] {cod} -> {path.name} ({resp.tiempo_segundos} s)")
        metricas["entregable2"].append(
            {
                "codigo": cod,
                "titulo": resp.encabezado.titulo,
                "area": resp.encabezado.area,
                "archivo": path.name,
                "tamano_bytes": path.stat().st_size,
                "tiempo_seg": resp.tiempo_segundos,
                "conclusiones": resp.conclusiones,
                "recomendaciones": resp.recomendaciones,
            }
        )

    metrics_path = PROJECT_ROOT / "outputs" / "metricas_ejecucion.json"
    metrics_path.write_text(json.dumps(metricas, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nMétricas guardadas en: {metrics_path}")


if __name__ == "__main__":
    main()
