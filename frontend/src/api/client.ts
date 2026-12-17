import type {
  DashboardStats,
  DocumentoPreview,
  DocumentoResumen,
  GenerarDirectoPayload,
  GenerarStreamResult,
  HealthResponse,
  HistorialItem,
  LoteExcelResponse,
  PlantillaDinamica,
  ProgresoEvento,
} from "../types/documento";

const API_BASE = import.meta.env.VITE_API_BASE || "/api/v1";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function parseError(resp: Response): Promise<ApiError> {
  try {
    const data = await resp.json();
    if (typeof data?.detail === "string") {
      return new ApiError(resp.status, data.detail);
    }
    if (Array.isArray(data?.detail)) {
      const msg = data.detail.map((d: { msg?: string }) => d.msg).filter(Boolean).join(" | ");
      return new ApiError(resp.status, msg || `Error HTTP ${resp.status}`);
    }
  } catch {
    // ignorar si no es JSON
  }
  return new ApiError(resp.status, `Error HTTP ${resp.status} al comunicarse con la API.`);
}

export async function fetchHealth(): Promise<HealthResponse> {
  const resp = await fetch(`${API_BASE}/health`);
  if (!resp.ok) throw await parseError(resp);
  return resp.json();
}

export async function fetchDocumentos(): Promise<DocumentoResumen[]> {
  const resp = await fetch(`${API_BASE}/documentos`);
  if (!resp.ok) throw await parseError(resp);
  return resp.json();
}

export async function fetchDocumentoPreview(codigo: string): Promise<DocumentoPreview> {
  const resp = await fetch(`${API_BASE}/documentos/${encodeURIComponent(codigo.trim())}`);
  if (!resp.ok) throw await parseError(resp);
  return resp.json();
}

export async function fetchDashboardStats(): Promise<DashboardStats> {
  const resp = await fetch(`${API_BASE}/dashboard/stats`);
  if (!resp.ok) throw await parseError(resp);
  return resp.json();
}

export async function fetchHistorial(limit = 50): Promise<HistorialItem[]> {
  const resp = await fetch(`${API_BASE}/historial?limit=${limit}`);
  if (!resp.ok) throw await parseError(resp);
  return resp.json();
}

export async function fetchPlantillasDinamicas(): Promise<PlantillaDinamica[]> {
  const resp = await fetch(`${API_BASE}/plantillas`);
  if (!resp.ok) throw await parseError(resp);
  return resp.json();
}

export function getExcelModeloUrl(tipoClave: string): string {
  return `${API_BASE}/plantillas/${encodeURIComponent(tipoClave)}/excel-modelo`;
}

export async function generarDirectoDesdeFormulario(
  payload: GenerarDirectoPayload
): Promise<GenerarStreamResult> {
  const resp = await fetch(`${API_BASE}/documentos/generar-directo`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!resp.ok) throw await parseError(resp);
  return resp.json();
}

export async function subirExcelGenerarLote(
  archivo: File,
  tipoClave: string,
  usarIa: boolean,
  guardarEnBd: boolean
): Promise<LoteExcelResponse> {
  const formData = new FormData();
  formData.append("archivo", archivo);
  formData.append("tipo_clave", tipoClave);
  formData.append("usar_ia", String(usarIa));
  formData.append("guardar_en_bd", String(guardarEnBd));

  const resp = await fetch(`${API_BASE}/lotes/generar-excel`, {
    method: "POST",
    body: formData,
  });
  if (!resp.ok) throw await parseError(resp);
  return resp.json();
}

export async function descargarDirectoPost(codigo: string, usarIa?: boolean): Promise<void> {
  const qs = usarIa === undefined ? "" : `?usar_ia=${usarIa}`;
  const resp = await fetch(`${API_BASE}/documentos/${encodeURIComponent(codigo.trim())}/generar${qs}`, {
    method: "POST",
  });
  if (!resp.ok) throw await parseError(resp);
  const blob = await resp.blob();
  const cd = resp.headers.get("Content-Disposition") || "";
  const match = cd.match(/filename="?([^"]+)"?/i);
  const filename = match?.[1] || `${codigo.trim().toUpperCase()}.docx`;
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function generarDocumentoStream(
  codigo: string,
  usarIa: boolean,
  onProgress: (ev: ProgresoEvento) => void,
  onComplete: (res: GenerarStreamResult) => void,
  onError: (status: number, msg: string) => void
): () => void {
  const controller = new AbortController();
  const url = `${API_BASE}/documentos/${encodeURIComponent(codigo.trim())}/generar-stream?usar_ia=${usarIa}`;

  (async () => {
    try {
      const resp = await fetch(url, { signal: controller.signal });
      if (!resp.ok || !resp.body) {
        const err = await parseError(resp);
        onError(err.status, err.message);
        return;
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const bloques = buffer.split("\n\n");
        buffer = bloques.pop() ?? "";

        for (const bloque of bloques) {
          if (!bloque.trim()) continue;
          let eventName = "message";
          let dataLine = "";
          for (const line of bloque.split("\n")) {
            if (line.startsWith("event:")) eventName = line.slice(6).trim();
            else if (line.startsWith("data:")) dataLine += line.slice(5).trim();
          }
          if (!dataLine) continue;
          const parsed = JSON.parse(dataLine);
          if (eventName === "progreso") {
            onProgress(parsed as ProgresoEvento);
          } else if (eventName === "completado") {
            onComplete(parsed as GenerarStreamResult);
          } else if (eventName === "error_proceso") {
            onError(parsed.status ?? 500, parsed.detail || "Error al generar el documento.");
          }
        }
      }
    } catch (err) {
      if ((err as Error).name === "AbortError") return;
      onError(0, err instanceof Error ? err.message : "Error de red con el servidor FastAPI.");
    }
  })();

  return () => controller.abort();
}
