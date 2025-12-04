-- Tabla para almacenar perfiles de usuarios
-- Almacena información de perfiles/roles que definen permisos y configuraciones
-- REFERENCE TABLE: Tabla pequeña replicada en todos los nodos, no necesita shard key
--
-- IMPORTANTE: 
-- - SingleStore NO soporta múltiples índices HASH en las mismas columnas.
--   profile_id es PRIMARY KEY.
-- - REFERENCE TABLE (replicada) para evitar problemas con shard keys en tablas pequeñas.

CREATE REFERENCE TABLE IF NOT EXISTS profiles (
    profile_id VARCHAR(255) NOT NULL PRIMARY KEY COMMENT 'ID único del perfil en el sistema ConnectAPI (proporcionado por el API)',
    profile_name VARCHAR(255) NOT NULL COMMENT 'Nombre del perfil',
    description TEXT COMMENT 'Descripción del perfil y sus permisos',
    created_at DATETIME COMMENT 'Fecha y hora de creación del perfil',
    KEY (profile_name) COMMENT 'Índice para búsquedas por nombre',
    SORT KEY (created_at) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha de creación'
) COMMENT = 'Tabla de perfiles de usuarios del sistema ConnectAPI. Almacena información de perfiles/roles que definen permisos y configuraciones para los usuarios. REFERENCE TABLE (replicada) para evitar problemas con shard keys.';

