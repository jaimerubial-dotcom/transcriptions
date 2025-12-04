-- Tabla para almacenar grupos
--
-- IMPORTANTE: SingleStore NO soporta múltiples índices HASH en las mismas columnas.
-- group_id es UNIQUE, por lo que ya tiene un índice implícito.
-- Esta tabla es COLUMNSTORE (almacenada en disco, no en memoria).

CREATE TABLE IF NOT EXISTS groups (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    group_id VARCHAR(255) NOT NULL UNIQUE,
    group_name VARCHAR(255) NOT NULL,
    description TEXT,
    created_at DATETIME,
    KEY (group_name),
    SORT KEY (created_at)
) USING CLUSTERED COLUMNSTORE;
