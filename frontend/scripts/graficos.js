// Gráficos em SVG e HTML, sem depender de serviços externos.
window.Graficos = (() => {
    const { escapeHtml, formatMoney } = window.App;
    const numero = (valor) => Number.isFinite(Number(valor)) ? Number(valor) : 0;
    const inteiro = (valor) => numero(valor).toLocaleString('pt-BR');
    const dinheiro = (valor) => `R$ ${formatMoney(valor)}`;
    const vazio = () => '<p class="chart-empty">Sem dados para exibir neste período.</p>';

    function tabela(cabecalhos, linhas) {
        return `<details class="chart-data"><summary>Ver dados do gráfico</summary>
            <div class="table-wrap"><table><thead><tr>${cabecalhos.map((c) => `<th scope="col">${escapeHtml(c)}</th>`).join('')}</tr></thead>
            <tbody>${linhas.map((linha) => `<tr>${linha.map((c) => `<td>${escapeHtml(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details>`;
    }

    function barras(dados, { formato = inteiro, maximo, cor = 0 } = {}) {
        if (!dados.length) return vazio();
        const teto = maximo || Math.max(1, ...dados.map((d) => numero(d.valor)));
        return `<ul class="chart-bars">${dados.map((d) => {
            const largura = Math.min(100, Math.max(0, numero(d.valor) / teto * 100));
            return `<li><div class="bar-heading"><span>${escapeHtml(d.rotulo)}</span><strong class="tabular">${escapeHtml(formato(d.valor))}</strong></div>
                <div class="bar-track" aria-hidden="true"><span class="chart-color-${cor}" style="width:${largura}%"></span></div>
                ${d.detalhe ? `<p class="muted bar-detail">${escapeHtml(d.detalhe)}</p>` : ''}</li>`;
        }).join('')}</ul>`;
    }

    function colunas(dados, series, { formato = inteiro, titulo = 'Evolução mensal' } = {}) {
        if (!dados.length || dados.every((d) => series.every((s) => numero(d[s.campo]) === 0))) return vazio();
        const maior = Math.max(1, ...dados.flatMap((d) => series.map((s) => numero(d[s.campo]))));
        const unidade = 10 ** Math.floor(Math.log10(maior));
        let teto = Math.ceil(maior / unidade) * unidade;
        if (formato === inteiro && teto > 4) teto = Math.ceil(teto / 4) * 4;
        const divisoes = formato === inteiro ? Math.min(4, teto) : 4;
        const largura = Math.max(560, dados.length * 65 + 80);
        const esquerda = 72, topo = 16, altura = 200;
        const passo = (largura - esquerda - 16) / dados.length;
        const barra = Math.min(22, (passo - 16) / series.length);
        const eixo = new Intl.NumberFormat('pt-BR', { notation: 'compact', maximumFractionDigits: 1 });
        const grade = Array.from({ length: divisoes + 1 }, (_, i) => i / divisoes).map((fracao) => {
            const y = topo + altura * (1 - fracao);
            return `<line x1="${esquerda}" x2="${largura - 8}" y1="${y}" y2="${y}" class="chart-gridline"/>
                <text x="${esquerda - 10}" y="${y + 4}" text-anchor="end" class="chart-axis">${escapeHtml(eixo.format(teto * fracao))}</text>`;
        }).join('');
        const valores = dados.map((d, i) => {
            const centro = esquerda + passo * (i + 0.5);
            const retangulos = series.map((s, j) => {
                const valor = Math.max(0, numero(d[s.campo]));
                const h = valor / teto * altura;
                const x = centro - (series.length * barra + (series.length - 1) * 3) / 2 + j * (barra + 3);
                return `<rect x="${x}" y="${topo + altura - h}" width="${barra}" height="${h}" rx="3" class="chart-color-${j}">
                    <title>${escapeHtml(`${d.rotulo} · ${s.nome}: ${formato(valor)}`)}</title></rect>`;
            }).join('');
            return `${retangulos}<text x="${centro}" y="242" text-anchor="middle" class="chart-axis">${escapeHtml(d.rotulo)}</text>`;
        }).join('');
        return `<div class="chart-legend">${series.map((s, i) => `<span><i class="chart-color-${i}" aria-hidden="true"></i>${escapeHtml(s.nome)}</span>`).join('')}</div>
            <div class="chart-scroll" tabindex="0" role="region" aria-label="${escapeHtml(titulo)}; use a tabela abaixo para os valores exatos">
                <svg class="chart-columns" viewBox="0 0 ${largura} 260" style="min-width:${largura}px" role="img" aria-label="${escapeHtml(titulo)}">
                <title>${escapeHtml(titulo)}</title><desc>Valores por mês. A tabela abaixo contém os mesmos dados.</desc>${grade}${valores}</svg>
            </div>${tabela(['Mês', ...series.map((s) => s.nome)], dados.map((d) => [d.rotulo, ...series.map((s) => formato(d[s.campo]))]))}`;
    }

    function meses(dados, inicio, fim) {
        const resultado = [];
        const data = new Date(`${inicio.slice(0, 7)}-01T12:00:00`);
        const ultimo = fim.slice(0, 7);
        const porMes = new Map(dados.map((d) => [d.mes.slice(0, 7), d]));
        for (let i = 0; i < 25; i++) {
            const chave = `${data.getFullYear()}-${String(data.getMonth() + 1).padStart(2, '0')}`;
            if (chave > ultimo) break;
            resultado.push({ ...porMes.get(chave), rotulo: data.toLocaleDateString('pt-BR', { month: 'short', year: '2-digit' }).replace('. de ', '/') });
            data.setMonth(data.getMonth() + 1);
        }
        return resultado;
    }

    return { barras, colunas, meses, dinheiro, inteiro };
})();
