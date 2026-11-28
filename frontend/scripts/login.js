// scripts/login.js

document.addEventListener('DOMContentLoaded', async () => {
    try {
        const res = await window.App.getMe();
        if (res.usuario) {
            window.location.href = window.App.paginaPadrao(res.usuario);
            return;
        }
    } catch (_) {
        // segue para tela de login
    }

    const tabLogin = document.getElementById('tab-login');
    const tabCad = document.getElementById('tab-cadastro');
    const formLogin = document.getElementById('form-login');
    const formCad = document.getElementById('form-cadastro');

    const perfProd = document.getElementById('perf-produtor');
    const perfEquipe = document.getElementById('perf-equipe');
    const wrapProdutora = document.getElementById('wrap-produtora');
    const wrapVinculo = document.getElementById('wrap-vinculo');

    function alternarAba(modo) {
        const ehLogin = modo === 'login';
        tabLogin.classList.toggle('active', ehLogin);
        tabCad.classList.toggle('active', !ehLogin);
        formLogin.classList.toggle('hidden', !ehLogin);
        formCad.classList.toggle('hidden', ehLogin);
    }

    tabLogin.addEventListener('click', () => alternarAba('login'));
    tabCad.addEventListener('click', () => alternarAba('cadastro'));

    perfProd.addEventListener('change', () => {
        wrapProdutora.classList.toggle('hidden', !perfProd.checked);
        document.getElementById('cad-produtora').required = perfProd.checked;
    });

    perfEquipe.addEventListener('change', () => {
        wrapVinculo.classList.toggle('hidden', !perfEquipe.checked);
    });

    async function entrar(email, senha) {
        try {
            const res = await window.App.login(email, senha);
            window.location.href = window.App.paginaPadrao(res.usuario);
        } catch (err) {
            window.App.showToast(err.message, 'error');
        }
    }

    formLogin.addEventListener('submit', async (e) => {
        e.preventDefault();
        const email = document.getElementById('login-email').value.trim();
        const senha = document.getElementById('login-senha').value;
        await entrar(email, senha);
    });

    document.querySelectorAll('.demo-btn').forEach((btn) => {
        btn.addEventListener('click', async () => {
            const email = btn.dataset.email;
            document.getElementById('login-email').value = email;
            document.getElementById('login-senha').value = '123456';
            await entrar(email, '123456');
        });
    });

    formCad.addEventListener('submit', async (e) => {
        e.preventDefault();
        const perfis = [];
        if (document.getElementById('perf-cliente').checked) perfis.push('cliente');
        if (perfProd.checked) perfis.push('produtor');

        const dados = {
            cpf: document.getElementById('cad-cpf').value,
            nome: document.getElementById('cad-nome').value.trim(),
            data_nasc: document.getElementById('cad-nasc').value,
            email: document.getElementById('cad-email').value.trim(),
            senha: document.getElementById('cad-senha').value,
            perfis,
            nome_produtora: perfProd.checked ? document.getElementById('cad-produtora').value.trim() : null,
            tipo_vinculo: perfEquipe.checked ? document.getElementById('cad-vinculo').value : null,
        };

        try {
            const res = await window.App.cadastro(dados);
            window.App.showToast(res.mensagem);
            window.location.href = window.App.paginaPadrao(res.usuario);
        } catch (err) {
            window.App.showToast(err.message, 'error');
        }
    });
});
