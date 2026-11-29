# Plataforma de Eventos e Ingressos (ACH2004 - Bancos de Dados 1 - 2026)

Sistema web minimalista para venda, gestão, transferência, cancelamento e validação de ingressos para eventos sociais e festas, desenvolvido com **PostgreSQL**, **Python (Flask)** e **HTML/CSS/JavaScript**.

## Integrantes do Grupo
- Beatriz Susaki Luz - 17069968
- Enzo Brilhante Mattos - 16815586
- Nicolas Fagundes Justi Muniz - 16938509
- Tae Jin Chun - 15675241
- Thiago de Salvo Castro Alves - 16991531

---

## Estrutura do Projeto

```text
Ingressos_BD/
├── banco/
│   ├── schema.sql          # Criação do schema, tabelas, restrições, trigger e views
│   ├── gerar_script.py     # Gerador determinístico da população (>= 30 registros/tabela)
│   └── script.sql          # Script completo (schema + população) para executar no PostgreSQL
├── backend/
│   ├── main.py             # Servidor Flask (porta 8000)
│   ├── util.py             # Sessão, controle de perfis (RF11) e validação de entrada
│   ├── requirements.txt    # Dependências Python
│   ├── rotas/              # Endpoints REST por módulo (auth, eventos, compras, carteira, produtor, portaria, relatorios)
│   └── servicos/           # Camada de acesso ao banco PostgreSQL (*DB.py) e conector.py
├── docs/
│   ├── Diagrama_ER.pdf     # Diagrama Entidade-Relacionamento
│   ├── Modelo_Logico.pdf   # Esquema do banco de dados relacional
│   └── Requisitos.pdf      # Minimundo, requisitos funcionais e de dados
└── frontend/
    ├── index.html          # Login e cadastro de usuários
    ├── eventos.html        # Busca avançada e compra de ingressos
    ├── carteira.html       # Carteira digital, transferência, cancelamento e ingresso offline
    ├── produtor.html       # Painel do produtor (eventos, lotes, equipe e faturamento)
    ├── portaria.html       # Validação de ingressos na entrada e escalas de trabalho
    ├── relatorios.html     # Taxas da plataforma, engajamento de clientes e bonificação
    ├── components/         # Cabeçalho reutilizável
    ├── scripts/            # Lógica de cada página + cliente da API (shared.js)
    └── styles/             # Folha de estilos minimalista (global.css)
```

---

## Como Executar o Sistema

### 1. Banco de Dados (PostgreSQL)
1. Crie um banco de dados chamado **`Ingressos`** no pgAdmin 4 (ou via `psql`: `CREATE DATABASE "Ingressos";`).
2. Execute o arquivo **`banco/script.sql`** nesse banco. Ele cria o schema `ingressos`, todas as tabelas, constraints, o trigger de virada de lote, as views auxiliares e popula todas as tabelas com pelo menos 30 registros consistentes.
3. Caso seu usuário/senha/porta do PostgreSQL não sejam `postgres` / `postgres` / `5432`, ajuste em **`backend/servicos/database/conector.py`** (ou defina as variáveis de ambiente `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`).

> Opcional: caso queira regenerar `banco/script.sql`, execute `python banco/gerar_script.py`.

### 2. Back-end (Flask)
No diretório `Ingressos_BD`:
```bash
pip install -r backend/requirements.txt
python backend/main.py
```
O servidor iniciará em `http://127.0.0.1:8000`.

### 3. Front-end (HTTP Estático)
Em outro terminal, a partir de `Ingressos_BD/frontend`:
```bash
npx http-server -p 8080
```
*(ou com Python: `python -m http.server 8080`)*

Acesse **`http://127.0.0.1:8080`** no navegador.

---

> Atalho: o Flask também serve o frontend, então basta rodar o backend e abrir **`http://127.0.0.1:8000`**.

### Deploy gratuito (Render + Neon)
- **Banco:** PostgreSQL no [Neon](https://neon.tech) (free). Carregar `banco/script.sql` **uma única vez** — ele faz `DROP SCHEMA ... CASCADE` e apagaria os dados de produção se executado de novo.
- **App:** serviço web gratuito no [Render](https://render.com) via `render.yaml` (frontend + API na mesma URL, `gunicorn`).
- **Variáveis:** `DB_HOST`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, `DB_PORT`, `PGSSLMODE=require`, `SECRET_KEY`.
- O plano free "dorme" após 15 min sem acesso; o primeiro acesso seguinte demora ~1 min.

---

## Contas de Demonstração

Todos os usuários da base inicial possuem senha **`123456`**. Na tela de login há atalhos rápidos para os perfis principais:

| Perfil | E-mail | Senha | O que testar |
|---|---|---|---|
| Cliente | `cliente@demo.com` | `123456` | Buscar eventos, comprar, carteira digital, transferir, cancelar e baixar ingresso offline |
| Produtor | `produtor@demo.com` | `123456` | Criar evento e lotes, alocar/avaliar equipe, cancelar evento e ver faturamento |
| Funcionário | `staff@demo.com` | `123456` | Portaria (validar códigos de ingresso), escalas e relatórios da plataforma |
| Voluntário | `voluntario@demo.com` | `123456` | Portaria, escalas e ranking de bonificação |

---

## Requisitos Funcionais Implementados

- **RF1 (Disponibilidade em tempo real):** bloqueio concorrente (`FOR UPDATE`) e validação de capacidade máxima do evento e cota do lote antes da transação financeira (`backend/servicos/comprasDB.py` + `ck_lote_cota`).
- **RF2 (Virada automática de lote):** consumo ordenado por fase e atualização automática de status para `Esgotado` via trigger `trg_virada_lote` (`banco/schema.sql`).
- **RF3 & RF13 (Faturamento do produtor):** relatório por período, evento e categoria de ingresso (`backend/servicos/produtorDB.py`).
- **RF4 (Carteira digital):** separação visual entre ingressos ativos (eventos futuros) e histórico (`backend/servicos/carteiraDB.py`).
- **RF5 (Busca avançada):** filtros combinados por título, categoria, período e faixa de preço (`backend/servicos/eventosDB.py`).
- **RF6 (Engajamento de clientes):** ranking dos consumidores mais ativos por volume de compras no período (`backend/servicos/relatoriosDB.py`).
- **RF7 (Bonificação de colaboradores):** ranking de participação e nota média de voluntários e colaboradores (`backend/servicos/relatoriosDB.py`).
- **RF8 (Transferência de titularidade):** transferência para outro cliente cadastrado antes do evento (`backend/servicos/carteiraDB.py`).
- **RF9 (Cancelamento e reembolso):** estorno por desistência do usuário ou cancelamento do evento pela organização (`backend/servicos/cancelamentoDB.py`).
- **RF10 (Painel de taxas da plataforma):** separação entre taxa de conveniência (10%) e repasse líquido às organizações (`backend/servicos/relatoriosDB.py`).
- **RF11 (Perfis e permissões):** controle de acesso por sessão e visibilidade de menus para Cliente, Produtor, Funcionário, Voluntário e Promotor (`backend/util.py`).
- **RF12 (Ingresso offline):** visualização pronta para impressão/PDF e download de arquivo HTML autocontido com código visual SVG (`frontend/scripts/shared.js`).
