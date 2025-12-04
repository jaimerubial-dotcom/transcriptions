-- Tabla para almacenar grupos de usuarios
-- Almacena información de grupos organizacionales a los que pertenecen los usuarios
--
-- IMPORTANTE: 
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
--   group_id es UNIQUE, por lo que ya tiene un índice implícito.
-- - Esta tabla es COLUMNSTORE (almacenada en disco, optimizada para análisis).
--   Se especifica con CREATE COLUMNSTORE TABLE.

CREATE COLUMNSTORE TABLE IF NOT EXISTS groups (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT 'ID interno autoincremental de la tabla',
    group_id VARCHAR(255) NOT NULL UNIQUE COMMENT 'ID único del grupo en el sistema ConnectAPI (proporcionado por el API)',
    group_name VARCHAR(255) NOT NULL COMMENT 'Nombre del grupo',
    description TEXT COMMENT 'Descripción del grupo y su propósito',
    created_at DATETIME COMMENT 'Fecha y hora de creación del grupo',
    KEY (group_name) COMMENT 'Índice para búsquedas por nombre',
    SORT KEY (created_at) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de creación'
) COMMENT = 'Tabla de grupos de usuarios del sistema ConnectAPI. Almacena información de grupos organizacionales a los que pueden pertenecer los usuarios.';
