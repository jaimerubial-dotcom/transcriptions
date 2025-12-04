-- Tabla principal para almacenar interacciones/llamadas
-- Esta es la tabla central que relaciona con todas las demás
--
-- IMPORTANTE: 
-- - SingleStore NO soporta FOREIGN KEY constraints. Las relaciones son lógicas.
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
-- - interaction_id es UNIQUE, por lo que ya tiene un índice implícito.
-- - Esta tabla es COLUMNSTORE (almacenada en disco, no en memoria).

CREATE TABLE IF NOT EXISTS interactions (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    interaction_id VARCHAR(255) NOT NULL UNIQUE,
    call_id VARCHAR(255),
    external_call_id VARCHAR(255),
    title VARCHAR(500),
    category VARCHAR(100),
    language VARCHAR(50),
    start_time DATETIME,
    start_datetime DATETIME,
    timestamp DATETIME,
    duration VARCHAR(50),
    duration_seconds INT,
    direction VARCHAR(50),
    status VARCHAR(50),
    file_path TEXT,
    file_name VARCHAR(500),
    file_size BIGINT,
    file_size_bytes BIGINT,
    transcript TEXT,
    has_recording BOOLEAN DEFAULT FALSE,
    has_transcript BOOLEAN DEFAULT FALSE,
    os_login VARCHAR(255),
    user_id VARCHAR(255),
    user_name VARCHAR(255),
    complete_id VARCHAR(255),
    created_at DATETIME,
    updated_at DATETIME,
    KEY (call_id),
    KEY (external_call_id),
    KEY (os_login),
    KEY (user_id),
    KEY (complete_id),
    KEY (category),
    KEY (status),
    SORT KEY (start_time)
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- Las relaciones user_id -> users(user_id) y os_login -> users(os_login)
    -- son lógicas y deben manejarse a nivel de aplicación.
) USING CLUSTERED COLUMNSTORE;
