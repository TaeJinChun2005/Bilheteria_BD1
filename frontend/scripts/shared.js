// scripts/shared.js

// Em produção o Flask serve o frontend e a API na mesma origem => URL relativa ('').
// No desenvolvimento com servidor estático separado (ex.: porta 8080), aponta para o Flask na 8000.
const IS_LOCAL = ['localhost', '127.0.0.1'].includes(window.location.hostname);
const API_BASE_URL = IS_LOCAL && window.location.port !== '8000'
    ? `http://${window.location.hostname}:8000`
    : '';

function escapeHtml(str) {
    return String(str ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function formatMoney(val) {
    const num = Number(val || 0);
    return num.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function formatDate(iso) {
    if (!iso) return '—';
    const [y, m, d] = String(iso).slice(0, 10).split('-');
    return `${d}/${m}/${y}`;
}

function formatDateTime(iso) {
    if (!iso) return '—';
    const [data, hora] = String(iso).replace('T', ' ').split(' ');
    return `${formatDate(data)}${hora ? ' às ' + hora.slice(0, 5) : ''}`;
}

function formatPeriodoEvento(evento) {
    const inicio = `${formatDate(evento.data_evento)} às ${evento.horario_ini}`;
    const dataFim = evento.data_fim && evento.data_fim !== evento.data_evento
        ? `${formatDate(evento.data_fim)} às ` : '';
    return `${inicio} até ${dataFim}${evento.horario_fim} (${evento.fuso_horario || 'America/Sao_Paulo'})`;
}

function badgeClass(status) {
    if (!status) return 'badge';
    const norm = status.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    return `badge badge-${norm.replace(/\s+/g, '-')}`;
}

function showToast(msg, type = 'success') {
    let container = document.getElementById('toast-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'toast-container';
        container.setAttribute('aria-live', 'polite');
        document.body.appendChild(container);
    }
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = msg;
    container.appendChild(toast);
    setTimeout(() => toast.remove(), 3800);
}

let operacoesPendentes = 0;
let botoesBloqueados = [];

async function apiRequest(endpoint, method = 'GET', body = null) {
    const escrita = method !== 'GET';
    if (escrita && operacoesPendentes++ === 0) {
        botoesBloqueados = Array.from(document.querySelectorAll('button[type="submit"]:not(:disabled)'));
        botoesBloqueados.forEach((btn) => { btn.disabled = true; btn.setAttribute('aria-busy', 'true'); });
    }
    try {
        const options = {
            method,
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include',
        };
        if (body !== null) {
            options.body = JSON.stringify(body);
        }
        let response;
        try {
            response = await fetch(`${API_BASE_URL}${endpoint}`, options);
        } catch (err) {
            showToast('Erro de conexão com o servidor. Se o site estava parado, aguarde alguns segundos e tente de novo.', 'error');
            throw err;
        }

        let data = null;
        try {
            data = await response.json();
        } catch (_) {
            data = null;
        }

        if (!response.ok) {
            const msg = (data && data.erro) || `Erro HTTP ${response.status}`;
            if (response.status === 401 && !window.location.pathname.endsWith('index.html')) {
                // Sessão expirada ou ausente
                sessionStorage.removeItem('usuario');
            }
            const erro = new Error(msg);
            erro.status = response.status;
            erro.data = data;
            throw erro;
        }
        return data;
    } finally {
        if (escrita && --operacoesPendentes === 0) {
            botoesBloqueados.forEach((btn) => { btn.disabled = false; btn.removeAttribute('aria-busy'); });
            botoesBloqueados = [];
        }
    }
}

function paginaPadrao(usuario) {
    if (!usuario?.perfis?.some((p) => ['cliente', 'produtor', 'funcionario', 'voluntario', 'promotor'].includes(p))) return 'eventos.html';
    return 'dashboard.html';
}

/**
 * Baixa arquivo HTML autocontido com os dados do ingresso para acesso offline (RF12).
 */
function baixarIngressoOffline(ing) {
    const html = `<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<title>Ingresso ${escapeHtml(ing.cod_validacao)} - ${escapeHtml(ing.titulo)}</title>
<style>
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background:#f8fafc; color:#0f172a; margin:0; padding:32px 16px; }
  .ticket { max-width:520px; margin:0 auto; background:#fff; border:1px solid #cbd5e1; border-radius:10px; padding:24px; }
  .top { display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid #e2e8f0; padding-bottom:12px; margin-bottom:16px; }
  .tag { font-size:12px; font-weight:600; background:#f1f5f9; padding:3px 10px; border-radius:999px; }
  h1 { font-size:20px; margin:0 0 6px; }
  .meta { font-size:13.5px; color:#475569; margin:4px 0; }
  .code-box { display:flex; justify-content:space-between; align-items:center; gap:16px; background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; padding:14px; margin-top:18px; }
  .code { font-family:monospace; font-size:22px; font-weight:700; letter-spacing:0.08em; }
  .foot { margin-top:16px; font-size:12px; color:#64748b; }
</style>
</head>
<body>
  <div class="ticket">
    <div class="top">
      <strong>INGRESSO DIGITAL (CÓPIA OFFLINE)</strong>
      <span class="tag">${escapeHtml(ing.categoria)} · Lote ${ing.id_fase}</span>
    </div>
    <h1>${escapeHtml(ing.titulo)}</h1>
    <p class="meta"><strong>Data:</strong> ${escapeHtml(formatPeriodoEvento(ing))}</p>
    <p class="meta"><strong>Local:</strong> ${escapeHtml(ing.endereco)}</p>
    <p class="meta"><strong>Organização:</strong> ${escapeHtml(ing.nome_produtora)}</p>
    <p class="meta"><strong>Titular:</strong> ${escapeHtml(ing.nome_titular)} (CPF ${escapeHtml(ing.cpf_titular)})</p>
    <p class="meta"><strong>Valor do ingresso:</strong> R$ ${formatMoney(ing.preco)} · <strong>Status:</strong> ${escapeHtml(ing.status)}</p>
    <div class="code-box">
      <div>
        <div style="font-size:11px;color:#64748b;font-weight:600;">CÓDIGO DE VALIDAÇÃO NA PORTARIA</div>
        <div class="code">${escapeHtml(ing.cod_validacao)}</div>
        <div style="font-size:12px;color:#64748b;">Ingresso #${ing.id_ingresso}</div>
      </div>
    </div>
    <p class="foot">Apresente este código na entrada do evento. Esta cópia pode ser aberta sem internet. A portaria consulta o sistema para validar o código. Transferir ou cancelar o ingresso invalida esta cópia.</p>
  </div>
</body>
</html>`;
    const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `ingresso-${ing.cod_validacao}.html`;
    a.click();
    URL.revokeObjectURL(url);
}

/**
 * Inicializa o header e verifica sessão/permissão da página atual (RF11).
 */
async function initPage({ requerAuth = true, perfisPermitidos = null } = {}) {
    let usuario = null;
    try {
        const res = await apiRequest('/me');
        usuario = res.usuario;
    } catch (_) {
        usuario = null;
    }

    if (requerAuth && !usuario) {
        window.location.href = 'index.html';
        return null;
    }

    if (usuario && perfisPermitidos && !perfisPermitidos.some((p) => usuario.perfis.includes(p))) {
        showToast('Seu perfil não tem permissão para acessar esta página.', 'error');
        window.location.href = paginaPadrao(usuario);
        return null;
    }

    const headerEl = document.querySelector('.header');
    if (headerEl) {
        try {
            const html = await fetch('components/header.html?v=3').then((r) => r.text());
            headerEl.innerHTML = html;
            window.Tema?.atualizar();

            const page = window.location.pathname.split('/').pop() || 'eventos.html';
            headerEl.querySelectorAll('.nav-link').forEach((link) => {
                const req = link.dataset.perfis;
                if (req) {
                    const lista = req.split(',');
                    const ok = usuario && lista.some((p) => usuario.perfis.includes(p));
                    link.classList.toggle('hidden', !ok);
                }
                if (link.dataset.page === page) {
                    link.classList.add('active');
                    link.setAttribute('aria-current', 'page');
                }
            });

            const userArea = document.getElementById('header-user-area');
            if (userArea && usuario) {
                const tags = usuario.perfis
                    .map((p) => `<span class="role-tag">${escapeHtml(p)}</span>`)
                    .join('');
                userArea.innerHTML = `
                    <div class="user-pill">
                        <span class="user-name" title="${escapeHtml(usuario.email)}">${escapeHtml(usuario.nome)}</span>
                        ${tags}
                    </div>
                    <button type="button" id="btn-logout" class="btn btn-sm btn-secondary">Sair</button>
                `;
                document.getElementById('btn-logout').addEventListener('click', async () => {
                    await apiRequest('/logout', 'POST');
                    window.location.href = 'index.html';
                });
            }
        } catch (err) {
            console.error('Erro ao carregar header:', err);
        }
    }

    return usuario;
}

window.App = {
    escapeHtml,
    formatMoney,
    formatDate,
    formatDateTime,
    formatPeriodoEvento,
    badgeClass,
    showToast,
    apiRequest,
    initPage,
    paginaPadrao,
    baixarIngressoOffline,

    // Auth
    getMe: () => apiRequest('/me'),
    login: (email, senha) => apiRequest('/login', 'POST', { email, senha }),
    cadastro: (dados) => apiRequest('/cadastro', 'POST', dados),
    logout: () => apiRequest('/logout', 'POST'),

    // Eventos & Compras
    getEventos: (filtros = {}) => {
        const q = new URLSearchParams();
        Object.entries(filtros).forEach(([k, v]) => {
            if (v !== '' && v !== null && v !== undefined && v !== false) q.append(k, v);
        });
        return apiRequest(`/eventos?${q.toString()}`);
    },
    getCategorias: () => apiRequest('/eventos/categorias'),
    getEvento: (id) => apiRequest(`/eventos/${id}`),
    cotarCompra: (dados) => apiRequest('/compras/cotacao', 'POST', dados),
    comprar: (dados) => apiRequest('/comprar', 'POST', dados),
    getMeusPedidos: () => apiRequest('/meus-pedidos'),

    // Carteira
    getCarteira: () => apiRequest('/carteira'),
    getIngresso: (id) => apiRequest(`/ingressos/${id}`),
    transferirIngresso: (id, destinatario) => apiRequest(`/ingressos/${id}/transferir`, 'POST', { destinatario }),
    cancelarIngresso: (id, motivo) => apiRequest(`/ingressos/${id}/cancelar`, 'POST', { motivo }),

    // Produtor
    getMeusEventos: () => apiRequest('/produtor/eventos'),
    criarEvento: (dados) => apiRequest('/produtor/eventos', 'POST', dados),
    adicionarLote: (idEvento, dados) => apiRequest(`/produtor/eventos/${idEvento}/lotes`, 'POST', dados),
    cancelarEvento: (idEvento, motivo) => apiRequest(`/produtor/eventos/${idEvento}/cancelar`, 'POST', { motivo }),
    getEquipeEvento: (idEvento) => apiRequest(`/produtor/eventos/${idEvento}/equipe`),
    alocarMembro: (idEvento, dados) => apiRequest(`/produtor/eventos/${idEvento}/equipe`, 'POST', dados),
    avaliarMembro: (idEvento, cpf, nota) => apiRequest(`/produtor/eventos/${idEvento}/equipe/${cpf}`, 'PATCH', { nota }),
    removerMembro: (idEvento, cpf) => apiRequest(`/produtor/eventos/${idEvento}/equipe/${cpf}`, 'DELETE'),
    getFaturamento: (filtros = {}) => {
        const q = new URLSearchParams();
        Object.entries(filtros).forEach(([k, v]) => { if (v) q.append(k, v); });
        return apiRequest(`/produtor/faturamento?${q.toString()}`);
    },

    // Portaria
    getEscalas: () => apiRequest('/portaria/escalas'),
    getValidacoes: (idEvento = '') => apiRequest(`/portaria/validacoes${idEvento ? '?id_evento=' + idEvento : ''}`),
    validarIngresso: (codigo, idEvento = null) => apiRequest('/portaria/validar', 'POST', { codigo, id_evento: idEvento }),

    // Relatórios
    getEngajamento: (dataIni, dataFim) => {
        const q = new URLSearchParams();
        if (dataIni) q.append('data_ini', dataIni);
        if (dataFim) q.append('data_fim', dataFim);
        return apiRequest(`/relatorios/engajamento?${q.toString()}`);
    },
    getBonificacao: (dataIni, dataFim, vinculo) => {
        const q = new URLSearchParams();
        if (dataIni) q.append('data_ini', dataIni);
        if (dataFim) q.append('data_fim', dataFim);
        if (vinculo) q.append('tipo_vinculo', vinculo);
        return apiRequest(`/relatorios/bonificacao?${q.toString()}`);
    },
    getTaxas: (dataIni, dataFim) => {
        const q = new URLSearchParams();
        if (dataIni) q.append('data_ini', dataIni);
        if (dataFim) q.append('data_fim', dataFim);
        return apiRequest(`/relatorios/taxas?${q.toString()}`);
    },
};


document.addEventListener('DOMContentLoaded', () => {
    document.getElementById('toast-container')?.setAttribute('aria-live', 'polite');
    const modais = Array.from(document.querySelectorAll('.modal-overlay'));
    const focoAnterior = new WeakMap();
    const focaveis = (modal) => Array.from(modal.querySelectorAll(
        'button, a[href], input, select, textarea, [tabindex="0"]'
    )).filter((el) => !el.disabled && el.getClientRects().length);

    modais.forEach((modal) => {
        const caixa = modal.querySelector('.modal-box');
        const titulo = modal.querySelector('h2');
        caixa.setAttribute('role', 'dialog');
        caixa.setAttribute('aria-modal', 'true');
        caixa.tabIndex = -1;
        if (titulo) {
            titulo.id ||= `${modal.id}-titulo`;
            caixa.setAttribute('aria-labelledby', titulo.id);
        }
        let estavaAberto = false;
        new MutationObserver(() => {
            const aberto = !modal.classList.contains('hidden');
            if (aberto === estavaAberto) return;
            estavaAberto = aberto;
            if (aberto) {
                focoAnterior.set(modal, document.activeElement);
                (focaveis(modal)[0] || caixa).focus();
            }
            const algumAberto = modais.some((m) => !m.classList.contains('hidden'));
            document.querySelectorAll('main, body > header').forEach((el) => { el.inert = algumAberto; });
            if (!aberto) focoAnterior.get(modal)?.focus();
        }).observe(modal, { attributes: true, attributeFilter: ['class'] });
        modal.addEventListener('keydown', (event) => {
            if (event.key === 'Escape') modal.classList.add('hidden');
            if (event.key !== 'Tab') return;
            const itens = focaveis(modal);
            if (!itens.length) { event.preventDefault(); return; }
            const primeiro = itens[0], ultimo = itens[itens.length - 1];
            if (event.shiftKey && document.activeElement === primeiro) {
                event.preventDefault(); ultimo.focus();
            } else if (!event.shiftKey && document.activeElement === ultimo) {
                event.preventDefault(); primeiro.focus();
            }
        });
    });
});

window.addEventListener('unhandledrejection', (event) => {
    showToast(event.reason?.message || 'Não foi possível carregar os dados. Tente novamente.', 'error');
});
