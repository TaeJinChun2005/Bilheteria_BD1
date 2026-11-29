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

    function alternarAba(modo) {
        const ehLogin = modo === 'login';
        tabLogin.classList.toggle('active', ehLogin);
        tabCad.classList.toggle('active', !ehLogin);
        formLogin.classList.toggle('hidden', !ehLogin);
        formCad.classList.toggle('hidden', ehLogin);
    }

    tabLogin.addEventListener('click', () => alternarAba('login'));
    tabCad.addEventListener('click', () => alternarAba('cadastro'));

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
        const dados = {
            cpf: document.getElementById('cad-cpf').value,
            nome: document.getElementById('cad-nome').value.trim(),
            data_nasc: document.getElementById('cad-nasc').value,
            email: document.getElementById('cad-email').value.trim(),
            senha: document.getElementById('cad-senha').value,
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
