"""
Gera schema.sql e script.sql a partir de base.sql, população e migrações.

Uso:  python banco/gerar_script.py

Os dados são gerados de forma determinística (seed fixa) e respeitam as regras
de negócio da aplicação:
  * qtd_vendida de cada lote = ingressos não cancelados daquele lote;
  * lotes são vendidos em ordem de fase (virada de lote);
  * pedido.valor_total = valor_subtotal + taxa (10%);
  * ingressos de eventos passados estão 'Utilizado' (com data/hora de validação)
    ou expirados ('Ativo' sem validação);
  * cancelamentos geram reembolso; um evento inteiro é cancelado pela organização.

Todos os usuários possuem a senha 123456.
"""

import hashlib
import os
import random
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP

random.seed(2026)

BASE = os.path.dirname(os.path.abspath(__file__))
HOJE = date(2026, 11, 28)  # data de referência da população
TAXA = Decimal("0.10")  # taxa de conveniência da plataforma
SENHA_PADRAO = "123456"


# ---------------------------------------------------------------- utilidades
def q(v):
    """Formata um valor Python como literal SQL."""
    if v is None:
        return "NULL"
    if isinstance(v, (int, Decimal)):
        return str(v)
    if isinstance(v, datetime):
        return f"'{v:%Y-%m-%d %H:%M:%S}'"
    if isinstance(v, date):
        return f"'{v:%Y-%m-%d}'"
    if isinstance(v, time):
        return f"'{v:%H:%M}'"
    return "'" + str(v).replace("'", "''") + "'"


def money(v):
    return Decimal(v).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def hash_senha(senha):
    """Hash compatível com werkzeug.security.check_password_hash."""
    salt = "".join(
        random.choice("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
        for _ in range(16)
    )
    it = 100000
    h = hashlib.pbkdf2_hmac("sha256", senha.encode(), salt.encode(), it).hex()
    return f"pbkdf2:sha256:{it}${salt}${h}"


def gerar_cpf(usados):
    while True:
        n = [random.randint(0, 9) for _ in range(9)]
        if len(set(n)) == 1:
            continue
        for _ in range(2):
            s = sum(d * w for d, w in zip(n, range(len(n) + 1, 1, -1)))
            dv = (s * 10) % 11
            n.append(0 if dv == 10 else dv)
        cpf = "".join(map(str, n))
        if cpf not in usados:
            usados.add(cpf)
            return cpf


def codigo(usados):
    alfabeto = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    while True:
        c = "".join(random.choice(alfabeto) for _ in range(10))
        if c not in usados:
            usados.add(c)
            return c


def insert(tabela, colunas, linhas):
    out = [
        f"\n-- {tabela.upper()} ({len(linhas)} registros)",
        f"INSERT INTO {tabela} ({', '.join(colunas)}) VALUES",
    ]
    out.append(",\n".join("  (" + ", ".join(q(v) for v in l) + ")" for l in linhas) + ";")
    return "\n".join(out)


# ---------------------------------------------------------------- dados base
PRIMEIROS = [
    "Ana",
    "Bruno",
    "Carla",
    "Diego",
    "Eduarda",
    "Felipe",
    "Gabriela",
    "Henrique",
    "Isabela",
    "João",
    "Karina",
    "Lucas",
    "Mariana",
    "Nicolas",
    "Olívia",
    "Pedro",
    "Rafaela",
    "Samuel",
    "Tatiane",
    "Vinícius",
    "Beatriz",
    "Enzo",
    "Thiago",
    "Larissa",
    "Matheus",
    "Júlia",
    "Gustavo",
    "Camila",
    "Rodrigo",
    "Letícia",
    "André",
    "Fernanda",
    "Caio",
    "Patrícia",
]
SOBRENOMES = [
    "Silva",
    "Santos",
    "Oliveira",
    "Souza",
    "Lima",
    "Pereira",
    "Costa",
    "Rodrigues",
    "Almeida",
    "Nascimento",
    "Carvalho",
    "Ferreira",
    "Gomes",
    "Martins",
    "Araújo",
    "Ribeiro",
    "Barbosa",
    "Rocha",
    "Mendes",
    "Teixeira",
    "Moura",
    "Cardoso",
    "Castro",
]
PRODUTORAS = [
    "Noite Viva",
    "Pulso Eventos",
    "Lumen Produções",
    "Vibe Hub",
    "Sunset Co.",
    "Bass Lab",
    "Rota 22",
    "Casa Aurora",
    "Pista Livre",
    "Neon Rec",
    "Grupo Eclipse",
    "Cia. do Som",
    "Festa Certa",
    "Atlântico Live",
    "Prisma Produtora",
    "Groove Station",
    "Ondas Eventos",
    "Selva Urbana",
    "Duna Produções",
    "Farol Music",
    "Kairos Live",
    "Meridiano",
    "Órbita",
    "Mosaico Eventos",
    "Beco Cultural",
    "Zênite",
    "Trilha Sonora",
    "Aurora Boreal",
    "Moinho Eventos",
    "Sintonia",
    "Faixa Bônus",
    "Vértice",
    "Ritmo Norte",
    "Estúdio Lar",
    "Cais Produções",
]
CATEGORIAS_EVENTO = [
    "Balada",
    "Festa",
    "Show",
    "Festival",
    "Universitária",
    "Eletrônica",
    "Sertanejo",
    "Samba",
]
TITULOS = {
    "Balada": ["Noite de Sexta", "Club Session", "After Dark", "Saturday Night"],
    "Festa": ["Festa Anos 2000", "Baile do Havaí", "Festa Branca", "Arraiá Fora de Época"],
    "Show": ["Acústico ao Vivo", "Tributo ao Rock", "Turnê Horizonte", "Noite MPB"],
    "Festival": ["Festival de Verão", "Sunset Festival", "Festival Indie", "Fest Urbano"],
    "Universitária": ["Calourada", "Intermed", "Interbixos", "Festa da Engenharia"],
    "Eletrônica": ["Techno Warehouse", "House Sessions", "Rave da Lua", "Bass Night"],
    "Sertanejo": ["Sertanejo Night", "Rodeio Fest", "Modão de Respeito", "Boteco Sertanejo"],
    "Samba": ["Roda de Samba", "Pagode do Domingo", "Samba de Raiz", "Feijoada com Samba"],
}
LOCAIS = [
    (
        "Arena Leste",
        "Rua Arlindo Béttio",
        "1000",
        "Ermelino Matarazzo",
        "São Paulo",
        "SP",
        "03828-000",
    ),
    ("Galpão 77", "Rua dos Trilhos", "77", "Mooca", "São Paulo", "SP", "03168-010"),
    ("Clube Aurora", "Av. Paulista", "1500", "Bela Vista", "São Paulo", "SP", "01310-200"),
    ("Espaço Vila", "Rua Fradique Coutinho", "320", "Pinheiros", "São Paulo", "SP", "05416-000"),
    (
        "Casa Barra Funda",
        "Rua Brigadeiro Galvão",
        "871",
        "Barra Funda",
        "São Paulo",
        "SP",
        "01151-000",
    ),
    (
        "Arena Campinas",
        "Av. John Boyd Dunlop",
        "3900",
        "Jardim Ipaussurama",
        "Campinas",
        "SP",
        "13060-904",
    ),
    ("Pavilhão Santos", "Av. Ana Costa", "450", "Gonzaga", "Santos", "SP", "11060-002"),
    ("Rooftop Centro", "Rua Augusta", "2203", "Cerqueira César", "São Paulo", "SP", "01413-000"),
    ("Sítio Recanto", "Estrada do Cerrado", "s/n", "Zona Rural", "Atibaia", "SP", "12940-000"),
    ("Teatro Lapa", "Rua Guaicurus", "1111", "Lapa", "São Paulo", "SP", "05033-002"),
]
CATS_INGRESSO = {
    "Pista": Decimal("60"),
    "VIP": Decimal("140"),
    "Meia-entrada": Decimal("35"),
    "Camarote": Decimal("220"),
    "Estudante": Decimal("40"),
}
METODOS = ["PIX", "Cartão de Crédito", "Cartão de Débito", "Boleto"]
CARGOS = {
    "Funcionário": ["Segurança", "Bilheteria", "Bar", "Coordenação", "Portaria"],
    "Voluntário": ["Recepção", "Apoio", "Informações", "Portaria"],
    "Promotor": ["Divulgação", "Promoter de Lista", "Relações Públicas"],
}
TURNOS = ["Manhã", "Tarde", "Noite", "Madrugada"]
MOTIVOS_USUARIO = [
    "Imprevisto pessoal",
    "Problema de saúde",
    "Viagem de trabalho",
    "Não poderei comparecer",
    "Comprei por engano",
    "Conflito de agenda",
]


def main():
    cpfs, codigos = set(), set()

    # ------------------------------------------------------------ usuários
    usuarios = []  # (cpf, nome, data_nasc, email, senha)
    demo = [
        ("Cliente Demo", "cliente@demo.com"),
        ("Produtor Demo", "produtor@demo.com"),
        ("Funcionário Demo", "staff@demo.com"),
        ("Voluntário Demo", "voluntario@demo.com"),
    ]
    for nome, email in demo:
        usuarios.append([gerar_cpf(cpfs), nome, date(1998, 5, 20), email, hash_senha(SENHA_PADRAO)])
    emails = {u[3] for u in usuarios}
    while len(usuarios) < 100:
        nome = f"{random.choice(PRIMEIROS)} {random.choice(SOBRENOMES)} {random.choice(SOBRENOMES)}"
        base = nome.lower().split()
        email = f"{base[0]}.{base[-1]}{random.randint(1, 999)}@email.com"
        for a, b in zip("áàâãéêíóôõúç", "aaaaeeiooouc"):
            email = email.replace(a, b)
        if email in emails:
            continue
        emails.add(email)
        nasc = date(random.randint(1975, 2007), random.randint(1, 12), random.randint(1, 28))
        usuarios.append([gerar_cpf(cpfs), nome, nasc, email, hash_senha(SENHA_PADRAO)])

    cpf_cli_demo, cpf_prod_demo, cpf_staff_demo, cpf_vol_demo = (u[0] for u in usuarios[:4])
    outros = [u[0] for u in usuarios[4:]]  # 96 usuários comuns

    # Perfis (especialização com sobreposição)
    clientes = [cpf_cli_demo, cpf_prod_demo] + outros[0:60]  # 62
    produtores = [cpf_prod_demo] + outros[50:84]  # 35 (10 também clientes)
    func_list = [(cpf_staff_demo, "Funcionário"), (cpf_vol_demo, "Voluntário")]
    vinculos = ["Funcionário"] * 18 + ["Voluntário"] * 16 + ["Promotor"] * 12
    for cpf, v in zip(outros[50:96], vinculos):  # 46 (sobrepõe produtor/cliente)
        func_list.append((cpf, v))
    vinculo_de = dict(func_list)

    produtoras = [(cpf, PRODUTORAS[i % len(PRODUTORAS)]) for i, cpf in enumerate(produtores)]

    # ------------------------------------------------------------ eventos e lotes
    eventos, lotes = [], []
    lotes_por_evento = {}
    id_lote = 0
    offsets = list(range(-150, -3, 6)) + [0, 0] + list(range(5, 130, 9))  # passado, hoje, futuro
    for id_evento, off in enumerate(offsets[:42], start=1):
        cat = random.choice(CATEGORIAS_EVENTO)
        titulo = f"{random.choice(TITULOS[cat])} #{id_evento}"
        data_ev = HOJE + timedelta(days=off)
        ini = time(random.choice([14, 16, 20, 22, 23]), random.choice([0, 30]))
        fim = time((ini.hour + random.randint(4, 7)) % 24, ini.minute)
        local = random.choice(LOCAIS)
        endereco = f"{local[0]} - {local[1]}, {local[2]} - {local[3]}, {local[4]}/{local[5]} - CEP {local[6]}"
        produtor = cpf_prod_demo if id_evento % 6 == 0 or off == 0 else random.choice(produtores)

        cats = random.sample(list(CATS_INGRESSO), random.choice([2, 2, 3]))
        ev_lotes = []
        for c in cats:
            for fase in range(1, random.choice([2, 3]) + 1):
                id_lote += 1
                preco = money(CATS_INGRESSO[c] * (1 + Decimal("0.25") * (fase - 1)))
                ev_lotes.append(
                    {
                        "id": id_lote,
                        "fase": fase,
                        "cat": c,
                        "preco": preco,
                        "total": random.randint(6, 16),
                        "vendida": 0,
                        "status": "Ativo",
                    }
                )
        capacidade = sum(l["total"] for l in ev_lotes) - random.randint(0, 4)
        eventos.append(
            {
                "id": id_evento,
                "titulo": titulo,
                "cat": cat,
                "data": data_ev,
                "ini": ini,
                "fim": fim,
                "end": endereco,
                "cap": capacidade,
                "prod": produtor,
            }
        )
        lotes_por_evento[id_evento] = ev_lotes
        lotes.extend(ev_lotes)

    # ------------------------------------------------------------ vendas (pedidos + ingressos)
    pedidos, pagamentos, ingressos = [], [], []
    id_pedido = id_ingresso = 0
    for ev in eventos:
        passado = ev["data"] < HOJE
        frac = random.uniform(0.75, 1.0) if passado else random.uniform(0.25, 0.7)
        alvo = int(ev["cap"] * frac)
        vendidos = []  # lotes de cada ingresso vendido, respeitando ordem das fases
        por_cat = {}
        for l in lotes_por_evento[ev["id"]]:
            por_cat.setdefault(l["cat"], []).append(l)
        cats = list(por_cat)
        while len(vendidos) < alvo:
            c = random.choice(cats)
            vigente = next((l for l in por_cat[c] if l["status"] == "Ativo"), None)
            if vigente is None:
                cats.remove(c)
                if not cats:
                    break
                continue
            vigente["vendida"] += 1
            if vigente["vendida"] == vigente["total"]:
                vigente["status"] = "Esgotado"  # virada de lote
            vendidos.append(vigente)
        random.shuffle(vendidos)

        # agrupa ingressos em pedidos de 1 a 4 ingressos
        i = 0
        limite_compra = min(ev["data"], HOJE) - timedelta(days=1)
        while i < len(vendidos):
            n = random.randint(1, 4)
            grupo = vendidos[i : i + n]
            i += n
            id_pedido += 1
            cliente = random.choice(clientes)
            dt = datetime.combine(
                limite_compra - timedelta(days=random.randint(0, 45)),
                time(random.randint(8, 23), random.randint(0, 59), random.randint(0, 59)),
            )
            subtotal = money(sum(l["preco"] for l in grupo))
            taxa = money(subtotal * TAXA)
            metodo = random.choice(METODOS)
            pedidos.append(
                {
                    "id": id_pedido,
                    "dt": dt,
                    "sub": subtotal,
                    "taxa": taxa,
                    "total": subtotal + taxa,
                    "status": "Concluída",
                    "cli": cliente,
                }
            )
            pagamentos.append(
                {
                    "dt": dt + timedelta(minutes=random.randint(1, 30)),
                    "metodo": metodo,
                    "status": "Aprovado",
                    "pedido": id_pedido,
                }
            )
            for l in grupo:
                id_ingresso += 1
                status, validacao = "Ativo", None
                if passado and random.random() < 0.85:
                    status = "Utilizado"
                    validacao = datetime.combine(ev["data"], ev["ini"]) + timedelta(
                        minutes=random.randint(0, 180)
                    )
                ingressos.append(
                    {
                        "id": id_ingresso,
                        "status": status,
                        "cod": codigo(codigos),
                        "val": validacao,
                        "lote": l,
                        "pedido": id_pedido,
                        "ev": ev,
                        "cli": cliente,
                    }
                )

    # Pedidos cancelados por pagamento recusado (sem ingressos emitidos)
    for _ in range(4):
        id_pedido += 1
        dt = datetime.combine(
            HOJE - timedelta(days=random.randint(2, 40)), time(random.randint(8, 23), 15)
        )
        subtotal = money(random.choice(list(CATS_INGRESSO.values())))
        taxa = money(subtotal * TAXA)
        pedidos.append(
            {
                "id": id_pedido,
                "dt": dt,
                "sub": subtotal,
                "taxa": taxa,
                "total": subtotal + taxa,
                "status": "Cancelada",
                "cli": random.choice(clientes),
            }
        )
        pagamentos.append(
            {
                "dt": dt + timedelta(minutes=5),
                "metodo": "Cartão de Crédito",
                "status": "Recusado",
                "pedido": id_pedido,
            }
        )

    ped_by_id = {p["id"]: p for p in pedidos}
    pag_by_ped = {p["pedido"]: p for p in pagamentos}

    # ------------------------------------------------------------ cancelamentos + reembolsos
    cancelamentos, reembolsos = [], []
    cancelados = set()

    def cancelar(ing, autor, motivo, quando):
        cancelados.add(ing["id"])
        ing["status"] = "Cancelado"
        ing["lote"]["vendida"] -= 1  # devolve a cota (sem reabrir lote esgotado)
        id_c = len(cancelamentos) + 1
        cancelamentos.append(
            {"id": id_c, "autor": autor, "dt": quando, "motivo": motivo, "ing": ing["id"]}
        )
        valor = ing["lote"]["preco"]
        if autor == "Organização":  # organização devolve também a taxa
            valor = money(valor * (1 + TAXA))
        reembolsos.append(
            {
                "valor": money(valor),
                "dt": quando + timedelta(minutes=random.randint(5, 180)),
                "metodo": pag_by_ped[ing["pedido"]]["metodo"],
                "canc": id_c,
            }
        )

    # (a) evento futuro inteiro cancelado pela organização
    ev_cancelado = next(e for e in eventos if e["data"] > HOJE + timedelta(days=20))
    quando = datetime.combine(HOJE, time(8, 0))
    for ing in [x for x in ingressos if x["ev"] is ev_cancelado]:
        cancelar(
            ing, "Organização", "Evento cancelado pela organização: problema com o local", quando
        )
    for l in lotes_por_evento[ev_cancelado["id"]]:
        l["status"] = "Cancelado"

    # (b) desistências antecipadas de usuários em eventos futuros
    limite = datetime.combine(HOJE, time(9, 0))
    candidatos = [x for x in ingressos if x["ev"]["data"] > HOJE and x["id"] not in cancelados]
    for ing in random.sample(candidatos, 24):
        comprado = ped_by_id[ing["pedido"]]["dt"]
        quando = min(comprado + timedelta(hours=random.randint(2, 240)), limite)
        cancelar(ing, "Usuário", random.choice(MOTIVOS_USUARIO), quando)

    # status do pedido: Reembolsada se todos os ingressos foram cancelados
    for p in pedidos:
        ings = [x for x in ingressos if x["pedido"] == p["id"]]
        if ings and all(x["status"] == "Cancelado" for x in ings):
            p["status"] = "Reembolsada"
            pag_by_ped[p["id"]]["status"] = "Estornado"

    # garante ingressos ativos e histórico para o cliente demo (carteira com conteúdo)
    futuros = [x for x in ingressos if x["ev"]["data"] >= HOJE and x["status"] == "Ativo"]
    passados = [x for x in ingressos if x["ev"]["data"] < HOJE and x["status"] == "Utilizado"]
    for ing in futuros[:5] + passados[:3]:
        ped_by_id[ing["pedido"]]["cli"] = cpf_cli_demo
        for x in ingressos:
            if x["pedido"] == ing["pedido"]:
                x["cli"] = cpf_cli_demo

    # ------------------------------------------------------------ transferências
    # (o titular é o cliente do pedido; um ingresso só pode ser transferido uma vez)
    transferencias = []
    candidatos = [x for x in ingressos if x["status"] != "Cancelado" and x["cli"] != cpf_cli_demo]
    for ing in random.sample(candidatos, 40):
        dest = random.choice([c for c in clientes if c != ing["cli"]])
        transferencias.append((ing["id"], ing["cli"], dest))
        if ing["status"] == "Ativo" and ing["ev"]["data"] >= HOJE:
            ing["status"] = "Transferido"

    # ------------------------------------------------------------ alocação de equipe
    trabalha = {}
    evento_hoje = [e for e in eventos if e["data"] == HOJE]
    for e in evento_hoje:  # demo de portaria
        trabalha[(cpf_vol_demo, e["id"])] = ("Noite", None, None, "Portaria")
        trabalha[(cpf_staff_demo, e["id"])] = ("Noite", money(180), None, "Coordenação")
    while len(trabalha) < 90:
        cpf, vinc = random.choice(func_list)
        ev = random.choice(eventos)
        if (cpf, ev["id"]) in trabalha:
            continue
        salario = (
            None if vinc == "Voluntário" else money(random.choice([120, 150, 180, 200, 250, 300]))
        )
        nota = Decimal(str(round(random.uniform(4, 10), 1))) if ev["data"] < HOJE else None
        trabalha[(cpf, ev["id"])] = (
            random.choice(TURNOS),
            salario,
            nota,
            random.choice(CARGOS[vinc]),
        )

    # ------------------------------------------------------------ SQL
    sql = [
        open(os.path.join(BASE, "base.sql"), encoding="utf-8").read(),
        "\n-- =====================================================================",
        "--  POPULAÇÃO (gerada por banco/gerar_script.py) - senha de todos: 123456",
        "-- =====================================================================",
        "SET search_path TO ingressos, public;",
    ]
    sql.append(insert("usuario", ["cpf", "nome", "data_nasc", "email", "senha"], usuarios))
    sql.append(insert("cliente", ["cpf"], [[c] for c in clientes]))
    sql.append(insert("produtor", ["cpf", "nome_produtora"], produtoras))
    sql.append(insert("funcionario", ["cpf", "tipo_vinculo"], func_list))
    sql.append(
        insert(
            "evento",
            [
                "id_evento",
                "titulo",
                "categoria",
                "data_evento",
                "horario_ini",
                "horario_fim",
                "endereco",
                "capacidade",
                "cpf_produtor",
            ],
            [
                [
                    e["id"],
                    e["titulo"],
                    e["cat"],
                    e["data"],
                    e["ini"],
                    e["fim"],
                    e["end"],
                    e["cap"],
                    e["prod"],
                ]
                for e in eventos
            ],
        )
    )
    sql.append(
        insert(
            "lote",
            [
                "id_lote",
                "id_fase",
                "categoria",
                "status",
                "preco",
                "qtd_total",
                "qtd_vendida",
                "id_evento",
            ],
            [
                [
                    l["id"],
                    l["fase"],
                    l["cat"],
                    l["status"],
                    l["preco"],
                    l["total"],
                    l["vendida"],
                    ev_id,
                ]
                for ev_id, ls in lotes_por_evento.items()
                for l in ls
            ],
        )
    )
    sql.append(
        insert(
            "pedido",
            [
                "id_pedido",
                "data_horario",
                "valor_subtotal",
                "taxa",
                "valor_total",
                "status",
                "cpf_cliente",
            ],
            [
                [p["id"], p["dt"], p["sub"], p["taxa"], p["total"], p["status"], p["cli"]]
                for p in pedidos
            ],
        )
    )
    sql.append(
        insert(
            "pagamento",
            ["data_horario", "metodo", "status", "id_pedido"],
            [[p["dt"], p["metodo"], p["status"], p["pedido"]] for p in pagamentos],
        )
    )
    sql.append(
        insert(
            "ingresso",
            [
                "id_ingresso",
                "status",
                "cod_validacao",
                "data_hora_validacao",
                "id_lote",
                "id_pedido",
            ],
            [
                [i["id"], i["status"], i["cod"], i["val"], i["lote"]["id"], i["pedido"]]
                for i in ingressos
            ],
        )
    )
    sql.append(
        insert(
            "cancelamento",
            ["id_cancelamento", "autor", "data_horario_solicitacao", "motivo", "id_ingresso"],
            [[c["id"], c["autor"], c["dt"], c["motivo"], c["ing"]] for c in cancelamentos],
        )
    )
    sql.append(
        insert(
            "reembolso",
            ["valor", "data_horario", "metodo", "id_cancelamento"],
            [[r["valor"], r["dt"], r["metodo"], r["canc"]] for r in reembolsos],
        )
    )
    sql.append(
        insert(
            "trabalha_em",
            ["cpf_funcionario", "id_evento", "turno", "salario", "nota", "cargo"],
            [[k[0], k[1], *v] for k, v in trabalha.items()],
        )
    )
    sql.append(
        insert(
            "transferencia", ["id_ingresso", "cpf_remetente", "cpf_destinatario"], transferencias
        )
    )

    sql.append("\n-- Ajusta as sequências após inserir IDs explícitos")
    for tabela, col in [
        ("evento", "id_evento"),
        ("lote", "id_lote"),
        ("pedido", "id_pedido"),
        ("pagamento", "id_pagamento"),
        ("ingresso", "id_ingresso"),
        ("cancelamento", "id_cancelamento"),
        ("reembolso", "id_reembolso"),
    ]:
        sql.append(
            f"SELECT setval(pg_get_serial_sequence('{tabela}', '{col}'), (SELECT MAX({col}) FROM {tabela}));"
        )

    from pathlib import Path

    migracoes = []
    for path in sorted((Path(BASE) / "migracoes").glob("*.sql")):
        migracoes.append(path.read_text(encoding="utf-8"))
        migracoes.append(
            "CREATE TABLE IF NOT EXISTS schema_migration (versao TEXT PRIMARY KEY, "
            "aplicada_em TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP);"
        )
        migracoes.append(f"INSERT INTO schema_migration (versao) VALUES ({q(path.name)});")
    sql.extend(migracoes)
    (Path(BASE) / "schema.sql").write_text(
        (Path(BASE) / "base.sql").read_text(encoding="utf-8") + "\n" + "\n".join(migracoes),
        encoding="utf-8",
    )

    destino = os.path.join(BASE, "script.sql")
    with open(destino, "w", encoding="utf-8") as fh:
        fh.write("\n".join(sql) + "\n")

    print(f"Gerado {destino}")
    for nome, n in [
        ("usuario", len(usuarios)),
        ("cliente", len(clientes)),
        ("produtor", len(produtoras)),
        ("funcionario", len(func_list)),
        ("evento", len(eventos)),
        ("lote", len(lotes)),
        ("pedido", len(pedidos)),
        ("pagamento", len(pagamentos)),
        ("ingresso", len(ingressos)),
        ("cancelamento", len(cancelamentos)),
        ("reembolso", len(reembolsos)),
        ("trabalha_em", len(trabalha)),
        ("transferencia", len(transferencias)),
    ]:
        print(f"  {nome:<14} {n}")


if __name__ == "__main__":
    main()
