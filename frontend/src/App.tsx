import { useCallback, useEffect, useState } from "react";
import {
  FileSpreadsheet,
  FileText,
  History,
  LayoutGrid,
  Scale,
} from "lucide-react";
import {
  fetchDashboardStats,
  fetchDocumentos,
  fetchHealth,
  fetchHistorial,
  fetchPlantillasDinamicas,
} from "./api/client";
import { AuditHistory } from "./components/AuditHistory";
import { BatchExcelGenerator } from "./components/BatchExcelGenerator";
import { DashboardOverview } from "./components/DashboardOverview";
import { DocumentGenerator } from "./components/DocumentGenerator";
import type {
  DashboardStats,
  DocumentoResumen,
  HealthResponse,
  HistorialItem,
  PlantillaDinamica,
} from "./types/documento";

type Tab = "generador" | "lote_excel" | "dashboard" | "historial";

export function App() {
  const [tab, setTab] = useState<Tab>("generador");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [plantillas, setPlantillas] = useState<PlantillaDinamica[]>([]);
  const [documentos, setDocumentos] = useState<DocumentoResumen[]>([]);
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [historial, setHistorial] = useState<HistorialItem[]>([]);
  const [selectedCodigo, setSelectedCodigo] = useState("VEH-2026-001");
  const [backendError, setBackendError] = useState<string | null>(null);

  const cargarDatos = useCallback(async () => {
    const [hRes, plRes, docsRes, stRes, histRes] = await Promise.allSettled([
      fetchHealth(),
      fetchPlantillasDinamicas(),
      fetchDocumentos(),
      fetchDashboardStats(),
      fetchHistorial(50),
    ]);

    if (hRes.status === "fulfilled") {
      setHealth(hRes.value);
      setBackendError(hRes.value.database_ok ? null : "Servicio de datos no disponible temporalmente.");
    } else {
      setHealth(null);
      setBackendError("Conectando con el servicio local...");
    }

    if (plRes.status === "fulfilled") setPlantillas(plRes.value);
    if (docsRes.status === "fulfilled") setDocumentos(docsRes.value);
    if (stRes.status === "fulfilled") setStats(stRes.value);
    if (histRes.status === "fulfilled") setHistorial(histRes.value);
  }, []);

  useEffect(() => {
    void cargarDatos();
  }, [cargarDatos]);

  useEffect(() => {
    if (!health || !health.database_ok || health.device.includes("cargando")) {
      const timer = window.setInterval(() => {
        void cargarDatos();
      }, 5000);
      return () => window.clearInterval(timer);
    }
  }, [health, cargarDatos]);

  const handleOpenDocumento = (codigo: string) => {
    setSelectedCodigo(codigo);
    setTab("generador");
  };

  const online = Boolean(health?.database_ok);

  const navItems: { id: Tab; label: string; icon: typeof FileText; badge?: number }[] = [
    { id: "generador", label: "Redactar Documento", icon: FileText },
    { id: "lote_excel", label: "Carga por Excel", icon: FileSpreadsheet },
    { id: "dashboard", label: "Resumen", icon: LayoutGrid },
    { id: "historial", label: "Historial", icon: History, badge: historial.length || undefined },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-[#f6f8fb]">
      {/* Encabezado limpio e institucional */}
      <header className="sticky top-0 z-30 bg-gradient-to-r from-navy-950 via-navy-900 to-navy-800 text-white shadow-md">
        <div className="h-1 bg-gradient-to-r from-gold-600 via-gold-400 to-gold-600" />
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          {/* Marca del Estudio */}
          <div className="flex items-center gap-3 min-w-0">
            <div className="h-10 w-10 rounded-xl bg-gradient-to-br from-gold-400/25 to-gold-600/10 border border-gold-400/40 flex items-center justify-center shrink-0">
              <Scale size={20} className="text-gold-400" />
            </div>
            <div className="truncate">
              <h1 className="text-base sm:text-lg font-bold tracking-tight text-white truncate">
                Estudio Jurídico Pino Ponce
              </h1>
              <p className="text-[11px] text-slate-300 truncate">
                Plataforma de Emisión Documental
              </p>
            </div>
          </div>

          {/* Navegación integrada tipo cápsula */}
          <nav className="hidden md:flex items-center gap-1 bg-white/8 p-1 rounded-xl border border-white/10">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = tab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setTab(item.id)}
                  className={`inline-flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition cursor-pointer ${
                    active
                      ? "bg-white text-navy-950 shadow-xs"
                      : "text-slate-200 hover:text-white hover:bg-white/10"
                  }`}
                >
                  <Icon size={15} className={active ? "text-gold-600" : ""} />
                  <span>{item.label}</span>
                  {item.badge !== undefined && (
                    <span
                      className={`text-[10px] px-1.5 py-0.2 rounded-full ${
                        active ? "bg-navy-900/10 text-navy-900" : "bg-white/15 text-white"
                      }`}
                    >
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>

          {/* Indicador discreto de estado */}
          <div className="flex items-center gap-2 shrink-0">
            <span
              className={`inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium border ${
                online
                  ? "bg-emerald-500/15 text-emerald-200 border-emerald-400/30"
                  : "bg-amber-500/15 text-amber-200 border-amber-400/30"
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  online ? "bg-emerald-400 animate-pulse" : "bg-amber-400"
                }`}
              />
              {online ? "Sistema activo" : "Conectando"}
            </span>
          </div>
        </div>

        {/* Navegación móvil */}
        <div className="md:hidden flex overflow-x-auto gap-1 px-4 pb-2.5 border-t border-white/10 pt-2">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setTab(item.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold whitespace-nowrap cursor-pointer ${
                  active ? "bg-white text-navy-950" : "text-slate-200 bg-white/5"
                }`}
              >
                <Icon size={14} />
                {item.label}
              </button>
            );
          })}
        </div>
      </header>

      {/* Contenido principal */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6">
        {backendError && (
          <div className="mb-5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs font-medium text-amber-900">
            {backendError}
          </div>
        )}

        {tab === "generador" && (
          <DocumentGenerator
            documentos={documentos}
            plantillas={plantillas}
            selectedCodigo={selectedCodigo}
            onCodigoChange={setSelectedCodigo}
            onGenerationSuccess={() => void cargarDatos()}
          />
        )}

        {tab === "lote_excel" && (
          <BatchExcelGenerator
            plantillas={plantillas}
            onBatchComplete={() => void cargarDatos()}
          />
        )}

        {tab === "dashboard" && (
          <DashboardOverview
            stats={stats}
            documentos={documentos}
            onSelectDocumento={handleOpenDocumento}
            onGoToGenerator={() => setTab("generador")}
            onGoToExcel={() => setTab("lote_excel")}
          />
        )}

        {tab === "historial" && (
          <AuditHistory
            historial={historial}
            onSelectDocumento={handleOpenDocumento}
          />
        )}
      </main>
    </div>
  );
}

export default App;
