-- Tabla para almacenar usuarios

CREATE TABLE IF NOT EXISTS users (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL UNIQUE,
    os_login VARCHAR(255) NOT NULL UNIQUE,
    user_name VARCHAR(255),
    email VARCHAR(255),
    domain VARCHAR(255),
    role VARCHAR(100),
    status VARCHAR(50),
    created_at DATETIME,
    last_login DATETIME,
    INDEX idx_user_id (user_id),
    INDEX idx_os_login (os_login),
    INDEX idx_email (email),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
