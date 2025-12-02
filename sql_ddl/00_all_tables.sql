-- Script completo para crear todas las tablas
-- Ejecutar este script para crear toda la estructura de base de datos

-- Crear base de datos
CREATE DATABASE IF NOT EXISTS connectapi;
USE connectapi;

-- Tabla de usuarios (debe crearse primero por las foreign keys)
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
    INDEX idx_user_id (user_id),
    INDEX idx_os_login (os_login),
    INDEX idx_email (email),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Tabla principal de interacciones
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
    INDEX idx_interaction_id (interaction_id),
    INDEX idx_call_id (call_id),
    INDEX idx_external_call_id (external_call_id),
    INDEX idx_os_login (os_login),
    INDEX idx_user_id (user_id),
    INDEX idx_complete_id (complete_id),
    INDEX idx_start_time (start_time),
    INDEX idx_category (category),
    INDEX idx_status (status),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL ON UPDATE CASCADE,
    FOREIGN KEY (os_login) REFERENCES users(os_login) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Tabla de grupos
CREATE TABLE IF NOT EXISTS groups (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    group_id VARCHAR(255) NOT NULL UNIQUE,
    group_name VARCHAR(255) NOT NULL,
    description TEXT,
    created_at DATETIME,
    INDEX idx_group_id (group_id),
    INDEX idx_group_name (group_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Tabla de perfiles
CREATE TABLE IF NOT EXISTS profiles (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    profile_id VARCHAR(255) NOT NULL UNIQUE,
    profile_name VARCHAR(255) NOT NULL,
    description TEXT,
    created_at DATETIME,
    INDEX idx_profile_id (profile_id),
    INDEX idx_profile_name (profile_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Tabla de grabaciones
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
    INDEX idx_recording_id (recording_id),
    INDEX idx_call_id (call_id),
    INDEX idx_interaction_id (interaction_id),
    INDEX idx_status (status),
    FOREIGN KEY (interaction_id) REFERENCES interactions(interaction_id) ON DELETE CASCADE,
    FOREIGN KEY (call_id) REFERENCES interactions(call_id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Tabla de grabaciones de compliance
CREATE TABLE IF NOT EXISTS compliance_recordings (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    recording_id VARCHAR(255) NOT NULL UNIQUE,
    compliance_type VARCHAR(100),
    interaction_id VARCHAR(255),
    call_id VARCHAR(255),
    status VARCHAR(50),
    archived_at DATETIME,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_recording_id (recording_id),
    INDEX idx_compliance_type (compliance_type),
    INDEX idx_interaction_id (interaction_id),
    INDEX idx_call_id (call_id),
    FOREIGN KEY (interaction_id) REFERENCES interactions(interaction_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Tabla de sesiones de reproducción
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
    INDEX idx_session_id (session_id),
    INDEX idx_call_id (call_id),
    INDEX idx_interaction_id (interaction_id),
    INDEX idx_status (status),
    FOREIGN KEY (interaction_id) REFERENCES interactions(interaction_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Tabla de archivos archivados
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
    INDEX idx_archive_id (archive_id),
    INDEX idx_archive_type (archive_type),
    INDEX idx_call_id (call_id),
    INDEX idx_interaction_id (interaction_id),
    INDEX idx_status (status),
    FOREIGN KEY (interaction_id) REFERENCES interactions(interaction_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Tabla de eventos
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
    INDEX idx_event_id (event_id),
    INDEX idx_event_type (event_type),
    INDEX idx_severity (severity),
    INDEX idx_interaction_id (interaction_id),
    INDEX idx_call_id (call_id),
    INDEX idx_user_id (user_id),
    INDEX idx_timestamp (timestamp),
    FOREIGN KEY (interaction_id) REFERENCES interactions(interaction_id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Tabla de business data
CREATE TABLE IF NOT EXISTS business_data (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    interaction_id VARCHAR(255) NOT NULL,
    business_data_key VARCHAR(255),
    business_data_value TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_interaction_id (interaction_id),
    INDEX idx_business_data_key (business_data_key),
    FOREIGN KEY (interaction_id) REFERENCES interactions(interaction_id) ON DELETE CASCADE,
    UNIQUE KEY unique_interaction_key (interaction_id, business_data_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Tabla de logging de requests
CREATE TABLE IF NOT EXISTS api_requests (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    endpoint VARCHAR(500) NOT NULL,
    method VARCHAR(10) NOT NULL,
    request_params JSON,
    response_data JSON,
    status_code INT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_endpoint (endpoint),
    INDEX idx_method (method),
    INDEX idx_status_code (status_code),
    INDEX idx_timestamp (timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
