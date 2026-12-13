-- Tabelas do serviço de trocas, do crédito na loja e dos eventos.
-- Executado pelo MySQL apenas na criação do volume de dados.

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS trocas (
    id                 INT AUTO_INCREMENT PRIMARY KEY,
    usuario_id         INT           NOT NULL,
    usuario_nome       VARCHAR(120)  NOT NULL,
    titulo             VARCHAR(200)  NOT NULL COMMENT 'Livro oferecido pelo usuário',
    autor              VARCHAR(200)  NOT NULL,
    estado             ENUM('novo', 'muito_bom', 'bom', 'regular') NOT NULL,
    selos              JSON          NOT NULL,
    fotos              JSON          NOT NULL COMMENT 'Até 5 caminhos em /uploads/trocas/',
    historia           TEXT          NULL,
    endereco           JSON          NOT NULL COMMENT 'Cidade, UF e CEP de origem do envio',
    frete_envio        DECIMAL(10,2) NOT NULL COMMENT 'Frete pago pelo usuário, devolvido em crédito',
    retorno            ENUM('credito', 'item') NOT NULL COMMENT 'Termos atuais: o que o usuário recebe',
    produto_id         INT           NULL COMMENT 'Livro do acervo pedido, quando retorno = item',
    produto_titulo     VARCHAR(200)  NULL,
    valor_credito      DECIMAL(10,2) NULL COMMENT 'Valor do livro oferecido, definido na negociação',
    status             ENUM('enviada', 'em_analise', 'contraproposta', 'aceita',
                            'recusada', 'recebida', 'concluida', 'cancelada') NOT NULL DEFAULT 'enviada',
    produto_criado_id  INT           NULL COMMENT 'Exemplar criado no acervo com o livro recebido',
    criado_em          DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    atualizado_em      DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT fk_trocas_usuario FOREIGN KEY (usuario_id) REFERENCES usuarios (id),
    INDEX idx_trocas_usuario_status (usuario_id, status),
    INDEX idx_trocas_status (status),
    INDEX idx_trocas_produto (produto_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Histórico da negociação: cada ação, quem fez, quando e a oferta da vez
CREATE TABLE IF NOT EXISTS trocas_mensagens (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    troca_id    INT          NOT NULL,
    autor       ENUM('usuario', 'admin', 'sistema') NOT NULL,
    autor_id    INT          NULL,
    autor_nome  VARCHAR(120) NULL,
    acao        VARCHAR(20)  NOT NULL COMMENT 'proposta, em_analise, contraproposta, aceite, recusa...',
    status      VARCHAR(15)  NOT NULL COMMENT 'Status da troca depois da ação',
    mensagem    TEXT         NULL,
    oferta      JSON         NULL,
    criado_em   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_mensagens_troca FOREIGN KEY (troca_id) REFERENCES trocas (id) ON DELETE CASCADE,
    INDEX idx_mensagens_troca (troca_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Saldo de crédito na loja (entra pela troca, sai nos pedidos)
CREATE TABLE IF NOT EXISTS creditos (
    usuario_id     INT           PRIMARY KEY,
    saldo          DECIMAL(10,2) NOT NULL DEFAULT 0,
    atualizado_em  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT fk_creditos_usuario FOREIGN KEY (usuario_id) REFERENCES usuarios (id),
    CONSTRAINT chk_creditos_saldo CHECK (saldo >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS creditos_movimentos (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    usuario_id     INT           NOT NULL,
    valor          DECIMAL(10,2) NOT NULL COMMENT 'Positivo: entrada; negativo: uso em pedido',
    origem         ENUM('troca', 'pedido') NOT NULL,
    referencia_id  INT           NOT NULL COMMENT 'Id da troca ou do pedido',
    descricao      VARCHAR(200)  NOT NULL,
    criado_em      DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_movimentos_usuario FOREIGN KEY (usuario_id) REFERENCES usuarios (id),
    INDEX idx_movimentos_usuario (usuario_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Eventos a publicar no RabbitMQ (transactional outbox). Gravados na mesma
-- transação da alteração que os gerou; publicado_em fica vazio até a publicação.
CREATE TABLE IF NOT EXISTS eventos_saida (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    tipo          VARCHAR(50) NOT NULL COMMENT 'Chave de roteamento, ex.: troca.aceita',
    dados         JSON        NOT NULL,
    criado_em     DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    publicado_em  DATETIME    NULL,

    INDEX idx_eventos_pendentes (publicado_em, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
