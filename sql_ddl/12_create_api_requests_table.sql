-- Tabla para logging de requests al API
-- Almacena un log de todas las peticiones realizadas al API de ConnectAPI para auditoría y análisis
-- PRIMARY KEY autoincremental (id) ya que no hay una columna única natural para esta tabla de logging
--
-- IMPORTANTE: 
-- - PRIMARY KEY autoincremental (id) ya que no hay una columna única natural para esta tabla de logging.
--   El shard key será el id, y no hay UNIQUE keys adicionales que puedan causar problemas.

CREATE TABLE IF NOT EXISTS api_requests (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT 'ID interno autoincremental de la tabla',
    endpoint VARCHAR(500) NOT NULL COMMENT 'Endpoint del API que fue llamado (ej: /v1/calls, /v1/users)',
    method VARCHAR(10) NOT NULL COMMENT 'Método HTTP utilizado (GET, POST, PUT, DELETE)',
    request_params JSON COMMENT 'Parámetros de la petición en formato JSON (query params, body, etc.)',
    response_data JSON COMMENT 'Datos de la respuesta del API en formato JSON (para análisis posterior)',
    status_code INT COMMENT 'Código de estado HTTP de la respuesta (200, 404, 500, etc.)',
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT 'Fecha y hora en que se realizó la petición',
    KEY (endpoint) COMMENT 'Índice para filtrar por endpoint',
    KEY (method) COMMENT 'Índice para filtrar por método HTTP',
    KEY (status_code) COMMENT 'Índice para filtrar por código de estado',
    SORT KEY (timestamp) COMMENT 'Clave de ordenamiento para optimizar consultas por fecha'
) COMMENT = 'Tabla de logging de requests al API de ConnectAPI. Almacena un log de todas las peticiones realizadas al API para auditoría, análisis de uso y debugging. PRIMARY KEY autoincremental (id) ya que no hay una columna única natural.';

