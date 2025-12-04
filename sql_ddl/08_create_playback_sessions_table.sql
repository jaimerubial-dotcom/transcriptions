-- Tabla para almacenar sesiones de reproducción
-- Almacena información sobre sesiones de reproducción de audio iniciadas mediante el Playback Service
-- Relación lógica: playback_sessions.interaction_id -> interactions.interaction_id
-- PRIMARY KEY es session_id directamente (no id autoincremental) para evitar problemas con shard key
--
-- IMPORTANTE: 
-- - SingleStore NO soporta FOREIGN KEY constraints. Las relaciones son lógicas.
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
-- - PRIMARY KEY es session_id directamente para evitar problemas con shard key.

CREATE TABLE IF NOT EXISTS playback_sessions (
    session_id VARCHAR(255) NOT NULL PRIMARY KEY COMMENT 'ID único de la sesión de reproducción en el sistema ConnectAPI (proporcionado por el API)',
    call_id VARCHAR(255) COMMENT 'ID de la llamada que se está reproduciendo (relación lógica con interactions.call_id)',
    interaction_id VARCHAR(255) COMMENT 'ID de la interacción asociada (relación lógica con interactions.interaction_id)',
    status VARCHAR(50) COMMENT 'Estado de la sesión de reproducción (playing, stopped, paused, error)',
    start_time DATETIME COMMENT 'Fecha y hora de inicio de la reproducción',
    stop_time DATETIME COMMENT 'Fecha y hora de finalización de la reproducción',
    stream_url TEXT COMMENT 'URL del stream de audio para la reproducción',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'Fecha y hora de creación del registro',
    KEY (call_id) COMMENT 'Índice para JOINs con interactions por call_id',
    KEY (interaction_id) COMMENT 'Índice para JOINs con interactions por interaction_id',
    KEY (status) COMMENT 'Índice para filtrar por estado',
    SORT KEY (start_time) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de inicio'
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- La relación interaction_id -> interactions(interaction_id) es lógica y debe manejarse a nivel de aplicación.
) COMMENT = 'Tabla de sesiones de reproducción del sistema ConnectAPI. Almacena información sobre sesiones de reproducción de audio iniciadas mediante el Playback Service. Relación lógica con interactions mediante interaction_id y call_id. PRIMARY KEY es session_id directamente.';

