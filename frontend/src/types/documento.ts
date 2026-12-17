export interface TipoPlantilla {
  id: number;
  clave: string;
  nombre: string;
  archivo_docx: string;
  prompt_seccion1_rol: string;
  prompt_seccion2_rol: string;
}

export interface DocumentoResumen {
  codigo: string;
  tipo_clave: string;
  tipo_nombre: string;
  archivo_docx: string;
  titulo_asunto: string;
  solicitante: string;
  contraparte_destinatario: string;
  abogado_responsable: string;
  colegiatura: string;
  lugar_fecha: string;
  tiene_txt: boolean;
  total_generaciones: number;
  ultimo_estado: string | null;
  ultima_fecha: string | null;
}

export interface DocumentoPreview {
  codigo: string;
  tipo_plantilla: TipoPlantilla;
  titulo_asunto: string;
  solicitante: string;
  contraparte_destinatario: string;
  abogado_responsable: string;
  colegiatura: string;
  lugar_fecha: string;
  datos_especificos: Record<string, unknown>;
  archivo_txt: string;
  contenido_txt: string;
  caracteres_txt: number;
  palabras_txt: number;
}

export interface HistorialItem {
  id: number;
  documento_codigo: string;
  tipo_clave: string | null;
  tipo_nombre: string | null;
  modo_ia: boolean;
  tiempo_segundos: number;
  estado: "EXITOSO" | "ERROR" | string;
  mensaje_error: string | null;
  archivo_salida: string | null;
  created_at: string;
}

export interface TipoDistribucionItem {
  clave: string;
  nombre: string;
  total_documentos: number;
  total_generaciones: number;
}

export interface DashboardStats {
  total_documentos: number;
  total_plantillas: number;
  total_generaciones: number;
  generaciones_exitosas: number;
  generaciones_error: number;
  generaciones_con_ia: number;
  tasa_exito_pct: number;
  tiempo_promedio_seg: number;
  distribucion_tipos: TipoDistribucionItem[];
  ultimas_generaciones: HistorialItem[];
}

export interface HealthResponse {
  status: string;
  database_ok: boolean;
  database_detail: string;
  use_ai: boolean;
  model_name: string;
  model_loaded: boolean;
  device: string;
  plantillas_ok: boolean;
  plantillas_disponibles: number;
  textos_disponibles: number;
}

export interface ProgresoEvento {
  paso: number;
  total: number;
  etapa: "bd" | "txt" | "ia" | "word" | string;
  mensaje: string;
}

export interface GenerarStreamResult {
  codigo: string;
  tipo_clave: string;
  tipo_nombre: string;
  archivo_salida: string;
  download_url: string;
  modo_ia: boolean;
  modelo: string;
  tiempo_segundos: number;
  texto1: string;
  texto2: string;
  etiqueta_seccion1: string;
  etiqueta_seccion2: string;
}

export interface CampoPlantillaSchema {
  key: string;
  label: string;
  placeholder: string;
}

export interface GrupoCamposSchema {
  grupo: string;
  titulo: string;
  campos: CampoPlantillaSchema[];
}

export interface PlantillaDinamica {
  clave: string;
  nombre: string;
  prefijo: string;
  archivo_docx: string;
  archivo_excel_ejemplo: string;
  etiqueta_seccion1: string;
  etiqueta_seccion2: string;
  placeholder_seccion1: string;
  placeholder_seccion2: string;
  grupos: GrupoCamposSchema[];
}

export interface GenerarDirectoPayload {
  tipo_clave: string;
  codigo?: string;
  lugar_fecha: string;
  datos_especificos: Record<string, Record<string, string>>;
  texto1: string;
  texto2: string;
  usar_ia: boolean;
  guardar_en_bd: boolean;
}

export interface LoteDocumentoItem {
  fila: number;
  codigo: string;
  solicitante: string;
  titulo_asunto: string;
  archivo_salida: string;
  download_url: string;
}

export interface LoteExcelResponse {
  tipo_clave: string;
  tipo_nombre: string;
  total_filas: number;
  generados_exitosos: number;
  modo_ia: boolean;
  tiempo_total_segundos: number;
  archivo_zip: string;
  zip_download_url: string;
  documentos: LoteDocumentoItem[];
}
