"""
Punto de entrada principal de la aplicación FastAPI.
Configura lifespan (precarga singleton Qwen/Qwen3-1.7B cuando USE_AI=true),
CORS y montaje del router /api/v1.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.routes import router as v1_router
from app.core.config import settings
from app.services.llm_service import llm_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Inicia la precarga del singleton Qwen/Qwen3-1.7B al arranque si USE_AI=true sin bloquear HTTP."""
    if settings.USE_AI:
        logger.info("USE_AI=true -> Iniciando precarga de %s en segundo plano...", settings.MODEL_NAME)
        llm_service.preload_async()
    else:
        logger.info("USE_AI=false -> Modo Entregable 1 (sin carga de modelo neuronal).")
    yield


app = FastAPI(
    title="Sistema de Generación Automática de Documentos Jurídicos con IA-NLP",
    description=(
        "API REST modular en FastAPI + PostgreSQL + docxtpl + Qwen/Qwen3-1.7B "
        "para las 5 plantillas oficiales del Estudio Jurídico."
    ),
    version="3.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(v1_router)


@app.get("/", tags=["Sistema"])
def root() -> dict[str, str]:
    return {
        "servicio": "Generador de Documentos Jurídicos IA-NLP",
        "version": "3.0.0",
        "docs": "/docs",
        "health": "/api/v1/health",
    }
