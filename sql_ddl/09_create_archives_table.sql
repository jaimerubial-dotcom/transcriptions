-- Tabla para almacenar archivos archivados
-- Almacena información sobre archivos archivados mediante el Archiving Service
-- Relación lógica: archives.interaction_id -> interactions.interaction_id
-- PRIMARY KEY es archive_id directamente (no id autoincremental) para evitar problemas con shard key
--
-- IMPORTANTE: 
-- - SingleStore NO soporta FOREIGN KEY constraints. Las relaciones son lógicas.
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
-- - PRIMARY KEY es archive_id directamente para evitar problemas con shard key.

CREATE TABLE IF NOT EXISTS archives (
    archive_id VARCHAR(255) NOT NULL PRIMARY KEY COMMENT 'ID único del archivo archivado en el sistema ConnectAPI (proporcionado por el API)',
    archive_type VARCHAR(100) COMMENT 'Tipo de archivo archivado (ej: audio, transcript, metadata)',
    call_id VARCHAR(255) COMMENT 'ID de la llamada archivada (relación lógica con interactions.call_id)',
    interaction_id VARCHAR(255) COMMENT 'ID de la interacción archivada (relación lógica con interactions.interaction_id)',
    status VARCHAR(50) COMMENT 'Estado del archivo (archived, restored, expired)',
    archived_at DATETIME COMMENT 'Fecha y hora en que fue archivado el archivo',
    restored_at DATETIME COMMENT 'Fecha y hora en que fue restaurado el archivo (NULL si no ha sido restaurado)',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'Fecha y hora de creación del registro',
    KEY (archive_type) COMMENT 'Índice para filtrar por tipo de archivo',
    KEY (call_id) COMMENT 'Índice para JOINs con interactions por call_id',
    KEY (interaction_id) COMMENT 'Índice para JOINs con interactions por interaction_id',
    KEY (status) COMMENT 'Índice para filtrar por estado',
    SORT KEY (archived_at) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de archivado'
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- La relación interaction_id -> interactions(interaction_id) es lógica y debe manejarse a nivel de aplicación.
) COMMENT = 'Tabla de archivos archivados del sistema ConnectAPI. Almacena información sobre archivos archivados mediante el Archiving Service. Relación lógica con interactions mediante interaction_id y call_id. PRIMARY KEY es archive_id directamente.';

