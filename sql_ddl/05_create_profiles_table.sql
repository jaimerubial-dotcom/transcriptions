-- Tabla para almacenar perfiles de usuarios
-- Almacena información de perfiles/roles que definen permisos y configuraciones
--
-- IMPORTANTE: 
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
--   profile_id es UNIQUE, por lo que ya tiene un índice implícito.
-- - Esta tabla es COLUMNSTORE (almacenada en disco, optimizada para análisis).
--   Se especifica con CREATE COLUMNSTORE TABLE.

CREATE COLUMNSTORE TABLE IF NOT EXISTS profiles (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT 'ID interno autoincremental de la tabla',
    profile_id VARCHAR(255) NOT NULL UNIQUE COMMENT 'ID único del perfil en el sistema ConnectAPI (proporcionado por el API)',
    profile_name VARCHAR(255) NOT NULL COMMENT 'Nombre del perfil',
    description TEXT COMMENT 'Descripción del perfil y sus permisos',
    created_at DATETIME COMMENT 'Fecha y hora de creación del perfil',
    KEY (profile_name) COMMENT 'Índice para búsquedas por nombre',
    SORT KEY (created_at) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de creación'
) COMMENT = 'Tabla de perfiles de usuarios del sistema ConnectAPI. Almacena información de perfiles/roles que definen permisos y configuraciones para los usuarios.';
