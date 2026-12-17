"""
Servicio de inferencia local con Qwen/Qwen3-1.7B (HuggingFace transformers + torch).

Características:
  - Singleton cargado en lifespan de FastAPI cuando USE_AI=true (float16 CUDA / float32 CPU).
  - enable_thinking=False en tokenizer.apply_chat_template.
  - Dos prompts completamente independientes por cada una de las 5 plantillas oficiales.
  - Control de calidad obligatorio: longitud máxima, idioma español, limpieza de <think>,
    markdown, viñetas, comillas externas y prefijos conversacionales, con reintento automático.
"""

from __future__ import annotations

import logging
import os
import re
import threading
from dataclasses import dataclass
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)

SPANISH_STOPWORDS = {
    "de", "la", "el", "en", "y", "a", "los", "las", "del", "se", "por",
    "con", "para", "un", "una", "que", "su", "al", "es", "como", "sobre",
    "ante", "mediante", "conforme", "cual", "dicho", "presente", "entre",
}

ENGLISH_MARKERS = {
    "the", "and", "that", "this", "with", "from", "based", "here", "following",
    "contract", "agreement", "court", "please", "should", "must", "would",
}

UNWANTED_PHRASES = (
    "como modelo de lenguaje",
    "como asistente de ia",
    "aquí tienes",
    "a continuación se presenta",
    "claro, aquí",
    "por supuesto, aquí",
    "the user",
    "based on the provided",
    "here is the",
)

CONVERSATIONAL_PREFIX_RE = re.compile(
    r"^\s*(?:s[íi][,.]?\s*)?(?:"
    r"claro(?:,|\.)?\s*(?:aqu[íi]\s+(?:tienes|est[áa]|se\s+presenta|le\s+presento))?"
    r"|por\s+supuesto(?:,|\.)?"
    r"|aqu[íi]\s+(?:tienes|est[áa]|presento|le\s+presento|se\s+detalla|se\s+presenta)"
    r"|a\s+continuaci[óo]n(?:\s+se\s+(?:presenta|redacta|detalla))?"
    r"|seg[úu]n\s+lo\s+solicitado"
    r"|con\s+(?:mucho\s+)?gusto"
    r")[^\n:]{0,140}[:.\-]\s*\n*",
    flags=re.IGNORECASE,
)


class LLMGenerationError(Exception):
    """Se lanza cuando Qwen/Qwen3-1.7B falla o no supera control de calidad tras MAX_RETRIES."""


@dataclass(frozen=True)
class PromptSpec:
    etiqueta_sec1: str
    etiqueta_sec2: str
    rol_sec1: str
    instruccion_sec1: str
    rol_sec2: str
    instruccion_sec2: str


PROMPT_SPECS: dict[str, PromptSpec] = {
    "VEH": PromptSpec(
        etiqueta_sec1="SEGUNDO.- Antecedentes, Estado del Vehículo y Saneamiento",
        etiqueta_sec2="TERCERO.- Precisiones de Pago, Constancia y Entrega",
        rol_sec1=(
            "Eres un abogado civilista y notarial peruano especialista en compraventa vehicular. "
            "Redacta únicamente el texto formal de la cláusula SEGUNDO (antecedentes de propiedad, estado de conservación, "
            "inexistencia de cargas/gravámenes/papeletas y obligación de saneamiento de ley conforme al Código Civil peruano)."
        ),
        instruccion_sec1=(
            "Redacta en 1 o 2 párrafos formales de minuta notarial la cláusula sobre antecedentes, situación registral, "
            "estado físico/mecánico, inexistencia de gravámenes o multas y saneamiento legal del vehículo. "
            "No incluyas título de cláusula, viñetas ni formato markdown. Extensión: 70 a 130 palabras en español."
        ),
        rol_sec2=(
            "Eres un abogado civilista y notarial peruano. Redacta únicamente el complemento de la cláusula TERCERO "
            "sobre oportunidad de cancelación del precio, validez probatoria del comprobante/voucher bancario, "
            "entrega inmediata del vehículo, llaves y tarjeta de propiedad, y transferencia de responsabilidad."
        ),
        instruccion_sec2=(
            "Redacta en 1 o 2 párrafos formales el complemento contractual sobre acreditación del pago bancarizado, "
            "entrega física y documental del vehículo y asunción de responsabilidad civil/administrativa desde la entrega. "
            "No repitas antecedentes ni el precio en cifras ya consignado; sin viñetas ni markdown. Extensión: 65 a 120 palabras en español."
        ),
    ),
    "CN": PromptSpec(
        etiqueta_sec1="Exposición Formal de Hechos e Incumplimiento",
        etiqueta_sec2="Apercibimiento Legal y Acciones Posteriores",
        rol_sec1=(
            "Eres un abogado civilista y litigante en Perú. Redacta únicamente la exposición formal de hechos, "
            "antecedente contractual y detalle del incumplimiento dentro de una Carta Notarial de requerimiento."
        ),
        instruccion_sec1=(
            "Redacta en 2 párrafos formales dirigidos en segunda persona ('usted') la relación de hechos, el origen de la obligación, "
            "el vencimiento del plazo pactado y el requerimiento formal de cumplimiento. Sin viñetas ni markdown. Extensión: 75 a 130 palabras en español."
        ),
        rol_sec2=(
            "Eres un abogado litigante en Perú. Redacta únicamente el párrafo de APERCIBIMIENTO LEGAL de una Carta Notarial, "
            "precisando las acciones judiciales o extrajudiciales, resolución contractual, indemnización, costas y costos."
        ),
        instruccion_sec2=(
            "Redacta un párrafo contundente y formal de apercibimiento legal indicando qué acciones legales (conciliación, "
            "demanda judicial, desalojo o resolución de pleno derecho del art. 1429 CC según corresponda) se iniciarán si persiste el incumplimiento. "
            "No repitas los hechos ni el monto ya detallado. Sin viñetas ni markdown. Extensión: 65 a 120 palabras en español."
        ),
    ),
    "JUD": PromptSpec(
        etiqueta_sec1="II. Fundamentos de Hecho y Defensa Técnica",
        etiqueta_sec2="III. Fundamentación Jurídica",
        rol_sec1=(
            "Eres un abogado procesalista peruano. Redacta únicamente la sección II (FUNDAMENTOS DE HECHO Y DEFENSA TÉCNICA) "
            "de un escrito judicial de absolución de traslado de apelación, refutando los agravios del apelante con base en los hechos del caso."
        ),
        instruccion_sec1=(
            "Redacta en 2 párrafos numerados (2.1. y 2.2.) los argumentos fácticos y probatorios que desvirtúan el recurso de apelación "
            "y acreditan que la resolución impugnada fue emitida con arreglo a los actuados. Sin markdown ni viñetas. Extensión: 80 a 140 palabras en español."
        ),
        rol_sec2=(
            "Eres un abogado procesalista peruano. Redacta únicamente la sección III (FUNDAMENTACIÓN JURÍDICA) "
            "citando de forma precisa las normas constitucionales, sustantivas y procesales pertinentes al caso y concluyendo por la confirmación de la recurrida."
        ),
        instruccion_sec2=(
            "Redacta en 2 párrafos numerados (3.1. y 3.2.) el sustento normativo y jurisprudencial aplicable al caso, "
            "solicitando al Colegiado Superior declarar infundada la apelación y confirmar la resolución impugnada. "
            "No repitas los hechos narrados en la sección II. Sin markdown ni viñetas. Extensión: 75 a 130 palabras en español."
        ),
    ),
    "ARR": PromptSpec(
        etiqueta_sec1="Cláusula Segunda.- Uso, Servicios y Obligaciones",
        etiqueta_sec2="Cláusula Tercera.- Penalidades, Resolución y Allanamiento Futuro",
        rol_sec1=(
            "Eres un abogado especialista en derecho inmobiliario en Perú. Redacta únicamente la CLÁUSULA SEGUNDA de un contrato de arrendamiento "
            "sobre destino exclusivo del inmueble, prohibición de subarrendamiento, pago oportuno de servicios públicos, arbitrios, conservación y mejoras."
        ),
        instruccion_sec1=(
            "Redacta en 2 párrafos contractuales formales las obligaciones de uso exclusivo, conservación, prohibición de subarriendo/cesión, "
            "régimen de mejoras y pago puntual de servicios básicos y arbitrios municipales por parte de EL ARRENDATARIO. "
            "Sin título repetido, viñetas ni markdown. Extensión: 80 a 140 palabras en español."
        ),
        rol_sec2=(
            "Eres un abogado inmobiliario peruano. Redacta únicamente la CLÁUSULA TERCERA de un contrato de arrendamiento "
            "sobre causales de resolución por falta de pago (artículo 1697 del Código Civil), penalidad por mora o retardo en la devolución "
            "y cláusula expresa de allanamiento futuro conforme a la Ley N.° 30201."
        ),
        instruccion_sec2=(
            "Redacta en 2 párrafos contractuales las causales de resolución automática o notarial del contrato, la penalidad aplicable por retardo "
            "en la restitución y el sometimiento expreso de EL ARRENDATARIO a la cláusula de allanamiento a futuro de la Ley N.° 30201. "
            "No repitas las obligaciones de la cláusula segunda. Sin viñetas ni markdown. Extensión: 80 a 140 palabras en español."
        ),
    ),
    "ADM": PromptSpec(
        etiqueta_sec1="I. Petitorio y Fundamentos de Hecho",
        etiqueta_sec2="II. Sustento Legal y Requerimiento Administrativo",
        rol_sec1=(
            "Eres un abogado especialista en derecho administrativo peruano. Redacta únicamente la sección I (PETITORIO Y FUNDAMENTOS DE HECHO) "
            "de una solicitud administrativa dirigida a una entidad pública del Perú."
        ),
        instruccion_sec1=(
            "Redacta en 2 párrafos formales el petitorio concreto y la exposición ordenada de los antecedentes de hecho que sustentan el trámite "
            "administrativo, identificando el bien, papeleta o partida de referencia. Sin títulos repetidos, viñetas ni markdown. Extensión: 75 a 130 palabras en español."
        ),
        rol_sec2=(
            "Eres un abogado administrativista peruano. Redacta únicamente la sección II (SUSTENTO LEGAL Y REQUERIMIENTO ADMINISTRATIVO) "
            "invocando el TUO de la Ley N.° 27444 y la normativa especial aplicable al trámite, solicitando atención dentro del plazo legal."
        ),
        instruccion_sec2=(
            "Redacta en 2 párrafos formales el amparo normativo aplicable (TUO de la Ley N.° 27444 y normas sectoriales del caso) "
            "y el requerimiento formal a la autoridad administrativa para que resuelva conforme a derecho dentro del plazo TUPA/legal. "
            "Sin repetir el relato fáctico ni usar markdown. Extensión: 70 a 125 palabras en español."
        ),
    ),
}


def limpiar_salida(texto: str, seccion_hint: str = "") -> str:
    """
    Limpia el texto generado por Qwen3-1.7B:
      - Elimina bloques <think>...</think> (cerrados o truncados).
      - Elimina prefijos conversacionales ('Aquí tienes:', 'Claro:', etc.).
      - Elimina markdown (**negritas**, __subrayado__, `código`, ### encabezados).
      - Elimina viñetas iniciales (-, *, •) al comienzo de cada línea.
      - Elimina comillas externas envolventes.
      - Recorta al límite máximo de caracteres y palabras respetando cierre de oración.
    """
    if not texto:
        return ""

    # 1. Eliminar bloques <think>...</think>
    limpio = re.sub(r"<think>.*?</think>", "", texto, flags=re.DOTALL | re.IGNORECASE)
    limpio = re.sub(r"<think>.*$", "", limpio, flags=re.DOTALL | re.IGNORECASE)
    limpio = re.sub(r"</?think>", "", limpio, flags=re.IGNORECASE)

    # 2. Eliminar bloques de código markdown si aparecieran
    limpio = re.sub(r"^```[a-zA-Z]*\s*", "", limpio.strip())
    limpio = re.sub(r"\s*```$", "", limpio)

    # 3. Eliminar prefijos conversacionales
    limpio = CONVERSATIONAL_PREFIX_RE.sub("", limpio)

    # 4. Eliminar markdown básico (**negrita**, __, `, ### títulos)
    limpio = re.sub(r"^#{1,6}\s*", "", limpio, flags=re.MULTILINE)
    limpio = limpio.replace("**", "").replace("__", "").replace("`", "")

    # 5. Eliminar título redundante de sección si fue repetido
    if seccion_hint:
        patron_sec = rf"^\s*(?:I{{1,3}}\.|SEGUNDO\.?-?|TERCERO\.?-?|\d+\.)?\s*{re.escape(seccion_hint)}\s*[:.\-]*\s*\n*"
        limpio = re.sub(patron_sec, "", limpio, flags=re.IGNORECASE)

    # 6. Eliminar viñetas al inicio de línea (-, *, •, —)
    limpio = re.sub(r"(?m)^\s*[•\-\*–—]+\s+", "", limpio)

    # 7. Normalizar espacios y saltos de línea
    limpio = re.sub(r"[ \t]+", " ", limpio)
    limpio = re.sub(r"\n{3,}", "\n\n", limpio).strip()

    # 8. Eliminar comillas externas envolventes ("..." o '...')
    if len(limpio) >= 2 and (
        (limpio[0] == '"' and limpio[-1] == '"')
        or (limpio[0] == "'" and limpio[-1] == "'")
        or (limpio[0] == "«" and limpio[-1] == "»")
    ):
        limpio = limpio[1:-1].strip()

    # 9. Aplicar límite máximo de palabras
    palabras = limpio.split()
    if len(palabras) > settings.LLM_MAX_WORDS:
        recorte_palabras = " ".join(palabras[: settings.LLM_MAX_WORDS])
        ultimo_punto = recorte_palabras.rfind(".")
        if ultimo_punto >= settings.LLM_MIN_CHARS:
            limpio = recorte_palabras[: ultimo_punto + 1].strip()
        else:
            limpio = recorte_palabras.rstrip(",;:") + "."

    # 10. Aplicar límite máximo de caracteres respetando cierre de oración
    if len(limpio) > settings.LLM_MAX_CHARS:
        recorte = limpio[: settings.LLM_MAX_CHARS]
        ultimo_punto = recorte.rfind(".")
        if ultimo_punto >= settings.LLM_MIN_CHARS:
            limpio = recorte[: ultimo_punto + 1].strip()
        else:
            limpio = recorte.rstrip(",;: ") + "."

    # 11. Si quedó truncado sin signo de cierre por max_new_tokens, cerrar en último punto
    if limpio and limpio[-1] not in ".!?)":
        ultimo_punto = limpio.rfind(".")
        if ultimo_punto >= settings.LLM_MIN_CHARS:
            limpio = limpio[: ultimo_punto + 1].strip()

    return limpio


def validar_salida(texto: str, min_chars: int | None = None) -> tuple[bool, str]:
    """
    Valida calidad obligatoria:
      1. No vacío, longitud mínima y límite máximo (caracteres y palabras).
      2. Idioma español (sin CJK, sin predominio de inglés, con conectores españoles).
      3. Sin residuos de <think> ni metatexto conversacional.
    """
    minimo = min_chars if min_chars is not None else settings.LLM_MIN_CHARS
    if not texto or len(texto.strip()) < minimo:
        return False, f"Texto insuficiente ({len(texto.strip())} caracteres; mínimo {minimo})."

    if len(texto) > settings.LLM_MAX_CHARS:
        return False, f"Texto excede límite máximo ({len(texto)} > {settings.LLM_MAX_CHARS} caracteres)."

    palabras = texto.split()
    if len(palabras) > settings.LLM_MAX_WORDS:
        return False, f"Texto excede límite de palabras ({len(palabras)} > {settings.LLM_MAX_WORDS})."

    if "<think>" in texto.lower() or "</think>" in texto.lower():
        return False, "Contiene etiquetas residuales <think>."

    # Rechazar chino / japonés / coreano
    if re.search(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]", texto):
        return False, "Contiene caracteres en idioma asiático (CJK)."

    texto_lower = texto.lower()
    for frase in UNWANTED_PHRASES:
        if frase in texto_lower:
            return False, f"Contiene frase conversacional no deseada ('{frase}')."

    tokens = re.findall(r"[a-záéíóúüñ]+", texto_lower)
    if len(tokens) < 12:
        return False, "Cantidad insuficiente de palabras válidas en español."

    hits_es = sum(1 for t in tokens if t in SPANISH_STOPWORDS)
    hits_en = sum(1 for t in tokens if t in ENGLISH_MARKERS)
    ratio_es = hits_es / len(tokens)

    if hits_en > hits_es or hits_en >= 4:
        return False, f"Texto detectado en idioma inglés (marcadores EN={hits_en}, ES={hits_es})."

    if hits_es < 3 or ratio_es < 0.10:
        return False, f"No supera verificación de idioma español (ratio={ratio_es:.2f})."

    return True, "OK"


def _resumen_contexto(doc_ctx: dict[str, Any]) -> str:
    """Formatea los metadatos del encabezado para alimentar los prompts."""
    return (
        f"Código: {doc_ctx.get('codigo', '')}\n"
        f"Tipo de documento: {doc_ctx.get('tipo_nombre', '')}\n"
        f"Asunto/Título: {doc_ctx.get('titulo_asunto', '')}\n"
        f"Solicitante/Otorgante: {doc_ctx.get('solicitante', '')}\n"
        f"Contraparte/Destinatario: {doc_ctx.get('contraparte_destinatario', '')}\n"
        f"Abogado Responsable: {doc_ctx.get('abogado_responsable', '')} ({doc_ctx.get('colegiatura', '')})\n"
        f"Lugar y Fecha: {doc_ctx.get('lugar_fecha', '')}"
    )


def construir_prompt_seccion1(
    doc_ctx: dict[str, Any], tipo_clave: str, cuerpo_txt: str
) -> list[dict[str, str]]:
    """Prompt independiente #1 para generar {{ texto.texto1 }}."""
    spec = PROMPT_SPECS[tipo_clave]
    user_content = (
        f"METADATOS DEL EXPEDIENTE / DOCUMENTO:\n{_resumen_contexto(doc_ctx)}\n\n"
        f"CUERPO BASE Y DIRECTRICES (.txt):\n{cuerpo_txt}\n\n"
        f"TAREA PARA SECCIÓN 1 ({spec.etiqueta_sec1}):\n{spec.instruccion_sec1}"
    )
    return [
        {
            "role": "system",
            "content": (
                f"{spec.rol_sec1} Inicia directamente con la redacción jurídica formal; "
                "prohibido escribir saludos o frases como 'Sí, aquí tienes' o 'A continuación'."
            ),
        },
        {"role": "user", "content": user_content},
    ]


def construir_prompt_seccion2(
    doc_ctx: dict[str, Any], tipo_clave: str, cuerpo_txt: str
) -> list[dict[str, str]]:
    """Prompt independiente #2 para generar {{ texto.texto2 }}."""
    spec = PROMPT_SPECS[tipo_clave]
    user_content = (
        f"METADATOS DEL EXPEDIENTE / DOCUMENTO:\n{_resumen_contexto(doc_ctx)}\n\n"
        f"CUERPO BASE Y DIRECTRICES (.txt):\n{cuerpo_txt}\n\n"
        f"TAREA PARA SECCIÓN 2 ({spec.etiqueta_sec2}):\n{spec.instruccion_sec2}"
    )
    return [
        {
            "role": "system",
            "content": (
                f"{spec.rol_sec2} Inicia directamente con la redacción jurídica formal; "
                "prohibido escribir saludos o frases como 'Sí, aquí tienes' o 'A continuación'."
            ),
        },
        {"role": "user", "content": user_content},
    ]


def generar_secciones_base(
    doc_ctx: dict[str, Any], tipo_clave: str, cuerpo_txt: str
) -> tuple[str, str]:
    """
    Genera dos secciones estructuradas sin IA (modo Entregable 1: USE_AI=false),
    extrayendo o estructurando las directrices del archivo .txt.
    """
    codigo = doc_ctx.get("codigo", "")
    asunto = doc_ctx.get("titulo_asunto", "")
    solicitante = doc_ctx.get("solicitante", "")
    contraparte = doc_ctx.get("contraparte_destinatario", "")

    sec1_match = re.search(
        r"(?:DIRECTRIZ\s+SECCI[ÓO]N\s*1|SECCI[ÓO]N\s*1)[^:]*:\s*(.+?)(?=\n\s*(?:DIRECTRIZ\s+SECCI[ÓO]N\s*2|SECCI[ÓO]N\s*2)|$)",
        cuerpo_txt,
        flags=re.IGNORECASE | re.DOTALL,
    )
    sec2_match = re.search(
        r"(?:DIRECTRIZ\s+SECCI[ÓO]N\s*2|SECCI[ÓO]N\s*2)[^:]*:\s*(.+)$",
        cuerpo_txt,
        flags=re.IGNORECASE | re.DOTALL,
    )

    detalle_1 = sec1_match.group(1).strip() if sec1_match else cuerpo_txt.strip()
    detalle_2 = sec2_match.group(1).strip() if sec2_match else ""

    if tipo_clave == "VEH":
        texto1 = (
            f"De conformidad con los antecedentes del registro {codigo}, el transferente {solicitante} "
            f"declara que el vehículo materia de transferencia cuenta con titularidad acreditada y se entrega "
            f"conforme a las condiciones pactadas: {detalle_1}"
        )
        texto2 = (
            f"Las partes dejan expresa constancia de que la operación celebrada entre {solicitante} y {contraparte} "
            f"se ejecuta bajo los siguientes términos de pago y entrega: "
            f"{detalle_2 or 'El pago se acredita mediante constancia bancaria y la posesión se transfiere a la firma.'}"
        )
    elif tipo_clave == "CN":
        texto1 = (
            f"En relación con el asunto '{asunto}', se deja constancia formal de los hechos y el incumplimiento "
            f"verificado respecto de la obligación asumida por {contraparte} frente a {solicitante}. "
            f"{detalle_1}"
        )
        texto2 = (
            f"APERCIBIMIENTO LEGAL: {detalle_2 or 'De persistir el incumplimiento vencido el plazo otorgado, se iniciarán las acciones legales correspondientes.'} "
            f"La presente se cursa por conducto notarial para los fines de ley."
        )
    elif tipo_clave == "JUD":
        texto1 = (
            f"2.1. En el presente proceso ({asunto}), la defensa técnica de {solicitante} absuelve los agravios formulados "
            f"por {contraparte}, precisando que: {detalle_1}\n"
            f"2.2. Los medios probatorios y actuaciones procesales del expediente respaldan plenamente el criterio de la resolución impugnada."
        )
        texto2 = (
            f"3.1. Base normativa invocada: {detalle_2 or 'Artículos pertinentes del Código Procesal y Constitución Política del Perú.'}\n"
            f"3.2. Por tales fundamentos, corresponde declarar infundado el recurso de apelación y confirmar la resolución recurrida."
        )
    elif tipo_clave == "ARR":
        texto1 = (
            f"EL ARRENDATARIO ({contraparte}) se obliga a respetar el destino pactado por EL ARRENDADOR ({solicitante}) "
            f"y a cumplir íntegramente las obligaciones de uso, servicios y mantenimiento: {detalle_1}"
        )
        texto2 = (
            f"Ambas partes acuerdan expresamente el régimen de penalidades, causales de resolución y allanamiento futuro "
            f"en los siguientes términos: {detalle_2 or 'El incumplimiento de pago faculta la resolución contractual y el allanamiento conforme a la Ley N.° 30201.'}"
        )
    else:  # ADM
        texto1 = (
            f"El administrado {solicitante} acude ante {contraparte} en el trámite '{asunto}', exponiendo como fundamento "
            f"fáctico y petitorio concreto lo siguiente: {detalle_1}"
        )
        texto2 = (
            f"La presente solicitud se encuentra debidamente sustentada en el marco normativo administrativo vigente: "
            f"{detalle_2 or 'Artículo 117 y concordantes del TUO de la Ley N.° 27444, Ley del Procedimiento Administrativo General.'}"
        )

    return texto1.strip(), texto2.strip()


class LLMService:
    """Singleton gestor del modelo local Qwen/Qwen3-1.7B."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._tokenizer = None
        self._model = None
        self._device = "no cargado"
        self._loading = False

    @property
    def is_loaded(self) -> bool:
        return self._model is not None and self._tokenizer is not None

    @property
    def device(self) -> str:
        if self._loading and not self.is_loaded:
            return "cargando modelo..."
        return self._device

    def preload_async(self) -> None:
        """Inicia la precarga de Qwen/Qwen3-1.7B en segundo plano sin bloquear el arranque HTTP."""
        if self.is_loaded or self._loading:
            return
        self._loading = True

        def _worker() -> None:
            try:
                self.load_model()
            except Exception as exc:
                logger.error("No se pudo precargar %s: %s", settings.MODEL_NAME, exc)
            finally:
                self._loading = False

        threading.Thread(target=_worker, name="qwen-preloader", daemon=True).start()

    def load_model(self) -> None:
        """Carga Qwen/Qwen3-1.7B localmente (float16 en CUDA o float32 en CPU)."""
        if self.is_loaded:
            return

        with self._lock:
            if self.is_loaded:
                return
            self._loading = True
            try:
                try:
                    import torch
                    from transformers import AutoModelForCausalLM, AutoTokenizer
                except ImportError as exc:
                    raise LLMGenerationError(
                        f"Dependencias de IA no instaladas en el entorno virtual ({exc}). "
                        "Instale torch, transformers y accelerate."
                    ) from exc

                os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
                model_id = settings.MODEL_NAME
                logger.info("Cargando modelo local %s...", model_id)
                self._tokenizer = AutoTokenizer.from_pretrained(model_id)

                forced_device = os.getenv("LLM_DEVICE", "auto").lower()
                use_cuda = False
                if forced_device == "cuda":
                    use_cuda = torch.cuda.is_available()
                elif forced_device == "auto" and torch.cuda.is_available():
                    vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
                    use_cuda = vram_gb >= 3.8

                def _load_causal_lm(dtype_val, **extra_kwargs):
                    try:
                        return AutoModelForCausalLM.from_pretrained(
                            model_id, dtype=dtype_val, **extra_kwargs
                        )
                    except TypeError:
                        return AutoModelForCausalLM.from_pretrained(
                            model_id, torch_dtype=dtype_val, **extra_kwargs
                        )

                if use_cuda:
                    try:
                        self._model = _load_causal_lm(
                            torch.float16,
                            device_map="cuda",
                            low_cpu_mem_usage=True,
                        )
                        self._model.eval()
                        self._device = f"cuda ({torch.cuda.get_device_name(0)})"
                        logger.info("Modelo %s cargado en %s", model_id, self._device)
                        return
                    except Exception as exc:
                        logger.warning("Fallo carga CUDA (%s); usando respaldo CPU.", exc)
                        if torch.cuda.is_available():
                            torch.cuda.empty_cache()

                if os.cpu_count():
                    torch.set_num_threads(max(1, min(os.cpu_count(), 8)))

                # En equipos con <= 12 GB de RAM total, bfloat16 con mmap evita agotamiento de memoria (6.8 GB -> 3.4 GB)
                cpu_dtype = torch.float32
                try:
                    import psutil

                    total_ram_gb = psutil.virtual_memory().total / (1024 ** 3)
                    if total_ram_gb < 12.0:
                        cpu_dtype = torch.bfloat16
                except Exception:
                    cpu_dtype = torch.bfloat16

                self._model = _load_causal_lm(cpu_dtype, low_cpu_mem_usage=True)
                self._model.eval()
                dtype_label = "bfloat16" if cpu_dtype == torch.bfloat16 else "float32"
                self._device = f"cpu ({dtype_label})"
                logger.info("Modelo %s cargado en %s", model_id, self._device)
            finally:
                self._loading = False

    def _infer(self, messages: list[dict[str, str]], temperature: float) -> str:
        """Ejecuta una inferencia individual con apply_chat_template(enable_thinking=False)."""
        import torch

        if not self.is_loaded:
            self.load_model()

        try:
            prompt_text = self._tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=False,
            )
        except TypeError:
            prompt_text = self._tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
            )

        inputs = self._tokenizer([prompt_text], return_tensors="pt")
        target_device = next(self._model.parameters()).device
        inputs = {k: v.to(target_device) for k, v in inputs.items()}

        gen_kwargs = {
            "max_new_tokens": settings.MAX_NEW_TOKENS,
            "do_sample": temperature > 0.0,
            "temperature": max(temperature, 0.01),
            "top_p": settings.LLM_TOP_P,
            "repetition_penalty": 1.12,
            "pad_token_id": self._tokenizer.eos_token_id,
        }

        with self._lock:
            with torch.no_grad():
                try:
                    output_ids = self._model.generate(**inputs, **gen_kwargs)
                except RuntimeError as exc:
                    if "out of memory" in str(exc).lower() and target_device.type == "cuda":
                        logger.warning("CUDA OOM durante generación; migrando a CPU float32.")
                        torch.cuda.empty_cache()
                        self._model = self._model.to("cpu").float()
                        self._device = "cpu (fallback)"
                        inputs = {k: v.to("cpu") for k, v in inputs.items()}
                        output_ids = self._model.generate(**inputs, **gen_kwargs)
                    else:
                        raise

        prompt_len = inputs["input_ids"].shape[1]
        generated_ids = output_ids[0][prompt_len:]
        return self._tokenizer.decode(generated_ids, skip_special_tokens=True)

    def generar_con_control_calidad(
        self, seccion_nombre: str, messages: list[dict[str, str]]
    ) -> str:
        """
        Ejecuta inferencia con limpieza, validación y reintentos automáticos
        (1 intento inicial + hasta MAX_RETRIES reintentos).
        """
        total_intentos = 1 + max(0, settings.MAX_RETRIES)
        ultimo_error = "Error desconocido"

        for intento in range(1, total_intentos + 1):
            temp = min(settings.LLM_TEMPERATURE + (intento - 1) * 0.1, 0.75)
            try:
                bruto = self._infer(messages, temperature=temp)
                limpio = limpiar_salida(bruto, seccion_hint=seccion_nombre)
                ok, motivo = validar_salida(limpio)
                if ok:
                    return limpio
                ultimo_error = motivo
                logger.warning(
                    "Intento %d/%d rechazado para '%s': %s",
                    intento,
                    total_intentos,
                    seccion_nombre,
                    motivo,
                )
            except LLMGenerationError:
                raise
            except Exception as exc:
                ultimo_error = str(exc)
                logger.warning(
                    "Excepción en intento %d/%d para '%s': %s",
                    intento,
                    total_intentos,
                    seccion_nombre,
                    exc,
                )

        raise LLMGenerationError(
            f"No se pudo generar '{seccion_nombre}' tras {total_intentos} intentos: {ultimo_error}"
        )

    def generar_dos_secciones(
        self, doc_ctx: dict[str, Any], tipo_clave: str, cuerpo_txt: str
    ) -> tuple[str, str]:
        """Ejecuta las dos generaciones completamente independientes para texto1 y texto2."""
        spec = PROMPT_SPECS[tipo_clave]
        p1 = construir_prompt_seccion1(doc_ctx, tipo_clave, cuerpo_txt)
        p2 = construir_prompt_seccion2(doc_ctx, tipo_clave, cuerpo_txt)

        texto1 = self.generar_con_control_calidad(spec.etiqueta_sec1, p1)
        texto2 = self.generar_con_control_calidad(spec.etiqueta_sec2, p2)
        return texto1, texto2


llm_service = LLMService()
