-- Tabla para almacenar grabaciones de compliance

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
