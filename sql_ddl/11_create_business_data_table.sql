-- Tabla para almacenar business data relacionado con interacciones
-- Almacena datos de negocio adicionales asociados a interacciones (key-value pairs)
-- Relación lógica: business_data.interaction_id -> interactions.interaction_id
-- PRIMARY KEY compuesto (interaction_id, business_data_key) para evitar problemas con shard key
--
-- IMPORTANTE: 
-- - SingleStore NO soporta FOREIGN KEY constraints. Las relaciones son lógicas.
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
-- - PRIMARY KEY compuesto (interaction_id, business_data_key) para evitar problemas con shard key.

CREATE TABLE IF NOT EXISTS business_data (
    interaction_id VARCHAR(255) NOT NULL COMMENT 'ID de la interacción asociada (relación lógica con interactions.interaction_id)',
    business_data_key VARCHAR(255) NOT NULL COMMENT 'Clave del dato de negocio (ej: customer_id, order_id, campaign_id)',
    business_data_value TEXT COMMENT 'Valor del dato de negocio (puede ser texto, JSON, etc.)',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'Fecha y hora de creación del registro',
    PRIMARY KEY (interaction_id, business_data_key) COMMENT 'Clave primaria compuesta para garantizar unicidad por interacción y clave',
    -- NOTA: interaction_id y business_data_key están en el PRIMARY KEY compuesto, tienen índices implícitos
    -- No crear KEY adicionales en estas columnas para evitar "Multiple HASH indices on the same columns"
    SORT KEY (created_at) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de creación'
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- La relación interaction_id -> interactions(interaction_id) es lógica y debe manejarse a nivel de aplicación.
) COMMENT = 'Tabla de business data del sistema ConnectAPI. Almacena datos de negocio adicionales asociados a interacciones en formato key-value. Relación lógica con interactions mediante interaction_id. PRIMARY KEY compuesto (interaction_id, business_data_key).';

