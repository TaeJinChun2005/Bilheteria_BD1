(() => {
    const sistema = window.matchMedia('(prefers-color-scheme: dark)');
    let preferencia = null;
    try {
        preferencia = localStorage.getItem('bilheteria-tema');
    } catch (_) {
        // O tema ainda funciona quando o navegador bloqueia o armazenamento.
    }

    function atualizar() {
        const escuro = preferencia === 'dark' || (preferencia !== 'light' && sistema.matches);
        document.documentElement.dataset.theme = escuro ? 'dark' : 'light';
        document.querySelectorAll('[data-alternar-tema]').forEach((botao) => {
            botao.setAttribute('aria-pressed', String(escuro));
            botao.setAttribute('aria-label', 'Modo escuro');
            botao.title = escuro ? 'Usar tema claro' : 'Usar tema escuro';
            botao.innerHTML = `<span aria-hidden="true">${escuro ? '☀' : '☾'}</span> <span>${escuro ? 'Tema claro' : 'Tema escuro'}</span>`;
        });
    }

    document.addEventListener('click', (evento) => {
        if (!evento.target.closest('[data-alternar-tema]')) return;
        preferencia = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
        try { localStorage.setItem('bilheteria-tema', preferencia); } catch (_) { /* sessão atual */ }
        atualizar();
    });
    window.addEventListener('storage', (evento) => {
        if (evento.key === 'bilheteria-tema' || evento.key === null) {
            preferencia = evento.newValue;
            atualizar();
        }
    });
    sistema.addEventListener('change', atualizar);
    document.addEventListener('DOMContentLoaded', atualizar);
    window.Tema = { atualizar };
    atualizar();
})();
