-- Tabla para almacenar business data relacionado con interacciones
--
-- IMPORTANTE: 
-- - SingleStore NO soporta FOREIGN KEY constraints. Las relaciones son lógicas.
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
-- - unique_interaction_key es UNIQUE, por lo que ya tiene un índice implícito.
-- - Esta tabla es COLUMNSTORE (almacenada en disco, no en memoria).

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
