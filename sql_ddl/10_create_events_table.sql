-- Tabla para almacenar eventos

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
