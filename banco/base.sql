-- =====================================================================
--  PLATAFORMA DE INGRESSOS - ESQUEMA RELACIONAL (PostgreSQL)
--  ACH2004 - Bancos de Dados 1 - 2026
--  Segue o projeto lógico (Untitled diagram / Evento Produtor ER Model)
-- =====================================================================

DROP SCHEMA IF EXISTS ingressos CASCADE;
CREATE SCHEMA ingressos;
SET search_path TO ingressos, public;

-- ---------------------------------------------------------------------
-- USUÁRIO e especializações (sobreposição: um usuário pode ter vários perfis)
-- ---------------------------------------------------------------------
CREATE TABLE usuario (
    cpf        CHAR(11)     PRIMARY KEY CHECK (cpf ~ '^[0-9]{11}$'),
    nome       VARCHAR(100) NOT NULL,
    data_nasc  DATE         NOT NULL,
    email      VARCHAR(120) NOT NULL UNIQUE,
    senha      VARCHAR(255) NOT NULL
);

CREATE TABLE produtor (
    cpf            CHAR(11)     PRIMARY KEY REFERENCES usuario(cpf) ON DELETE CASCADE,
    nome_produtora VARCHAR(100) NOT NULL
);

CREATE TABLE funcionario (
    cpf          CHAR(11)    PRIMARY KEY REFERENCES usuario(cpf) ON DELETE CASCADE,
    tipo_vinculo VARCHAR(20) NOT NULL
                 CHECK (tipo_vinculo IN ('Funcionário', 'Voluntário', 'Promotor'))
);

CREATE TABLE cliente (
    cpf CHAR(11) PRIMARY KEY REFERENCES usuario(cpf) ON DELETE CASCADE
);

-- ---------------------------------------------------------------------
-- EVENTO (Organiza: PRODUTOR 1:N EVENTO)
-- ---------------------------------------------------------------------
CREATE TABLE evento (
    id_evento    SERIAL       PRIMARY KEY,
    titulo       VARCHAR(120) NOT NULL,
    categoria    VARCHAR(40)  NOT NULL,
    data_evento  DATE         NOT NULL,
    horario_ini  TIME         NOT NULL,
    horario_fim  TIME         NOT NULL,
    endereco     VARCHAR(255) NOT NULL,
    capacidade   INT          NOT NULL CHECK (capacidade > 0),
    cpf_produtor CHAR(11)     NOT NULL REFERENCES produtor(cpf)
);

-- ---------------------------------------------------------------------
-- LOTE (Possui: EVENTO 1:N LOTE)
-- ---------------------------------------------------------------------
CREATE TABLE lote (
    id_lote     SERIAL        PRIMARY KEY,
    id_fase     INT           NOT NULL CHECK (id_fase > 0),
    categoria   VARCHAR(40)   NOT NULL,
    status      VARCHAR(10)   NOT NULL DEFAULT 'Ativo'
                CHECK (status IN ('Ativo', 'Esgotado', 'Cancelado')),
    preco       NUMERIC(10,2) NOT NULL CHECK (preco >= 0),
    qtd_total   INT           NOT NULL CHECK (qtd_total > 0),
    qtd_vendida INT           NOT NULL DEFAULT 0,
    id_evento   INT           NOT NULL REFERENCES evento(id_evento) ON DELETE CASCADE,
    -- RF1: a cota do lote nunca pode ser ultrapassada
    CONSTRAINT ck_lote_cota CHECK (qtd_vendida >= 0 AND qtd_vendida <= qtd_total),
    CONSTRAINT uq_lote_fase UNIQUE (id_evento, categoria, id_fase)
);

-- ---------------------------------------------------------------------
-- PEDIDO (Realiza: CLIENTE 1:N PEDIDO)
-- ---------------------------------------------------------------------
CREATE TABLE pedido (
    id_pedido      SERIAL        PRIMARY KEY,
    data_horario   TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    valor_subtotal NUMERIC(10,2) NOT NULL CHECK (valor_subtotal >= 0),
    taxa           NUMERIC(10,2) NOT NULL CHECK (taxa >= 0),
    valor_total    NUMERIC(10,2) NOT NULL,
    status         VARCHAR(12)   NOT NULL DEFAULT 'Concluída'
                   CHECK (status IN ('Concluída', 'Cancelada', 'Reembolsada')),
    cpf_cliente    CHAR(11)      NOT NULL REFERENCES cliente(cpf),
    -- RF10: total = subtotal (repasse à organização) + taxa (receita da plataforma)
    CONSTRAINT ck_pedido_total CHECK (valor_total = valor_subtotal + taxa)
);

-- ---------------------------------------------------------------------
-- PAGAMENTO (Pago por: PEDIDO 1:1 PAGAMENTO)
-- ---------------------------------------------------------------------
CREATE TABLE pagamento (
    id_pagamento SERIAL      PRIMARY KEY,
    data_horario TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    metodo       VARCHAR(20) NOT NULL
                 CHECK (metodo IN ('PIX', 'Cartão de Crédito', 'Cartão de Débito', 'Boleto')),
    status       VARCHAR(10) NOT NULL DEFAULT 'Aprovado'
                 CHECK (status IN ('Aprovado', 'Pendente', 'Recusado', 'Estornado')),
    id_pedido    INT         NOT NULL UNIQUE REFERENCES pedido(id_pedido) ON DELETE CASCADE
);

-- ---------------------------------------------------------------------
-- INGRESSO (Gera: LOTE 1:N INGRESSO / Contém: PEDIDO 1:N INGRESSO)
-- ---------------------------------------------------------------------
CREATE TABLE ingresso (
    id_ingresso         SERIAL      PRIMARY KEY,
    status              VARCHAR(12) NOT NULL DEFAULT 'Ativo'
                        CHECK (status IN ('Ativo', 'Utilizado', 'Cancelado', 'Transferido')),
    cod_validacao       VARCHAR(20) NOT NULL UNIQUE,
    data_hora_validacao TIMESTAMP   NULL,
    id_lote             INT         NOT NULL REFERENCES lote(id_lote),
    id_pedido           INT         NULL REFERENCES pedido(id_pedido),
    CONSTRAINT ck_ingresso_validacao
        CHECK ((status = 'Utilizado') = (data_hora_validacao IS NOT NULL))
);

-- ---------------------------------------------------------------------
-- CANCELAMENTO (Cancelado por: INGRESSO 1:1 CANCELAMENTO)
-- ---------------------------------------------------------------------
CREATE TABLE cancelamento (
    id_cancelamento          SERIAL       PRIMARY KEY,
    autor                    VARCHAR(12)  NOT NULL CHECK (autor IN ('Usuário', 'Organização')),
    data_horario_solicitacao TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    motivo                   VARCHAR(255) NOT NULL,
    id_ingresso              INT          NOT NULL UNIQUE REFERENCES ingresso(id_ingresso)
);

-- ---------------------------------------------------------------------
-- REEMBOLSO (Gera: CANCELAMENTO 1:1 REEMBOLSO)
-- ---------------------------------------------------------------------
CREATE TABLE reembolso (
    id_reembolso    SERIAL        PRIMARY KEY,
    valor           NUMERIC(10,2) NOT NULL CHECK (valor >= 0),
    data_horario    TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    metodo          VARCHAR(20)   NOT NULL,
    id_cancelamento INT           NOT NULL UNIQUE REFERENCES cancelamento(id_cancelamento)
);

-- ---------------------------------------------------------------------
-- TRABALHA_EM (FUNCIONARIO N:M EVENTO)
-- ---------------------------------------------------------------------
CREATE TABLE trabalha_em (
    cpf_funcionario CHAR(11)      NOT NULL REFERENCES funcionario(cpf) ON DELETE CASCADE,
    id_evento       INT           NOT NULL REFERENCES evento(id_evento) ON DELETE CASCADE,
    turno           VARCHAR(10)   NOT NULL CHECK (turno IN ('Manhã', 'Tarde', 'Noite', 'Madrugada')),
    salario         NUMERIC(10,2) NULL CHECK (salario >= 0),
    nota            NUMERIC(3,1)  NULL CHECK (nota BETWEEN 0 AND 10),
    cargo           VARCHAR(40)   NOT NULL,
    PRIMARY KEY (cpf_funcionario, id_evento)
);

-- ---------------------------------------------------------------------
-- TRANSFERENCIA (Transfere: INGRESSO x CLIENTE remetente x CLIENTE destinatário)
-- ---------------------------------------------------------------------
CREATE TABLE transferencia (
    id_ingresso      INT      PRIMARY KEY REFERENCES ingresso(id_ingresso),
    cpf_remetente    CHAR(11) NOT NULL REFERENCES cliente(cpf),
    cpf_destinatario CHAR(11) NOT NULL REFERENCES cliente(cpf),
    CONSTRAINT ck_transf_pessoas CHECK (cpf_remetente <> cpf_destinatario)
);

-- ---------------------------------------------------------------------
-- ÍNDICES de apoio às consultas da aplicação
-- ---------------------------------------------------------------------
CREATE INDEX idx_evento_data      ON evento (data_evento);
CREATE INDEX idx_evento_produtor  ON evento (cpf_produtor);
CREATE INDEX idx_lote_evento      ON lote (id_evento);
CREATE INDEX idx_ingresso_lote    ON ingresso (id_lote);
CREATE INDEX idx_ingresso_pedido  ON ingresso (id_pedido);
CREATE INDEX idx_pedido_cliente   ON pedido (cpf_cliente);
CREATE INDEX idx_pedido_data      ON pedido (data_horario);

-- ---------------------------------------------------------------------
-- TRIGGER - RF2: "virada" automática de lote.
-- Quando a quantidade vendida atinge a quantidade total, o lote passa a
-- 'Esgotado' e a próxima fase (id_fase seguinte) torna-se o lote vigente.
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_virada_lote() RETURNS TRIGGER AS $$
BEGIN
    IF NEW.status = 'Ativo' AND NEW.qtd_vendida >= NEW.qtd_total THEN
        NEW.status := 'Esgotado';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_virada_lote
    BEFORE UPDATE OF qtd_vendida ON lote
    FOR EACH ROW EXECUTE FUNCTION fn_virada_lote();

-- ---------------------------------------------------------------------
-- VIEWS auxiliares
-- ---------------------------------------------------------------------

-- Titular atual do ingresso: destinatário da transferência (se houver),
-- senão o cliente que realizou o pedido.
CREATE VIEW vw_ingresso_titular AS
SELECT i.id_ingresso,
       i.status,
       i.cod_validacao,
       i.data_hora_validacao,
       i.id_lote,
       i.id_pedido,
       COALESCE(t.cpf_destinatario, p.cpf_cliente) AS cpf_titular
FROM ingresso i
LEFT JOIN pedido p        ON p.id_pedido   = i.id_pedido
LEFT JOIN transferencia t ON t.id_ingresso = i.id_ingresso;

-- Status do evento derivado dos dados: Cancelado (todos os lotes
-- cancelados), Encerrado (data já passou) ou Ativo.
CREATE VIEW vw_evento_status AS
SELECT e.id_evento,
       CASE
           WHEN EXISTS (SELECT 1 FROM lote l WHERE l.id_evento = e.id_evento)
            AND NOT EXISTS (SELECT 1 FROM lote l
                            WHERE l.id_evento = e.id_evento AND l.status <> 'Cancelado')
               THEN 'Cancelado'
           WHEN e.data_evento < CURRENT_DATE THEN 'Encerrado'
           ELSE 'Ativo'
       END AS status,
       (SELECT COUNT(*) FROM ingresso i JOIN lote l ON l.id_lote = i.id_lote
         WHERE l.id_evento = e.id_evento AND i.status <> 'Cancelado') AS ingressos_emitidos
FROM evento e;
