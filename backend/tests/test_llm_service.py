"""Pruebas unitarias para app.services.llm_service (prompts, limpieza, idioma y reintentos)."""

import pytest

from app.services.llm_service import (
    LLMGenerationError,
    LLMService,
    PROMPT_SPECS,
    construir_prompt_seccion1,
    construir_prompt_seccion2,
    limpiar_salida,
    validar_salida,
)


def _doc_ctx(clave: str = "VEH") -> dict:
    return {
        "codigo": f"{clave}-2026-001",
        "tipo_clave": clave,
        "tipo_nombre": "Documento Jurídico de Prueba",
        "titulo_asunto": "Asunto de prueba legal",
        "solicitante": "Solicitante de prueba",
        "contraparte_destinatario": "Contraparte de prueba",
        "abogado_responsable": "Abogado de prueba",
        "colegiatura": "Colegiatura de prueba",
        "lugar_fecha": "Puno, 16 de diciembre de 2026",
    }


@pytest.mark.parametrize("clave", list(PROMPT_SPECS.keys()))
def test_dos_prompts_independientes_por_plantilla(clave: str) -> None:
    ctx = _doc_ctx(clave)
    cuerpo = "Contenido base del expediente para redactar las dos secciones."
    p1 = construir_prompt_seccion1(ctx, clave, cuerpo)
    p2 = construir_prompt_seccion2(ctx, clave, cuerpo)
    assert p1 != p2
    assert p1[0]["content"] != p2[0]["content"]
    assert "SECCIÓN 1" in p1[1]["content"]
    assert "SECCIÓN 2" in p2[1]["content"]


def test_limpieza_think_markdown_vinetas_comillas_y_prefijos() -> None:
    bruto = (
        '<think>Razonamiento interno que debe desaparecer</think>\n'
        'Aquí tienes:\n'
        '"### Sección:\n'
        '- **El vendedor** declara que el vehículo se encuentra libre de gravámenes y cargas en SUNARP.\n'
        '• Asimismo, se obliga al saneamiento legal conforme al Código Civil peruano."'
    )
    limpio = limpiar_salida(bruto)
    assert "<think>" not in limpio
    assert "**" not in limpio
    assert "Aquí tienes" not in limpio
    assert not limpio.startswith('"')
    assert not limpio.endswith('"')
    assert not limpio.startswith("-")
    assert "El vendedor declara" in limpio


def test_validacion_rechaza_ingles_chino_y_texto_corto() -> None:
    ok_en, _ = validar_salida(
        "The seller declares that the vehicle is free of liens and mortgages in accordance with the Peruvian Civil Code."
    )
    assert not ok_en

    ok_cjk, _ = validar_salida(
        "El vendedor declara que el vehículo está libre de gravámenes 中文 según el Código Civil del Perú."
    )
    assert not ok_cjk

    ok_short, _ = validar_salida("Texto breve.")
    assert not ok_short


def test_validacion_acepta_espanol_formal() -> None:
    texto = (
        "El vendedor declara bajo fe de ley que el vehículo automotor se encuentra completamente libre "
        "de gravámenes, medidas cautelares y papeletas de tránsito impagas, obligándose al saneamiento "
        "por evicción y vicios ocultos conforme al Código Civil peruano."
    )
    ok, motivo = validar_salida(texto)
    assert ok, motivo


def test_reintento_exitoso_en_ambas_secciones_y_error_si_falla(monkeypatch: pytest.MonkeyPatch) -> None:
    svc = LLMService()
    respuestas = iter(
        [
            "   ",  # Falla sec1 intento 1 (vacío)
            "The vehicle is free of liens.",  # Falla sec1 intento 2 (inglés)
            (
                "El vendedor declara que el vehículo automotor se encuentra libre de gravámenes, "
                "cargas y papeletas de tránsito pendientes, obligándose al saneamiento de ley."
            ),
            (
                "El pago total ha sido verificado mediante transferencia bancaria y el comprador "
                "recibe las llaves y tarjeta de identificación vehicular asumiendo responsabilidad."
            ),
        ]
    )
    monkeypatch.setattr(svc, "_infer", lambda messages, temperature: next(respuestas))
    t1, t2 = svc.generar_dos_secciones(_doc_ctx("VEH"), "VEH", "Cuerpo base")
    assert "libre de gravámenes" in t1
    assert "transferencia bancaria" in t2

    # Agotar MAX_RETRIES debe lanzar LLMGenerationError
    monkeypatch.setattr(svc, "_infer", lambda messages, temperature: "short invalid")
    with pytest.raises(LLMGenerationError):
        svc.generar_dos_secciones(_doc_ctx("VEH"), "VEH", "Cuerpo base")
