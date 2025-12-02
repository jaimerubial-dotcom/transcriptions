-- Tabla para almacenar sesiones de reproducción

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
