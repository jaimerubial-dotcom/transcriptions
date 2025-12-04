-- Tabla para almacenar eventos del sistema
-- Almacena eventos y notificaciones del sistema ConnectAPI
-- Relación lógica: events.interaction_id -> interactions.interaction_id, events.user_id -> users.user_id
-- PRIMARY KEY es event_id directamente (no id autoincremental) para evitar problemas con shard key
--
-- IMPORTANTE: 
-- - SingleStore NO soporta FOREIGN KEY constraints. Las relaciones son lógicas.
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
-- - PRIMARY KEY es event_id directamente para evitar problemas con shard key.

CREATE TABLE IF NOT EXISTS events (
    event_id VARCHAR(255) NOT NULL PRIMARY KEY COMMENT 'ID único del evento en el sistema ConnectAPI (proporcionado por el API)',
    event_type VARCHAR(100) COMMENT 'Tipo de evento (ej: call_started, call_ended, recording_started, error)',
    severity VARCHAR(50) COMMENT 'Severidad del evento (info, warning, error, critical)',
    message TEXT COMMENT 'Mensaje descriptivo del evento',
    interaction_id VARCHAR(255) COMMENT 'ID de la interacción asociada (relación lógica con interactions.interaction_id)',
    call_id VARCHAR(255) COMMENT 'ID de la llamada asociada (relación lógica con interactions.call_id)',
    user_id VARCHAR(255) COMMENT 'ID del usuario asociado (relación lógica con users.user_id)',
    os_login VARCHAR(255) COMMENT 'Login del sistema operativo del usuario asociado',
    timestamp DATETIME COMMENT 'Fecha y hora en que ocurrió el evento',
    metadata JSON COMMENT 'Metadatos adicionales del evento en formato JSON (puede contener información estructurada)',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'Fecha y hora de creación del registro',
    KEY (event_type) COMMENT 'Índice para filtrar por tipo de evento',
    KEY (severity) COMMENT 'Índice para filtrar por severidad',
    KEY (interaction_id) COMMENT 'Índice para JOINs con interactions por interaction_id',
    KEY (call_id) COMMENT 'Índice para JOINs con interactions por call_id',
    KEY (user_id) COMMENT 'Índice para JOINs con users por user_id',
    SORT KEY (timestamp) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha del evento'
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- Las relaciones interaction_id -> interactions(interaction_id) y user_id -> users(user_id)
    -- son lógicas y deben manejarse a nivel de aplicación.
) COMMENT = 'Tabla de eventos del sistema ConnectAPI. Almacena eventos y notificaciones del sistema. Relación lógica con interactions mediante interaction_id y call_id, y con users mediante user_id. PRIMARY KEY es event_id directamente.';

