// scripts/portaria.js

document.addEventListener('DOMContentLoaded', async () => {
    const usuario = await window.App.initPage({
        requerAuth: true,
        perfisPermitidos: ['funcionario', 'voluntario', 'promotor'],
    });
    if (!usuario) return;

    const { escapeHtml, formatMoney, formatDate, formatDateTime, badgeClass, showToast } = window.App;

    if (usuario.tipo_vinculo) {
        document.getElementById('port-sub').textContent =
            `Vínculo: ${usuario.tipo_vinculo} · Validação de ingressos e histórico de escalas.`;
    }

    const selEvento = document.getElementById('v-evento');
    const resultadoEl = document.getElementById('v-resultado');

    async function carregarEscalas() {
        const escalas = await window.App.getEscalas();
        const atual = selEvento.value;
        selEvento.innerHTML = `<option value="">Selecione um evento</option>` +
            escalas.filter((e) => e.pode_validar).map((e) => `<option value="${e.id_evento}">${escapeHtml(e.titulo)} (${formatDate(e.data_evento)})</option>`).join('');
        if (Array.from(selEvento.options).some((opt) => opt.value === atual)) selEvento.value = atual;
        if (!selEvento.value && selEvento.options.length > 1) selEvento.selectedIndex = 1;
        document.querySelector('#form-validar button[type="submit"]').disabled = selEvento.options.length === 1;

        const el = document.getElementById('sec-escalas');
        if (!escalas.length) {
            el.innerHTML = `<div class="empty-state">Você ainda não foi alocado a nenhum evento.</div>`;
            return;
        }

        el.innerHTML = `
            <div class="table-wrap">
                <table>
                    <thead>
                        <tr><th>Evento</th><th>Data</th><th>Cargo / Turno</th><th>Supervisor</th><th>Remuneração</th><th>Nota</th><th>Status</th></tr>
                    </thead>
                    <tbody>
                        ${escalas.map((s) => `
                            <tr>
                                <td>
                                    <div style="font-weight:600;">${escapeHtml(s.titulo)}</div>
                                    <div class="muted" style="font-size:12px;">${escapeHtml(s.nome_produtora)} · ${escapeHtml(s.endereco)}</div>
                                </td>
                                <td class="tabular">${formatDate(s.data_evento)} · ${escapeHtml(s.horario_ini)}</td>
                                <td>${escapeHtml(s.cargo)} <span class="muted">(${escapeHtml(s.turno)})</span></td>
                                <td>${escapeHtml(s.supervisor || "Não registrado")}</td>
                                <td class="tabular">${s.salario !== null ? 'R$ ' + formatMoney(s.salario) : (s.tipo_vinculo === 'Voluntário' ? 'Voluntário' : 'Não informada')}</td>
                                <td class="tabular">${s.nota !== null ? `${s.nota} / 10` : '—'}</td>
                                <td><span class="${badgeClass(s.status_evento)}">${escapeHtml(s.status_evento)}</span> · ${escapeHtml(s.situacao)}</td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        `;
    }

    async function carregarValidacoes() {
        const lista = await window.App.getValidacoes(selEvento.value);
        const el = document.getElementById('sec-validacoes');
        if (!lista.length) {
            el.innerHTML = `<div class="empty-state">Nenhuma validação registrada ainda.</div>`;
            return;
        }
        el.innerHTML = `
            <div class="table-wrap">
                <table>
                    <thead>
                        <tr><th>Código</th><th>Titular</th><th>Categoria</th><th>Evento</th><th>Data/Hora Validação</th></tr>
                    </thead>
                    <tbody>
                        ${lista.map((v) => `
                            <tr>
                                <td class="mono" style="font-weight:600;">${escapeHtml(v.cod_validacao)}</td>
                                <td>${escapeHtml(v.titular)}</td>
                                <td>${escapeHtml(v.categoria)} · Lote ${v.id_fase}</td>
                                <td>${escapeHtml(v.titulo)}</td>
                                <td class="tabular">${formatDateTime(v.data_hora_validacao)}</td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        `;
    }

    selEvento.addEventListener('change', carregarValidacoes);

    document.getElementById('form-validar').addEventListener('submit', async (e) => {
        e.preventDefault();
        const inp = document.getElementById('v-codigo');
        const codigo = inp.value.trim();
        const idEvento = selEvento.value ? Number(selEvento.value) : null;

        try {
            const res = await window.App.validarIngresso(codigo, idEvento);
            const ing = res.ingresso;
            resultadoEl.innerHTML = `
                <div class="alert alert-success" style="margin-bottom:0;">
                    <strong>${escapeHtml(res.mensagem)}</strong><br>
                    <span style="font-size:12.5px;">
                        Evento: ${escapeHtml(ing.evento)} · Lote ${ing.id_fase} · Código <span class="mono">${escapeHtml(ing.cod_validacao)}</span> · Validado em ${formatDateTime(ing.data_hora_validacao)}
                    </span>
                </div>
            `;
            inp.value = '';
            inp.focus();
            await carregarValidacoes();
        } catch (err) {
            resultadoEl.innerHTML = `
                <div class="alert alert-danger" style="margin-bottom:0;">
                    <strong>Entrada bloqueada:</strong> ${escapeHtml(err.message)}
                </div>
            `;
            showToast(err.message, 'error');
        }
    });

    await carregarEscalas();
    await carregarValidacoes();
});
