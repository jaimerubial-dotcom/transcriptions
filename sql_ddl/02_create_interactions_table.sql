-- Tabla principal para almacenar interacciones (llamadas, chats, emails, etc.)
-- Esta es la tabla central que relaciona lógicamente con todas las demás
-- Relación lógica: recordings.interaction_id -> interactions.interaction_id, events.interaction_id -> interactions.interaction_id, etc.
--
-- IMPORTANTE: 
-- - SingleStore NO soporta FOREIGN KEY constraints. Las relaciones son lógicas.
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
--   interaction_id es UNIQUE, por lo que ya tiene un índice implícito.
-- - Esta tabla es COLUMNSTORE (almacenada en disco, optimizada para análisis).
--   Se especifica con CREATE COLUMNSTORE TABLE.

CREATE COLUMNSTORE TABLE IF NOT EXISTS interactions (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT 'ID interno autoincremental de la tabla',
    interaction_id VARCHAR(255) NOT NULL UNIQUE COMMENT 'ID único de la interacción en el sistema ConnectAPI (proporcionado por el API)',
    call_id VARCHAR(255) COMMENT 'ID de la llamada asociada (puede ser igual a interaction_id)',
    external_call_id VARCHAR(255) COMMENT 'ID externo de la llamada (proporcionado por sistemas externos)',
    title VARCHAR(500) COMMENT 'Título o asunto de la interacción',
    category VARCHAR(100) COMMENT 'Categoría de la interacción (ej: call, chat, email)',
    language VARCHAR(50) COMMENT 'Idioma detectado en la interacción',
    start_time DATETIME COMMENT 'Fecha y hora de inicio de la interacción',
    start_datetime DATETIME COMMENT 'Fecha y hora de inicio en formato datetime (alternativo)',
    timestamp DATETIME COMMENT 'Timestamp de la interacción (puede diferir de start_time)',
    duration VARCHAR(50) COMMENT 'Duración de la interacción en formato legible (ej: "5m 30s")',
    duration_seconds INT COMMENT 'Duración de la interacción en segundos (para cálculos)',
    direction VARCHAR(50) COMMENT 'Dirección de la interacción (inbound, outbound)',
    status VARCHAR(50) COMMENT 'Estado de la interacción (completed, failed, in_progress)',
    file_path TEXT COMMENT 'Ruta del archivo de audio/grabación asociado',
    file_name VARCHAR(500) COMMENT 'Nombre del archivo de audio/grabación',
    file_size BIGINT COMMENT 'Tamaño del archivo en bytes',
    file_size_bytes BIGINT COMMENT 'Tamaño del archivo en bytes (alternativo)',
    transcript TEXT COMMENT 'Transcripción completa de la interacción',
    has_recording BOOLEAN DEFAULT FALSE COMMENT 'Indica si existe una grabación de audio asociada',
    has_transcript BOOLEAN DEFAULT FALSE COMMENT 'Indica si existe una transcripción asociada',
    os_login VARCHAR(255) COMMENT 'Login del sistema operativo del usuario que realizó la interacción (relación lógica con users.os_login)',
    user_id VARCHAR(255) COMMENT 'ID del usuario que realizó la interacción (relación lógica con users.user_id)',
    user_name VARCHAR(255) COMMENT 'Nombre del usuario que realizó la interacción (denormalizado para consultas rápidas)',
    complete_id VARCHAR(255) COMMENT 'ID completo de la interacción (usado para búsquedas específicas)',
    created_at DATETIME COMMENT 'Fecha y hora de creación del registro',
    updated_at DATETIME COMMENT 'Fecha y hora de última actualización del registro',
    KEY (call_id) COMMENT 'Índice para búsquedas por call_id',
    KEY (external_call_id) COMMENT 'Índice para búsquedas por external_call_id',
    KEY (os_login) COMMENT 'Índice para JOINs con users por os_login',
    KEY (user_id) COMMENT 'Índice para JOINs con users por user_id',
    KEY (complete_id) COMMENT 'Índice para búsquedas por complete_id',
    KEY (category) COMMENT 'Índice para filtrar por categoría',
    KEY (status) COMMENT 'Índice para filtrar por estado',
    SORT KEY (start_time) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de inicio'
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- Las relaciones user_id -> users(user_id) y os_login -> users(os_login)
    -- son lógicas y deben manejarse a nivel de aplicación.
) COMMENT = 'Tabla principal de interacciones del sistema ConnectAPI. Almacena todas las interacciones (llamadas, chats, emails, etc.). Esta es la tabla central que relaciona lógicamente con recordings, events, archives, business_data, etc. mediante interaction_id.';
