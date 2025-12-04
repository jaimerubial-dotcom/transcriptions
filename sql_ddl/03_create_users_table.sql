-- Tabla para almacenar usuarios
--
-- IMPORTANTE: SingleStore NO soporta múltiples índices HASH en las mismas columnas.
-- Las columnas UNIQUE (user_id, os_login) ya crean índices implícitos.
-- Esta tabla es COLUMNSTORE (almacenada en disco, no en memoria).

CREATE TABLE IF NOT EXISTS users (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL UNIQUE,
    os_login VARCHAR(255) NOT NULL UNIQUE,
    user_name VARCHAR(255),
    email VARCHAR(255),
    domain VARCHAR(255),
    role VARCHAR(100),
    status VARCHAR(50),
    created_at DATETIME,
    last_login DATETIME,
    KEY (email),
    KEY (status),
    SORT KEY (created_at)
) USING CLUSTERED COLUMNSTORE;
