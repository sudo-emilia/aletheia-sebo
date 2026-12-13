-- Tabela do serviço de usuários.
-- Executado pelo MySQL apenas na criação do volume de dados.
-- O administrador inicial é criado pelo próprio serviço, a partir do .env.

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS usuarios (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    nome           VARCHAR(120) NOT NULL,
    email          VARCHAR(254) NOT NULL,
    senha_hash     CHAR(60)     NOT NULL COMMENT 'Hash bcrypt da senha',
    papel          ENUM('cliente', 'admin') NOT NULL DEFAULT 'cliente',
    criado_por     INT          NULL COMMENT 'Administrador que criou a conta',
    criado_em      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    atualizado_em  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT uq_usuarios_email UNIQUE (email),
    CONSTRAINT fk_usuarios_criado_por FOREIGN KEY (criado_por) REFERENCES usuarios (id),
    INDEX idx_papel (papel)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
