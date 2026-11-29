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
