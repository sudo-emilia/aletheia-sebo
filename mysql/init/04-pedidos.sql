-- Tabelas do serviço de pedidos.
-- Executado pelo MySQL apenas na criação do volume de dados.
-- O carrinho e as reservas não ficam aqui: são temporários e ficam no Redis.

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS enderecos (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    usuario_id    INT          NOT NULL,
    destinatario  VARCHAR(120) NOT NULL,
    telefone      VARCHAR(11)  NOT NULL COMMENT 'Somente dígitos, com DDD',
    cep           CHAR(8)      NOT NULL COMMENT 'Somente dígitos',
    logradouro    VARCHAR(200) NOT NULL,
    numero        VARCHAR(20)  NOT NULL,
    complemento   VARCHAR(100) NULL,
    bairro        VARCHAR(100) NOT NULL,
    cidade        VARCHAR(100) NOT NULL,
    uf            CHAR(2)      NOT NULL,
    criado_em     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_enderecos_usuario FOREIGN KEY (usuario_id) REFERENCES usuarios (id),
    INDEX idx_enderecos_usuario (usuario_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS pedidos (
    id                INT AUTO_INCREMENT PRIMARY KEY,
    usuario_id        INT           NOT NULL,
    endereco_id       INT           NULL,
    endereco          JSON          NOT NULL COMMENT 'Cópia do endereço no momento da compra',
    status            ENUM('pago', 'separando', 'enviado', 'saiu_entrega', 'entregue') NOT NULL DEFAULT 'pago',
    metodo_pagamento  ENUM('pix', 'cartao', 'credito') NOT NULL COMMENT 'Pagamento simulado; credito quando o crédito de troca cobre tudo',
    cartao_final      CHAR(4)       NULL,
    subtotal          DECIMAL(10,2) NOT NULL,
    frete             DECIMAL(10,2) NOT NULL,
    credito_usado     DECIMAL(10,2) NOT NULL DEFAULT 0 COMMENT 'Crédito de troca aplicado',
    total             DECIMAL(10,2) NOT NULL,
    codigo_rastreio   CHAR(13)      NULL COMMENT 'Código fictício no formato dos Correios, gerado no envio',
    previsao_entrega  DATE          NULL COMMENT 'Dias úteis conforme a região do destino',
    entrega_confirmada_por ENUM('correios', 'cliente') NULL COMMENT 'Quem registrou a entrega',
    criado_em         DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    atualizado_em     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT fk_pedidos_usuario FOREIGN KEY (usuario_id) REFERENCES usuarios (id),
    CONSTRAINT fk_pedidos_endereco FOREIGN KEY (endereco_id) REFERENCES enderecos (id) ON DELETE SET NULL,
    UNIQUE KEY uq_pedidos_rastreio (codigo_rastreio),
    INDEX idx_pedidos_usuario (usuario_id),
    INDEX idx_pedidos_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Itens com os dados do produto copiados na compra (o produto pode mudar ou sair do acervo)
CREATE TABLE IF NOT EXISTS itens_pedido (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    pedido_id       INT           NOT NULL,
    produto_id      INT           NOT NULL,
    titulo          VARCHAR(200)  NOT NULL,
    autor           VARCHAR(200)  NOT NULL,
    tipo            VARCHAR(20)   NOT NULL,
    exemplar_unico  BOOLEAN       NOT NULL,
    preco_unitario  DECIMAL(10,2) NOT NULL,
    quantidade      INT           NOT NULL,

    CONSTRAINT fk_itens_pedido FOREIGN KEY (pedido_id) REFERENCES pedidos (id) ON DELETE CASCADE,
    CONSTRAINT chk_itens_quantidade CHECK (quantidade > 0),
    INDEX idx_itens_produto (produto_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Cada mudança de status, com quem alterou e quando
CREATE TABLE IF NOT EXISTS pedidos_historico (
    id                 INT AUTO_INCREMENT PRIMARY KEY,
    pedido_id          INT          NOT NULL,
    status             ENUM('pago', 'separando', 'enviado', 'saiu_entrega', 'entregue') NOT NULL,
    alterado_por       INT          NULL COMMENT 'Administrador, ou o cliente ao confirmar o recebimento; vazio quando é o próprio sistema',
    alterado_por_nome  VARCHAR(120) NULL,
    alterado_em        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_historico_pedido FOREIGN KEY (pedido_id) REFERENCES pedidos (id) ON DELETE CASCADE,
    CONSTRAINT fk_historico_admin FOREIGN KEY (alterado_por) REFERENCES usuarios (id),
    INDEX idx_historico_pedido (pedido_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
