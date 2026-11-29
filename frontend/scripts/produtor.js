// scripts/produtor.js

document.addEventListener('DOMContentLoaded', async () => {
    const usuario = await window.App.initPage({ requerAuth: true, perfisPermitidos: ['produtor'] });
    if (!usuario) return;

    const { escapeHtml, formatMoney, formatDate, badgeClass, showToast } = window.App;

    if (usuario.nome_produtora) {
        document.getElementById('prod-sub').textContent =
            `${usuario.nome_produtora} · Gerencie seus eventos, lotes, equipe e faturamento.`;
    }

    const secEventos = document.getElementById('sec-eventos');
    const secFat = document.getElementById('sec-faturamento');

    document.querySelectorAll('#prod-tabs .tab-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('#prod-tabs .tab-btn').forEach((b) => b.classList.remove('active'));
            btn.classList.add('active');
            const ehEv = btn.dataset.tab === 'eventos';
            secEventos.classList.toggle('hidden', !ehEv);
            secFat.classList.toggle('hidden', ehEv);
            if (!ehEv) carregarFaturamento();
        });
    });

    // --- Modais ---
    const modalNovo = document.getElementById('modal-novo-evento');
    const modalLotes = document.getElementById('modal-lotes');
    const modalEquipe = document.getElementById('modal-equipe');
    const modalCanc = document.getElementById('modal-canc-evento');
    let eventoAlvoId = null;

    document.getElementById('ne-fechar').addEventListener('click', () => modalNovo.classList.add('hidden'));
    document.getElementById('ne-cancelar').addEventListener('click', () => modalNovo.classList.add('hidden'));
    document.getElementById('ml-fechar').addEventListener('click', () => modalLotes.classList.add('hidden'));
    document.getElementById('me-fechar').addEventListener('click', () => modalEquipe.classList.add('hidden'));
    document.getElementById('ce-fechar').addEventListener('click', () => modalCanc.classList.add('hidden'));
    document.getElementById('ce-voltar').addEventListener('click', () => modalCanc.classList.add('hidden'));

    function adicionarLinhaLote(cat = 'Pista', fase = 1, preco = '60.00', qtd = 100) {
        const wrap = document.getElementById('ne-lotes');
        const row = document.createElement('div');
        row.className = 'row-actions lote-row';
        row.innerHTML = `
            <input type="text" class="l-cat" placeholder="Categoria" value="${escapeHtml(cat)}" style="flex:2;" required>
            <input type="number" class="l-fase" placeholder="Fase" min="1" value="${fase}" style="width:70px;" required>
            <input type="number" class="l-preco" placeholder="Preço R$" min="0" step="0.01" value="${preco}" style="width:110px;" required>
            <input type="number" class="l-qtd" placeholder="Qtd" min="1" value="${qtd}" style="width:90px;" required>
            <button type="button" class="btn btn-ghost btn-sm btn-rem-lote">✕</button>
        `;
        row.querySelector('.btn-rem-lote').addEventListener('click', () => {
            if (wrap.querySelectorAll('.lote-row').length > 1) row.remove();
        });
        wrap.appendChild(row);
    }

    document.getElementById('btn-add-linha-lote').addEventListener('click', () => adicionarLinhaLote('VIP', 1, '120.00', 50));

    document.getElementById('btn-novo-evento').addEventListener('click', () => {
        document.getElementById('form-novo-evento').reset();
        document.getElementById('ne-lotes').innerHTML = '';
        adicionarLinhaLote('Pista', 1, '60.00', 100);
        adicionarLinhaLote('VIP', 1, '120.00', 50);
        modalNovo.classList.remove('hidden');
    });

    document.getElementById('form-novo-evento').addEventListener('submit', async (e) => {
        e.preventDefault();
        const lotes = Array.from(document.querySelectorAll('#ne-lotes .lote-row')).map((r) => ({
            categoria: r.querySelector('.l-cat').value.trim(),
            id_fase: Number(r.querySelector('.l-fase').value),
            preco: r.querySelector('.l-preco').value,
            qtd_total: Number(r.querySelector('.l-qtd').value),
        }));

        const dados = {
            titulo: document.getElementById('ne-titulo').value.trim(),
            categoria: document.getElementById('ne-categoria').value,
            capacidade: Number(document.getElementById('ne-cap').value),
            data_evento: document.getElementById('ne-data').value,
            data_fim: document.getElementById('ne-data-fim').value,
            fuso_horario: document.getElementById('ne-fuso').value,
            horario_ini: document.getElementById('ne-ini').value,
            horario_fim: document.getElementById('ne-fim').value,
            estabelecimento: document.getElementById('ne-est').value.trim(),
            cep: document.getElementById('ne-cep').value.trim(),
            rua: document.getElementById('ne-rua').value.trim(),
            numero: document.getElementById('ne-num').value.trim(),
            bairro: document.getElementById('ne-bairro').value.trim(),
            cidade: document.getElementById('ne-cidade').value.trim(),
            estado: document.getElementById('ne-uf').value.trim(),
            lotes,
        };

        try {
            const res = await window.App.criarEvento(dados);
            showToast(res.mensagem);
            modalNovo.classList.add('hidden');
            await carregarEventos();
        } catch (err) {
            showToast(err.message, 'error');
        }
    });

    async function carregarEventos() {
        const lista = await window.App.getMeusEventos();

        const selFat = document.getElementById('fat-evento');
        const selAtual = selFat.value;
        selFat.innerHTML = `<option value="">Todos os meus eventos</option>` +
            lista.map((e) => `<option value="${e.id_evento}">${escapeHtml(e.titulo)} (${formatDate(e.data_evento)})</option>`).join('');
        selFat.value = selAtual;

        if (!lista.length) {
            secEventos.innerHTML = `<div class="empty-state">Você ainda não cadastrou eventos.</div>`;
            return;
        }

        secEventos.innerHTML = `
            <div class="table-wrap">
                <table>
                    <thead>
                        <tr>
                            <th>Evento</th>
                            <th>Data</th>
                            <th>Ocupação</th>
                            <th>Receita Líquida</th>
                            <th>Status</th>
                            <th class="text-right">Ações</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${lista.map((ev) => `
                            <tr>
                                <td>
                                    <div style="font-weight:600;">${escapeHtml(ev.titulo)}</div>
                                    <div class="muted" style="font-size:12px;">${escapeHtml(ev.categoria)} · ${escapeHtml(ev.endereco)}</div>
                                </td>
                                <td class="tabular">
                                    <div>${formatDate(ev.data_evento)}</div>
                                    <div class="muted" style="font-size:12px;">${escapeHtml(ev.horario_ini)} - ${escapeHtml(ev.horario_fim)}</div>
                                </td>
                                <td class="tabular">${ev.ingressos_emitidos} / ${ev.capacidade}</td>
                                <td class="tabular"><strong>R$ ${formatMoney(ev.receita_liquida)}</strong></td>
                                <td><span class="${badgeClass(ev.status)}">${escapeHtml(ev.status)}</span></td>
                                <td class="text-right">
                                    <div class="row-actions" style="justify-content:flex-end;">
                                        <button type="button" class="btn btn-secondary btn-sm btn-lotes" data-id="${ev.id_evento}">Lotes</button>
                                        <button type="button" class="btn btn-secondary btn-sm btn-equipe" data-id="${ev.id_evento}" data-titulo="${escapeHtml(ev.titulo)}">Equipe</button>
                                        ${ev.vendas_abertas
                                            ? `<button type="button" class="btn btn-danger btn-sm btn-canc-ev" data-id="${ev.id_evento}" data-titulo="${escapeHtml(ev.titulo)}">Cancelar</button>`
                                            : ''}
                                    </div>
                                </td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        `;

        secEventos.querySelectorAll('.btn-lotes').forEach((b) =>
            b.addEventListener('click', () => abrirModalLotes(Number(b.dataset.id)))
        );
        secEventos.querySelectorAll('.btn-equipe').forEach((b) =>
            b.addEventListener('click', () => abrirModalEquipe(Number(b.dataset.id), b.dataset.titulo))
        );
        secEventos.querySelectorAll('.btn-canc-ev').forEach((b) =>
            b.addEventListener('click', () => {
                eventoAlvoId = Number(b.dataset.id);
                document.getElementById('ce-aviso').textContent =
                    `Atenção: cancelar "${b.dataset.titulo}" cancelará todos os lotes e reembolsará integralmente (ingresso + taxa) todos os ingressos ativos.`;
                document.getElementById('ce-motivo').value = '';
                modalCanc.classList.remove('hidden');
            })
        );
    }

    async function abrirModalLotes(idEvento) {
        try {
            const ev = await window.App.getEvento(idEvento);
            document.getElementById('ml-titulo').textContent = `Lotes — ${ev.titulo}`;
            const linhas = ev.lotes.map((l) => `
                <tr>
                    <td>${escapeHtml(l.categoria)}</td>
                    <td class="tabular">Lote ${l.id_fase}</td>
                    <td class="tabular">R$ ${formatMoney(l.preco)}</td>
                    <td class="tabular">${l.qtd_vendida} / ${l.qtd_total}</td>
                    <td><span class="${badgeClass(l.status)}">${escapeHtml(l.status)}</span></td>
                </tr>
            `).join('');

            const formHtml = ev.antes_do_evento ? `
                <form id="form-add-lote" class="card stack" style="background:var(--bg);">
                    <div style="font-weight:600;">Adicionar novo lote</div>
                    <div class="form-grid">
                        <div class="field">
                            <label for="al-cat">Categoria</label>
                            <input type="text" id="al-cat" placeholder="Ex: Pista, VIP" required>
                        </div>
                        <div class="field">
                            <label for="al-fase">Fase</label>
                            <input type="number" id="al-fase" min="1" value="1" required>
                        </div>
                        <div class="field">
                            <label for="al-preco">Preço (R$)</label>
                            <input type="number" id="al-preco" min="0" step="0.01" required>
                        </div>
                        <div class="field">
                            <label for="al-qtd">Quantidade</label>
                            <input type="number" id="al-qtd" min="1" required>
                        </div>
                    </div>
                    <button type="submit" class="btn btn-primary btn-sm">Adicionar lote</button>
                </form>
            ` : '';

            document.getElementById('ml-body').innerHTML = `
                <div class="table-wrap">
                    <table>
                        <thead><tr><th>Categoria</th><th>Fase</th><th>Preço</th><th>Vendidos</th><th>Status</th></tr></thead>
                        <tbody>${linhas}</tbody>
                    </table>
                </div>
                ${formHtml}
            `;

            const form = document.getElementById('form-add-lote');
            if (form) {
                form.addEventListener('submit', async (e) => {
                    e.preventDefault();
                    try {
                        const res = await window.App.adicionarLote(idEvento, {
                            categoria: document.getElementById('al-cat').value.trim(),
                            id_fase: Number(document.getElementById('al-fase').value),
                            preco: document.getElementById('al-preco').value,
                            qtd_total: Number(document.getElementById('al-qtd').value),
                        });
                        showToast(res.mensagem);
                        await abrirModalLotes(idEvento);
                    } catch (err) {
                        showToast(err.message, 'error');
                    }
                });
            }
            modalLotes.classList.remove('hidden');
        } catch (err) {
            showToast(err.message, 'error');
        }
    }

    async function abrirModalEquipe(idEvento, titulo) {
        try {
            const data = await window.App.getEquipeEvento(idEvento);
            const podeEditar = data.status_evento === 'Ativo';
            const podeAvaliar = data.status_evento === 'Encerrado';
            document.getElementById('me-titulo').textContent = `Equipe — ${titulo}`;

            const linhas = data.alocados.length
                ? data.alocados.map((m) => `
                    <tr>
                        <td>
                            <div style="font-weight:600;">${escapeHtml(m.nome)}</div>
                            <div class="muted" style="font-size:12px;">${escapeHtml(m.tipo_vinculo)} · ${escapeHtml(m.cargo)} (${escapeHtml(m.turno)})</div>
                        </td>
                        <td>${escapeHtml(m.supervisor || 'Não registrado')}<br><span class="${badgeClass(m.situacao)}">${escapeHtml(m.situacao)}</span></td>
                        <td class="tabular">${m.salario !== null ? 'R$ ' + formatMoney(m.salario) : (m.tipo_vinculo === 'Voluntário' ? 'Voluntário' : 'Não informada')}</td>
                        <td>
                            <div class="row-actions" style="flex-wrap:nowrap;">
                                ${podeAvaliar && m.situacao !== 'Cancelado' ? `<input type="number" class="inp-nota" data-cpf="${m.cpf_funcionario}" min="0" max="10" step="0.5"
                                       value="${m.nota !== null ? m.nota : ''}" placeholder="0-10" style="width:70px;padding:5px 7px;">
                                <button type="button" class="btn btn-secondary btn-sm btn-nota" data-cpf="${m.cpf_funcionario}">Confirmar presença e nota</button>` : escapeHtml(m.nota ?? '—')}
                            </div>
                        </td>
                        <td class="text-right">
                            ${podeEditar && m.situacao === 'Escalado' ? `<button type="button" class="btn btn-danger btn-sm btn-rem-eq" data-cpf="${m.cpf_funcionario}">Cancelar escala</button>` : '—'}
                        </td>
                    </tr>
                `).join('')
                : `<tr><td colspan="5" class="muted" style="text-align:center;">Nenhum colaborador alocado.</td></tr>`;

            const optsDisp = data.disponiveis
                .map((d) => `<option value="${d.cpf}" data-vinculo="${escapeHtml(d.tipo_vinculo)}">${escapeHtml(d.nome)} (${escapeHtml(d.tipo_vinculo)})</option>`)
                .join('');

            const supervisores = data.alocados.filter((m) => m.situacao === 'Escalado')
                .map((m) => `<option value="${m.cpf_funcionario}">${escapeHtml(m.nome)}</option>`).join('');

            document.getElementById('me-body').innerHTML = `
                <div class="table-wrap">
                    <table>
                        <thead><tr><th>Colaborador</th><th>Supervisor / situação</th><th>Remuneração</th><th>Nota (0-10)</th><th class="text-right">Ação</th></tr></thead>
                        <tbody>${linhas}</tbody>
                    </table>
                </div>

                <p class="muted">A participação só entra na bonificação após o término do evento e a confirmação do produtor.</p>
                <form id="form-alocar" class="card stack ${podeEditar ? '' : 'hidden'}" style="background:var(--bg);">
                    <div style="font-weight:600;">Alocar colaborador</div>
                    <div class="form-grid">
                        <div class="field span-2">
                            <label for="eq-func">Colaborador</label>
                            <select id="eq-func" required>
                                <option value="">Selecionar...</option>
                                ${optsDisp}
                            </select>
                        </div>
                        <div class="field">
                            <label for="eq-cargo">Cargo</label>
                            <input type="text" id="eq-cargo" placeholder="Ex: Portaria, Segurança, Bar" required>
                        </div>
                        <div class="field">
                            <label for="eq-turno">Turno</label>
                            <select id="eq-turno">
                                <option value="Noite">Noite</option>
                                <option value="Madrugada">Madrugada</option>
                                <option value="Tarde">Tarde</option>
                                <option value="Manhã">Manhã</option>
                            </select>
                        </div>
                        <div class="field span-2">
                            <label for="eq-supervisor">Supervisor</label>
                            <select id="eq-supervisor"><option value="">Produtor responsável</option>${supervisores}</select>
                        </div>
                        <div class="field span-2" id="wrap-eq-sal">
                            <label for="eq-sal">Remuneração (R$) — deixe vazio para voluntário</label>
                            <input type="number" id="eq-sal" min="0" step="0.01" placeholder="0.00">
                        </div>
                    </div>
                    <button type="submit" class="btn btn-primary btn-sm">Alocar ao evento</button>
                </form>
            `;

            const body = document.getElementById('me-body');
            body.querySelectorAll('.btn-nota').forEach((b) => {
                b.addEventListener('click', async () => {
                    const cpf = b.dataset.cpf;
                    const nota = body.querySelector(`.inp-nota[data-cpf="${cpf}"]`).value;
                    try {
                        const res = await window.App.avaliarMembro(idEvento, cpf, nota);
                        showToast(res.mensagem);
                        await abrirModalEquipe(idEvento, titulo);
                    } catch (err) {
                        showToast(err.message, 'error');
                    }
                });
            });

            body.querySelectorAll('.btn-rem-eq').forEach((b) => {
                b.addEventListener('click', async () => {
                    try {
                        const res = await window.App.removerMembro(idEvento, b.dataset.cpf);
                        showToast(res.mensagem);
                        await abrirModalEquipe(idEvento, titulo);
                    } catch (err) {
                        showToast(err.message, 'error');
                    }
                });
            });

            const selFunc = document.getElementById('eq-func');
            selFunc.addEventListener('change', () => {
                const opt = selFunc.selectedOptions[0];
                const ehVol = opt && opt.dataset.vinculo === 'Voluntário';
                document.getElementById('wrap-eq-sal').classList.toggle('hidden', ehVol);
                if (ehVol) document.getElementById('eq-sal').value = '';
            });

            document.getElementById('form-alocar').addEventListener('submit', async (e) => {
                e.preventDefault();
                try {
                    const res = await window.App.alocarMembro(idEvento, {
                        cpf_funcionario: selFunc.value,
                        cpf_supervisor: document.getElementById('eq-supervisor').value,
                        cargo: document.getElementById('eq-cargo').value.trim(),
                        turno: document.getElementById('eq-turno').value,
                        salario: document.getElementById('eq-sal').value || null,
                    });
                    showToast(res.mensagem);
                    await abrirModalEquipe(idEvento, titulo);
                } catch (err) {
                    showToast(err.message, 'error');
                }
            });

            modalEquipe.classList.remove('hidden');
        } catch (err) {
            showToast(err.message, 'error');
        }
    }

    document.getElementById('form-canc-evento').addEventListener('submit', async (e) => {
        e.preventDefault();
        try {
            const res = await window.App.cancelarEvento(eventoAlvoId, document.getElementById('ce-motivo').value.trim());
            showToast(res.mensagem);
            modalCanc.classList.add('hidden');
            await carregarEventos();
        } catch (err) {
            showToast(err.message, 'error');
        }
    });

    async function carregarFaturamento() {
        try {
            const data = await window.App.getFaturamento({
                data_ini: document.getElementById('fat-ini').value,
                data_fim: document.getElementById('fat-fim').value,
                id_evento: document.getElementById('fat-evento').value,
            });
            const r = data.resumo;

            const catsHtml = data.por_categoria.length
                ? data.por_categoria.map((c) => `
                    <tr>
                        <td><strong>${escapeHtml(c.categoria)}</strong></td>
                        <td class="tabular">${c.qtd_vendida}</td>
                        <td class="tabular">${c.qtd_cancelada}</td>
                        <td class="tabular"><strong>R$ ${formatMoney(c.receita_liquida)}</strong></td>
                        <td class="tabular muted">R$ ${formatMoney(c.taxas_plataforma)}</td>
                    </tr>
                `).join('')
                : `<tr><td colspan="5" class="muted" style="text-align:center;">Sem vendas no período selecionado.</td></tr>`;

            const evsHtml = data.por_evento.length
                ? data.por_evento.map((e) => `
                    <tr>
                        <td>${escapeHtml(e.titulo)}</td>
                        <td class="tabular">${formatDate(e.data_evento)}</td>
                        <td><span class="${badgeClass(e.status)}">${escapeHtml(e.status)}</span></td>
                        <td class="tabular">${e.qtd_vendida}</td>
                        <td class="tabular">${e.qtd_cancelada}</td>
                        <td class="tabular"><strong>R$ ${formatMoney(e.receita_liquida)}</strong></td>
                    </tr>
                `).join('')
                : `<tr><td colspan="6" class="muted" style="text-align:center;">Nenhum evento no período.</td></tr>`;

            document.getElementById('fat-conteudo').innerHTML = `
                <div class="kpi-grid">
                    <div class="kpi-card">
                        <div class="kpi-label">Receita Líquida (Produtor)</div>
                        <div class="kpi-value">R$ ${formatMoney(r.receita_liquida)}</div>
                    </div>
                    <div class="kpi-card">
                        <div class="kpi-label">Taxas da Plataforma</div>
                        <div class="kpi-value">R$ ${formatMoney(r.taxas_plataforma)}</div>
                    </div>
                    <div class="kpi-card">
                        <div class="kpi-label">Ingressos Vendidos</div>
                        <div class="kpi-value">${r.qtd_vendida}</div>
                        <div class="kpi-sub">${r.total_eventos} evento(s)</div>
                    </div>
                    <div class="kpi-card">
                        <div class="kpi-label">Cancelamentos / Reembolsos</div>
                        <div class="kpi-value">${r.qtd_cancelada}</div>
                        <div class="kpi-sub">R$ ${formatMoney(r.total_reembolsos)}</div>
                    </div>
                </div>

                <div>
                    <h3 style="font-size:15px;margin-bottom:8px;">Vendas por Categoria de Ingresso</h3>
                    <div class="table-wrap">
                        <table>
                            <thead><tr><th>Categoria</th><th>Vendidos</th><th>Cancelados</th><th>Receita Líquida</th><th>Taxas Retidas</th></tr></thead>
                            <tbody>${catsHtml}</tbody>
                        </table>
                    </div>
                </div>

                <div>
                    <h3 style="font-size:15px;margin-bottom:8px;">Resumo por Evento</h3>
                    <div class="table-wrap">
                        <table>
                            <thead><tr><th>Evento</th><th>Data</th><th>Status</th><th>Vendidos</th><th>Cancelados</th><th>Receita Líquida</th></tr></thead>
                            <tbody>${evsHtml}</tbody>
                        </table>
                    </div>
                </div>
            `;
        } catch (err) {
            showToast(err.message, 'error');
        }
    }

    document.getElementById('form-fat-filtro').addEventListener('submit', (e) => {
        e.preventDefault();
        carregarFaturamento();
    });

    await carregarEventos();
});
