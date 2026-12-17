-- ============================================================================
-- Sistema de Generación Automática de Informes Jurídicos con IA-NLP
-- Esquema de base de datos para una aplicación de gestión documental jurídica
-- Script 01: Creación del Modelo Relacional en PostgreSQL
-- ============================================================================

-- Limpieza idempotente para reinicialización controlada
DROP VIEW IF EXISTS vista_informes_completos CASCADE;
DROP TABLE IF EXISTS historial_generaciones CASCADE;
DROP TABLE IF EXISTS informes CASCADE;
DROP TABLE IF EXISTS expedientes CASCADE;
DROP TABLE IF EXISTS abogados CASCADE;

-- ----------------------------------------------------------------------------
-- 1. Tabla de Abogados del Estudio Jurídico
-- ----------------------------------------------------------------------------
CREATE TABLE abogados (
    codigo_abg      VARCHAR(20) PRIMARY KEY,
    nombres_apellidos VARCHAR(150) NOT NULL,
    colegiatura_cap VARCHAR(30) NOT NULL,
    especialidad    VARCHAR(100) NOT NULL,
    correo          VARCHAR(120),
    activo          BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE abogados IS 'Catálogo de abogados asociados responsables de los casos e informes.';

-- ----------------------------------------------------------------------------
-- 2. Tabla de Expedientes Judiciales / Administrativos (Inventario Real)
-- ----------------------------------------------------------------------------
CREATE TABLE expedientes (
    id                  SERIAL PRIMARY KEY,
    nro_registro        VARCHAR(40) NOT NULL UNIQUE,
    patrocinado         VARCHAR(200) NOT NULL,
    celular_patrocinado VARCHAR(40),
    codigo_abg          VARCHAR(20) REFERENCES abogados(codigo_abg) ON UPDATE CASCADE,
    parte_contraria     VARCHAR(200),
    detalle_caso        VARCHAR(250) NOT NULL,
    carpeta_fiscal      VARCHAR(60),
    nro_expediente      VARCHAR(80),
    juzgado_sala        VARCHAR(180),
    observaciones       VARCHAR(100),
    creado_en           TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_expedientes_registro ON expedientes(nro_registro);
CREATE INDEX idx_expedientes_patrocinado ON expedientes(patrocinado);

COMMENT ON TABLE expedientes IS 'Inventario real de expedientes patrocinados por el Estudio Jurídico.';

-- ----------------------------------------------------------------------------
-- 3. Tabla Principal de Informes (Datos del Encabezado)
-- ----------------------------------------------------------------------------
CREATE TABLE informes (
    codigo_informe  VARCHAR(30) PRIMARY KEY,
    tipo_documento  VARCHAR(40) NOT NULL DEFAULT 'INFORME_JURIDICO'
                    CHECK (tipo_documento IN (
                        'INFORME_JURIDICO',
                        'CONTRADOCUMENTO',
                        'TRANSCRIPCION',
                        'ESCRITO_CUMPLIMIENTO',
                        'ESCRITO_APELACION'
                    )),
    expediente_id   INTEGER NOT NULL REFERENCES expedientes(id) ON DELETE RESTRICT,
    codigo_abg      VARCHAR(20) NOT NULL REFERENCES abogados(codigo_abg) ON UPDATE CASCADE,
    titulo          VARCHAR(250) NOT NULL,
    fecha_emision   DATE NOT NULL DEFAULT CURRENT_DATE,
    area            VARCHAR(100) NOT NULL,
    solicitante     VARCHAR(180) NOT NULL,
    responsable     VARCHAR(180) NOT NULL,
    especialista    VARCHAR(150),
    nro_escrito     VARCHAR(30),
    sumilla         VARCHAR(200),
    estado          VARCHAR(40) NOT NULL DEFAULT 'PENDIENTE'
                    CHECK (estado IN ('PENDIENTE', 'EN_PROCESO', 'GENERADO', 'ARCHIVADO')),
    creado_en       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_informes_area ON informes(area);
CREATE INDEX idx_informes_fecha ON informes(fecha_emision DESC);

COMMENT ON TABLE informes IS 'Registro maestro de informes jurídicos con los campos de encabezado.';

-- ----------------------------------------------------------------------------
-- 4. Tabla de Auditoría / Historial de Generaciones (.docx + Qwen3-1.7B)
-- ----------------------------------------------------------------------------
CREATE TABLE historial_generaciones (
    id                  SERIAL PRIMARY KEY,
    codigo_informe      VARCHAR(30) NOT NULL REFERENCES informes(codigo_informe) ON DELETE CASCADE,
    modelo_ia           VARCHAR(100) NOT NULL,
    uso_ia              BOOLEAN NOT NULL DEFAULT TRUE,
    tiempo_segundos     NUMERIC(8, 2) NOT NULL DEFAULT 0.00,
    ruta_archivo_docx   VARCHAR(300) NOT NULL,
    estado_generacion   VARCHAR(30) NOT NULL DEFAULT 'EXITOSO'
                        CHECK (estado_generacion IN ('EXITOSO', 'ERROR')),
    detalle_error       TEXT,
    generado_en         TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_historial_codigo ON historial_generaciones(codigo_informe, generado_en DESC);

COMMENT ON TABLE historial_generaciones IS 'Bitácora de documentos .docx generados y métricas del modelo IA.';

-- ----------------------------------------------------------------------------
-- 5. Vista Consolidada para Consulta Rápida de Encabezados
-- ----------------------------------------------------------------------------
CREATE VIEW vista_informes_completos AS
SELECT
    i.codigo_informe,
    i.tipo_documento,
    i.titulo,
    i.fecha_emision,
    i.area,
    i.solicitante,
    i.responsable,
    COALESCE(i.especialista, 'No aplica') AS especialista,
    COALESCE(i.nro_escrito, '001') AS nro_escrito,
    COALESCE(i.sumilla, i.titulo) AS sumilla,
    i.estado,
    e.nro_registro,
    e.patrocinado,
    e.celular_patrocinado,
    e.parte_contraria,
    e.detalle_caso,
    COALESCE(e.carpeta_fiscal, 'No aplica') AS carpeta_fiscal,
    COALESCE(e.nro_expediente, 'En trámite / Sin número asignado') AS nro_expediente,
    COALESCE(e.juzgado_sala, 'Por determinar') AS juzgado_sala,
    a.codigo_abg,
    a.nombres_apellidos AS abogado_responsable,
    a.colegiatura_cap,
    a.especialidad AS especialidad_abogado
FROM informes i
INNER JOIN expedientes e ON i.expediente_id = e.id
INNER JOIN abogados a ON i.codigo_abg = a.codigo_abg;
