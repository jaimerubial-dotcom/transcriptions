-- Tabla para almacenar grabaciones de llamadas
-- Almacena información sobre grabaciones de audio iniciadas/controladas mediante el Recording Control Service
-- Relación lógica: recordings.interaction_id -> interactions.interaction_id
--
-- IMPORTANTE: 
-- - SingleStore NO soporta FOREIGN KEY constraints. Las relaciones son lógicas.
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
--   recording_id es UNIQUE, por lo que ya tiene un índice implícito.
-- - Esta tabla es COLUMNSTORE (almacenada en disco, optimizada para análisis).
--   Se especifica con CREATE COLUMNSTORE TABLE.

CREATE COLUMNSTORE TABLE IF NOT EXISTS recordings (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT 'ID interno autoincremental de la tabla',
    recording_id VARCHAR(255) NOT NULL UNIQUE COMMENT 'ID único de la grabación en el sistema ConnectAPI (proporcionado por el API)',
    call_id VARCHAR(255) COMMENT 'ID de la llamada que se está grabando (relación lógica con interactions.call_id)',
    interaction_id VARCHAR(255) COMMENT 'ID de la interacción asociada (relación lógica con interactions.interaction_id)',
    status VARCHAR(50) COMMENT 'Estado de la grabación (recording, stopped, paused, error)',
    start_time DATETIME COMMENT 'Fecha y hora de inicio de la grabación',
    stop_time DATETIME COMMENT 'Fecha y hora de finalización de la grabación',
    os_login VARCHAR(255) COMMENT 'Login del sistema operativo del usuario que inició la grabación',
    agent_id VARCHAR(255) COMMENT 'ID del agente que inició la grabación',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'Fecha y hora de creación del registro',
    KEY (call_id) COMMENT 'Índice para JOINs con interactions por call_id',
    KEY (interaction_id) COMMENT 'Índice para JOINs con interactions por interaction_id',
    KEY (status) COMMENT 'Índice para filtrar por estado',
    SORT KEY (start_time) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de inicio'
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- Las relaciones interaction_id -> interactions(interaction_id) y call_id -> interactions(call_id)
    -- son lógicas y deben manejarse a nivel de aplicación.
) COMMENT = 'Tabla de grabaciones de llamadas del sistema ConnectAPI. Almacena información sobre grabaciones de audio iniciadas/controladas mediante el Recording Control Service. Relación lógica con interactions mediante interaction_id y call_id.';
