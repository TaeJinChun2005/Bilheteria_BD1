// scripts/carteira.js

document.addEventListener('DOMContentLoaded', async () => {
    const usuario = await window.App.initPage({ requerAuth: true, perfisPermitidos: ['cliente'] });
    if (!usuario) return;

    const { escapeHtml, formatMoney, formatDate, formatDateTime, badgeClass, showToast } = window.App;

    const secoes = {
        ativos: document.getElementById('tab-ativos'),
        historico: document.getElementById('tab-historico'),
        enviados: document.getElementById('tab-enviados'),
        pedidos: document.getElementById('tab-pedidos'),
    };

    document.querySelectorAll('#carteira-tabs .tab-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('#carteira-tabs .tab-btn').forEach((b) => b.classList.remove('active'));
            btn.classList.add('active');
            Object.entries(secoes).forEach(([k, el]) => el.classList.toggle('hidden', k !== btn.dataset.tab));
        });
    });

    // Modais
    const modalTicket = document.getElementById('modal-ticket');
    const modalTransf = document.getElementById('modal-transferir');
    const modalCanc = document.getElementById('modal-cancelar');
    let ingressoAtual = null;
    let idAlvo = null;

    document.getElementById('t-fechar').addEventListener('click', () => modalTicket.classList.add('hidden'));
    document.getElementById('t-imprimir').addEventListener('click', () => window.print());
    document.getElementById('t-baixar-html').addEventListener('click', () => {
        if (ingressoAtual) window.App.baixarIngressoOffline(ingressoAtual);
    });

    document.getElementById('tr-fechar').addEventListener('click', () => modalTransf.classList.add('hidden'));
    document.getElementById('tr-cancelar').addEventListener('click', () => modalTransf.classList.add('hidden'));
    document.getElementById('ca-fechar').addEventListener('click', () => modalCanc.classList.add('hidden'));
    document.getElementById('ca-voltar').addEventListener('click', () => modalCanc.classList.add('hidden'));

    function cardIngresso(ing, ehAtivo) {
        const situacao = ing.situacao || ing.status;
        const recebidoTag = ing.recebido
            ? `<span class="badge badge-transferido">Recebido de ${escapeHtml(ing.nome_remetente)}</span>`
            : '';
        const validacaoInfo = ing.data_hora_validacao
            ? `<div class="muted" style="font-size:12px;">Validado em ${formatDateTime(ing.data_hora_validacao)}</div>`
            : '';

        const acoes = ehAtivo
            ? `
                <div class="row-actions" style="border-top:1px solid var(--border);padding-top:12px;">
                    <button type="button" class="btn btn-primary btn-sm btn-offline" data-id="${ing.id_ingresso}">Offline / PDF</button>
                    ${!ing.recebido && ing.status === 'Ativo' && ing.antes_do_evento
                        ? `<button type="button" class="btn btn-secondary btn-sm btn-transf" data-id="${ing.id_ingresso}" data-titulo="${escapeHtml(ing.titulo)}">Transferir</button>`
                        : ''}
                    ${ing.antes_do_evento
                        ? `<button type="button" class="btn btn-danger btn-sm btn-canc" data-id="${ing.id_ingresso}" data-titulo="${escapeHtml(ing.titulo)}" data-preco="${ing.preco}">Cancelar</button>`
                        : ''}
                </div>
            `
            : '';

        return `
            <article class="card stack" style="justify-content:space-between;">
                <div class="stack" style="gap:8px;">
                    <div class="row-between">
                        <span class="badge">${escapeHtml(ing.categoria)} · Lote ${ing.id_fase}</span>
                        <span class="${badgeClass(situacao)}">${escapeHtml(situacao)}</span>
                    </div>
                    <h3 style="font-size:16px;font-weight:700;">${escapeHtml(ing.titulo)}</h3>
                    <div class="muted" style="font-size:13px;">
                        <div>${formatDate(ing.data_evento)} · ${escapeHtml(ing.horario_ini)} às ${escapeHtml(ing.horario_fim)}</div>
                        <div style="margin-top:2px;">${escapeHtml(ing.endereco)}</div>
                    </div>
                    <div class="row-between" style="background:var(--bg);padding:8px 10px;border-radius:6px;border:1px solid var(--border);">
                        <span class="muted" style="font-size:12px;">Código</span>
                        <span class="mono" style="font-weight:700;letter-spacing:0.06em;">${escapeHtml(ing.cod_validacao)}</span>
                    </div>
                    ${recebidoTag ? `<div>${recebidoTag}</div>` : ''}
                    ${validacaoInfo}
                </div>
                ${acoes}
            </article>
        `;
    }

    async function abrirTicket(id) {
        try {
            const ing = await window.App.getIngresso(id);
            ingressoAtual = ing;
            document.getElementById('print-ticket-area').innerHTML = `
                <div class="ticket-sheet">
                    <div class="row-between" style="border-bottom:1px solid var(--border);padding-bottom:10px;margin-bottom:12px;">
                        <strong>EVENTOS BD1 · INGRESSO</strong>
                        <span class="badge">${escapeHtml(ing.categoria)} · Lote ${ing.id_fase}</span>
                    </div>
                    <h3 style="font-size:18px;margin-bottom:6px;">${escapeHtml(ing.titulo)}</h3>
                    <div class="muted" style="font-size:13px;">
                        <div><strong>Data:</strong> ${formatDate(ing.data_evento)} · ${escapeHtml(ing.horario_ini)} às ${escapeHtml(ing.horario_fim)}</div>
                        <div><strong>Local:</strong> ${escapeHtml(ing.endereco)}</div>
                        <div><strong>Organização:</strong> ${escapeHtml(ing.nome_produtora)}</div>
                        <div><strong>Titular:</strong> ${escapeHtml(ing.nome_titular)} (CPF ${escapeHtml(ing.cpf_titular)})</div>
                        <div><strong>Valor:</strong> R$ ${formatMoney(ing.preco)} · <strong>Status:</strong> ${escapeHtml(ing.status)}</div>
                    </div>
                    <div class="ticket-code-box">
                        <div>
                            <div class="muted" style="font-size:11px;font-weight:600;">CÓDIGO DE VALIDAÇÃO</div>
                            <div class="mono" style="font-size:20px;font-weight:700;letter-spacing:0.08em;">${escapeHtml(ing.cod_validacao)}</div>
                            <div class="muted" style="font-size:12px;">Ingresso #${ing.id_ingresso}</div>
                        </div>
                        <div>${window.App.gerarCodigoSvg(ing.cod_validacao)}</div>
                    </div>
                </div>
            `;
            modalTicket.classList.remove('hidden');
        } catch (err) {
            showToast(err.message, 'error');
        }
    }

    async function carregarTudo() {
        const [carteira, pedidos] = await Promise.all([
            window.App.getCarteira(),
            window.App.getMeusPedidos(),
        ]);

        document.getElementById('cnt-ativos').textContent = carteira.ativos.length;
        document.getElementById('cnt-historico').textContent = carteira.historico.length;
        document.getElementById('cnt-enviados').textContent = carteira.enviados.length;
        document.getElementById('cnt-pedidos').textContent = pedidos.length;

        secoes.ativos.innerHTML = carteira.ativos.length
            ? carteira.ativos.map((i) => cardIngresso(i, true)).join('')
            : `<div class="empty-state" style="grid-column:1/-1;">Você não possui ingressos ativos para eventos futuros.</div>`;

        secoes.historico.innerHTML = carteira.historico.length
            ? carteira.historico.map((i) => cardIngresso(i, false)).join('')
            : `<div class="empty-state" style="grid-column:1/-1;">Nenhum ingresso no histórico.</div>`;

        secoes.enviados.innerHTML = carteira.enviados.length
            ? `<div class="table-wrap"><table>
                <thead><tr><th>#</th><th>Evento</th><th>Data</th><th>Categoria</th><th>Destinatário</th></tr></thead>
                <tbody>${carteira.enviados.map((e) => `
                    <tr>
                        <td class="tabular">#${e.id_ingresso}</td>
                        <td>${escapeHtml(e.titulo)}</td>
                        <td class="tabular">${formatDate(e.data_evento)}</td>
                        <td>${escapeHtml(e.categoria)}</td>
                        <td>${escapeHtml(e.destinatario)}</td>
                    </tr>
                `).join('')}</tbody>
               </table></div>`
            : `<div class="empty-state">Nenhuma transferência enviada.</div>`;

        secoes.pedidos.innerHTML = pedidos.length
            ? `<div class="table-wrap"><table>
                <thead><tr><th>Pedido</th><th>Data</th><th>Evento</th><th>Qtd</th><th>Subtotal</th><th>Taxa</th><th>Total</th><th>Pagamento</th><th>Status</th></tr></thead>
                <tbody>${pedidos.map((p) => `
                    <tr>
                        <td class="tabular">#${p.id_pedido}</td>
                        <td class="tabular">${formatDateTime(p.data_horario)}</td>
                        <td>${escapeHtml(p.evento || '—')}</td>
                        <td class="tabular">${p.qtd_ingressos}</td>
                        <td class="tabular">R$ ${formatMoney(p.valor_subtotal)}</td>
                        <td class="tabular">R$ ${formatMoney(p.taxa)}</td>
                        <td class="tabular"><strong>R$ ${formatMoney(p.valor_total)}</strong></td>
                        <td>${escapeHtml(p.metodo || '—')}</td>
                        <td><span class="${badgeClass(p.status)}">${escapeHtml(p.status)}</span></td>
                    </tr>
                `).join('')}</tbody>
               </table></div>`
            : `<div class="empty-state">Nenhum pedido registrado.</div>`;

        // Eventos dos botões
        secoes.ativos.querySelectorAll('.btn-offline').forEach((b) =>
            b.addEventListener('click', () => abrirTicket(Number(b.dataset.id)))
        );
        secoes.ativos.querySelectorAll('.btn-transf').forEach((b) =>
            b.addEventListener('click', () => {
                idAlvo = Number(b.dataset.id);
                document.getElementById('tr-desc').textContent = `Transferir ingresso de "${b.dataset.titulo}". Cada ingresso só pode ser transferido uma vez.`;
                document.getElementById('tr-dest').value = '';
                modalTransf.classList.remove('hidden');
            })
        );
        secoes.ativos.querySelectorAll('.btn-canc').forEach((b) =>
            b.addEventListener('click', () => {
                idAlvo = Number(b.dataset.id);
                document.getElementById('ca-aviso').textContent =
                    `Cancelamento de "${b.dataset.titulo}". Por desistência antecipada, será reembolsado R$ ${formatMoney(b.dataset.preco)} (a taxa de conveniência não é reembolsável).`;
                document.getElementById('ca-motivo').value = '';
                modalCanc.classList.remove('hidden');
            })
        );
    }

    document.getElementById('form-transferir').addEventListener('submit', async (e) => {
        e.preventDefault();
        try {
            const res = await window.App.transferirIngresso(idAlvo, document.getElementById('tr-dest').value.trim());
            showToast(res.mensagem);
            modalTransf.classList.add('hidden');
            await carregarTudo();
        } catch (err) {
            showToast(err.message, 'error');
        }
    });

    document.getElementById('form-cancelar').addEventListener('submit', async (e) => {
        e.preventDefault();
        try {
            const res = await window.App.cancelarIngresso(idAlvo, document.getElementById('ca-motivo').value.trim());
            showToast(res.mensagem);
            modalCanc.classList.add('hidden');
            await carregarTudo();
        } catch (err) {
            showToast(err.message, 'error');
        }
    });

    await carregarTudo();
});
