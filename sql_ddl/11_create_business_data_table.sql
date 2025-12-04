-- Tabla para almacenar business data relacionado con interacciones
-- Almacena datos de negocio adicionales asociados a interacciones (key-value pairs)
-- Relación lógica: business_data.interaction_id -> interactions.interaction_id
--
-- IMPORTANTE: 
-- - SingleStore NO soporta FOREIGN KEY constraints. Las relaciones son lógicas.
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
--   unique_interaction_key es UNIQUE, por lo que ya tiene un índice implícito.
-- - Esta tabla es COLUMNSTORE (almacenada en disco, optimizada para análisis).
--   Se especifica con CREATE COLUMNSTORE TABLE.

CREATE COLUMNSTORE TABLE IF NOT EXISTS business_data (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT 'ID interno autoincremental de la tabla',
    interaction_id VARCHAR(255) NOT NULL COMMENT 'ID de la interacción asociada (relación lógica con interactions.interaction_id)',
    business_data_key VARCHAR(255) COMMENT 'Clave del dato de negocio (ej: customer_id, order_id, campaign_id)',
    business_data_value TEXT COMMENT 'Valor del dato de negocio (puede ser texto, JSON, etc.)',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'Fecha y hora de creación del registro',
    KEY (business_data_key) COMMENT 'Índice para búsquedas por clave',
    UNIQUE KEY unique_interaction_key (interaction_id, business_data_key) COMMENT 'Índice único compuesto para evitar duplicados de la misma clave por interacción',
    SORT KEY (created_at) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de creación'
    -- NOTA: SingleStore no soporta FOREIGN KEY constraints.
    -- La relación interaction_id -> interactions(interaction_id) es lógica y debe manejarse a nivel de aplicación.
) COMMENT = 'Tabla de business data del sistema ConnectAPI. Almacena datos de negocio adicionales asociados a interacciones en formato key-value. Relación lógica con interactions mediante interaction_id.';
