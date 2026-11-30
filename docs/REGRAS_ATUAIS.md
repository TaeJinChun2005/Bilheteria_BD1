# Regras e estrutura atuais

Este arquivo complementa os requisitos e diagramas em PDF da pasta `docs`. Os PDFs continuam como referência do enunciado; as alterações de estrutura abaixo estão em `banco/migracoes/001_regras.sql`.

## Acesso

O cadastro público cria um cliente. Perfis de produtor e equipe são concedidos pelo responsável pelo banco, usando `scripts/definir_perfil.py`. Não há cadastro público de administrador.

| Perfil | Acesso |
|---|---|
| Cliente | Próprias compras e ingressos dos quais é titular |
| Produtor | Próprios eventos, equipe, faturamento e clientes desses eventos |
| Equipe | Próprias escalas, avaliações e remuneração; portaria dos eventos em que está escalada |

O painel de taxas mostra as vendas do produtor conectado. Um painel global exigiria um perfil administrativo com permissão explícita; funcionário não recebe esse acesso. As permissões são consultadas no banco a cada requisição autenticada.

## Compra, lotes e valores

1. O cliente seleciona de 1 a 10 ingressos e consulta o total.
2. O servidor distribui a quantidade entre os lotes disponíveis, em ordem de fase, e devolve os valores exatos. Uma seleção pode consumir mais de um lote.
3. A tela mostra subtotal, taxa de 10% e total. O cliente confirma esses valores.
4. O servidor verifica novamente os lotes e a capacidade. Se mudaram, pede uma nova consulta; não cobra outro valor silenciosamente.

A cotação vale por cinco minutos e não reserva ingressos. A confirmação usa uma chave única: repetir a mesma requisição devolve o mesmo pedido. Uma nova compra usa outra chave. O preço e a parcela da taxa ficam registrados em cada ingresso, sem depender do preço futuro do lote. Os cálculos usam `Decimal` e o rateio conserva os centavos da taxa do pedido.

Compras, transferências, validações e cancelamentos bloqueiam primeiro o evento e depois os registros necessários. Isso serializa operações sobre o mesmo evento e evita ultrapassar a capacidade ou alterar um ingresso simultaneamente por dois caminhos. É uma solução simples para a escala deste trabalho; eventos de grande volume exigiriam outra análise de desempenho.

Pagamentos e reembolsos são simulados. Não há integração com cartão, PIX ou banco externo.

## Datas e portaria

Cada evento tem data e hora de início, data e hora de término e fuso horário. No cadastro, se a data final ficar vazia e a hora final for anterior ou igual à inicial, o término será no dia seguinte. Uma data final explícita permite eventos de vários dias.

Vendas são permitidas até o término do evento, inclusive enquanto ele está em andamento. Transferências e desistências são permitidas antes do início. A portaria aceita códigos apenas durante o intervalo do evento e exige uma escala ativa da pessoa conectada. Um ingresso utilizado não pode ser validado novamente. A carteira mantém ingressos válidos até o término, inclusive em eventos que atravessam a meia-noite.

## Transferências e ingresso offline

Cada transferência tem um identificador próprio e data/hora. O titular é o destinatário da última transferência, ou o comprador quando não há transferência. O ingresso pode ser transferido novamente enquanto as demais regras permitirem.

Transferir gera outro código de validação. Assim, uma cópia baixada pelo titular anterior deixa de servir para entrar. O arquivo offline contém o código alfanumérico; o desenho que parecia um QR Code foi removido porque não codificava o ingresso. O arquivo pode ser aberto sem internet, mas a validação na portaria consulta o servidor.

A repetição de uma compra mantém o resumo do pedido, mas só devolve o código de cada ingresso se o comprador ainda for seu titular. Para ingressos transferidos, devolve `cod_validacao: null` e `na_carteira: false`. E-mail e CPF do destinatário são pesquisados separadamente: um e-mail numérico nunca é usado como CPF. O CPF pode ser informado com a máscara `000.000.000-00` ou com 11 dígitos.

## Cancelamentos e relatórios

As regras do projeto são:

- Desistência do titular: devolve o valor pago pelo ingresso e retém a taxa de conveniência.
- Cancelamento do evento pelo produtor: devolve ingresso e taxa dos ingressos ainda válidos, cancela os lotes e as escalas ativas.
- Um cancelamento anterior por desistência não é reprocessado se o evento for cancelado depois.
- Pedido com parte dos ingressos cancelada fica como `Reembolso parcial`; pagamento fica como `Estorno parcial`.

`vw_ingresso_financeiro` centraliza os valores utilizados pelos relatórios:

```text
repasse líquido = valor do ingresso − reembolso do ingresso
 taxa retida    = taxa cobrada − reembolso da taxa
```

Faturamento, taxas e engajamento filtram pela **data da compra**. O valor líquido dessas vendas considera os reembolsos processados, mesmo se ocorreram depois do período selecionado. Portanto, são relatórios da situação atual das vendas daquele período, não um extrato de caixa por data de cada movimentação.

A bonificação usa a **data do evento** e considera apenas participações confirmadas em eventos encerrados. O produtor confirma presença e nota na tela de equipe. Cancelar uma escala preserva o registro, sem contar como participação. Uma nova alocação da mesma pessoa no mesmo evento reativa essa escala; não há histórico de cada edição de escala.

## Dashboards

As rotas `/dashboard/cliente`, `/dashboard/produtor` e `/dashboard/equipe` verificam o perfil e usam o CPF da sessão. Cada consulta reúne os indicadores na mesma fotografia do banco (`REPEATABLE READ`), para os totais e gráficos não divergirem durante uma compra concorrente.

O cliente vê valores dos pedidos que comprou, inclusive os ingressos que enviou depois. Receber uma transferência não aumenta seus gastos. O gasto líquido é a soma do valor original dos ingressos e taxas, descontando reembolsos processados desses pedidos; não é um extrato de movimentações da conta do titular.

O produtor vê apenas vendas dos próprios eventos. Receita líquida exclui taxas da plataforma e reembolsos do valor dos ingressos. O percentual de cancelamentos usa ingressos cancelados sobre todos os ingressos vendidos no período. Ocupação usa ingressos emitidos não cancelados sobre a capacidade do evento, sem depender do mês de compra.

Na equipe, somente a própria pessoa vê suas participações e notas. Remuneração registrada soma os valores das participações confirmadas em eventos encerrados; o sistema não registra a quitação desses pagamentos. Escalas encerradas ainda sem confirmação aparecem separadas. Voluntários não recebem gráficos financeiros.

O intervalo padrão cobre o mês atual e os cinco anteriores, até hoje. O limite de 730 dias mantém os gráficos legíveis. Meses sem movimento aparecem com zero entre meses com dados. Agenda e situação da carteira são atuais e não obedecem ao filtro histórico; isso também está indicado nas telas.

## Alterações no modelo lógico

| Tabela | Alteração |
|---|---|
| `evento` | Endereço separado em campos, data de término, fuso e marcação explícita de cancelamento |
| `trabalha_em` | Supervisor e situação da escala |
| `transferencia` | Chave própria e data/hora; várias transferências por ingresso |
| `ingresso` | Valor pago e parcela da taxa |
| `pedido` | Reembolso parcial e chave de compra para impedir duplicação da requisição |
| `pagamento` | Estorno parcial |
| `reembolso` | Situação do processamento e separação entre ingresso e taxa |
| `schema_migration` | Controle técnico das atualizações aplicadas |

Na migração, o endereço antigo é preservado. Campos que não puderem ser extraídos ficam vazios. Supervisores antigos e horários antigos de transferência permanecem desconhecidos; não são inventados. Para ingressos antigos, o preço é recuperado do lote, pois o modelo anterior não guardava esse valor; não é possível reconstruir alterações manuais antigas de preço. As taxas já registradas no pedido são rateadas entre seus ingressos. O horário de marcação dos eventos já cancelados indica a migração, não a data histórica do cancelamento.

## Manutenção e testes

- `banco/base.sql`: estrutura original, usada como ponto de partida.
- `banco/migracoes/`: atualizações incrementais; para novas alterações, criar outro arquivo numerado.
- `banco/migrar.py`: aplica somente as atualizações pendentes, em transação.
- `banco/gerar_script.py`: gera a instalação completa com dados e a estrutura sem dados. Não atualiza um banco em execução.
- `banco/script.sql` e `banco/schema.sql`: instalações do zero; ambos removem um schema existente.

Os testes em `tests/test_fluxos.py` criam schemas temporários com nomes próprios no mesmo PostgreSQL e removem somente esses schemas ao terminar. Cobrem permissões, cotação, repetição de compra, disputa pela última vaga, transferências, portaria, reembolsos, conciliação, escalas e migração da base antiga. Não substituem a revisão dos diagramas e das regras pelo grupo.
