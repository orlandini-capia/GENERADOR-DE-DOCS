import { useEffect, useState } from "react";
import {
  AlertCircle,
  Building2,
  Car,
  CheckCircle2,
  Download,
  Eraser,
  FileText,
  Gavel,
  Landmark,
  Loader2,
  MailWarning,
  Plus,
  Search,
  Sparkles,
} from "lucide-react";
import {
  ApiError,
  fetchDocumentoPreview,
  generarDirectoDesdeFormulario,
} from "../api/client";
import type {
  DocumentoResumen,
  GenerarStreamResult,
  PlantillaDinamica,
} from "../types/documento";

interface Props {
  documentos: DocumentoResumen[];
  plantillas: PlantillaDinamica[];
  selectedCodigo: string;
  onCodigoChange: (codigo: string) => void;
  onGenerationSuccess: () => void;
}

const META_VISUAL: Record<
  string,
  { tituloCorto: string; subtitulo: string; filtroLabel: string; icon: typeof FileText }
> = {
  VEH: {
    tituloCorto: "Minuta Vehicular",
    subtitulo: "Transferencia automotor",
    filtroLabel: "Vehicular",
    icon: Car,
  },
  CN: {
    tituloCorto: "Carta Notarial",
    subtitulo: "Requerimiento formal",
    filtroLabel: "Notarial",
    icon: MailWarning,
  },
  JUD: {
    tituloCorto: "Escrito Judicial",
    subtitulo: "Recurso de apelación",
    filtroLabel: "Judicial",
    icon: Gavel,
  },
  ARR: {
    tituloCorto: "Arrendamiento",
    subtitulo: "Contrato de inmueble",
    filtroLabel: "Inmuebles",
    icon: Building2,
  },
  ADM: {
    tituloCorto: "Solicitud Entidad",
    subtitulo: "Trámite administrativo",
    filtroLabel: "Entidades",
    icon: Landmark,
  },
};

const FILTROS: { id: string; label: string }[] = [
  { id: "TODOS", label: "Todos" },
  { id: "VEH", label: "Vehicular" },
  { id: "CN", label: "Notarial" },
  { id: "JUD", label: "Judicial" },
  { id: "ARR", label: "Inmuebles" },
  { id: "ADM", label: "Entidades" },
];

function extraerSeccionesDeTxt(contenidoTxt: string): { s1: string; s2: string } {
  const m1 = contenidoTxt.match(
    /DIRECTRIZ\s+SECCI[ÓO]N\s*1[^:]*:\s*([\s\S]+?)(?=\n\s*DIRECTRIZ\s+SECCI[ÓO]N\s*2|$)/i
  );
  const m2 = contenidoTxt.match(/DIRECTRIZ\s+SECCI[ÓO]N\s*2[^:]*:\s*([\s\S]+)$/i);
  return {
    s1: m1 ? m1[1].trim() : contenidoTxt.trim(),
    s2: m2 ? m2[1].trim() : "",
  };
}

function construirEstadoVacio(plantilla: PlantillaDinamica): Record<string, Record<string, string>> {
  const estado: Record<string, Record<string, string>> = {};
  for (const g of plantilla.grupos) {
    estado[g.grupo] = {};
    for (const c of g.campos) {
      estado[g.grupo][c.key] = "";
    }
  }
  return estado;
}

export function DocumentGenerator({
  documentos,
  plantillas,
  selectedCodigo,
  onCodigoChange,
  onGenerationSuccess,
}: Props) {
  const [tipoClave, setTipoClave] = useState<string>("VEH");
  const [codigoDoc, setCodigoDoc] = useState<string>(selectedCodigo || "VEH-2026-001");
  const [lugarFecha, setLugarFecha] = useState<string>("Puno, 16 de diciembre de 2026");
  const [camposDinamicos, setCamposDinamicos] = useState<Record<string, Record<string, string>>>({});
  const [texto1, setTexto1] = useState<string>("");
  const [texto2, setTexto2] = useState<string>("");

  const [usarIa, setUsarIa] = useState<boolean>(false);
  const [guardarEnBd, setGuardarEnBd] = useState<boolean>(true);

  const [filtroCatalogo, setFiltroCatalogo] = useState<string>("TODOS");
  const [busqueda, setBusqueda] = useState<string>("");
  const [cargandoCaso, setCargandoCaso] = useState<boolean>(false);
  const [generando, setGenerando] = useState<boolean>(false);
  const [resultado, setResultado] = useState<GenerarStreamResult | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const plantillaActiva =
    plantillas.find((p) => p.clave === tipoClave) ?? plantillas[0] ?? null;

  const seleccionarPlantilla = (nuevaClave: string) => {
    setTipoClave(nuevaClave);
    setResultado(null);
    setErrorMsg(null);

    const pl = plantillas.find((p) => p.clave === nuevaClave);
    if (!pl) return;

    const ejemplo = documentos.find((d) => d.tipo_clave === nuevaClave);
    if (ejemplo) {
      void cargarExpediente(ejemplo.codigo, pl);
    } else {
      setCamposDinamicos(construirEstadoVacio(pl));
      setCodigoDoc(`${pl.prefijo}001`);
      setLugarFecha("Puno, 16 de diciembre de 2026");
      setTexto1("");
      setTexto2("");
    }
  };

  const nuevoEnBlanco = () => {
    if (!plantillaActiva) return;
    const correlativo = String(
      documentos.filter((d) => d.tipo_clave === plantillaActiva.clave).length + 1
    ).padStart(3, "0");
    setCamposDinamicos(construirEstadoVacio(plantillaActiva));
    setCodigoDoc(`${plantillaActiva.prefijo}${correlativo}`);
    setLugarFecha("Puno, 16 de diciembre de 2026");
    setTexto1("");
    setTexto2("");
    setResultado(null);
    setErrorMsg(null);
  };

  const cargarExpediente = async (
    codigoTarget: string,
    plantillaOverride?: PlantillaDinamica
  ) => {
    const target = codigoTarget.trim().toUpperCase();
    if (!target) return;
    setCargandoCaso(true);
    setErrorMsg(null);
    setResultado(null);
    try {
      const prev = await fetchDocumentoPreview(target);
      const clave = prev.tipo_plantilla.clave;
      const pl =
        plantillaOverride ?? plantillas.find((p) => p.clave === clave) ?? plantillaActiva;

      setTipoClave(clave);
      setCodigoDoc(prev.codigo);
      onCodigoChange(prev.codigo);
      setLugarFecha(prev.lugar_fecha);

      if (pl) {
        const nuevoEstado = construirEstadoVacio(pl);
        const rawDatos = (prev.datos_especificos ?? {}) as Record<string, unknown>;
        for (const g of pl.grupos) {
          const bloque = rawDatos[g.grupo];
          if (bloque && typeof bloque === "object") {
            for (const c of g.campos) {
              const v = (bloque as Record<string, unknown>)[c.key];
              nuevoEstado[g.grupo][c.key] = v !== undefined && v !== null ? String(v) : "";
            }
          } else if (g.grupo === "abogado") {
            nuevoEstado.abogado = {
              nombre: prev.abogado_responsable,
              colegiatura: prev.colegiatura,
            };
          }
        }
        setCamposDinamicos(nuevoEstado);
      }

      const { s1, s2 } = extraerSeccionesDeTxt(prev.contenido_txt);
      setTexto1(s1);
      setTexto2(s2);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg(err instanceof Error ? err.message : "No se pudo abrir el expediente.");
      }
    } finally {
      setCargandoCaso(false);
    }
  };

  useEffect(() => {
    if (plantillas.length > 0 && Object.keys(camposDinamicos).length === 0) {
      void cargarExpediente(selectedCodigo || "VEH-2026-001");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [plantillas.length]);

  useEffect(() => {
    if (selectedCodigo && selectedCodigo !== codigoDoc && plantillas.length > 0) {
      void cargarExpediente(selectedCodigo);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedCodigo]);

  const handleCampoChange = (grupo: string, key: string, valor: string) => {
    setCamposDinamicos((prev) => ({
      ...prev,
      [grupo]: {
        ...(prev[grupo] ?? {}),
        [key]: valor,
      },
    }));
  };

  const handleGenerarWord = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!plantillaActiva) return;

    setGenerando(true);
    setErrorMsg(null);
    setResultado(null);
    try {
      const res = await generarDirectoDesdeFormulario({
        tipo_clave: plantillaActiva.clave,
        codigo: codigoDoc.trim() || undefined,
        lugar_fecha: lugarFecha.trim() || "Puno, 16 de diciembre de 2026",
        datos_especificos: camposDinamicos,
        texto1,
        texto2,
        usar_ia: usarIa,
        guardar_en_bd: guardarEnBd,
      });
      setResultado(res);
      setCodigoDoc(res.codigo);
      onGenerationSuccess();

      const link = document.createElement("a");
      link.href = res.download_url;
      link.download = res.archivo_salida;
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg(err instanceof Error ? err.message : "Error al generar el documento.");
      }
    } finally {
      setGenerando(false);
    }
  };

  const docsFiltrados = documentos.filter((d) => {
    const okTipo = filtroCatalogo === "TODOS" || d.tipo_clave === filtroCatalogo;
    const okTexto =
      !busqueda.trim() ||
      d.codigo.toLowerCase().includes(busqueda.toLowerCase()) ||
      d.solicitante.toLowerCase().includes(busqueda.toLowerCase()) ||
      d.titulo_asunto.toLowerCase().includes(busqueda.toLowerCase());
    return okTipo && okTexto;
  });

  return (
    <div className="space-y-6">
      {/* Selector visual de tipo de documento */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
        {plantillas.map((p) => {
          const active = p.clave === tipoClave;
          const visual = META_VISUAL[p.clave] ?? {
            tituloCorto: p.nombre,
            subtitulo: "Formato oficial",
            filtroLabel: p.clave,
            icon: FileText,
          };
          const Icon = visual.icon;
          return (
            <button
              key={p.clave}
              type="button"
              disabled={generando}
              onClick={() => seleccionarPlantilla(p.clave)}
              className={`group relative text-left p-4 rounded-2xl border transition-all cursor-pointer ${
                active
                  ? "bg-navy-900 text-white border-navy-900 shadow-md ring-2 ring-gold-400/50"
                  : "bg-white text-slate-800 border-slate-200/90 hover:border-gold-500 hover:shadow-sm"
              }`}
            >
              <div
                className={`h-9 w-9 rounded-xl flex items-center justify-center mb-3 transition ${
                  active
                    ? "bg-gold-500/20 text-gold-400"
                    : "bg-slate-100 text-navy-800 group-hover:bg-gold-100 group-hover:text-gold-600"
                }`}
              >
                <Icon size={19} />
              </div>
              <div className="text-sm font-bold leading-snug">{visual.tituloCorto}</div>
              <div
                className={`text-xs mt-0.5 ${
                  active ? "text-slate-300" : "text-slate-500"
                }`}
              >
                {visual.subtitulo}
              </div>
            </button>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Columna izquierda: Expedientes guardados */}
        <aside className="lg:col-span-4 rounded-2xl bg-white border border-slate-200/90 p-5 shadow-xs space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h3 className="font-bold text-navy-950 text-sm">Expedientes</h3>
              <p className="text-xs text-slate-500">Selecciona uno para cargar sus datos</p>
            </div>
            <button
              type="button"
              onClick={nuevoEnBlanco}
              disabled={generando}
              className="inline-flex items-center gap-1 rounded-xl bg-navy-900 hover:bg-navy-800 text-white px-3 py-1.5 text-xs font-semibold transition cursor-pointer shrink-0"
            >
              <Plus size={14} />
              Nuevo
            </button>
          </div>

          <div className="relative">
            <Search
              size={15}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
            />
            <input
              value={busqueda}
              onChange={(e) => setBusqueda(e.target.value)}
              placeholder="Buscar cliente, asunto o código..."
              className="w-full pl-9 pr-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:border-navy-800 focus:outline-none transition"
            />
          </div>

          <div className="flex flex-wrap gap-1.5">
            {FILTROS.map((f) => (
              <button
                key={f.id}
                type="button"
                onClick={() => setFiltroCatalogo(f.id)}
                className={`text-[11px] font-semibold px-2.5 py-1 rounded-lg transition cursor-pointer ${
                  filtroCatalogo === f.id
                    ? "bg-navy-900 text-white"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                }`}
              >
                {f.label}
              </button>
            ))}
          </div>

          <div className="space-y-2 max-h-[600px] overflow-y-auto pr-1">
            {docsFiltrados.map((doc) => {
              const active = codigoDoc.trim().toUpperCase() === doc.codigo;
              const cat = META_VISUAL[doc.tipo_clave]?.filtroLabel ?? doc.tipo_clave;
              return (
                <button
                  key={doc.codigo}
                  type="button"
                  disabled={generando || cargandoCaso}
                  onClick={() => void cargarExpediente(doc.codigo)}
                  className={`w-full text-left p-3 rounded-xl border transition cursor-pointer ${
                    active
                      ? "border-navy-800 bg-blue-50/60 shadow-2xs"
                      : "border-slate-100 bg-slate-50/60 hover:bg-white hover:border-slate-300"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-navy-900 truncate">
                      {doc.solicitante}
                    </span>
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded-md bg-white border border-slate-200 text-slate-600 shrink-0">
                      {cat}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500 truncate mt-0.5">
                    {doc.titulo_asunto}
                  </div>
                  <div className="text-[11px] font-mono text-slate-400 mt-1">
                    {doc.codigo}
                  </div>
                </button>
              );
            })}
            {docsFiltrados.length === 0 && (
              <p className="text-xs text-slate-400 text-center py-6">
                No se encontraron expedientes con ese criterio.
              </p>
            )}
          </div>
        </aside>

        {/* Columna derecha: Formulario limpio y adaptable */}
        <section className="lg:col-span-8 space-y-4">
          {errorMsg && (
            <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-red-900 flex items-start gap-3">
              <AlertCircle size={19} className="shrink-0 mt-0.5 text-red-600" />
              <div className="text-sm">
                <div className="font-semibold">Revisa los datos ingresados</div>
                <p className="text-xs text-red-800 mt-0.5">{errorMsg}</p>
              </div>
            </div>
          )}

          {resultado && (
            <div className="rounded-2xl bg-emerald-50 border border-emerald-200 p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="h-10 w-10 rounded-xl bg-emerald-600/10 text-emerald-700 flex items-center justify-center shrink-0">
                  <CheckCircle2 size={22} />
                </div>
                <div>
                  <div className="text-sm font-bold text-emerald-950">
                    Documento generado correctamente
                  </div>
                  <div className="text-xs text-emerald-800">
                    {resultado.archivo_salida}
                  </div>
                </div>
              </div>
              <a
                href={resultado.download_url}
                download={resultado.archivo_salida}
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white font-semibold px-4 py-2.5 text-xs transition shrink-0"
              >
                <Download size={15} />
                Descargar nuevamente
              </a>
            </div>
          )}

          {plantillaActiva && (
            <form
              onSubmit={handleGenerarWord}
              className="rounded-2xl bg-white border border-slate-200/90 p-6 shadow-xs space-y-6"
            >
              {/* Cabecera del formulario */}
              <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-100">
                <div>
                  <span className="text-[11px] font-bold uppercase tracking-wider text-gold-600">
                    Formato seleccionado
                  </span>
                  <h2 className="text-xl font-bold text-navy-950">
                    {plantillaActiva.nombre}
                  </h2>
                </div>

                <div className="flex items-center gap-2">
                  {cargandoCaso && (
                    <span className="inline-flex items-center gap-1.5 text-xs text-slate-500 mr-2">
                      <Loader2 size={14} className="animate-spin" />
                      Cargando...
                    </span>
                  )}
                  <button
                    type="button"
                    onClick={nuevoEnBlanco}
                    disabled={generando}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 hover:bg-slate-50 text-slate-600 px-3 py-2 text-xs font-semibold transition cursor-pointer"
                  >
                    <Eraser size={14} />
                    Limpiar campos
                  </button>
                </div>
              </div>

              {/* Identificación básica */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                    Código de referencia
                  </label>
                  <input
                    value={codigoDoc}
                    onChange={(e) => setCodigoDoc(e.target.value.toUpperCase())}
                    placeholder={`${plantillaActiva.prefijo}001`}
                    required
                    className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-slate-50/70 focus:bg-white focus:border-navy-800 focus:outline-none font-mono transition"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                    Lugar y fecha de emisión
                  </label>
                  <input
                    value={lugarFecha}
                    onChange={(e) => setLugarFecha(e.target.value)}
                    placeholder="Puno, 16 de diciembre de 2026"
                    required
                    className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-slate-50/70 focus:bg-white focus:border-navy-800 focus:outline-none transition"
                  />
                </div>
              </div>

              {/* Bloques de campos dinámicos según el documento elegido */}
              <div className="space-y-5">
                {plantillaActiva.grupos.map((grupo) => (
                  <div
                    key={grupo.grupo}
                    className="rounded-2xl border border-slate-200/80 bg-slate-50/40 p-4 sm:p-5 space-y-3.5"
                  >
                    <div className="flex items-center gap-2">
                      <span className="h-4 w-1 rounded-full bg-gold-500" />
                      <h3 className="text-xs font-bold uppercase tracking-wider text-navy-900">
                        {grupo.titulo}
                      </h3>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                      {grupo.campos.map((campo) => (
                        <div
                          key={`${grupo.grupo}.${campo.key}`}
                          className={grupo.campos.length === 1 ? "sm:col-span-2" : ""}
                        >
                          <label className="block text-xs font-medium text-slate-600 mb-1">
                            {campo.label}
                          </label>
                          <input
                            value={camposDinamicos[grupo.grupo]?.[campo.key] ?? ""}
                            onChange={(e) =>
                              handleCampoChange(grupo.grupo, campo.key, e.target.value)
                            }
                            placeholder={campo.placeholder}
                            required
                            className="w-full px-3.5 py-2 text-sm rounded-xl border border-slate-200 bg-white focus:border-navy-800 focus:outline-none transition"
                          />
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>

              {/* Redacción de cláusulas / secciones */}
              <div className="rounded-2xl border border-amber-200/80 bg-gold-100/40 p-4 sm:p-5 space-y-4">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="h-4 w-1 rounded-full bg-navy-900" />
                    <h3 className="text-xs font-bold uppercase tracking-wider text-navy-950">
                      Contenido y Cláusulas del Documento
                    </h3>
                  </div>

                  <label className="inline-flex items-center gap-2 text-xs font-medium text-navy-900 cursor-pointer select-none">
                    <input
                      type="checkbox"
                      checked={usarIa}
                      onChange={(e) => setUsarIa(e.target.checked)}
                      disabled={generando}
                      className="accent-navy-900 rounded"
                    />
                    <Sparkles size={13} className="text-gold-600" />
                    Mejorar redacción con IA
                  </label>
                </div>

                <div className="space-y-3.5">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      {plantillaActiva.etiqueta_seccion1}
                    </label>
                    <textarea
                      rows={3}
                      value={texto1}
                      onChange={(e) => setTexto1(e.target.value)}
                      placeholder={plantillaActiva.placeholder_seccion1}
                      className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-white focus:border-navy-800 focus:outline-none leading-relaxed transition"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      {plantillaActiva.etiqueta_seccion2}
                    </label>
                    <textarea
                      rows={3}
                      value={texto2}
                      onChange={(e) => setTexto2(e.target.value)}
                      placeholder={plantillaActiva.placeholder_seccion2}
                      className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-white focus:border-navy-800 focus:outline-none leading-relaxed transition"
                    />
                  </div>
                </div>
              </div>

              {/* Pie de acción */}
              <div className="pt-2 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-600 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={guardarEnBd}
                    onChange={(e) => setGuardarEnBd(e.target.checked)}
                    disabled={generando}
                    className="accent-navy-900 rounded"
                  />
                  Guardar en mis expedientes
                </label>

                <button
                  type="submit"
                  disabled={generando}
                  className="inline-flex items-center justify-center gap-2.5 rounded-xl bg-gradient-to-r from-navy-900 to-navy-800 hover:from-navy-950 hover:to-navy-900 text-white font-semibold px-7 py-3.5 text-sm shadow-sm transition disabled:opacity-50 cursor-pointer"
                >
                  {generando ? (
                    <Loader2 size={18} className="animate-spin" />
                  ) : (
                    <Download size={18} className="text-gold-400" />
                  )}
                  {generando ? "Generando documento..." : "Generar y Descargar Word"}
                </button>
              </div>
            </form>
          )}
        </section>
      </div>
    </div>
  );
}
