-- Script completo para crear todas las tablas para SingleStore
-- Ejecutar este script para crear toda la estructura de base de datos
--
-- IMPORTANTE: 
-- - SingleStore NO soporta la ejecución de FOREIGN KEY constraints.
--   Las relaciones entre tablas son lógicas y deben manejarse a nivel de aplicación.
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
--   Las columnas UNIQUE ya crean índices implícitos, no crear índices adicionales.
-- - Todas las tablas son COLUMNSTORE (almacenadas en disco, no en memoria).
--   Se especifica con USING CLUSTERED COLUMNSTORE.
-- - Los índices se mantienen para mejorar el rendimiento de las consultas.

-- Crear base de datos
CREATE DATABASE IF NOT EXISTS connectapi;
USE connectapi;

-- Tabla de usuarios
-- NOTA: user_id y os_login son UNIQUE, por lo que ya tienen índices implícitos.
-- No se crean índices adicionales en estas columnas para evitar el error de múltiples índices HASH.
-- Esta tabla es COLUMNSTORE (almacenada en disco, no en memoria).
CREATE TABLE IF NOT EXISTS users (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL UNIQUE,
    os_login VARCHAR(255) NOT NULL UNIQUE,
    user_name VARCHAR(255),
    email VARCHAR(255),
    domain VARCHAR(255),
    role VARCHAR(100),
    status VARCHAR(50),
    created_at DATETIME,
    last_login DATETIME,
    KEY (email),
    KEY (status),
    SORT KEY (created_at)
) USING CLUSTERED COLUMNSTORE;

-- Tabla principal de interacciones
-- NOTA: interaction_id es UNIQUE, por lo que ya tiene un índice implícito.
CREATE TABLE IF NOT EXISTS interactions (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    interaction_id VARCHAR(255) NOT NULL UNIQUE,
    call_id VARCHAR(255),
    external_call_id VARCHAR(255),
    title VARCHAR(500),
    category VARCHAR(100),
    language VARCHAR(50),
    start_time DATETIME,
    start_datetime DATETIME,
    timestamp DATETIME,
    duration VARCHAR(50),
    duration_seconds INT,
    direction VARCHAR(50),
    status VARCHAR(50),
    file_path TEXT,
    file_name VARCHAR(500),
    file_size BIGINT,
    file_size_bytes BIGINT,
    transcript TEXT,
    has_recording BOOLEAN DEFAULT FALSE,
    has_transcript BOOLEAN DEFAULT FALSE,
    os_login VARCHAR(255),
    user_id VARCHAR(255),
    user_name VARCHAR(255),
    complete_id VARCHAR(255),
    created_at DATETIME,
    updated_at DATETIME,
    KEY (call_id),
    KEY (external_call_id),
    KEY (os_login),
    KEY (user_id),
    KEY (complete_id),
    KEY (category),
    KEY (status),
    SORT KEY (start_time)
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- Las relaciones user_id -> users(user_id) y os_login -> users(os_login)
    -- son lógicas y deben manejarse a nivel de aplicación.
) USING CLUSTERED COLUMNSTORE;

-- Tabla de grupos
-- NOTA: group_id es UNIQUE, por lo que ya tiene un índice implícito.
CREATE TABLE IF NOT EXISTS groups (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    group_id VARCHAR(255) NOT NULL UNIQUE,
    group_name VARCHAR(255) NOT NULL,
    description TEXT,
    created_at DATETIME,
    KEY (group_name),
    SORT KEY (created_at)
) USING CLUSTERED COLUMNSTORE;

-- Tabla de perfiles
-- NOTA: profile_id es UNIQUE, por lo que ya tiene un índice implícito.
CREATE TABLE IF NOT EXISTS profiles (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    profile_id VARCHAR(255) NOT NULL UNIQUE,
    profile_name VARCHAR(255) NOT NULL,
    description TEXT,
    created_at DATETIME,
    KEY (profile_name),
    SORT KEY (created_at)
) USING CLUSTERED COLUMNSTORE;

-- Tabla de grabaciones
-- NOTA: recording_id es UNIQUE, por lo que ya tiene un índice implícito.
CREATE TABLE IF NOT EXISTS recordings (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    recording_id VARCHAR(255) NOT NULL UNIQUE,
    call_id VARCHAR(255),
    interaction_id VARCHAR(255),
    status VARCHAR(50),
    start_time DATETIME,
    stop_time DATETIME,
    os_login VARCHAR(255),
    agent_id VARCHAR(255),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    KEY (call_id),
    KEY (interaction_id),
    KEY (status),
    SORT KEY (start_time)
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- Las relaciones interaction_id -> interactions(interaction_id) y call_id -> interactions(call_id)
    -- son lógicas y deben manejarse a nivel de aplicación.
) USING CLUSTERED COLUMNSTORE;

-- Tabla de grabaciones de compliance
-- NOTA: recording_id es UNIQUE, por lo que ya tiene un índice implícito.
-- Esta tabla es COLUMNSTORE (almacenada en disco, no en memoria).
CREATE TABLE IF NOT EXISTS compliance_recordings (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    recording_id VARCHAR(255) NOT NULL UNIQUE,
    compliance_type VARCHAR(100),
    interaction_id VARCHAR(255),
    call_id VARCHAR(255),
    status VARCHAR(50),
    archived_at DATETIME,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    KEY (compliance_type),
    KEY (interaction_id),
    KEY (call_id),
    SORT KEY (archived_at)
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- La relación interaction_id -> interactions(interaction_id) es lógica y debe manejarse a nivel de aplicación.
) USING CLUSTERED COLUMNSTORE;

-- Tabla de sesiones de reproducción
-- NOTA: session_id es UNIQUE, por lo que ya tiene un índice implícito.
-- Esta tabla es COLUMNSTORE (almacenada en disco, no en memoria).
CREATE TABLE IF NOT EXISTS playback_sessions (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    session_id VARCHAR(255) NOT NULL UNIQUE,
    call_id VARCHAR(255),
    interaction_id VARCHAR(255),
    status VARCHAR(50),
    start_time DATETIME,
    stop_time DATETIME,
    stream_url TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    KEY (call_id),
    KEY (interaction_id),
    KEY (status),
    SORT KEY (start_time)
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- La relación interaction_id -> interactions(interaction_id) es lógica y debe manejarse a nivel de aplicación.
) USING CLUSTERED COLUMNSTORE;

-- Tabla de archivos archivados
-- NOTA: archive_id es UNIQUE, por lo que ya tiene un índice implícito.
-- Esta tabla es COLUMNSTORE (almacenada en disco, no en memoria).
CREATE TABLE IF NOT EXISTS archives (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    archive_id VARCHAR(255) NOT NULL UNIQUE,
    archive_type VARCHAR(100),
    call_id VARCHAR(255),
    interaction_id VARCHAR(255),
    status VARCHAR(50),
    archived_at DATETIME,
    restored_at DATETIME,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    KEY (archive_type),
    KEY (call_id),
    KEY (interaction_id),
    KEY (status),
    SORT KEY (archived_at)
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- La relación interaction_id -> interactions(interaction_id) es lógica y debe manejarse a nivel de aplicación.
) USING CLUSTERED COLUMNSTORE;

-- Tabla de eventos
-- NOTA: event_id es UNIQUE, por lo que ya tiene un índice implícito.
CREATE TABLE IF NOT EXISTS events (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    event_id VARCHAR(255) NOT NULL UNIQUE,
    event_type VARCHAR(100),
    severity VARCHAR(50),
    message TEXT,
    interaction_id VARCHAR(255),
    call_id VARCHAR(255),
    user_id VARCHAR(255),
    os_login VARCHAR(255),
    timestamp DATETIME,
    metadata JSON,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    KEY (event_type),
    KEY (severity),
    KEY (interaction_id),
    KEY (call_id),
    KEY (user_id),
    SORT KEY (timestamp)
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- Las relaciones interaction_id -> interactions(interaction_id) y user_id -> users(user_id)
    -- son lógicas y deben manejarse a nivel de aplicación.
) USING CLUSTERED COLUMNSTORE;

-- Tabla de business data
-- NOTA: unique_interaction_key es UNIQUE, por lo que ya tiene un índice implícito.
CREATE TABLE IF NOT EXISTS business_data (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    interaction_id VARCHAR(255) NOT NULL,
    business_data_key VARCHAR(255),
    business_data_value TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    KEY (business_data_key),
    UNIQUE KEY unique_interaction_key (interaction_id, business_data_key),
    SORT KEY (created_at)
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- La relación interaction_id -> interactions(interaction_id) es lógica y debe manejarse a nivel de aplicación.
) USING CLUSTERED COLUMNSTORE;

-- Tabla de logging de requests
CREATE TABLE IF NOT EXISTS api_requests (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    endpoint VARCHAR(500) NOT NULL,
    method VARCHAR(10) NOT NULL,
    request_params JSON,
    response_data JSON,
    status_code INT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    KEY (endpoint),
    KEY (method),
    KEY (status_code),
    SORT KEY (timestamp)
) USING CLUSTERED COLUMNSTORE;
