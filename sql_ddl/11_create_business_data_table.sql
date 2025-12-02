-- Tabla para almacenar business data relacionado con interacciones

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
