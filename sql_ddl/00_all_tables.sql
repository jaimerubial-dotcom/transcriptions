-- Script completo para crear todas las tablas para SingleStore
-- Ejecutar este script para crear toda la estructura de base de datos
--
-- IMPORTANTE: 
-- - SingleStore NO soporta la ejecución de FOREIGN KEY constraints.
--   Las relaciones entre tablas son lógicas y deben manejarse a nivel de aplicación.
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
--   Las columnas PRIMARY KEY y UNIQUE ya crean índices HASH implícitos.
--   NO crear índices adicionales (KEY) en columnas que ya tienen PRIMARY KEY o UNIQUE.
-- - Todas las tablas son COLUMNSTORE por defecto (almacenadas en disco, optimizadas para análisis).
--   No es necesario especificar COLUMNSTORE explícitamente.
-- - Las UNIQUE keys deben incluir todas las columnas del SHARD KEY.
--   Para tablas pequeñas usamos REFERENCE TABLE (replicada, no necesita shard key).
--   Para tablas grandes usamos la columna única como PRIMARY KEY directamente.

-- Crear base de datos
CREATE DATABASE IF NOT EXISTS connectapi;
USE connectapi;

-- Tabla de usuarios del sistema ConnectAPI
-- Almacena información de usuarios que pueden iniciar sesión y realizar llamadas
-- Relación lógica: interactions.user_id -> users.user_id, interactions.os_login -> users.os_login
-- REFERENCE TABLE: Tabla pequeña replicada en todos los nodos, no necesita shard key
CREATE REFERENCE TABLE IF NOT EXISTS users (
    user_id VARCHAR(255) NOT NULL PRIMARY KEY COMMENT 'ID único del usuario en el sistema ConnectAPI (proporcionado por el API)',
    os_login VARCHAR(255) NOT NULL UNIQUE COMMENT 'Login del sistema operativo del usuario (usado para autenticación)',
    user_name VARCHAR(255) COMMENT 'Nombre completo o display name del usuario',
    email VARCHAR(255) COMMENT 'Dirección de correo electrónico del usuario',
    domain VARCHAR(255) COMMENT 'Dominio de red al que pertenece el usuario',
    role VARCHAR(100) COMMENT 'Rol del usuario en el sistema (ej: admin, agent, supervisor)',
    status VARCHAR(50) COMMENT 'Estado del usuario (ej: active, inactive, suspended)',
    created_at DATETIME COMMENT 'Fecha y hora de creación del registro del usuario',
    last_login DATETIME COMMENT 'Fecha y hora del último inicio de sesión del usuario',
    KEY (email) COMMENT 'Índice para búsquedas por email',
    KEY (status) COMMENT 'Índice para filtrar por estado',
    -- NOTA: user_id tiene índice implícito por ser PRIMARY KEY, os_login tiene índice implícito por ser UNIQUE
    -- No crear KEY adicionales en estas columnas para evitar "Multiple HASH indices on the same columns"
    SORT KEY (created_at) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de creación'
) COMMENT = 'Tabla de usuarios del sistema ConnectAPI. Almacena información de usuarios que pueden iniciar sesión y realizar llamadas. Relación lógica con interactions mediante user_id y os_login. REFERENCE TABLE (replicada) para evitar problemas con shard keys.';

-- Tabla principal de interacciones (llamadas, chats, emails, etc.)
-- Almacena todas las interacciones del sistema ConnectAPI
-- Esta es la tabla central que relaciona lógicamente con recordings, events, archives, etc.
-- PRIMARY KEY es interaction_id directamente (no id autoincremental) para evitar problemas con shard key
CREATE TABLE IF NOT EXISTS interactions (
    interaction_id VARCHAR(255) NOT NULL PRIMARY KEY COMMENT 'ID único de la interacción en el sistema ConnectAPI (proporcionado por el API)',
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
    -- NOTA: interaction_id tiene índice implícito por ser PRIMARY KEY
    -- No crear KEY adicional en interaction_id para evitar "Multiple HASH indices on the same columns"
    SORT KEY (start_time) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de inicio'
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- Las relaciones user_id -> users(user_id) y os_login -> users(os_login)
    -- son lógicas y deben manejarse a nivel de aplicación.
) COMMENT = 'Tabla principal de interacciones del sistema ConnectAPI. Almacena todas las interacciones (llamadas, chats, emails, etc.). Esta es la tabla central que relaciona lógicamente con recordings, events, archives, business_data, etc. mediante interaction_id. PRIMARY KEY es interaction_id directamente.';

-- Tabla de grupos de usuarios
-- Almacena información de grupos organizacionales a los que pertenecen los usuarios
-- REFERENCE TABLE: Tabla pequeña replicada en todos los nodos, no necesita shard key
CREATE REFERENCE TABLE IF NOT EXISTS groups (
    group_id VARCHAR(255) NOT NULL PRIMARY KEY COMMENT 'ID único del grupo en el sistema ConnectAPI (proporcionado por el API)',
    group_name VARCHAR(255) NOT NULL COMMENT 'Nombre del grupo',
    description TEXT COMMENT 'Descripción del grupo y su propósito',
    created_at DATETIME COMMENT 'Fecha y hora de creación del grupo',
    KEY (group_name) COMMENT 'Índice para búsquedas por nombre',
    -- NOTA: group_id tiene índice implícito por ser PRIMARY KEY
    -- No crear KEY adicional en group_id para evitar "Multiple HASH indices on the same columns"
    SORT KEY (created_at) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de creación'
) COMMENT = 'Tabla de grupos de usuarios del sistema ConnectAPI. Almacena información de grupos organizacionales a los que pueden pertenecer los usuarios. REFERENCE TABLE (replicada) para evitar problemas con shard keys.';

-- Tabla de perfiles de usuarios
-- Almacena información de perfiles/roles que definen permisos y configuraciones
-- REFERENCE TABLE: Tabla pequeña replicada en todos los nodos, no necesita shard key
CREATE REFERENCE TABLE IF NOT EXISTS profiles (
    profile_id VARCHAR(255) NOT NULL PRIMARY KEY COMMENT 'ID único del perfil en el sistema ConnectAPI (proporcionado por el API)',
    profile_name VARCHAR(255) NOT NULL COMMENT 'Nombre del perfil',
    description TEXT COMMENT 'Descripción del perfil y sus permisos',
    created_at DATETIME COMMENT 'Fecha y hora de creación del perfil',
    KEY (profile_name) COMMENT 'Índice para búsquedas por nombre',
    -- NOTA: profile_id tiene índice implícito por ser PRIMARY KEY
    -- No crear KEY adicional en profile_id para evitar "Multiple HASH indices on the same columns"
    SORT KEY (created_at) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de creación'
) COMMENT = 'Tabla de perfiles de usuarios del sistema ConnectAPI. Almacena información de perfiles/roles que definen permisos y configuraciones para los usuarios. REFERENCE TABLE (replicada) para evitar problemas con shard keys.';

-- Tabla de grabaciones de llamadas
-- Almacena información sobre grabaciones de audio iniciadas/controladas mediante el Recording Control Service
-- Relación lógica: recordings.interaction_id -> interactions.interaction_id
-- PRIMARY KEY es recording_id directamente (no id autoincremental) para evitar problemas con shard key
CREATE TABLE IF NOT EXISTS recordings (
    recording_id VARCHAR(255) NOT NULL PRIMARY KEY COMMENT 'ID único de la grabación en el sistema ConnectAPI (proporcionado por el API)',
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
    -- NOTA: recording_id tiene índice implícito por ser PRIMARY KEY
    -- No crear KEY adicional en recording_id para evitar "Multiple HASH indices on the same columns"
    SORT KEY (start_time) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de inicio'
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- Las relaciones interaction_id -> interactions(interaction_id) y call_id -> interactions(call_id)
    -- son lógicas y deben manejarse a nivel de aplicación.
) COMMENT = 'Tabla de grabaciones de llamadas del sistema ConnectAPI. Almacena información sobre grabaciones de audio iniciadas/controladas mediante el Recording Control Service. Relación lógica con interactions mediante interaction_id y call_id. PRIMARY KEY es recording_id directamente.';

-- Tabla de grabaciones de compliance
-- Almacena información sobre grabaciones de compliance (regulatorias, legales, etc.)
-- Relación lógica: compliance_recordings.interaction_id -> interactions.interaction_id
-- PRIMARY KEY es recording_id directamente (no id autoincremental) para evitar problemas con shard key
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
    -- NOTA: recording_id tiene índice implícito por ser PRIMARY KEY
    -- No crear KEY adicional en recording_id para evitar "Multiple HASH indices on the same columns"
    SORT KEY (archived_at) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de archivado'
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- La relación interaction_id -> interactions(interaction_id) es lógica y debe manejarse a nivel de aplicación.
) COMMENT = 'Tabla de grabaciones de compliance del sistema ConnectAPI. Almacena información sobre grabaciones de compliance (regulatorias, legales, etc.). Relación lógica con interactions mediante interaction_id y call_id. PRIMARY KEY es recording_id directamente.';

-- Tabla de sesiones de reproducción
-- Almacena información sobre sesiones de reproducción de audio iniciadas mediante el Playback Service
-- Relación lógica: playback_sessions.interaction_id -> interactions.interaction_id
-- PRIMARY KEY es session_id directamente (no id autoincremental) para evitar problemas con shard key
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
    -- NOTA: session_id tiene índice implícito por ser PRIMARY KEY
    -- No crear KEY adicional en session_id para evitar "Multiple HASH indices on the same columns"
    SORT KEY (start_time) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de inicio'
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- La relación interaction_id -> interactions(interaction_id) es lógica y debe manejarse a nivel de aplicación.
) COMMENT = 'Tabla de sesiones de reproducción del sistema ConnectAPI. Almacena información sobre sesiones de reproducción de audio iniciadas mediante el Playback Service. Relación lógica con interactions mediante interaction_id y call_id. PRIMARY KEY es session_id directamente.';

-- Tabla de archivos archivados
-- Almacena información sobre archivos archivados mediante el Archiving Service
-- Relación lógica: archives.interaction_id -> interactions.interaction_id
-- PRIMARY KEY es archive_id directamente (no id autoincremental) para evitar problemas con shard key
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
    -- NOTA: archive_id tiene índice implícito por ser PRIMARY KEY
    -- No crear KEY adicional en archive_id para evitar "Multiple HASH indices on the same columns"
    SORT KEY (archived_at) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de archivado'
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- La relación interaction_id -> interactions(interaction_id) es lógica y debe manejarse a nivel de aplicación.
) COMMENT = 'Tabla de archivos archivados del sistema ConnectAPI. Almacena información sobre archivos archivados mediante el Archiving Service. Relación lógica con interactions mediante interaction_id y call_id. PRIMARY KEY es archive_id directamente.';

-- Tabla de eventos del sistema
-- Almacena eventos y notificaciones del sistema ConnectAPI
-- Relación lógica: events.interaction_id -> interactions.interaction_id, events.user_id -> users.user_id
-- PRIMARY KEY es event_id directamente (no id autoincremental) para evitar problemas con shard key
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
    -- NOTA: event_id tiene índice implícito por ser PRIMARY KEY
    -- No crear KEY adicional en event_id para evitar "Multiple HASH indices on the same columns"
    SORT KEY (timestamp) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha del evento'
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- Las relaciones interaction_id -> interactions(interaction_id) y user_id -> users(user_id)
    -- son lógicas y deben manejarse a nivel de aplicación.
) COMMENT = 'Tabla de eventos del sistema ConnectAPI. Almacena eventos y notificaciones del sistema. Relación lógica con interactions mediante interaction_id y call_id, y con users mediante user_id. PRIMARY KEY es event_id directamente.';

-- Tabla de business data relacionado con interacciones
-- Almacena datos de negocio adicionales asociados a interacciones (key-value pairs)
-- Relación lógica: business_data.interaction_id -> interactions.interaction_id
-- PRIMARY KEY compuesto (interaction_id, business_data_key) para evitar problemas con shard key
CREATE TABLE IF NOT EXISTS business_data (
    interaction_id VARCHAR(255) NOT NULL COMMENT 'ID de la interacción asociada (relación lógica con interactions.interaction_id)',
    business_data_key VARCHAR(255) NOT NULL COMMENT 'Clave del dato de negocio (ej: customer_id, order_id, campaign_id)',
    business_data_value TEXT COMMENT 'Valor del dato de negocio (puede ser texto, JSON, etc.)',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'Fecha y hora de creación del registro',
    PRIMARY KEY (interaction_id, business_data_key) COMMENT 'Clave primaria compuesta para garantizar unicidad por interacción y clave',
    -- NOTA: interaction_id y business_data_key están en el PRIMARY KEY compuesto, tienen índices implícitos
    -- No crear KEY adicionales en estas columnas para evitar "Multiple HASH indices on the same columns"
    SORT KEY (created_at) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de creación'
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- La relación interaction_id -> interactions(interaction_id) es lógica y debe manejarse a nivel de aplicación.
) COMMENT = 'Tabla de business data del sistema ConnectAPI. Almacena datos de negocio adicionales asociados a interacciones en formato key-value. Relación lógica con interactions mediante interaction_id. PRIMARY KEY compuesto (interaction_id, business_data_key).';

-- Tabla de logging de requests al API
-- Almacena un log de todas las peticiones realizadas al API de ConnectAPI para auditoría y análisis
-- PRIMARY KEY autoincremental (id) ya que no hay una columna única natural para esta tabla de logging
CREATE TABLE IF NOT EXISTS api_requests (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT 'ID interno autoincremental de la tabla',
    endpoint VARCHAR(500) NOT NULL COMMENT 'Endpoint del API que fue llamado (ej: /v1/calls, /v1/users)',
    method VARCHAR(10) NOT NULL COMMENT 'Método HTTP utilizado (GET, POST, PUT, DELETE)',
    request_params JSON COMMENT 'Parámetros de la petición en formato JSON (query params, body, etc.)',
    response_data JSON COMMENT 'Datos de la respuesta del API en formato JSON (para análisis posterior)',
    status_code INT COMMENT 'Código de estado HTTP de la respuesta (200, 404, 500, etc.)',
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'Fecha y hora en que se realizó la petición',
    KEY (endpoint) COMMENT 'Índice para filtrar por endpoint',
    KEY (method) COMMENT 'Índice para filtrar por método HTTP',
    KEY (status_code) COMMENT 'Índice para filtrar por código de estado',
    -- NOTA: id tiene índice implícito por ser PRIMARY KEY
    -- No crear KEY adicional en id para evitar "Multiple HASH indices on the same columns"
    SORT KEY (timestamp) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha'
) COMMENT = 'Tabla de logging de requests al API de ConnectAPI. Almacena un log de todas las peticiones realizadas al API para auditoría, análisis de uso y debugging. PRIMARY KEY autoincremental (id) ya que no hay una columna única natural.';

