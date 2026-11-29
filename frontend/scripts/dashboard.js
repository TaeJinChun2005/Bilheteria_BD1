document.addEventListener('DOMContentLoaded', async () => {
    const { initPage, apiRequest, escapeHtml: esc, formatDate, formatMoney } = window.App;
    const usuario = await initPage({ perfisPermitidos: ['cliente', 'produtor', 'funcionario', 'voluntario', 'promotor'] });
    if (!usuario) return;
    const grafico = window.Graficos;
    const conteudo = document.getElementById('dashboard-conteudo');
    const status = document.getElementById('dashboard-status');
    const formulario = document.getElementById('dashboard-filtro');
    const inicio = document.getElementById('dashboard-inicio');
    const fim = document.getElementById('dashboard-fim');
    const perfis = [];
    if (usuario.perfis.includes('produtor')) perfis.push('produtor');
    if (usuario.perfis.some((p) => ['funcionario', 'voluntario', 'promotor'].includes(p))) perfis.push('equipe');
    if (usuario.perfis.includes('cliente')) perfis.push('cliente');
    let perfil = perfis[0];
    let consulta = 0;

    const telas = {
        cliente: { titulo: 'Seus eventos, em números', descricao: 'Acompanhe suas compras e encontre seu próximo evento.', atalho: 'Minha carteira →', pagina: 'carteira.html', nome: 'Cliente' },
        produtor: { titulo: 'Como estão seus eventos?', descricao: 'Acompanhe vendas, reembolsos e vagas disponíveis.', atalho: 'Gerenciar eventos →', pagina: 'produtor.html', nome: 'Produtor' },
        equipe: { titulo: 'Sua participação nos eventos', descricao: 'Confira seu histórico e prepare-se para as próximas escalas.', atalho: 'Minhas escalas →', pagina: 'portaria.html', nome: 'Equipe' },
    };

    function semestre() {
        const hoje = new Date();
        const dataLocal = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
        inicio.value = dataLocal(new Date(hoje.getFullYear(), hoje.getMonth() - 5, 1));
        fim.value = dataLocal(hoje);
    }

    function kpi(titulo, valor, detalhe) {
        return `<article class="kpi-card"><p class="kpi-label">${esc(titulo)}</p><p class="kpi-value">${esc(valor)}</p><p class="kpi-sub">${esc(detalhe)}</p></article>`;
    }

    function card(titulo, descricao, html, classe = '') {
        return `<section class="card chart-card ${classe}"><h2>${esc(titulo)}</h2><p class="chart-description">${esc(descricao)}</p>${html}</section>`;
    }

    function agenda(dados, equipe = false) {
        if (!dados.length) return '<p class="chart-empty">Nenhum evento na sua agenda por enquanto.</p>';
        return `<ul class="agenda-list">${dados.map((d) => `<li>
            <div class="agenda-date" aria-hidden="true"><strong>${esc(d.data_evento.slice(8, 10))}</strong><span>${esc(new Date(`${d.data_evento}T12:00:00`).toLocaleDateString('pt-BR', { month: 'short' }))}</span></div>
            <div><h3>${esc(d.titulo)}</h3><p class="muted">${esc(formatDate(d.data_evento))} às ${esc(d.horario_ini)} · ${esc(d.fuso_horario)}</p>
                <p>${equipe ? `${esc(d.cargo)} · Turno: ${esc(d.turno)}<br><span class="muted">Supervisor: ${esc(d.supervisor || 'Não informado')}</span>` : `${d.ingressos} ingresso(s) na carteira`}</p>
                ${d.em_andamento ? '<span class="badge badge-ativo">Em andamento</span>' : ''}
            </div></li>`).join('')}</ul>`;
    }

    function cliente(dados) {
        const r = dados.resumo;
        const disponiveis = dados.carteira.find((c) => c.situacao === 'Disponíveis')?.quantidade || 0;
        const mensal = grafico.meses(dados.mensal, dados.periodo.inicio, dados.periodo.fim);
        return `<div class="kpi-grid">
            ${kpi('Gasto líquido', grafico.dinheiro(r.gasto_liquido), 'Compras com taxas, menos reembolsos')}
            ${kpi('Pedidos no período', r.pedidos, `${r.ingressos} ingresso(s) comprados`)}
            ${kpi('Reembolsos processados', grafico.dinheiro(r.reembolsos), 'Referentes às compras do período')}
            ${kpi('Ingressos disponíveis', disponiveis, 'Sua carteira agora, incluindo recebidos')}
        </div><div class="dashboard-grid">
            ${card('Quanto você gastou', 'Por mês da compra · valores em R$', grafico.colunas(mensal, [{ campo: 'gasto_liquido', nome: 'Gasto líquido' }, { campo: 'reembolsos', nome: 'Reembolsado' }], { formato: grafico.dinheiro, titulo: 'Gastos e reembolsos por mês de compra' }))}
            ${card('Gastos por categoria de ingresso', 'Valores líquidos com taxas. Transferências recebidas não são compras suas.', grafico.barras(dados.categorias.map((c) => ({ rotulo: c.categoria, valor: c.gasto_liquido })), { formato: grafico.dinheiro }))}
            ${card('Sua carteira agora', 'Todos os seus ingressos atuais, independentemente do período. Ingressos enviados ficam fora desta contagem.', grafico.barras(dados.carteira.map((c) => ({ rotulo: c.situacao, valor: c.quantidade })), { cor: 2 }))}
            ${card('Próximos eventos', 'Até 6 eventos futuros ou em andamento. Não depende do filtro de compras.', agenda(dados.agenda))}
        </div>`;
    }

    function produtor(dados) {
        const r = dados.resumo;
        const mensal = grafico.meses(dados.mensal, dados.periodo.inicio, dados.periodo.fim);
        const taxaCancelamento = r.ingressos ? (r.cancelados / r.ingressos * 100).toLocaleString('pt-BR', { maximumFractionDigits: 1 }) : '0';
        return `<div class="kpi-grid">
            ${kpi('Receita líquida do produtor', grafico.dinheiro(r.receita_liquida), 'Sem taxas e após reembolsos de ingressos')}
            ${kpi('Ingressos não cancelados', r.ingressos - r.cancelados, `${r.pedidos} pedido(s) no período`)}
            ${kpi('Reembolsos processados', grafico.dinheiro(r.reembolsos), `${r.cancelados} cancelado(s) · ${taxaCancelamento}% dos ingressos`)}
            ${kpi('Taxas da plataforma', grafico.dinheiro(r.taxas), 'Taxas retidas, fora da sua receita')}
        </div><div class="dashboard-grid">
            ${card('Evolução das vendas', 'Por mês da compra · valores em R$', grafico.colunas(mensal, [{ campo: 'receita_liquida', nome: 'Receita líquida' }, { campo: 'reembolsos', nome: 'Reembolsado' }], { formato: grafico.dinheiro, titulo: 'Receita e reembolsos por mês de compra' }))}
            ${card('Categorias mais vendidas', 'Ingressos vendidos no período que não foram cancelados.', grafico.barras(dados.categorias.map((c) => ({ rotulo: c.categoria, valor: c.ingressos })), { cor: 2 }))}
            ${card('Eventos com maior receita', 'Até 8 eventos · receita líquida das vendas do período.', grafico.barras(dados.eventos.map((e) => ({ rotulo: e.titulo, valor: e.receita_liquida })), { formato: grafico.dinheiro }))}
            ${card('Ocupação dos próximos eventos', 'Até 8 eventos ativos, por ordem de início. Situação atual, sem filtro de compras.', grafico.barras(dados.ocupacao.map((e) => ({ rotulo: e.titulo, valor: e.percentual, detalhe: `${e.ingressos_emitidos} de ${e.capacidade} vagas · ${formatDate(e.data_evento)}` })), { formato: (n) => `${Number(n).toLocaleString('pt-BR')}%`, maximo: 100, cor: 2 }))}
        </div>`;
    }

    function equipe(dados) {
        const r = dados.resumo;
        const voluntario = dados.vinculo === 'Voluntário';
        const mensal = grafico.meses(dados.mensal, dados.periodo.inicio, dados.periodo.fim);
        const nota = r.nota_media === null ? 'Sem nota' : `${Number(r.nota_media).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} / 10`;
        const pagamentos = voluntario ? '' : card('Remuneração por mês', 'Valores registrados nas participações confirmadas. Não representa comprovante de pagamento.', grafico.colunas(mensal, [{ campo: 'remuneracao', nome: 'Remuneração registrada' }], { formato: grafico.dinheiro, titulo: 'Remuneração por mês do evento' }));
        return `<div class="kpi-grid">
            ${kpi('Participações confirmadas', r.participacoes, 'Somente eventos encerrados no período')}
            ${kpi('Nota média', nota, `${r.avaliacoes} participação(ões) avaliadas`)}
            ${voluntario ? kpi('Seu vínculo', 'Voluntário', 'Participação sem remuneração') : kpi('Remuneração registrada', `R$ ${formatMoney(r.remuneracao)}`, 'Participações confirmadas no período')}
            ${kpi('Aguardando confirmação', r.aguardando_confirmacao, 'Escalas de eventos já encerrados')}
        </div><div class="dashboard-grid">
            ${card('Participações ao longo do tempo', 'Por mês de início do evento. Escalas canceladas não contam.', grafico.colunas(mensal, [{ campo: 'participacoes', nome: 'Participações confirmadas' }], { titulo: 'Participações confirmadas por mês' }))}
            ${card('Suas últimas avaliações', 'Até 8 avaliações no período · escala de 0 a 10.', grafico.barras(dados.avaliacoes.map((a) => ({ rotulo: a.titulo, valor: a.nota, detalhe: formatDate(a.data_evento) })), { formato: (n) => `${Number(n).toLocaleString('pt-BR')} / 10`, maximo: 10, cor: 2 }))}
            ${pagamentos}
            ${card('Próximas escalas', 'Até 6 eventos futuros ou em andamento. Não depende do período do histórico.', agenda(dados.agenda, true), voluntario ? 'chart-wide' : '')}
        </div>`;
    }

    async function carregar() {
        if (!formulario.reportValidity()) return;
        const numeroConsulta = ++consulta;
        const tela = telas[perfil];
        document.getElementById('dashboard-titulo').textContent = tela.titulo;
        document.getElementById('dashboard-descricao').textContent = tela.descricao;
        const atalho = document.getElementById('dashboard-atalho');
        atalho.href = tela.pagina;
        atalho.textContent = tela.atalho;
        atalho.classList.remove('hidden');
        document.querySelectorAll('[data-painel]').forEach((b) => {
            b.classList.toggle('active', b.dataset.painel === perfil);
            b.setAttribute('aria-pressed', String(b.dataset.painel === perfil));
        });
        conteudo.innerHTML = '';
        conteudo.setAttribute('aria-busy', 'true');
        status.textContent = 'Carregando seu painel…';
        try {
            const parametros = new URLSearchParams({ data_ini: inicio.value, data_fim: fim.value });
            const dados = await apiRequest(`/dashboard/${perfil}?${parametros}`);
            // Uma resposta antiga não deve sobrescrever outro perfil ou período.
            if (numeroConsulta !== consulta) return;
            conteudo.innerHTML = { cliente, produtor, equipe }[dados.perfil](dados);
            const periodo = `${formatDate(dados.periodo.inicio)} a ${formatDate(dados.periodo.fim)}`;
            status.textContent = perfil === 'equipe'
                ? `Histórico por data de início do evento: ${periodo}.`
                : `Compras de ${periodo}. Os reembolsos mostram a situação atual dessas compras, mesmo quando processados depois. Pagamentos simulados.`;
        } catch (erro) {
            if (numeroConsulta !== consulta) return;
            status.textContent = 'Não foi possível carregar o painel.';
            conteudo.innerHTML = `<div class="alert alert-danger" role="alert">${esc(erro.message)} Use “Aplicar período” para tentar novamente.</div>`;
        } finally {
            if (numeroConsulta === consulta) conteudo.setAttribute('aria-busy', 'false');
        }
    }

    const seletor = document.getElementById('dashboard-perfis');
    if (perfis.length > 1) {
        seletor.classList.remove('hidden');
        seletor.innerHTML = perfis.map((p) => `<button type="button" class="tab-btn" data-painel="${p}">${telas[p].nome}</button>`).join('');
        seletor.addEventListener('click', (evento) => {
            const botao = evento.target.closest('[data-painel]');
            if (!botao || !formulario.reportValidity()) return;
            perfil = botao.dataset.painel;
            carregar();
        });
    }
    formulario.addEventListener('submit', (evento) => { evento.preventDefault(); carregar(); });
    document.getElementById('dashboard-semestre').addEventListener('click', () => { semestre(); carregar(); });
    semestre();
    await carregar();
});
