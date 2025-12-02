-- Tabla para almacenar grabaciones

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
