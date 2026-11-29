# Plataforma de Eventos e Ingressos (ACH2004 - Bancos de Dados 1 - 2026)

Sistema web minimalista para venda, gestão, transferência, cancelamento e validação de ingressos para eventos sociais e festas, desenvolvido com **PostgreSQL**, **Python (Flask)** e **HTML/CSS/JavaScript**.

## Integrantes do Grupo
- Beatriz Susaki Luz - 17069968
- Enzo Brilhante Mattos - 16815586
- Nicolas Fagundes Justi Muniz - 16938509
- Tae Jin Chun - 15675241
- Thiago de Salvo Castro Alves - 16991531
-TESTE

---

## Estrutura do Projeto

```text
Ingressos_BD/
├── banco/
│   ├── base.sql            # Estrutura original usada pelo gerador
│   ├── migracoes/          # Atualizações incrementais do banco existente
│   ├── migrar.py           # Aplica apenas as atualizações pendentes
│   ├── schema.sql          # Criação do schema, tabelas, restrições, trigger e views
│   ├── gerar_script.py     # Gerador determinístico da população (>= 30 registros/tabela)
│   └── script.sql          # Script completo (schema + população) para executar no PostgreSQL
├── backend/
│   ├── main.py             # Servidor Flask (porta 8000)
│   ├── util.py             # Sessão, controle de perfis (RF11) e validação de entrada
│   ├── requirements.txt    # Dependências Python
│   ├── rotas/              # Endpoints REST por módulo, incluindo relatórios e dashboard
│   └── servicos/           # Camada de acesso ao banco PostgreSQL (*DB.py) e conector.py
├── docs/
│   ├── REGRAS_ATUAIS.md    # Regras e mudanças que complementam os PDFs
│   ├── Diagrama_ER.pdf     # Diagrama Entidade-Relacionamento
│   ├── Modelo_Logico.pdf   # Esquema do banco de dados relacional
│   └── Requisitos.pdf      # Minimundo, requisitos funcionais e de dados
└── frontend/
    ├── index.html          # Login e cadastro de usuários
    ├── dashboard.html      # Visão geral com gráficos por perfil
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

### 1. Configuração no Ubuntu

Pré-requisitos: PostgreSQL instalado e ativo, `psql`, Python com `venv` e acesso a `sudo` para a primeira configuração. O ambiente foi preparado com Python 3.12; o script prefere essa versão quando disponível.

Abra um terminal na pasta do projeto e execute:

```bash
bash scripts/configurar.sh
```

Quando aparecer `[sudo] senha para ...`, digite a **senha de login do Ubuntu** e pressione Enter. O terminal não mostra os caracteres digitados. Na instalação padrão do Ubuntu, o administrador local acessa o PostgreSQL por autenticação do sistema, por isso o instalador pode não pedir uma senha para o usuário `postgres`.

O comando instala as dependências em `.venv`, gera o arquivo privado `.env` com senhas aleatórias, cria o usuário `bilheteria` e o banco `Ingressos`, e importa `banco/script.sql`. Se o schema `ingressos` já existir, preserva os dados e aplica as migrações pendentes. Também não altera senhas nem proprietários de usuários/bancos existentes; nesse caso, ajuste o `.env` para uma conta com acesso à base.

O backend lê o `.env` automaticamente, independentemente da pasta de onde é executado. Variáveis de ambiente já definidas têm precedência. O `.env` não é versionado; `.env.example` documenta os campos.

> O arquivo `banco/script.sql` contém `DROP SCHEMA ... CASCADE`. Executá-lo manualmente sobre uma base já populada apaga o schema anterior. O assistente só importa esse arquivo quando o schema ainda não existe. `schema.sql` cria apenas a estrutura; `script.sql` já inclui a estrutura e os dados.

### 2. Iniciar front-end e back-end

Na pasta do projeto:

```bash
bash scripts/iniciar.sh
```

Abra **http://127.0.0.1:8080** no navegador. A API fica em **http://127.0.0.1:8000**. Mantenha o terminal aberto; `Ctrl+C` encerra os dois servidores. Nas próximas vezes, basta executar esse mesmo comando; não precisa importar o SQL novamente nem abrir o pgAdmin para usar o site.

O script verifica a conexão com o banco e se as portas 8000/8080 estão livres. Os servidores ficam acessíveis apenas neste computador. Para depurar o Flask ao executá-lo separadamente, defina `FLASK_DEBUG=1` no `.env`; o padrão é desligado.

### 3. Conectar o pgAdmin 4

O PostgreSQL armazena os dados; o pgAdmin é a interface para administrá-los. A árvore `Servers` pode começar vazia, mesmo com o PostgreSQL instalado e funcionando.

No pgAdmin, clique com o botão direito em **Servers → Register → Server…** (em português, **Servidores → Registrar → Servidor…**). Preencha:

| Aba | Campo | Valor padrão desta configuração |
|---|---|---|
| General | Name | `Bilheteria BD1` |
| Connection | Host name/address | `127.0.0.1` |
| Connection | Port | `5432` |
| Connection | Maintenance database | `Ingressos` (I maiúsculo) |
| Connection | Username | `bilheteria` |
| Connection | Password | Valor de `DB_PASSWORD` no `.env` |
| Connection | Save password | Ative se desejar salvar a senha |

Abra o `.env` no editor e copie somente o texto após `DB_PASSWORD=`. Se tiver personalizado a configuração, use os valores atuais desse arquivo. A senha do banco é diferente da senha do Ubuntu e da senha `123456` das contas de demonstração do site.

Como alternativa ao preenchimento manual, após configurar o banco use **Tools → Import/Export Servers → Import** e selecione `banco/pgadmin-servidor.json`, sem remover servidores existentes. Esse arquivo não contém senha; informe `DB_PASSWORD` ao conectar. Escolha apenas uma das formas para evitar duplicar o cadastro.

Depois de conectar, expanda **Bilheteria BD1 → Databases → Ingressos → Schemas → ingressos → Tables**. As tabelas do trabalho estão no schema `ingressos`, não em `public`. Clique com o botão direito no banco `Ingressos`, abra **Query Tool** e teste:

```sql
SELECT COUNT(*) FROM ingressos.usuario;
SELECT id_evento, titulo, data_evento
FROM ingressos.evento
ORDER BY data_evento;
```

O pgAdmin Desktop recente pode usar o cofre de senhas do sistema e não pedir uma *Master Password*. Se pedir, ela protege as senhas salvas pelo pgAdmin; não substitui a senha de conexão com o PostgreSQL. Referências: [conexão com servidores](https://www.pgadmin.org/docs/pgadmin4/latest/connecting.html), [importação de servidores](https://www.pgadmin.org/docs/pgadmin4/latest/import_export_servers.html) e [senhas no pgAdmin](https://www.pgadmin.org/faq/).

### Problemas comuns

- **Connection refused / no response:** confira `pg_lsclusters`. Se o PostgreSQL estiver parado, execute `sudo systemctl start postgresql`.
- **Password authentication failed:** confira usuário e `DB_PASSWORD` no `.env` e no pgAdmin. O assistente não redefine senhas de contas existentes.
- **Address already in use:** o sistema pode já estar rodando em outro terminal; acesse o endereço ou encerre a execução anterior com `Ctrl+C`.
- **Não foi possível conectar à API:** mantenha `scripts/iniciar.sh` em execução e abra o site por `http://127.0.0.1:8080`, sem abrir o HTML diretamente como arquivo.
- **Nenhuma tabela em public:** procure em `Schemas → ingressos → Tables` e atualize a árvore com **Refresh**.

Para execução manual em outros ambientes, crie `.venv`, instale `backend/requirements.txt`, copie `.env.example` para `.env` e preencha as credenciais de um banco já criado. Importe `banco/script.sql` apenas na base inicial vazia. Execute `.venv/bin/python backend/main.py` e, em outro terminal, `.venv/bin/python -m http.server 8080 --bind 127.0.0.1 --directory frontend` a partir da raiz do projeto.

> A população usa 28/11/2026 como data de referência. No futuro, parte dos eventos aparecerá no histórico. O gerador `banco/gerar_script.py` permite ajustar essa referência para criar outra base de demonstração.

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
| Funcionário | `staff@demo.com` | `123456` | Portaria dos eventos em que está escalado, escalas e próprias avaliações |
| Voluntário | `voluntario@demo.com` | `123456` | Portaria dos eventos em que está escalado, escalas e próprias participações |

## Dashboard e aparência

Depois do login, a página **Visão geral** mostra o painel do perfil conectado. Contas com mais de um perfil podem alternar entre as visões pelas abas.

- **Cliente:** gastos líquidos e reembolsos por mês, gastos por categoria, situação da carteira e próximos eventos.
- **Produtor:** receita líquida e reembolsos por mês, categorias mais vendidas, eventos com maior receita e ocupação dos próximos eventos.
- **Funcionário e promotor:** participações confirmadas, avaliações, remuneração registrada e próximas escalas.
- **Voluntário:** participações, avaliações e próximas escalas, sem gráficos de remuneração.

O filtro começa nos últimos seis meses e aceita intervalos de até dois anos. Compras usam a data da compra; participações usam a data de início do evento. Agenda, carteira e ocupação mostram a situação atual e estão identificadas como independentes desse filtro. Nos gráficos mensais, **Ver dados do gráfico** abre os valores em tabela.

O botão **Tema escuro / Tema claro** aparece no login e no cabeçalho das demais páginas. A primeira visita segue o tema do sistema; a escolha fica salva no navegador. Os gráficos usam HTML e SVG locais, sem bibliotecas ou fontes carregadas por CDN.

Esta atualização de dashboards não altera a estrutura do banco. Para uma instalação já migrada, basta reiniciar os servidores e recarregar a página.

---

## Requisitos Funcionais Implementados

- **RF1 (Disponibilidade em tempo real):** bloqueio concorrente (`FOR UPDATE`) e validação de capacidade máxima do evento e cota do lote antes da transação financeira (`backend/servicos/comprasDB.py` + `ck_lote_cota`).
- **RF2 (Virada automática de lote):** consumo ordenado por fase e atualização automática de status para `Esgotado` via trigger `trg_virada_lote` (`banco/schema.sql`).
- **RF3 & RF13 (Faturamento do produtor):** relatório por período, evento e categoria de ingresso (`backend/servicos/produtorDB.py`).
- **RF4 (Carteira digital):** separação visual entre ingressos ativos (eventos futuros) e histórico (`backend/servicos/carteiraDB.py`).
- **RF5 (Busca avançada):** filtros combinados por título, categoria, período e faixa de preço (`backend/servicos/eventosDB.py`).
- **RF6 (Engajamento de clientes):** ranking dos consumidores mais ativos por volume de compras no período (`backend/servicos/relatoriosDB.py`).
- **RF7 (Bonificação de colaboradores):** participações confirmadas em eventos encerrados e nota média de voluntários e colaboradores (`backend/servicos/relatoriosDB.py`).
- **RF8 (Transferência de titularidade):** histórico de transferências para outros clientes antes do evento, com troca do código de validação (`backend/servicos/carteiraDB.py`).
- **RF9 (Cancelamento e reembolso):** estorno por desistência do usuário ou cancelamento do evento pela organização (`backend/servicos/cancelamentoDB.py`).
- **RF10 (Painel de taxas da plataforma):** separação entre taxa de conveniência (10%) e repasse líquido, restrita aos eventos do produtor conectado (`backend/servicos/relatoriosDB.py`).
- **RF11 (Perfis e permissões):** controle de acesso por sessão e visibilidade de menus para Cliente, Produtor, Funcionário, Voluntário e Promotor (`backend/util.py`).
- **RF12 (Ingresso offline):** visualização pronta para impressão/PDF e download de arquivo HTML autocontido com código alfanumérico de validação (`frontend/scripts/shared.js`).


## Atualizar uma instalação existente

Encerre o sistema com `Ctrl+C` no terminal que executa os servidores. Na raiz do projeto, faça uma cópia antes de aplicar as mudanças:

```bash
.venv/bin/python scripts/backup.py
.venv/bin/python banco/migrar.py
bash scripts/iniciar.sh
```

O backup fica em `.backups/`, fora do Git. A migração mantém os registros e pode ser chamada novamente: versões já aplicadas são ignoradas. Não reimporte `script.sql` para atualizar uma instalação existente.

## Conceder perfil de produtor ou equipe

Cadastre a pessoa pelo site e execute um dos comandos como responsável pela instalação:

```bash
.venv/bin/python scripts/definir_perfil.py pessoa@exemplo.com --produtora "Minha produtora"
.venv/bin/python scripts/definir_perfil.py pessoa@exemplo.com --vinculo "Funcionário"
```

Também são aceitos os vínculos `Voluntário` e `Promotor`. Depois, o produtor precisa alocar o colaborador ao evento. Ter um perfil de equipe não dá acesso à portaria de todos os eventos. As contas de demonstração já têm seus perfis configurados.

## Verificação das mudanças

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Os testes precisam das credenciais do `.env` e de permissão para criar schemas temporários no banco. Não usam as tabelas do schema `ingressos` para suas operações de teste.

Com Node.js disponível, os gráficos também podem ser verificados com `node --test tests/test_graficos.cjs`. O Node é necessário apenas para esse teste, não para executar o site.

Consulte [Regras e estrutura atuais](docs/REGRAS_ATUAIS.md) para entender as cotações, transferências, períodos dos relatórios, reembolsos simulados e os campos acrescentados ao modelo lógico. Os PDFs originais ainda precisam incorporar essas mudanças na próxima revisão dos diagramas.
