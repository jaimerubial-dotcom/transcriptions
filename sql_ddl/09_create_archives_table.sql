-- Tabla para almacenar archivos archivados
--
-- IMPORTANTE: 
-- - SingleStore NO soporta FOREIGN KEY constraints. Las relaciones son lógicas.
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
-- - archive_id es UNIQUE, por lo que ya tiene un índice implícito.
-- - Esta tabla es COLUMNSTORE (almacenada en disco, no en memoria).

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
