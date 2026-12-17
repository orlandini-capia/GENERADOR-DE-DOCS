DROP TABLE IF EXISTS historial_generaciones CASCADE;
DROP TABLE IF EXISTS documentos CASCADE;
DROP TABLE IF EXISTS tipos_plantilla CASCADE;

CREATE TABLE tipos_plantilla (
    id SERIAL PRIMARY KEY,
    clave VARCHAR(16) NOT NULL UNIQUE,
    nombre VARCHAR(120) NOT NULL,
    archivo_docx VARCHAR(160) NOT NULL,
    prompt_seccion1_rol TEXT NOT NULL,
    prompt_seccion2_rol TEXT NOT NULL
);

CREATE TABLE documentos (
    codigo VARCHAR(30) PRIMARY KEY,
    tipo_plantilla_id INTEGER NOT NULL REFERENCES tipos_plantilla(id) ON DELETE RESTRICT,
    titulo_asunto VARCHAR(250) NOT NULL,
    solicitante VARCHAR(200) NOT NULL,
    contraparte_destinatario VARCHAR(200) NOT NULL,
    abogado_responsable VARCHAR(160) NOT NULL,
    colegiatura VARCHAR(40) NOT NULL,
    lugar_fecha VARCHAR(120) NOT NULL,
    datos_especificos JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_documentos_tipo ON documentos(tipo_plantilla_id);

CREATE TABLE historial_generaciones (
    id SERIAL PRIMARY KEY,
    documento_codigo VARCHAR(30) NOT NULL REFERENCES documentos(codigo) ON DELETE CASCADE,
    modo_ia BOOLEAN NOT NULL DEFAULT FALSE,
    tiempo_segundos NUMERIC(8, 2) NOT NULL DEFAULT 0.00,
    estado VARCHAR(20) NOT NULL CHECK (estado IN ('EXITOSO', 'ERROR')),
    mensaje_error TEXT,
    archivo_salida VARCHAR(255),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_historial_doc_fecha ON historial_generaciones(documento_codigo, created_at DESC);

INSERT INTO tipos_plantilla (id, clave, nombre, archivo_docx, prompt_seccion1_rol, prompt_seccion2_rol) VALUES
    (1, 'VEH', 'Minuta de Compraventa Vehicular', '01_plantilla_minuta_compraventa_vehicular.docx',
     'Redacta antecedentes, estado del vehículo y saneamiento por evicción y vicios ocultos.',
     'Redacta condiciones de pago, transferencia de riesgo y entrega del vehículo.'),
    (2, 'CN', 'Carta Notarial de Requerimiento', '02_plantilla_carta_notarial_requerimiento.docx',
     'Redacta antecedentes contractuales, obligación vencida e incumplimiento.',
     'Redacta el apercibimiento legal y las consecuencias del incumplimiento.'),
    (3, 'JUD', 'Escrito Judicial de Apelación', '03_plantilla_escrito_judicial_apelacion.docx',
     'Redacta los fundamentos de hecho y la defensa técnica.',
     'Redacta la fundamentación jurídica y la solicitud correspondiente.'),
    (4, 'ARR', 'Contrato de Arrendamiento de Inmueble', '04_plantilla_contrato_arrendamiento_inmueble.docx',
     'Redacta el destino del inmueble, servicios, mantenimiento y mejoras.',
     'Redacta penalidades, causales de resolución y restitución del inmueble.'),
    (5, 'ADM', 'Solicitud Administrativa ante Entidad', '05_plantilla_solicitud_administrativa_entidad.docx',
     'Redacta el petitorio y los fundamentos de hecho.',
     'Redacta el sustento legal y el requerimiento administrativo.');

SELECT setval('tipos_plantilla_id_seq', (SELECT MAX(id) FROM tipos_plantilla));
