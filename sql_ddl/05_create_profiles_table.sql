-- Tabla para almacenar perfiles
--
-- IMPORTANTE: SingleStore NO soporta múltiples índices HASH en las mismas columnas.
-- profile_id es UNIQUE, por lo que ya tiene un índice implícito.
-- Esta tabla es COLUMNSTORE (almacenada en disco, no en memoria).

CREATE TABLE IF NOT EXISTS profiles (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    profile_id VARCHAR(255) NOT NULL UNIQUE,
    profile_name VARCHAR(255) NOT NULL,
    description TEXT,
    created_at DATETIME,
    KEY (profile_name),
    SORT KEY (created_at)
) USING CLUSTERED COLUMNSTORE;
