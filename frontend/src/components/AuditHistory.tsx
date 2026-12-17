import { useState } from "react";
import { CheckCircle2, Download, History, Search, XCircle } from "lucide-react";
import type { HistorialItem } from "../types/documento";

interface Props {
  historial: HistorialItem[];
  onSelectDocumento: (codigo: string) => void;
}

export function AuditHistory({ historial, onSelectDocumento }: Props) {
  const [query, setQuery] = useState("");
  const [estadoFiltro, setEstadoFiltro] = useState<"TODOS" | "EXITOSO" | "ERROR">("TODOS");

  const filtrados = historial.filter((h) => {
    const matchText =
      !query.trim() ||
      h.documento_codigo.toLowerCase().includes(query.toLowerCase()) ||
      (h.tipo_nombre ?? "").toLowerCase().includes(query.toLowerCase());
    const matchEstado = estadoFiltro === "TODOS" || h.estado === estadoFiltro;
    return matchText && matchEstado;
  });

  return (
    <div className="rounded-xl bg-white border border-slate-200 p-5 shadow-xs space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <h2 className="font-bold text-navy-900 text-lg flex items-center gap-2">
          <History size={19} className="text-navy-700" />
          Auditoría e Historial de Generaciones (PostgreSQL)
        </h2>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search
              size={14}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
            />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filtrar código o plantilla..."
              className="pl-8 pr-3 py-1.5 text-sm rounded-lg border border-slate-300 focus:border-navy-800 focus:outline-none"
            />
          </div>

          <select
            value={estadoFiltro}
            onChange={(e) => setEstadoFiltro(e.target.value as "TODOS" | "EXITOSO" | "ERROR")}
            className="py-1.5 px-2.5 text-sm rounded-lg border border-slate-300 bg-white"
          >
            <option value="TODOS">Todos los estados</option>
            <option value="EXITOSO">EXITOSO</option>
            <option value="ERROR">ERROR</option>
          </select>
        </div>
      </div>

      {filtrados.length === 0 ? (
        <p className="text-sm text-slate-500 py-8 text-center">
          No hay registros de auditoría que coincidan con el filtro.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <th className="py-2.5 pr-4">ID</th>
                <th className="py-2.5 pr-4">Código</th>
                <th className="py-2.5 pr-4">Plantilla</th>
                <th className="py-2.5 pr-4">Modo</th>
                <th className="py-2.5 pr-4">Estado</th>
                <th className="py-2.5 pr-4">Duración</th>
                <th className="py-2.5 pr-4">Detalle / Error</th>
                <th className="py-2.5 pr-4">Fecha</th>
                <th className="py-2.5 text-right">Descarga</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtrados.map((item) => (
                <tr key={item.id} className="hover:bg-slate-50">
                  <td className="py-2.5 pr-4 text-xs text-slate-400">#{item.id}</td>
                  <td className="py-2.5 pr-4 font-mono font-bold text-navy-800">
                    <button
                      onClick={() => onSelectDocumento(item.documento_codigo)}
                      className="hover:underline cursor-pointer"
                    >
                      {item.documento_codigo}
                    </button>
                  </td>
                  <td className="py-2.5 pr-4 text-slate-700">
                    {item.tipo_nombre ?? item.tipo_clave ?? "—"}
                  </td>
                  <td className="py-2.5 pr-4">
                    <span
                      className={`text-xs font-semibold px-2 py-0.5 rounded-full ${
                        item.modo_ia
                          ? "bg-purple-100 text-purple-800"
                          : "bg-slate-100 text-slate-700"
                      }`}
                    >
                      {item.modo_ia ? "Qwen3-1.7B" : "Base"}
                    </span>
                  </td>
                  <td className="py-2.5 pr-4">
                    {item.estado === "EXITOSO" ? (
                      <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
                        <CheckCircle2 size={14} /> EXITOSO
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-xs font-semibold text-red-700">
                        <XCircle size={14} /> ERROR
                      </span>
                    )}
                  </td>
                  <td className="py-2.5 pr-4 text-slate-600">{item.tiempo_segundos} s</td>
                  <td className="py-2.5 pr-4 text-xs text-slate-500 max-w-xs truncate">
                    {item.mensaje_error || item.archivo_salida || "—"}
                  </td>
                  <td className="py-2.5 pr-4 text-xs text-slate-500">
                    {new Date(item.created_at).toLocaleString("es-PE")}
                  </td>
                  <td className="py-2.5 text-right">
                    {item.archivo_salida ? (
                      <a
                        href={`/api/v1/descargas/${encodeURIComponent(item.archivo_salida)}`}
                        download={item.archivo_salida}
                        className="inline-flex items-center gap-1 text-xs font-semibold text-navy-700 hover:underline"
                      >
                        <Download size={14} /> Descargar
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
      )}
    </div>
  );
}
