# Sistema de Generación Automática de Documentos Jurídicos con IA-NLP

Sistema integral para la generación automática de documentos legales en formato Word (`.docx`) a partir de registros en **PostgreSQL**, archivos de cuerpo en texto plano (`.txt`), inferencia local con **Qwen/Qwen3-1.7B** (HuggingFace Transformers + PyTorch), motor de plantillas **docxtpl + Jinja2** y **Dashboard interactivo en React + TypeScript + Tailwind CSS**.

Proyecto académico para generar documentos jurídicos a partir de datos estructurados y plantillas.

Por seguridad, el repositorio no incluye expedientes, documentos de clientes, archivos Excel con datos, firmas, evidencias ni bases de datos locales. Proporciona tus propios archivos localmente antes de ejecutar las tareas de carga o generación.

---

## Estructura del Proyecto

```text
├── db/
│   └── schema.sql                   # Esquema PostgreSQL 16 y catálogo de tipos, sin expedientes de muestra
├── docker-compose.yml               # Servicio PostgreSQL 16 con schema.sql automático
├── plantillas/
│   ├── plantillas_word/             # Plantillas locales (no incluidas)
│   └── datos_excel/                 # Archivos Excel locales (no incluidos)
├── data/                            # Textos fuente locales (no incluidos)
├── backend/
│   ├── .env.example                 # Ejemplo de variables de entorno
│   ├── requirements.txt             # Dependencias Python
│   ├── app/
│   │   ├── core/config.py           # Configuración pydantic-settings
│   │   ├── db/database.py, models.py# SQLAlchemy 2.0 + psycopg
│   │   ├── schemas/documento.py     # Modelos Pydantic v2
│   │   ├── repositories/documento_repo.py # Consultas parametrizadas con JOIN
│   │   ├── services/
│   │   │   ├── txt_reader.py        # Lector robusto .txt (422 ante faltante/vacío/encoding)
│   │   │   ├── llm_service.py       # Qwen/Qwen3-1.7B singleton, 2 prompts, QC y reintentos
│   │   │   └── docx_service.py      # Renderizado docxtpl + Listing() + verificación sin {{
│   │   ├── api/v1/routes.py         # Endpoints REST v1 + SSE progreso + Dashboard stats
│   │   └── main.py                  # FastAPI + lifespan
│   └── tests/                       # Suite pytest + TestClient
├── frontend/                        # Dashboard React + TypeScript + Vite + Tailwind CSS
├── scripts/
│   ├── seed_from_excel.py           # Carga los Excel proporcionados localmente y crea archivos .txt
│   └── generar_evidencias.py        # Genera muestras en evidencias/entregable1 y entregable2
└── docs/
    └── arquitectura_y_flujo.md      # Diagramas ER/Flujo Mermaid, prompts y pruebas
```

---

## 1. Requisitos Previos

- **Python 3.13** (recomendado `3.11`–`3.13`)
- **Node.js 20+** y `npm`
- **Docker Desktop** (para levantar PostgreSQL 16 con `docker-compose.yml`)
- GPU NVIDIA con CUDA (opcional; si no hay VRAM suficiente, el backend usa CPU `float32` automáticamente)

---

## 2. Configuración Inicial

### 2.1 Variables de entorno (`backend/.env`)

Copie `backend/.env.example` a `backend/.env` y ajuste según el entregable:

```env
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/documentos_juridicos
USE_AI=false
MODEL_NAME=Qwen/Qwen3-1.7B
MAX_NEW_TOKENS=280
MAX_RETRIES=2
PLANTILLAS_DIR=../plantillas/plantillas_word
TEXTOS_DIR=../data/textos
OUTPUT_DIR=../outputs
```

- **Entregable 1 (40 %):** `USE_AI=false`
- **Entregable 2 (60 %):** `USE_AI=true`

### 2.2 Levantar PostgreSQL 16 (`db/schema.sql`)

```powershell
docker compose up -d postgres
```

Al iniciar por primera vez, `db/schema.sql` crea las tablas `tipos_plantilla`, `documentos` y `historial_generaciones`, e inserta el catálogo de tipos de plantilla. No se incluyen expedientes ni datos personales de muestra.

### 2.3 Entorno virtual del Backend y Carga de los 15 Excel

```powershell
cd backend
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cd ..
```

Coloca tus archivos Excel en `plantillas/datos_excel/` localmente y luego ejecuta el cargador para insertar esos registros en PostgreSQL y generar los archivos `data/textos/{codigo}.txt`:

```powershell
.\backend\.venv\Scripts\python.exe scripts\seed_from_excel.py
```

*(Si deseas generar únicamente los `.txt` sin conectar a PostgreSQL, ejecuta `.\backend\.venv\Scripts\python.exe scripts\seed_from_excel.py --solo-textos`.)*

---

## 3. Ejecución del Sistema

### 3.1 Backend FastAPI

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Documentación interactiva Swagger disponible en: `http://127.0.0.1:8000/docs`

### 3.2 Frontend Dashboard (React + TypeScript + Tailwind CSS)

```powershell
cd frontend
npm install
npm run dev
```

Abrir en el navegador: `http://localhost:5173`

También puede iniciar PostgreSQL, Backend y Frontend en un solo paso ejecutando:

```powershell
.\scripts\iniciar_sistema.ps1
```

---

## 4. Pruebas Automatizadas (`pytest`)

```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

Incluye pruebas unitarias de `txt_reader.py`, control de calidad/reintentos de `llm_service.py`, renderizado de las 5 plantillas en `docx_service.py` y pruebas de integración de los endpoints `/api/v1/*` (`404`, `422`, `200`).

---

## 5. Generación de Evidencias Oficiales

- **Entregable 1 (3 documentos de muestra con `USE_AI=false`):**

```powershell
.\backend\.venv\Scripts\python.exe scripts\generar_evidencias.py --modo entregable1
```

Salida en `evidencias/entregable1/`.

- **Entregable 2 (5 documentos completos, 1 por cada tipo de plantilla, con `Qwen/Qwen3-1.7B`):**

```powershell
.\backend\.venv\Scripts\python.exe scripts\generar_evidencias.py --modo entregable2
```

Salida en `evidencias/entregable2/`.
