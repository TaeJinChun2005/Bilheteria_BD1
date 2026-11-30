// scripts/eventos.js

document.addEventListener('DOMContentLoaded', async () => {
    const usuario = await window.App.initPage({ requerAuth: false });
    const { escapeHtml, formatMoney, badgeClass, showToast } = window.App;

    const grid = document.getElementById('eventos-grid');
    const countEl = document.getElementById('eventos-count');
    const catSelect = document.getElementById('f-categoria');
    const modal = document.getElementById('modal-evento');
    const modalTitulo = document.getElementById('m-titulo');
    const modalBody = document.getElementById('m-body');

    document.getElementById('m-fechar').addEventListener('click', () => modal.classList.add('hidden'));
    modal.addEventListener('click', (e) => {
        if (e.target === modal) modal.classList.add('hidden');
    });

    try {
        const cats = await window.App.getCategorias();
        cats.forEach((c) => {
            const opt = document.createElement('option');
            opt.value = c;
            opt.textContent = c;
            catSelect.appendChild(opt);
        });
    } catch (_) {
        // segue sem categorias preenchidas
    }

    async function carregarEventos() {
        const filtros = {
            titulo: document.getElementById('f-titulo').value.trim(),
            categoria: catSelect.value,
            data_ini: document.getElementById('f-data-ini').value,
            data_fim: document.getElementById('f-data-fim').value,
            preco_min: document.getElementById('f-preco-min').value,
            preco_max: document.getElementById('f-preco-max').value,
            incluir_encerrados: document.getElementById('f-encerrados').checked ? '1' : '',
            em_andamento: document.getElementById('f-andamento').checked ? '1' : '',
        };
        const lista = await window.App.getEventos(filtros);
        countEl.textContent = `${lista.length} evento(s)`;

        if (!lista.length) {
            grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1;">Nenhum evento encontrado com os filtros aplicados.</div>`;
            return;
        }

        grid.innerHTML = lista.map((ev) => {
            const preco = ev.preco_a_partir !== null ? `A partir de R$ ${formatMoney(ev.preco_a_partir)}` : 'Sem lotes disponíveis';
            const vagas = Math.max(0, ev.vagas);
            return `
                <article class="card stack" style="justify-content:space-between;">
                    <div class="stack" style="gap:8px;">
                        <div class="row-between">
                            <span class="badge">${escapeHtml(ev.categoria)}</span>
                            <span class="${badgeClass(ev.status)}">${escapeHtml(ev.status)}</span>
                        </div>
                        <h3 style="font-size:16px;font-weight:700;">${escapeHtml(ev.titulo)}</h3>
                        <div class="muted" style="font-size:13px;">
                            <div>${escapeHtml(window.App.formatPeriodoEvento(ev))}</div>
                            <div style="margin-top:2px;">${escapeHtml(ev.endereco)}</div>
                            <div style="margin-top:2px;">Org.: ${escapeHtml(ev.nome_produtora)}</div>
                        </div>
                    </div>
                    <div class="row-between" style="border-top:1px solid var(--border);padding-top:12px;">
                        <div>
                            <div style="font-weight:700;" class="tabular">${preco}</div>
                            <div class="muted tabular" style="font-size:12px;">${vagas} / ${ev.capacidade} vagas</div>
                        </div>
                        <button type="button" class="btn btn-primary btn-sm btn-detalhes" data-id="${ev.id_evento}">
                            ${ev.vendas_abertas ? 'Ver lotes' : 'Detalhes'}
                        </button>
                    </div>
                </article>
            `;
        }).join('');

        grid.querySelectorAll('.btn-detalhes').forEach((btn) => {
            btn.addEventListener('click', () => abrirEvento(Number(btn.dataset.id)));
        });
    }

    async function abrirEvento(idEvento) {
        try {
            const ev = await window.App.getEvento(idEvento);
            renderModalEvento(ev);
            modal.classList.remove('hidden');
        } catch (err) {
            showToast(err.message, 'error');
        }
    }

    function renderModalEvento(ev) {
        modalTitulo.textContent = ev.titulo;
        const ehCliente = usuario && usuario.perfis.includes('cliente');
        const vagas = Math.max(0, ev.vagas);
        const podeComprar = ev.vendas_abertas && ev.vigentes.length > 0 && vagas > 0;

        const linhasLotes = ev.lotes.map((l) => `
            <tr>
                <td>${escapeHtml(l.categoria)}</td>
                <td class="tabular">Lote ${l.id_fase}</td>
                <td class="tabular">R$ ${formatMoney(l.preco)}</td>
                <td class="tabular">${l.qtd_vendida} / ${l.qtd_total}</td>
                <td><span class="${badgeClass(l.status)}">${escapeHtml(l.status)}</span></td>
            </tr>
        `).join('');

        let blocoCompra = '';
        if (!podeComprar) {
            blocoCompra = `<div class="alert alert-warning">Vendas indisponíveis para este evento (${escapeHtml(ev.status)}, ${vagas} vagas).</div>`;
        } else if (!usuario) {
            blocoCompra = `
                <div class="alert alert-info row-between">
                    <span>Faça login como cliente para comprar ingressos.</span>
                    <a href="index.html" class="btn btn-primary btn-sm">Entrar</a>
                </div>
            `;
        } else if (!ehCliente) {
            blocoCompra = `<div class="alert alert-warning">Seu usuário atual não possui o perfil de <strong>Cliente</strong> habilitado para compra.</div>`;
        } else {
            const inputsCat = ev.vigentes.map((v) => `
                <div class="row-between" style="padding:10px 12px;border:1px solid var(--border);border-radius:6px;">
                    <div>
                        <div style="font-weight:600;">${escapeHtml(v.categoria)} <span class="muted" style="font-weight:400;">· Lote ${v.id_fase} vigente</span></div>
                        <div class="muted tabular" style="font-size:12.5px;">R$ ${formatMoney(v.preco)} · ${v.restantes} restante(s) neste lote</div>
                    </div>
                    <input type="number" class="qtd-cat" data-cat="${escapeHtml(v.categoria)}" aria-label="Quantidade de ingressos: ${escapeHtml(v.categoria)}"
                           min="0" max="10" value="0" style="width:76px;text-align:center;">
                </div>
            `).join('');

            blocoCompra = `
                <form id="form-comprar" class="stack">
                    <div style="font-weight:600;">Selecionar ingressos</div>
                    <div class="stack" style="gap:8px;">${inputsCat}</div>
                    <div class="form-grid">
                        <div class="field">
                            <label for="c-metodo">Método de pagamento</label>
                            <select id="c-metodo">
                                <option value="PIX">PIX</option>
                                <option value="Cartão de Crédito">Cartão de Crédito</option>
                                <option value="Cartão de Débito">Cartão de Débito</option>
                                <option value="Boleto">Boleto</option>
                            </select>
                        </div>
                        <div class="card" style="padding:10px 12px;background:var(--bg);">
                            <div class="row-between muted" style="font-size:12.5px;">
                                <span>Subtotal (organização)</span>
                                <span id="res-sub" class="tabular">—</span>
                            </div>
                            <div class="row-between muted" style="font-size:12.5px;">
                                <span>Taxa de conveniência (10%)</span>
                                <span id="res-taxa" class="tabular">—</span>
                            </div>
                            <div class="row-between" style="font-weight:700;margin-top:4px;border-top:1px solid var(--border);padding-top:4px;">
                                <span>Total</span>
                                <span id="res-total" class="tabular">—</span>
                            </div>
                        </div>
                    </div>
                    <div id="c-cotacao" class="muted" aria-live="polite">Consulte o total para conferir os lotes e os valores.</div>
                    <p class="muted">Pagamento simulado para o trabalho da disciplina.</p>
                    <button type="submit" class="btn btn-primary btn-block">Consultar total</button>
                </form>
            `;
        }

        modalBody.innerHTML = `
            <div class="row-between">
                <span class="badge">${escapeHtml(ev.categoria)}</span>
                <span class="${badgeClass(ev.status)}">${escapeHtml(ev.status)} · ${vagas}/${ev.capacidade} vagas</span>
            </div>
            <div class="muted" style="font-size:13.5px;">
                <div><strong>Data:</strong> ${escapeHtml(window.App.formatPeriodoEvento(ev))}</div>
                <div><strong>Local:</strong> ${escapeHtml(ev.endereco)}</div>
                <div><strong>Produtora:</strong> ${escapeHtml(ev.nome_produtora)}</div>
            </div>

            <div>
                <div style="font-weight:600;margin-bottom:6px;">Lotes do evento</div>
                <div class="table-wrap">
                    <table>
                        <thead>
                            <tr><th>Categoria</th><th>Fase</th><th>Preço</th><th>Vendidos</th><th>Status</th></tr>
                        </thead>
                        <tbody>${linhasLotes}</tbody>
                    </table>
                </div>
            </div>

            ${blocoCompra}
            <div id="compra-resultado"></div>
        `;

        const formComprar = document.getElementById('form-comprar');
        if (formComprar) {
            const inputs = formComprar.querySelectorAll('.qtd-cat');
            let cotacao = null;
            let chaveCompra = null;
            const confirmar = formComprar.querySelector('button[type="submit"]');
            function limparCotacao() {
                cotacao = null;
                chaveCompra = null;
                confirmar.textContent = 'Consultar total';
                ['res-sub', 'res-taxa', 'res-total'].forEach((id) => document.getElementById(id).textContent = '—');
                document.getElementById('c-cotacao').textContent = 'Consulte o total para conferir os lotes e os valores.';
            }
            inputs.forEach((inp) => inp.addEventListener('input', limparCotacao));
            document.getElementById('c-metodo').addEventListener('change', limparCotacao);

            formComprar.addEventListener('submit', async (e) => {
                e.preventDefault();
                const itens = Array.from(inputs)
                    .map((inp) => ({ categoria: inp.dataset.cat, quantidade: Number(inp.value || 0) }))
                    .filter((i) => i.quantidade > 0);
                const metodo = document.getElementById('c-metodo').value;

                try {
                    if (!cotacao) {
                        cotacao = await window.App.cotarCompra({ id_evento: ev.id_evento, itens });
                        chaveCompra = crypto.randomUUID();
                        document.getElementById('res-sub').textContent = `R$ ${formatMoney(cotacao.valor_subtotal)}`;
                        document.getElementById('res-taxa').textContent = `R$ ${formatMoney(cotacao.taxa)}`;
                        document.getElementById('res-total').textContent = `R$ ${formatMoney(cotacao.valor_total)}`;
                        document.getElementById('c-cotacao').innerHTML = cotacao.lotes.map((l) =>
                            `<div>${l.quantidade} × ${escapeHtml(l.categoria)} · lote ${l.id_fase} · R$ ${formatMoney(l.preco)} cada</div>`
                        ).join('') + '<p>Confira os valores. Cotação válida por 5 minutos; disponibilidade conferida na confirmação.</p>';
                        confirmar.textContent = 'Confirmar compra';
                        return;
                    }
                    const res = await window.App.comprar({ token: cotacao.token, chave_compra: chaveCompra, metodo });
                    showToast('Compra confirmada! Ingressos adicionados à sua carteira.');
                    const cods = res.ingressos
                        .map((i) => `<li><strong>${escapeHtml(i.categoria)} (Lote ${i.id_fase})</strong> — ${i.na_carteira ? `Código: <span class="mono">${escapeHtml(i.cod_validacao)}</span>` : 'Transferido para outro titular'}</li>`)
                        .join('');
                    document.getElementById('compra-resultado').innerHTML = `
                        <div class="alert alert-success">
                            <div><strong>Pedido #${res.id_pedido} confirmado!</strong> Total: R$ ${formatMoney(res.valor_total)}</div>
                            <ul style="margin:6px 0 6px 18px;">${cods}</ul>
                            <a href="carteira.html" class="btn btn-primary btn-sm">Abrir minha carteira</a>
                        </div>
                    `;
                    formComprar.classList.add('hidden');
                    await carregarEventos();
                } catch (err) {
                    showToast(err.message, 'error');
                    if (err.status === 409) limparCotacao();
                }
            });
        }
    }

    document.getElementById('form-filtros').addEventListener('submit', (e) => {
        e.preventDefault();
        carregarEventos();
    });

    document.getElementById('btn-limpar').addEventListener('click', () => {
        document.getElementById('form-filtros').reset();
        carregarEventos();
    });

    await carregarEventos();
});
