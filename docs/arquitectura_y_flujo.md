# Arquitectura y Flujo del Sistema de Generación Automática de Documentos Jurídicos con IA-NLP

> Documento técnico de referencia para los entregables del curso **Aprendizaje Profundo**, aplicado a un entorno de gestión documental jurídica.

---

## 1. Arquitectura General por Capas

El sistema implementa una arquitectura desacoplada en cuatro capas principales:

1. **Presentación (Frontend Dashboard):** React + TypeScript + Vite + Tailwind CSS. Consume la API REST `/api/v1/*`, muestra KPIs de PostgreSQL, permite previsualizar metadatos y `.txt`, muestra progreso en 4 etapas vía SSE y descarga el `.docx` resultante.
2. **Orquestación y Servicios (Backend FastAPI):**
   - `app/core/config.py`: Configuración centralizada por `.env` (`pydantic-settings`).
   - `app/db/`: Motor SQLAlchemy 2.0 + `psycopg` con modelos `TipoPlantilla`, `Documento` e `HistorialGeneracion`.
   - `app/repositories/documento_repo.py`: Consultas SQL parametrizadas con `JOIN` explícito y agregaciones para el Dashboard.
   - `app/services/txt_reader.py`: Lectura y validación estricta UTF-8 de `data/textos/{codigo}.txt` (`TxtNotFoundError`, `TxtEmptyError`, `TxtEncodingError`).
   - `app/services/llm_service.py`: Singleton `Qwen/Qwen3-1.7B` (`transformers` + `torch`), `enable_thinking=False`, 2 prompts independientes por tipo de plantilla, limpieza y control de calidad con reintentos (`MAX_RETRIES`).
   - `app/services/docx_service.py`: Mapeo exacto para las 5 plantillas oficiales, renderizado con `docxtpl` + `Listing()`, preservación del membrete y verificación post-renderizado de cero etiquetas `{{` pendientes.
3. **Persistencia (PostgreSQL 16):** Contenedor Docker (`docker-compose.yml`) inicializado automáticamente con `db/init.sql` y ampliado a los 15 casos reales mediante `scripts/seed_from_excel.py`.
4. **Motor NLP Local:** `Qwen/Qwen3-1.7B` en `float16` (CUDA) o `float32` (CPU).

---

## 2. Modelo Relacional de PostgreSQL (Diagrama ER)

```mermaid
erDiagram
    tipos_plantilla ||--o{ documentos : "clasifica"
    documentos ||--o{ historial_generaciones : "registra"

    tipos_plantilla {
        SERIAL id PK
        VARCHAR clave UK "VEH | CN | JUD | ARR | ADM"
        VARCHAR nombre
        VARCHAR archivo_docx
        TEXT prompt_seccion1_rol
        TEXT prompt_seccion2_rol
    }

    documentos {
        VARCHAR codigo PK "Ej. VEH-2026-001"
        INTEGER tipo_plantilla_id FK
        VARCHAR titulo_asunto
        VARCHAR solicitante
        VARCHAR contraparte_destinatario
        VARCHAR abogado_responsable
        VARCHAR colegiatura
        VARCHAR lugar_fecha
        JSONB datos_especificos
        TIMESTAMP created_at
    }

    historial_generaciones {
        SERIAL id PK
        VARCHAR documento_codigo FK
        BOOLEAN modo_ia
        NUMERIC tiempo_segundos
        VARCHAR estado "EXITOSO | ERROR"
        TEXT mensaje_error
        VARCHAR archivo_salida
        TIMESTAMP created_at
    }
```

---

## 3. Diagrama de Flujo del Pipeline Obligatorio

```mermaid
flowchart TD
    A["Usuario / Dashboard React"] -->|"1. Ingresa código (ej. VEH-2026-001)"| B["FastAPI /api/v1/documentos/{codigo}/generar"]
    B --> C["PostgreSQL: JOIN documentos + tipos_plantilla"]
    C -->|"No existe"| E404["HTTP 404: Código no encontrado"]
    C -->|"Existe"| D["txt_reader.py: Leer data/textos/{codigo}.txt"]
    D -->|"Faltante / Vacío / No UTF-8"| E422["HTTP 422: Error controlado de .txt"]
    D -->|"UTF-8 válido"| F{"USE_AI = true?"}
    F -->|"false (Entregable 1)"| G["generar_secciones_base()"]
    F -->|"true (Entregable 2)"| H1["Prompt 1 Independiente -> Qwen/Qwen3-1.7B"]
    F -->|"true (Entregable 2)"| H2["Prompt 2 Independiente -> Qwen/Qwen3-1.7B"]
    H1 --> Q1["Control de Calidad 1: sin think/markdown/CJK/inglés + MAX_RETRIES"]
    H2 --> Q2["Control de Calidad 2: sin think/markdown/CJK/inglés + MAX_RETRIES"]
    G --> I["docx_service.py: docxtpl + Listing(texto1, texto2)"]
    Q1 --> I
    Q2 --> I
    I --> V["Validación post-render: 0 etiquetas {{ pendientes + membrete intacto"]
    V --> R["Registrar auditoría en historial_generaciones"]
    R --> OUT["Devolver .docx descargable (Content-Disposition: attachment)"]
```

---

## 4. Mapeo Exacto de las 5 Plantillas Oficiales (Jinja2 + `docxtpl`)

Las plantillas usan párrafos y conservan su estructura de pie de página institucional (`word/footer1.xml`).

| Clave | Prefijo | Plantilla `.docx` | Variables de Encabezado / Cuerpo Estático (`datos_especificos` JSONB) | Variables Generadas por `Qwen/Qwen3-1.7B` (`Listing()`) |
|---|---|---|---|---|
| `VEH` | `VEH-2026-xxx` | `01_plantilla_minuta_compraventa_vehicular.docx` | `vendedor.{nombre, dni, estado_civil, domicilio}`, `comprador.{nombre, dni, estado_civil, domicilio}`, `vehiculo.{placa, partida, marca_modelo, anio, color, combustible, motor, serie}`, `operacion.{moneda, precio, precio_letras, medio_pago, asume_gastos}`, `abogado.{nombre, colegiatura}`, `lugar_fecha` | `texto.texto1` (Antecedentes, estado y saneamiento) / `texto.texto2` (Pago, constancia bancaria y entrega) |
| `CN` | `CN-2026-xxx` | `02_plantilla_carta_notarial_requerimiento.docx` | `lugar_fecha`, `destinatario.{nombre, direccion}`, `carta.{asunto, referencia, monto_obligacion, plazo_dias, lugar_pago}`, `remitente.{nombre, documento, domicilio}`, `abogado.{nombre, colegiatura}` | `texto.texto1` (Exposición de hechos e incumplimiento) / `texto.texto2` (Apercibimiento legal expreso) |
| `JUD` | `JUD-2026-xxx` | `03_plantilla_escrito_judicial_apelacion.docx` | `expediente.{numero, especialista, num_escrito, sumilla}`, `destinatario.juzgado_sala`, `partes.{solicitante, materia, contraparte}`, `apelacion.{res_concesorio, fecha_concesorio, res_impugnada, fecha_impugnada}`, `abogado.{nombre, colegiatura}`, `lugar_fecha` | `texto.texto1` (II. Fundamentos de hecho y defensa técnica) / `texto.texto2` (III. Fundamentación jurídica) |
| `ARR` | `ARR-2026-xxx` | `04_plantilla_contrato_arrendamiento_inmueble.docx` | `arrendador.{nombre, dni, domicilio}`, `arrendatario.{nombre, dni, domicilio}`, `inmueble.{direccion, partida, uso}`, `contrato.{plazo, fecha_inicio, fecha_fin, renta, garantia}`, `lugar_fecha` | `texto.texto1` (Cláusula Segunda: uso, servicios y obligaciones) / `texto.texto2` (Cláusula Tercera: penalidades, resolución y allanamiento Ley 30201) |
| `ADM` | `ADM-2026-xxx` | `05_plantilla_solicitud_administrativa_entidad.docx` | `tramite.{sumilla, referencia, anexo_1, anexo_2}`, `entidad.{cargo_destinatario, nombre_entidad}`, `administrado.{nombre, documento, domicilio, telefono, correo}`, `lugar_fecha` | `texto.texto1` (I. Petitorio y fundamentos de hecho) / `texto.texto2` (II. Sustento legal TUO Ley 27444 y requerimiento) |

---

## 5. Diseño de los 2 Prompts Independientes y Control de Calidad (`Qwen/Qwen3-1.7B`)

Cada documento ejecuta **dos llamadas independientes** con `tokenizer.apply_chat_template(..., enable_thinking=False)` y `max_new_tokens=280`:

- **Prompt 1 (`texto.texto1`):** Asume el rol especialista para la primera sección sustantiva (antecedentes/saneamiento en `VEH`, hechos e incumplimiento en `CN`, fundamentos de hecho en `JUD`, uso y servicios en `ARR`, petitorio y hechos en `ADM`).
- **Prompt 2 (`texto.texto2`):** Asume el rol especialista para la segunda sección diferenciada (pago bancarizado y entrega en `VEH`, apercibimiento en `CN`, base normativa en `JUD`, penalidades y allanamiento futuro en `ARR`, sustento legal TUO Ley 27444 en `ADM`), prohibiendo explícitamente repetir hechos de la Sección 1.

### Reglas de Control de Calidad Obligatorias
1. **Limpieza (`limpiar_salida`):**
   - Elimina bloques `<think>...</think>` (cerrados o truncados).
   - Elimina prefijos conversacionales (`"Aquí tienes:"`, `"Claro:"`, `"Por supuesto:"`, etc.).
   - Elimina formato markdown (`**`, `__`, `` ` ``, encabezados `#`), viñetas (`-`, `*`, `•`) y comillas externas envolventes.
   - Recorta a los límites máximos (`LLM_MAX_WORDS=260`, `LLM_MAX_CHARS=1800`) respetando el cierre de la última oración completa.
2. **Validación (`validar_salida`):**
   - Verifica longitud mínima (`LLM_MIN_CHARS=90`) y máxima.
   - Verifica idioma español mediante stopwords castellanas y rechaza textos en inglés o caracteres asiáticos (CJK).
   - Rechaza residuos de `<think>` o metatexto de asistente IA.
3. **Reintentos (`MAX_RETRIES=2`):**
   - Si una salida falla validación o lanza excepción, reintenta automáticamente incrementando ligeramente la temperatura; si agota los intentos lanza `LLMGenerationError` (HTTP `500`) y lo registra en `historial_generaciones`.

---

## 6. Resumen de Pruebas Automatizadas (`pytest`)

| Archivo de Prueba | Cobertura Verificada |
|---|---|
| `backend/tests/test_txt_reader.py` | Lectura UTF-8 válida, archivo inexistente (`TxtNotFoundError`), 0 bytes y solo espacios (`TxtEmptyError`), Latin-1 corrupto y bytes nulos (`TxtEncodingError`), path traversal (`TxtInvalidCodeError`). |
| `backend/tests/test_llm_service.py` | Prompts independientes y diferenciados para las 5 plantillas, limpieza de `<think>`/`**`/viñetas/comillas/prefijos, rechazo de inglés/CJK/corto, reintentos con mock y `LLMGenerationError` al agotar `MAX_RETRIES`. |
| `backend/tests/test_docx_service.py` | Renderizado de las 5 plantillas oficiales con `Listing()`, preservación del membrete (`footer1.xml`) y verificación de cero etiquetas `{{` / `}}` pendientes. |
| `backend/tests/test_api.py` | `GET /api/v1/health`, `GET /api/v1/documentos`, `GET /api/v1/documentos/{codigo}` (`200`, `404`, `422`), `POST /api/v1/documentos/{codigo}/generar` (`200` con `Content-Disposition: attachment` y registro en historial) y `GET /api/v1/dashboard/stats`. |

---

## 7. Limitaciones y Trabajo Futuro

- **Limitaciones actuales:**
  - En hardware con GPU de 4–6 GB VRAM compartida con pantalla WDDM, la ejecución de `Qwen/Qwen3-1.7B` en `float16` puede activar respaldo automático a CPU (`float32`), incrementando el tiempo por sección.
  - Los anexos fotográficos o firmas manuscritas escaneadas no se incrustan automáticamente en estas 5 plantillas oficiales de párrafos puros.
- **Trabajo futuro:**
  - Soporte de cuantización 4-bit (`bitsandbytes` / GGUF vía `llama.cpp`) para reducir VRAM por debajo de 1.8 GB.
  - Formulario de alta directa de nuevos documentos desde el Dashboard con generación automática del `.txt` y conversión opcional `.docx -> .pdf` vía LibreOffice headless.
