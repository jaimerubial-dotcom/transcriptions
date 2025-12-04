-- Tabla para almacenar usuarios del sistema ConnectAPI
-- Almacena información de usuarios que pueden iniciar sesión y realizar llamadas
-- Relación lógica: interactions.user_id -> users.user_id, interactions.os_login -> users.os_login
--
-- IMPORTANTE: 
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
--   Las columnas UNIQUE (user_id, os_login) ya crean índices implícitos.
-- - Esta tabla es COLUMNSTORE (almacenada en disco, optimizada para análisis).
--   Se especifica con CREATE COLUMNSTORE TABLE.

CREATE COLUMNSTORE TABLE IF NOT EXISTS users (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT 'ID interno autoincremental de la tabla',
    user_id VARCHAR(255) NOT NULL UNIQUE COMMENT 'ID único del usuario en el sistema ConnectAPI (proporcionado por el API)',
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
    SORT KEY (created_at) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de creación'
) COMMENT = 'Tabla de usuarios del sistema ConnectAPI. Almacena información de usuarios que pueden iniciar sesión y realizar llamadas. Relación lógica con interactions mediante user_id y os_login.';
