import { useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Download,
  FileArchive,
  FileSpreadsheet,
  FileText,
  Loader2,
  UploadCloud,
} from "lucide-react";
import {
  ApiError,
  getExcelModeloUrl,
  subirExcelGenerarLote,
} from "../api/client";
import type { LoteExcelResponse, PlantillaDinamica } from "../types/documento";

interface Props {
  plantillas: PlantillaDinamica[];
  onBatchComplete: () => void;
}

export function BatchExcelGenerator({ plantillas, onBatchComplete }: Props) {
  const [archivo, setArchivo] = useState<File | null>(null);
  const [dragging, setDragging] = useState<boolean>(false);
  const [tipoClave, setTipoClave] = useState<string>("AUTO");
  const [guardarEnBd, setGuardarEnBd] = useState<boolean>(true);

  const [procesando, setProcesando] = useState<boolean>(false);
  const [resultado, setResultado] = useState<LoteExcelResponse | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!archivo) {
      setErrorMsg("Selecciona un archivo Excel (.xlsx) para continuar.");
      return;
    }
    setProcesando(true);
    setErrorMsg(null);
    setResultado(null);
    try {
      const res = await subirExcelGenerarLote(archivo, tipoClave, false, guardarEnBd);
      setResultado(res);
      onBatchComplete();
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg(err instanceof Error ? err.message : "No se pudo procesar el archivo.");
      }
    } finally {
      setProcesando(false);
    }
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Tarjeta principal */}
      <div className="rounded-2xl bg-white border border-slate-200/90 p-6 sm:p-8 shadow-xs space-y-6">
        <div>
          <span className="text-[11px] font-bold uppercase tracking-wider text-gold-600">
            Emisión por lote
          </span>
          <h2 className="text-xl sm:text-2xl font-bold text-navy-950 mt-0.5">
            Generación masiva desde Excel
          </h2>
          <p className="text-sm text-slate-500 mt-1">
            Carga una hoja Excel con varios registros (10, 20 o más filas) y obtén todos los
            documentos Word listos para imprimir o firmar.
          </p>
        </div>

        {/* Formatos descargables */}
        <div className="space-y-2.5">
          <div className="text-xs font-semibold text-slate-600">
            Descargar formato Excel de referencia
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5">
            {plantillas.map((p) => (
              <a
                key={p.clave}
                href={getExcelModeloUrl(p.clave)}
                download={p.archivo_excel_ejemplo}
                className="group flex items-center justify-between gap-2 px-3.5 py-2.5 rounded-xl border border-slate-200 bg-slate-50/70 hover:bg-white hover:border-gold-500 transition text-xs font-semibold text-navy-950"
              >
                <span className="flex items-center gap-2 truncate">
                  <FileSpreadsheet
                    size={15}
                    className="text-emerald-600 shrink-0"
                  />
                  <span className="truncate">{p.nombre}</span>
                </span>
                <Download
                  size={13}
                  className="text-slate-400 group-hover:text-navy-900 shrink-0"
                />
              </a>
            ))}
          </div>
        </div>

        {/* Zona de carga Drag & Drop */}
        <form onSubmit={handleSubmit} className="space-y-5">
          <label
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              const f = e.dataTransfer.files?.[0];
              if (f && f.name.toLowerCase().endsWith(".xlsx")) {
                setArchivo(f);
                setErrorMsg(null);
              } else if (f) {
                setErrorMsg("Por favor selecciona un archivo con extensión .xlsx");
              }
            }}
            className={`flex flex-col items-center justify-center text-center p-8 rounded-2xl border-2 border-dashed transition cursor-pointer ${
              dragging
                ? "border-navy-800 bg-blue-50/60"
                : archivo
                ? "border-emerald-400 bg-emerald-50/30"
                : "border-slate-300 hover:border-gold-500 bg-slate-50/50"
            }`}
          >
            <div
              className={`h-12 w-12 rounded-2xl flex items-center justify-center mb-3 ${
                archivo
                  ? "bg-emerald-100 text-emerald-700"
                  : "bg-navy-900/5 text-navy-800"
              }`}
            >
              <UploadCloud size={24} />
            </div>
            <div className="text-sm font-bold text-navy-950">
              {archivo ? archivo.name : "Arrastra tu archivo Excel aquí o haz clic para buscar"}
            </div>
            <div className="text-xs text-slate-500 mt-1">
              {archivo
                ? `${(archivo.size / 1024).toFixed(1)} KB · Archivo listo`
                : "Formato compatible: .xlsx"}
            </div>
            <input
              type="file"
              accept=".xlsx"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0] || null;
                setArchivo(f);
                setErrorMsg(null);
              }}
            />
          </label>

          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pt-1">
            <div className="flex flex-wrap items-center gap-4">
              <select
                value={tipoClave}
                onChange={(e) => setTipoClave(e.target.value)}
                disabled={procesando}
                className="py-2 px-3.5 text-xs font-semibold rounded-xl border border-slate-200 bg-slate-50 text-slate-700 focus:outline-none focus:border-navy-800"
              >
                <option value="AUTO">Reconocer formato automáticamente</option>
                {plantillas.map((p) => (
                  <option key={p.clave} value={p.clave}>
                    {p.nombre}
                  </option>
                ))}
              </select>

              <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-600 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={guardarEnBd}
                  onChange={(e) => setGuardarEnBd(e.target.checked)}
                  disabled={procesando}
                  className="accent-navy-900 rounded"
                />
                Guardar en expedientes
              </label>
            </div>

            <button
              type="submit"
              disabled={procesando || !archivo}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-navy-900 to-navy-800 hover:from-navy-950 hover:to-navy-900 text-white font-semibold px-7 py-3 text-sm shadow-sm transition disabled:opacity-50 cursor-pointer"
            >
              {procesando ? (
                <Loader2 size={18} className="animate-spin" />
              ) : (
                <FileArchive size={18} className="text-gold-400" />
              )}
              {procesando ? "Procesando documentos..." : "Generar Documentos Word"}
            </button>
          </div>
        </form>
      </div>

      {errorMsg && (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-red-900 flex items-start gap-3">
          <AlertCircle size={19} className="text-red-600 shrink-0 mt-0.5" />
          <div className="text-sm">
            <div className="font-semibold">No se pudo procesar el archivo</div>
            <p className="text-xs text-red-800 mt-0.5">{errorMsg}</p>
          </div>
        </div>
      )}

      {/* Lista de resultados */}
      {resultado && (
        <div className="rounded-2xl bg-white border border-slate-200/90 p-6 shadow-xs space-y-5">
          <div className="rounded-2xl bg-emerald-50 border border-emerald-200 p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="h-11 w-11 rounded-xl bg-emerald-600/10 text-emerald-700 flex items-center justify-center shrink-0">
                <CheckCircle2 size={24} />
              </div>
              <div>
                <div className="font-bold text-emerald-950 text-base">
                  {resultado.generados_exitosos} documentos listos para descargar
                </div>
                <div className="text-xs text-emerald-800">
                  Formato: {resultado.tipo_nombre}
                </div>
              </div>
            </div>

            <a
              href={resultado.zip_download_url}
              download={resultado.archivo_zip}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white font-semibold px-5 py-3 text-xs sm:text-sm shadow-xs shrink-0"
            >
              <FileArchive size={17} />
              Descargar todos (.ZIP)
            </a>
          </div>

          <div className="divide-y divide-slate-100">
            {resultado.documentos.map((doc) => (
              <div
                key={doc.codigo}
                className="py-3 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 hover:bg-slate-50/70 px-2 rounded-lg"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-mono font-bold text-navy-900">
                      {doc.codigo}
                    </span>
                    <span className="text-sm font-semibold text-slate-800 truncate">
                      {doc.solicitante}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500 truncate">
                    {doc.titulo_asunto}
                  </div>
                </div>

                <a
                  href={doc.download_url}
                  download={doc.archivo_salida}
                  className="inline-flex items-center gap-1.5 self-start sm:self-center rounded-lg border border-slate-200 hover:border-navy-800 bg-white px-3 py-1.5 text-xs font-semibold text-navy-900 transition shrink-0"
                >
                  <FileText size={14} className="text-navy-700" />
                  Descargar Word
                </a>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
