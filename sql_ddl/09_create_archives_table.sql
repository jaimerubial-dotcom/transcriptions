-- Tabla para almacenar archivos archivados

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
