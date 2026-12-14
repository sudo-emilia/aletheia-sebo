-- Tabelas do serviço de catálogo.
-- Executado pelo MySQL apenas na criação do volume de dados.

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS produtos (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    titulo          VARCHAR(200)  NOT NULL,
    autor           VARCHAR(200)  NOT NULL COMMENT 'Autor, artista ou diretor',
    tipo            ENUM('livro_novo', 'livro_usado', 'independente', 'vinil', 'cd', 'dvd') NOT NULL,
    genero          VARCHAR(60)   NULL,
    preco           DECIMAL(10,2) NOT NULL,
    estado          ENUM('novo', 'muito_bom', 'bom', 'regular') NOT NULL,
    isbn            VARCHAR(13)   NULL COMMENT 'ISBN da edição (livros); usado para mostrar a capa',
    descricao       TEXT          NULL,
    historia        TEXT          NULL COMMENT 'História do exemplar (opcional)',
    selos           JSON          NOT NULL COMMENT 'Lista de características, ex.: ["primeira_edicao"]',
    fotos           JSON          NOT NULL COMMENT 'Lista de caminhos das fotos',
    exemplar_unico  BOOLEAN       NOT NULL DEFAULT TRUE,
    estoque         INT           NOT NULL DEFAULT 1,
    criado_em       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    atualizado_em   DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT chk_estoque CHECK (estoque >= 0),
    INDEX idx_tipo (tipo),
    INDEX idx_genero (genero),
    INDEX idx_preco (preco),
    INDEX idx_criado_em (criado_em)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
