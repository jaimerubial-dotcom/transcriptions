-- Tabla para almacenar eventos
--
-- IMPORTANTE: 
-- - SingleStore NO soporta FOREIGN KEY constraints. Las relaciones son lógicas.
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
-- - event_id es UNIQUE, por lo que ya tiene un índice implícito.
-- - Esta tabla es COLUMNSTORE (almacenada en disco, no en memoria).

CREATE TABLE IF NOT EXISTS events (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    event_id VARCHAR(255) NOT NULL UNIQUE,
    event_type VARCHAR(100),
    severity VARCHAR(50),
    message TEXT,
    interaction_id VARCHAR(255),
    call_id VARCHAR(255),
    user_id VARCHAR(255),
    os_login VARCHAR(255),
    timestamp DATETIME,
    metadata JSON,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    KEY (event_type),
    KEY (severity),
    KEY (interaction_id),
    KEY (call_id),
    KEY (user_id),
    SORT KEY (timestamp)
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- Las relaciones interaction_id -> interactions(interaction_id) y user_id -> users(user_id)
    -- son lógicas y deben manejarse a nivel de aplicación.
) USING CLUSTERED COLUMNSTORE;
