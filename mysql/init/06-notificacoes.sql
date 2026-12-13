-- Tabelas dos serviços de notificações e de e-mail.
-- Executado pelo MySQL apenas na criação do volume de dados.

SET NAMES utf8mb4;

-- Histórico de notificações de cada usuário (o sino da área do usuário).
-- A chave única (evento_id, usuario_id) impede que um evento entregue duas
-- vezes pelo RabbitMQ gere a mesma notificação duas vezes.
CREATE TABLE IF NOT EXISTS notificacoes (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    usuario_id  INT          NOT NULL,
    evento_id   INT          NOT NULL COMMENT 'Id do evento em eventos_saida (message_id)',
    tipo        VARCHAR(50)  NOT NULL COMMENT 'Tipo do evento, ex.: troca.aceita',
    titulo      VARCHAR(120) NOT NULL,
    mensagem    VARCHAR(500) NOT NULL,
    ref_tipo    VARCHAR(20)  NULL COMMENT 'troca, pedido, credito ou produto',
    ref_id      INT          NULL,
    criado_em   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    lida_em     DATETIME     NULL,

    CONSTRAINT uq_notificacoes_evento UNIQUE (evento_id, usuario_id),
    INDEX idx_notificacoes_usuario (usuario_id, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- E-mails enviados. A chave única em evento_id impede o reenvio de um
-- e-mail quando o mesmo evento chega de novo.
CREATE TABLE IF NOT EXISTS emails_enviados (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    evento_id   INT          NOT NULL,
    tipo        VARCHAR(50)  NOT NULL,
    para        VARCHAR(254) NOT NULL,
    assunto     VARCHAR(200) NOT NULL,
    enviado_em  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_emails_evento UNIQUE (evento_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
