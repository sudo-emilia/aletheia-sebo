-- Tabelas do serviço de lista de desejos.
-- Executado pelo MySQL apenas na criação do volume de dados.

SET NAMES utf8mb4;

-- Itens marcados com ♥. Título e autor são copiados do produto, para que um
-- novo exemplar da mesma obra (mesmo título e autor) seja reconhecido mesmo
-- depois que o exemplar desejado foi vendido. A comparação segue a collation
-- utf8mb4_unicode_ci: não diferencia maiúsculas nem acentos.
CREATE TABLE IF NOT EXISTS desejos (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    usuario_id  INT          NOT NULL,
    produto_id  INT          NOT NULL,
    titulo      VARCHAR(200) NOT NULL,
    autor       VARCHAR(200) NOT NULL,
    tipo        VARCHAR(20)  NOT NULL,
    criado_em   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_desejos_usuario_produto UNIQUE (usuario_id, produto_id),
    INDEX idx_desejos_produto (produto_id),
    INDEX idx_desejos_obra (titulo(100), autor(100))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Eventos de produto já tratados pelo serviço de desejos (deduplicação).
-- É gravado na mesma transação que os avisos gerados, então um evento
-- entregue de novo pelo RabbitMQ não gera avisos repetidos.
CREATE TABLE IF NOT EXISTS desejos_eventos (
    evento_id      INT      PRIMARY KEY,
    processado_em  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
