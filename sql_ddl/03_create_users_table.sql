-- Tabla para almacenar usuarios del sistema ConnectAPI
-- Almacena información de usuarios que pueden iniciar sesión y realizar llamadas
-- Relación lógica: interactions.user_id -> users.user_id, interactions.os_login -> users.os_login
-- REFERENCE TABLE: Tabla pequeña replicada en todos los nodos, no necesita shard key
--
-- IMPORTANTE: 
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
--   user_id es PRIMARY KEY, os_login es UNIQUE.
-- - REFERENCE TABLE (replicada) para evitar problemas con shard keys en tablas pequeñas.

CREATE REFERENCE TABLE IF NOT EXISTS users (
    user_id VARCHAR(255) NOT NULL PRIMARY KEY COMMENT 'ID único del usuario en el sistema ConnectAPI (proporcionado por el API)',
    os_login VARCHAR(255) NOT NULL UNIQUE COMMENT 'Login del sistema operativo del usuario (usado para autenticación)',
    user_name VARCHAR(255) COMMENT 'Nombre completo o display name del usuario',
    email VARCHAR(255) COMMENT 'Dirección de correo electrónico del usuario',
    domain VARCHAR(255) COMMENT 'Dominio de red al que pertenece el usuario',
    role VARCHAR(100) COMMENT 'Rol del usuario en el sistema (ej: admin, agent, supervisor)',
    status VARCHAR(50) COMMENT 'Estado del usuario (ej: active, inactive, suspended)',
    created_at DATETIME COMMENT 'Fecha y hora de creación del registro del usuario',
    last_login DATETIME COMMENT 'Fecha y hora del último inicio de sesión del usuario',
    KEY (email) COMMENT 'Índice para búsquedas por email',
    KEY (status) COMMENT 'Índice para filtrar por estado',
    -- NOTA: user_id tiene índice implícito por ser PRIMARY KEY, os_login tiene índice implícito por ser UNIQUE
    -- No crear KEY adicionales en estas columnas para evitar "Multiple HASH indices on the same columns"
    SORT KEY (created_at) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de creación'
) COMMENT = 'Tabla de usuarios del sistema ConnectAPI. Almacena información de usuarios que pueden iniciar sesión y realizar llamadas. Relación lógica con interactions mediante user_id y os_login. REFERENCE TABLE (replicada) para evitar problemas con shard keys.';

