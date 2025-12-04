-- Tabla para logging de requests al API
--
-- IMPORTANTE: Esta tabla es COLUMNSTORE (almacenada en disco, no en memoria).

CREATE TABLE IF NOT EXISTS api_requests (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    endpoint VARCHAR(500) NOT NULL,
    method VARCHAR(10) NOT NULL,
    request_params JSON,
    response_data JSON,
    status_code INT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    KEY (endpoint),
    KEY (method),
    KEY (status_code),
    SORT KEY (timestamp)
) USING CLUSTERED COLUMNSTORE;
