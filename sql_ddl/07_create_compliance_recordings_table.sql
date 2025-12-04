-- Tabla para almacenar grabaciones de compliance
-- Almacena información sobre grabaciones de compliance (regulatorias, legales, etc.)
-- Relación lógica: compliance_recordings.interaction_id -> interactions.interaction_id
-- PRIMARY KEY es recording_id directamente (no id autoincremental) para evitar problemas con shard key
--
-- IMPORTANTE: 
-- - SingleStore NO soporta FOREIGN KEY constraints. Las relaciones son lógicas.
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
-- - PRIMARY KEY es recording_id directamente para evitar problemas con shard key.

CREATE TABLE IF NOT EXISTS compliance_recordings (
    recording_id VARCHAR(255) NOT NULL PRIMARY KEY COMMENT 'ID único de la grabación de compliance en el sistema ConnectAPI (proporcionado por el API)',
    compliance_type VARCHAR(100) COMMENT 'Tipo de compliance (ej: regulatory, legal, audit)',
    interaction_id VARCHAR(255) COMMENT 'ID de la interacción asociada (relación lógica con interactions.interaction_id)',
    call_id VARCHAR(255) COMMENT 'ID de la llamada asociada (relación lógica con interactions.call_id)',
    status VARCHAR(50) COMMENT 'Estado de la grabación de compliance (archived, active, expired)',
    archived_at DATETIME COMMENT 'Fecha y hora en que fue archivada la grabación',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'Fecha y hora de creación del registro',
    KEY (compliance_type) COMMENT 'Índice para filtrar por tipo de compliance',
    KEY (interaction_id) COMMENT 'Índice para JOINs con interactions por interaction_id',
    KEY (call_id) COMMENT 'Índice para JOINs con interactions por call_id',
    SORT KEY (archived_at) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de archivado'
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- La relación interaction_id -> interactions(interaction_id) es lógica y debe manejarse a nivel de aplicación.
) COMMENT = 'Tabla de grabaciones de compliance del sistema ConnectAPI. Almacena información sobre grabaciones de compliance (regulatorias, legales, etc.). Relación lógica con interactions mediante interaction_id y call_id. PRIMARY KEY es recording_id directamente.';

