from util import ErroNegocio


def bloquear_evento(db, id_evento):
    if not db.fetch_one("SELECT id_evento FROM evento WHERE id_evento=%s FOR UPDATE", (id_evento,)):
        raise ErroNegocio("Evento não encontrado.", 404)
    return db.fetch_one(
        """SELECT e.*, s.status, s.inicio, s.fim, s.ingressos_emitidos,
        s.inicio > CURRENT_TIMESTAMP AS antes_do_evento,
        CURRENT_TIMESTAMP >= s.inicio AND CURRENT_TIMESTAMP < s.fim AS em_andamento
        FROM evento e JOIN vw_evento_status s USING(id_evento) WHERE id_evento=%s""",
        (id_evento,),
    )


def bloquear_ingresso(db, id_ingresso):
    row = db.fetch_one(
        """SELECT l.id_evento FROM ingresso i JOIN lote l USING(id_lote)
        WHERE i.id_ingresso=%s""",
        (id_ingresso,),
    )
    if not row:
        raise ErroNegocio("Ingresso não encontrado.", 404)
    # Todas as operações seguem a ordem evento -> ingresso -> lote.
    evento = bloquear_evento(db, row["id_evento"])
    db.execute("SELECT id_ingresso FROM ingresso WHERE id_ingresso=%s FOR UPDATE", (id_ingresso,))
    return evento


def verificar_equipe(db, cpf, id_evento, historico=False):
    if not db.fetch_one(
        """SELECT 1 FROM trabalha_em WHERE cpf_funcionario=%s
        AND id_evento=%s AND (situacao='Escalado' OR (%s AND situacao='Concluído'))""",
        (cpf, id_evento, historico),
    ):
        raise ErroNegocio("Você não está escalado para este evento.", 403)
