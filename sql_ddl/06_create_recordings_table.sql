-- Tabla para almacenar grabaciones
--
-- IMPORTANTE: 
-- - SingleStore NO soporta FOREIGN KEY constraints. Las relaciones son lógicas.
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
-- - recording_id es UNIQUE, por lo que ya tiene un índice implícito.
-- - Esta tabla es COLUMNSTORE (almacenada en disco, no en memoria).

CREATE TABLE IF NOT EXISTS recordings (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    recording_id VARCHAR(255) NOT NULL UNIQUE,
    call_id VARCHAR(255),
    interaction_id VARCHAR(255),
    status VARCHAR(50),
    start_time DATETIME,
    stop_time DATETIME,
    os_login VARCHAR(255),
    agent_id VARCHAR(255),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    KEY (call_id),
    KEY (interaction_id),
    KEY (status),
    SORT KEY (start_time)
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- Las relaciones interaction_id -> interactions(interaction_id) y call_id -> interactions(call_id)
    -- son lógicas y deben manejarse a nivel de aplicación.
) USING CLUSTERED COLUMNSTORE;
