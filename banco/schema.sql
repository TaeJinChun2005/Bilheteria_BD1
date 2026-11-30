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

ALTER TABLE evento
    ADD COLUMN data_fim DATE,
    ADD COLUMN fuso_horario VARCHAR(60) NOT NULL DEFAULT 'America/Sao_Paulo',
    ADD COLUMN cancelado_em TIMESTAMPTZ,
    ADD COLUMN estabelecimento VARCHAR(100),
    ADD COLUMN cep VARCHAR(9),
    ADD COLUMN rua VARCHAR(100),
    ADD COLUMN numero VARCHAR(20),
    ADD COLUMN bairro VARCHAR(80),
    ADD COLUMN cidade VARCHAR(80),
    ADD COLUMN estado CHAR(2);

UPDATE evento SET data_fim = data_evento + CASE WHEN horario_fim <= horario_ini THEN 1 ELSE 0 END;
ALTER TABLE evento ALTER COLUMN data_fim SET NOT NULL;
ALTER TABLE evento ADD CONSTRAINT ck_evento_periodo
    CHECK (data_fim + horario_fim > data_evento + horario_ini);

-- O endereço antigo é preservado mesmo quando não segue o formato do gerador.
WITH partes AS (
    SELECT id_evento, regexp_match(endereco,
        '^(.*) - (.*), (.*) - (.*), (.*)/([A-Z]{2}) - CEP ([0-9]{5}-[0-9]{3})$') AS p
    FROM evento
)
UPDATE evento e SET estabelecimento=p[1], rua=p[2], numero=p[3], bairro=p[4],
    cidade=p[5], estado=p[6], cep=p[7]
FROM partes WHERE partes.id_evento=e.id_evento AND p IS NOT NULL;
UPDATE evento e SET cancelado_em=CURRENT_TIMESTAMP
WHERE EXISTS (SELECT FROM lote l WHERE l.id_evento=e.id_evento)
  AND NOT EXISTS (SELECT FROM lote l WHERE l.id_evento=e.id_evento AND l.status<>'Cancelado');

ALTER TABLE trabalha_em
    ADD COLUMN cpf_supervisor CHAR(11) REFERENCES usuario(cpf),
    ADD COLUMN situacao VARCHAR(12) NOT NULL DEFAULT 'Escalado'
        CHECK (situacao IN ('Escalado', 'Concluído', 'Cancelado'));
UPDATE trabalha_em t SET situacao='Concluído'
FROM evento e WHERE e.id_evento=t.id_evento AND t.nota IS NOT NULL
    AND (e.data_fim+e.horario_fim) AT TIME ZONE e.fuso_horario < CURRENT_TIMESTAMP;
UPDATE trabalha_em t SET situacao='Cancelado'
FROM evento e WHERE e.id_evento=t.id_evento AND e.cancelado_em IS NOT NULL;

ALTER TABLE transferencia DROP CONSTRAINT transferencia_pkey;
ALTER TABLE transferencia ADD COLUMN id_transferencia SERIAL PRIMARY KEY;
ALTER TABLE transferencia ADD COLUMN data_horario TIMESTAMPTZ;
-- Não é possível reconstruir o horário das transferências antigas.
ALTER TABLE transferencia ALTER COLUMN data_horario SET DEFAULT CURRENT_TIMESTAMP;
CREATE INDEX idx_transferencia_ingresso ON transferencia (id_ingresso, id_transferencia DESC);

ALTER TABLE ingresso ADD COLUMN valor_unitario NUMERIC(10,2);
ALTER TABLE ingresso ADD COLUMN taxa NUMERIC(10,2);
UPDATE ingresso i SET valor_unitario=CASE WHEN id_pedido IS NULL THEN 0 ELSE l.preco END, taxa=0
FROM lote l WHERE l.id_lote=i.id_lote;
-- O rateio acumulado conserva exatamente a taxa registrada em cada pedido.
WITH valores AS (
    SELECT i.id_ingresso, p.taxa,
        SUM(i.valor_unitario) OVER (PARTITION BY i.id_pedido ORDER BY i.id_ingresso) AS acumulado,
        SUM(i.valor_unitario) OVER (PARTITION BY i.id_pedido) AS total,
        i.valor_unitario
    FROM ingresso i JOIN pedido p USING (id_pedido)
)
UPDATE ingresso i SET taxa=CASE WHEN v.total=0 THEN 0 ELSE
    ROUND(v.taxa*v.acumulado/v.total,2)-ROUND(v.taxa*(v.acumulado-v.valor_unitario)/v.total,2) END
FROM valores v WHERE v.id_ingresso=i.id_ingresso;
ALTER TABLE ingresso ALTER COLUMN valor_unitario SET NOT NULL;
ALTER TABLE ingresso ALTER COLUMN taxa SET NOT NULL;
ALTER TABLE ingresso ADD CONSTRAINT ck_ingresso_valores CHECK (valor_unitario>=0 AND taxa>=0);

ALTER TABLE pedido DROP CONSTRAINT pedido_status_check;
ALTER TABLE pedido ALTER COLUMN status TYPE VARCHAR(24);
ALTER TABLE pedido ADD CONSTRAINT pedido_status_check
    CHECK (status IN ('Concluída','Cancelada','Reembolsada','Reembolso parcial'));
ALTER TABLE pedido ADD COLUMN chave_compra UUID UNIQUE;
ALTER TABLE pedido ADD COLUMN assinatura_compra TEXT;
ALTER TABLE pagamento DROP CONSTRAINT pagamento_status_check;
ALTER TABLE pagamento ALTER COLUMN status TYPE VARCHAR(24);
ALTER TABLE pagamento ADD CONSTRAINT pagamento_status_check
    CHECK (status IN ('Aprovado','Pendente','Recusado','Estornado','Estorno parcial'));

ALTER TABLE reembolso ADD COLUMN status VARCHAR(12) NOT NULL DEFAULT 'Pendente'
    CHECK (status IN ('Pendente','Processado','Falhou'));
ALTER TABLE reembolso ADD COLUMN valor_ingresso NUMERIC(10,2);
ALTER TABLE reembolso ADD COLUMN valor_taxa NUMERIC(10,2);
UPDATE reembolso r SET status='Processado', valor_ingresso=LEAST(r.valor,i.valor_unitario),
    valor_taxa=GREATEST(0,r.valor-i.valor_unitario)
FROM cancelamento c JOIN ingresso i USING(id_ingresso) WHERE c.id_cancelamento=r.id_cancelamento;
ALTER TABLE reembolso ALTER COLUMN valor_ingresso SET NOT NULL;
ALTER TABLE reembolso ALTER COLUMN valor_taxa SET NOT NULL;
ALTER TABLE reembolso ADD CONSTRAINT ck_reembolso_valores
    CHECK (valor_ingresso>=0 AND valor_taxa>=0 AND valor=valor_ingresso+valor_taxa);
UPDATE pedido p SET status='Reembolso parcial'
WHERE p.status='Concluída'
  AND EXISTS (SELECT FROM ingresso i WHERE i.id_pedido=p.id_pedido AND i.status='Cancelado');
UPDATE pagamento pg SET status='Estorno parcial' FROM pedido p
WHERE p.id_pedido=pg.id_pedido AND p.status='Reembolso parcial';

CREATE OR REPLACE VIEW vw_ingresso_titular AS
SELECT i.id_ingresso,i.status,i.cod_validacao,i.data_hora_validacao,i.id_lote,i.id_pedido,
       COALESCE(t.cpf_destinatario,p.cpf_cliente) AS cpf_titular
FROM ingresso i LEFT JOIN pedido p USING(id_pedido)
LEFT JOIN LATERAL (
    SELECT cpf_destinatario FROM transferencia t WHERE t.id_ingresso=i.id_ingresso
    ORDER BY id_transferencia DESC LIMIT 1
) t ON TRUE;

CREATE OR REPLACE VIEW vw_evento_status AS
SELECT e.id_evento,
    CASE WHEN e.cancelado_em IS NOT NULL THEN 'Cancelado'
         WHEN (e.data_fim+e.horario_fim) AT TIME ZONE e.fuso_horario <= CURRENT_TIMESTAMP THEN 'Encerrado'
         ELSE 'Ativo' END AS status,
    (SELECT COUNT(*) FROM ingresso i JOIN lote l USING(id_lote)
     WHERE l.id_evento=e.id_evento AND i.status<>'Cancelado') AS ingressos_emitidos,
    (e.data_evento+e.horario_ini) AT TIME ZONE e.fuso_horario AS inicio,
    (e.data_fim+e.horario_fim) AT TIME ZONE e.fuso_horario AS fim
FROM evento e;

CREATE VIEW vw_ingresso_financeiro AS
SELECT i.id_ingresso,i.id_pedido,l.id_evento,e.cpf_produtor,l.categoria,i.status,
    p.cpf_cliente,p.data_horario,i.valor_unitario,i.taxa,
    COALESCE(r.valor_ingresso,0) AS reembolso_ingresso,
    COALESCE(r.valor_taxa,0) AS reembolso_taxa,
    i.valor_unitario-COALESCE(r.valor_ingresso,0) AS repasse_liquido,
    i.taxa-COALESCE(r.valor_taxa,0) AS taxa_retida
FROM ingresso i JOIN pedido p USING(id_pedido) JOIN lote l USING(id_lote)
JOIN evento e USING(id_evento)
LEFT JOIN cancelamento c USING(id_ingresso)
LEFT JOIN reembolso r ON r.id_cancelamento=c.id_cancelamento AND r.status='Processado';

-- Uma desistência devolve a vaga; o lote volta a aceitar vendas se tiver saldo.
CREATE OR REPLACE FUNCTION fn_virada_lote() RETURNS TRIGGER AS $$
BEGIN
    IF NEW.status <> 'Cancelado' THEN
        NEW.status := CASE WHEN NEW.qtd_vendida>=NEW.qtd_total THEN 'Esgotado' ELSE 'Ativo' END;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
UPDATE lote SET qtd_vendida=qtd_vendida WHERE status<>'Cancelado';

CREATE TABLE IF NOT EXISTS schema_migration (versao TEXT PRIMARY KEY, aplicada_em TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP);
INSERT INTO schema_migration (versao) VALUES ('001_regras.sql');