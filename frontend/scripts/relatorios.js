// scripts/relatorios.js

document.addEventListener('DOMContentLoaded', async () => {
    const usuario = await window.App.initPage({
        requerAuth: true,
        perfisPermitidos: ['produtor', 'funcionario', 'voluntario', 'promotor'],
    });
    if (!usuario) return;

    const { escapeHtml, formatMoney, formatDate, formatDateTime, showToast } = window.App;
    const podeGerencial = usuario.perfis.some((p) => p === 'produtor');

    const tabs = {
        taxas: document.querySelector('#rel-tabs [data-tab="taxas"]'),
        engajamento: document.querySelector('#rel-tabs [data-tab="engajamento"]'),
        bonificacao: document.querySelector('#rel-tabs [data-tab="bonificacao"]'),
    };
    const secs = {
        taxas: document.getElementById('sec-taxas'),
        engajamento: document.getElementById('sec-engajamento'),
        bonificacao: document.getElementById('sec-bonificacao'),
    };
    const wrapVinculo = document.getElementById('wrap-vinculo');

    if (podeGerencial) {
        tabs.taxas.classList.remove('hidden');
        tabs.engajamento.classList.remove('hidden');
    }
    tabs.bonificacao.classList.remove('hidden');
    if (!podeGerencial) {
        tabs.bonificacao.textContent = 'Minhas participações';
        document.querySelector('.page-subtitle').textContent = 'Consulte suas participações, avaliações e remuneração.';
    }

    let abaAtual = podeGerencial ? 'taxas' : 'bonificacao';

    function selecionarAba(nome) {
        abaAtual = nome;
        Object.entries(tabs).forEach(([k, btn]) => btn.classList.toggle('active', k === nome));
        Object.entries(secs).forEach(([k, sec]) => sec.classList.toggle('hidden', k !== nome));
        wrapVinculo.classList.toggle('hidden', nome !== 'bonificacao' || !podeGerencial);
        document.getElementById('rel-criterio').textContent = nome === 'bonificacao'
            ? 'Período pela data do evento. Apenas participações confirmadas em eventos encerrados.'
            : 'Período pela data da compra. Valores atualizados pelos reembolsos dessas vendas.';
        carregarAbaAtual();
    }

    Object.entries(tabs).forEach(([k, btn]) => btn.addEventListener('click', () => selecionarAba(k)));

    async function carregarAbaAtual() {
        const ini = document.getElementById('r-ini').value;
        const fim = document.getElementById('r-fim').value;

        try {
            if (abaAtual === 'taxas') {
                const data = await window.App.getTaxas(ini, fim);
                const r = data.resumo;
                secs.taxas.innerHTML = `
                    <div class="kpi-grid">
                        <div class="kpi-card">
                            <div class="kpi-label">Taxas retidas nas minhas vendas</div>
                            <div class="kpi-value">R$ ${formatMoney(r.receita_plataforma)}</div>
                            <div class="kpi-sub">${r.pedidos_concluidos} pedido(s) concluído(s), ${r.pedidos_parciais} com reembolso parcial</div>
                        </div>
                        <div class="kpi-card">
                            <div class="kpi-label">Repasse líquido dos meus eventos</div>
                            <div class="kpi-value">R$ ${formatMoney(r.repasse_organizacoes)}</div>
                        </div>
                        <div class="kpi-card">
                            <div class="kpi-label">Volume Bruto Transacionado</div>
                            <div class="kpi-value">R$ ${formatMoney(r.volume_bruto)}</div>
                        </div>
                        <div class="kpi-card">
                            <div class="kpi-label">Reembolsos Processados</div>
                            <div class="kpi-value">R$ ${formatMoney(r.total_reembolsado)}</div>
                            <div class="kpi-sub">${r.qtd_reembolsos} estorno(s)</div>
                        </div>
                    </div>

                    <div class="form-grid">
                        <div class="stack" style="gap:8px;">
                            <h3 style="font-size:15px;">Por Método de Pagamento</h3>
                            <div class="table-wrap">
                                <table>
                                    <thead><tr><th>Método</th><th>Pedidos</th><th>Bruto</th><th>Taxas</th></tr></thead>
                                    <tbody>
                                        ${data.por_metodo.length ? data.por_metodo.map((m) => `
                                            <tr>
                                                <td>${escapeHtml(m.metodo)}</td>
                                                <td class="tabular">${m.qtd_pedidos}</td>
                                                <td class="tabular">R$ ${formatMoney(m.volume_bruto)}</td>
                                                <td class="tabular"><strong>R$ ${formatMoney(m.receita_taxas)}</strong></td>
                                            </tr>
                                        `).join('') : `<tr><td colspan="4" class="muted">Sem movimentação no período.</td></tr>`}
                                    </tbody>
                                </table>
                            </div>
                        </div>

                        <div class="stack" style="gap:8px;">
                            <h3 style="font-size:15px;">Repasse por Produtora</h3>
                            <div class="table-wrap" style="max-height:360px;overflow-y:auto;">
                                <table>
                                    <thead><tr><th>Produtora</th><th>Ingressos</th><th>Repasse</th><th>Taxa retida</th></tr></thead>
                                    <tbody>
                                        ${data.por_produtor.length ? data.por_produtor.map((p) => `
                                            <tr>
                                                <td>${escapeHtml(p.nome_produtora)}</td>
                                                <td class="tabular">${p.ingressos_validos}</td>
                                                <td class="tabular">R$ ${formatMoney(p.repasse_liquido)}</td>
                                                <td class="tabular"><strong>R$ ${formatMoney(p.taxa_retida)}</strong></td>
                                            </tr>
                                        `).join('') : `<tr><td colspan="4" class="muted">Sem vendas no período.</td></tr>`}
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    </div>
                `;
            } else if (abaAtual === 'engajamento') {
                const lista = await window.App.getEngajamento(ini, fim);
                secs.engajamento.innerHTML = lista.length ? `
                    <div class="table-wrap">
                        <table>
                            <thead>
                                <tr><th>#</th><th>Cliente</th><th>Pedidos</th><th>Ingressos</th><th>Valor líquido sem taxas</th><th>Última Compra</th></tr>
                            </thead>
                            <tbody>
                                ${lista.map((c, idx) => `
                                    <tr>
                                        <td class="tabular"><strong>${idx + 1}º</strong></td>
                                        <td>
                                            <div style="font-weight:600;">${escapeHtml(c.nome)}</div>
                                            <div class="muted" style="font-size:12px;">${escapeHtml(c.email)}</div>
                                        </td>
                                        <td class="tabular">${c.total_pedidos}</td>
                                        <td class="tabular"><strong>${c.total_ingressos}</strong></td>
                                        <td class="tabular">R$ ${formatMoney(c.valor_ingressos)}</td>
                                        <td class="tabular">${formatDateTime(c.ultima_compra)}</td>
                                    </tr>
                                `).join('')}
                            </tbody>
                        </table>
                    </div>
                ` : `<div class="empty-state">Nenhuma compra efetivada no período selecionado.</div>`;
            } else {
                const vinculo = document.getElementById('r-vinculo').value;
                const lista = await window.App.getBonificacao(ini, fim, vinculo);
                secs.bonificacao.innerHTML = lista.length ? `
                    <div class="table-wrap">
                        <table>
                            <thead>
                                <tr><th>#</th><th>Colaborador</th><th>Vínculo</th><th>Participações</th><th>Nota Média</th><th>Remuneração Total</th><th>Último Evento</th></tr>
                            </thead>
                            <tbody>
                                ${lista.map((f, idx) => `
                                    <tr>
                                        <td class="tabular"><strong>${idx + 1}º</strong></td>
                                        <td>
                                            <div style="font-weight:600;">${escapeHtml(f.nome)}</div>
                                            <div class="muted" style="font-size:12px;">${escapeHtml(f.email)}</div>
                                        </td>
                                        <td><span class="badge">${escapeHtml(f.tipo_vinculo)}</span></td>
                                        <td class="tabular"><strong>${f.eventos_trabalhados}</strong></td>
                                        <td class="tabular">${f.nota_media !== null ? `${f.nota_media} / 10 (${f.eventos_avaliados})` : '—'}</td>
                                        <td class="tabular">${f.tipo_vinculo === 'Voluntário' ? 'Voluntário' : 'R$ ' + formatMoney(f.total_remuneracao)}</td>
                                        <td class="tabular">${formatDate(f.ultimo_evento)}</td>
                                    </tr>
                                `).join('')}
                            </tbody>
                        </table>
                    </div>
                ` : `<div class="empty-state">Nenhuma atuação registrada no período selecionado.</div>`;
            }
        } catch (err) {
            showToast(err.message, 'error');
        }
    }

    document.getElementById('form-rel-filtro').addEventListener('submit', (e) => {
        e.preventDefault();
        carregarAbaAtual();
    });
    document.getElementById('r-vinculo').addEventListener('change', carregarAbaAtual);
    document.getElementById('btn-rel-limpar').addEventListener('click', () => {
        document.getElementById('form-rel-filtro').reset();
        carregarAbaAtual();
    });

    selecionarAba(abaAtual);
});
