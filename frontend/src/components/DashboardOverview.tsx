import {
  Activity,
  ArrowRight,
  CheckCircle2,
  Clock,
  Cpu,
  Database,
  Download,
  FileCheck2,
  FileSpreadsheet,
  FileText,
  Layers,
  Sparkles,
  XCircle,
} from "lucide-react";
import type { DashboardStats, DocumentoResumen, HealthResponse } from "../types/documento";

interface Props {
  stats: DashboardStats | null;
  health: HealthResponse | null;
  documentos: DocumentoResumen[];
  onSelectDocumento: (codigo: string) => void;
  onGoToGenerator: () => void;
}

const BADGE_COLOR: Record<string, string> = {
  VEH: "bg-blue-100 text-blue-800 border-blue-200",
  CN: "bg-amber-100 text-amber-800 border-amber-200",
  JUD: "bg-purple-100 text-purple-800 border-purple-200",
  ARR: "bg-emerald-100 text-emerald-800 border-emerald-200",
  ADM: "bg-cyan-100 text-cyan-800 border-cyan-200",
};

export function DashboardOverview({
  stats,
  health,
  documentos,
  onSelectDocumento,
  onGoToGenerator,
}: Props) {
  const maxDocs = Math.max(
    1,
    ...(stats?.distribucion_tipos.map((d) => d.total_documentos) ?? [1])
  );

  return (
    <div className="space-y-6">
      {/* Banner superior */}
      <div className="rounded-2xl bg-gradient-to-r from-navy-900 via-navy-800 to-navy-700 p-6 text-white shadow-md border-b-4 border-gold-500">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div>
            <p className="text-xs uppercase tracking-widest text-amber-300 font-semibold">
              Panel Ejecutivo · Gestión Documental Jurídica
            </p>
            <h2 className="text-2xl font-bold mt-1">
              Dashboard de Generación Automática con IA-NLP
            </h2>
            <p className="text-sm text-slate-200 mt-1 max-w-2xl">
              Monitoreo en tiempo real del repositorio PostgreSQL, archivos fuente{" "}
              <code className="bg-white/10 px-1.5 py-0.5 rounded text-amber-200">.txt</code>,
              inferencia local con{" "}
              <span className="font-semibold text-white">Qwen/Qwen3-1.7B</span> y
              renderizado sobre las 5 plantillas Word oficiales.
            </p>
          </div>
          <button
            onClick={onGoToGenerator}
            className="inline-flex items-center gap-2 self-start md:self-center rounded-xl bg-gold-500 hover:bg-amber-600 text-white font-semibold px-5 py-3 text-sm transition shadow cursor-pointer"
          >
            <Sparkles size={17} />
            Ir al Generador
            <ArrowRight size={16} />
          </button>
        </div>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-xl bg-white border border-slate-200 p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Documentos en BD
            </span>
            <Database size={18} className="text-navy-800" />
          </div>
          <div className="mt-2 text-3xl font-bold text-navy-900">
            {stats?.total_documentos ?? documentos.length}
          </div>
          <p className="text-xs text-slate-500 mt-1">
            {health?.textos_disponibles ?? 0} archivos .txt disponibles en disco
          </p>
        </div>

        <div className="rounded-xl bg-white border border-slate-200 p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Plantillas Oficiales
            </span>
            <Layers size={18} className="text-gold-500" />
          </div>
          <div className="mt-2 text-3xl font-bold text-navy-900">
            {health?.plantillas_disponibles ?? stats?.total_plantillas ?? 5} / 5
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Membrete oficial docxtpl (cero tablas)
          </p>
        </div>

        <div className="rounded-xl bg-white border border-slate-200 p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Generaciones Totales
            </span>
            <FileCheck2 size={18} className="text-emerald-600" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-3xl font-bold text-navy-900">
              {stats?.total_generaciones ?? 0}
            </span>
            <span className="text-xs font-semibold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-full">
              {stats?.tasa_exito_pct ?? 100}% éxito
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            {stats?.generaciones_con_ia ?? 0} con Qwen3-1.7B · {stats?.generaciones_error ?? 0} errores
          </p>
        </div>

        <div className="rounded-xl bg-white border border-slate-200 p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Tiempo Promedio
            </span>
            <Clock size={18} className="text-indigo-600" />
          </div>
          <div className="mt-2 text-3xl font-bold text-navy-900">
            {stats?.tiempo_promedio_seg?.toFixed(2) ?? "0.00"} s
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Modo activo: {health?.use_ai ? "IA Local (Entregable 2)" : "Base (Entregable 1)"}
          </p>
        </div>
      </div>

      {/* Distribución por Plantilla + Estado de Infraestructura */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 rounded-xl bg-white border border-slate-200 p-5 shadow-xs">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-bold text-navy-900 flex items-center gap-2">
              <FileSpreadsheet size={18} className="text-navy-700" />
              Distribución por Tipo de Plantilla Jurídica
            </h3>
            <span className="text-xs text-slate-500">5 tipos oficiales</span>
          </div>

          <div className="space-y-4">
            {(stats?.distribucion_tipos ?? []).map((item) => {
              const pct = Math.round((item.total_documentos / maxDocs) * 100);
              const primerDoc = documentos.find((d) => d.tipo_clave === item.clave);
              return (
                <div key={item.clave} className="space-y-1.5">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
                    <div className="flex items-center gap-2">
                      <span
                        className={`text-xs font-bold px-2 py-0.5 rounded-md border ${
                          BADGE_COLOR[item.clave] ?? "bg-slate-100 text-slate-700"
                        }`}
                      >
                        {item.clave}
                      </span>
                      <span className="font-semibold text-slate-800">{item.nombre}</span>
                    </div>
                    <div className="flex items-center gap-3 text-xs text-slate-500">
                      <span>
                        <strong className="text-slate-800">{item.total_documentos}</strong> registros
                      </span>
                      <span>
                        <strong className="text-slate-800">{item.total_generaciones}</strong> generados
                      </span>
                      {primerDoc && (
                        <button
                          onClick={() => onSelectDocumento(primerDoc.codigo)}
                          className="text-navy-700 hover:underline font-semibold cursor-pointer"
                        >
                          Abrir {primerDoc.codigo}
                        </button>
                      )}
                    </div>
                  </div>
                  <div className="h-2.5 w-full rounded-full bg-slate-100 overflow-hidden">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-navy-800 to-gold-500 transition-all"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Estado de Infraestructura */}
        <div className="rounded-xl bg-white border border-slate-200 p-5 shadow-xs space-y-4">
          <h3 className="font-bold text-navy-900 flex items-center gap-2">
            <Activity size={18} className="text-emerald-600" />
            Estado de Servicios
          </h3>

          <div className="space-y-3 text-sm">
            <div className="flex items-start justify-between p-3 rounded-lg bg-slate-50 border border-slate-200">
              <div className="flex items-center gap-2.5">
                <Database size={16} className="text-navy-700" />
                <div>
                  <div className="font-semibold text-slate-800">PostgreSQL 16</div>
                  <div className="text-xs text-slate-500">
                    {health?.database_detail ?? "Verificando..."}
                  </div>
                </div>
              </div>
              <span
                className={`text-xs font-semibold px-2 py-0.5 rounded-full ${
                  health?.database_ok
                    ? "bg-emerald-100 text-emerald-700"
                    : "bg-red-100 text-red-700"
                }`}
              >
                {health?.database_ok ? "OK" : "Offline"}
              </span>
            </div>

            <div className="flex items-start justify-between p-3 rounded-lg bg-slate-50 border border-slate-200">
              <div className="flex items-center gap-2.5">
                <Cpu size={16} className="text-purple-700" />
                <div>
                  <div className="font-semibold text-slate-800">
                    {health?.model_name ?? "Qwen/Qwen3-1.7B"}
                  </div>
                  <div className="text-xs text-slate-500">
                    Dispositivo: {health?.device ?? "no cargado"}
                  </div>
                </div>
              </div>
              <span
                className={`text-xs font-semibold px-2 py-0.5 rounded-full ${
                  health?.model_loaded
                    ? "bg-emerald-100 text-emerald-700"
                    : "bg-amber-100 text-amber-800"
                }`}
              >
                {health?.model_loaded ? "Cargado" : "Standby"}
              </span>
            </div>

            <div className="flex items-start justify-between p-3 rounded-lg bg-slate-50 border border-slate-200">
              <div className="flex items-center gap-2.5">
                <FileText size={16} className="text-amber-700" />
                <div>
                  <div className="font-semibold text-slate-800">Plantillas y Textos</div>
                  <div className="text-xs text-slate-500">
                    {health?.plantillas_disponibles ?? 0}/5 .docx ·{" "}
                    {health?.textos_disponibles ?? 0} .txt
                  </div>
                </div>
              </div>
              <span
                className={`text-xs font-semibold px-2 py-0.5 rounded-full ${
                  health?.plantillas_ok
                    ? "bg-emerald-100 text-emerald-700"
                    : "bg-red-100 text-red-700"
                }`}
              >
                {health?.plantillas_ok ? "Completas" : "Incompleto"}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Últimas Generaciones */}
      <div className="rounded-xl bg-white border border-slate-200 p-5 shadow-xs">
        <h3 className="font-bold text-navy-900 mb-3 flex items-center gap-2">
          <Clock size={18} className="text-navy-700" />
          Actividad Reciente de Generación
        </h3>
        {stats && stats.ultimas_generaciones.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead>
                <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                  <th className="py-2.5 pr-4">Código</th>
                  <th className="py-2.5 pr-4">Plantilla</th>
                  <th className="py-2.5 pr-4">Modo</th>
                  <th className="py-2.5 pr-4">Estado</th>
                  <th className="py-2.5 pr-4">Tiempo</th>
                  <th className="py-2.5 pr-4">Fecha</th>
                  <th className="py-2.5 text-right">Archivo</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {stats.ultimas_generaciones.slice(0, 6).map((h) => (
                  <tr key={h.id} className="hover:bg-slate-50">
                    <td className="py-2.5 pr-4 font-semibold text-navy-800">
                      <button
                        onClick={() => onSelectDocumento(h.documento_codigo)}
                        className="hover:underline cursor-pointer"
                      >
                        {h.documento_codigo}
                      </button>
                    </td>
                    <td className="py-2.5 pr-4 text-slate-600">{h.tipo_nombre ?? h.tipo_clave}</td>
                    <td className="py-2.5 pr-4">
                      <span
                        className={`text-xs font-semibold px-2 py-0.5 rounded-full ${
                          h.modo_ia
                            ? "bg-purple-100 text-purple-800"
                            : "bg-slate-100 text-slate-700"
                        }`}
                      >
                        {h.modo_ia ? "Qwen3-1.7B" : "Base"}
                      </span>
                    </td>
                    <td className="py-2.5 pr-4">
                      {h.estado === "EXITOSO" ? (
                        <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
                          <CheckCircle2 size={14} /> EXITOSO
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-xs font-semibold text-red-700">
                          <XCircle size={14} /> ERROR
                        </span>
                      )}
                    </td>
                    <td className="py-2.5 pr-4 text-slate-600">{h.tiempo_segundos} s</td>
                    <td className="py-2.5 pr-4 text-xs text-slate-500">
                      {new Date(h.created_at).toLocaleString("es-PE")}
                    </td>
                    <td className="py-2.5 text-right">
                      {h.archivo_salida ? (
                        <a
                          href={`/api/v1/descargas/${encodeURIComponent(h.archivo_salida)}`}
                          download={h.archivo_salida}
                          className="inline-flex items-center gap-1 text-xs font-semibold text-navy-700 hover:text-navy-900"
                        >
                          <Download size={14} />
                          .docx
                        </a>
                      ) : (
                        <span className="text-xs text-slate-400">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-sm text-slate-500 py-4">
            Aún no hay generaciones registradas. Selecciona un documento e inicia la primera generación.
          </p>
        )}
      </div>
    </div>
  );
}
