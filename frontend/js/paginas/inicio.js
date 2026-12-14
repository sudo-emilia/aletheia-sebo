// Página inicial: novidades do acervo e autores independentes.

import { api, escapar } from "/js/api.js";
import { iniciarPagina, cartaoProduto, ligarAcoesProdutos, registrarProdutos, $ } from "/js/site.js";

iniciarPagina();

// Lombadas da estante ilustrada da abertura
const CORES = ["#7A2E2E", "#2F4A3A", "#B8893B", "#3D5A6C", "#8C5A3C", "#5B3A4A", "#C9B79C", "#2A3B30"];
function lombadas(quantidade, semente) {
  return Array.from({ length: quantidade }, (_, i) => {
    const altura = 120 + ((i * 37 + semente) % 60);
    const largura = 18 + ((i * 13 + semente) % 14);
    const cor = CORES[(i * 5 + semente) % CORES.length];
    return `<div class="lombada" style="width:${largura}px;height:${altura}px;background:${cor}"></div>`;
  }).join("");
}
$("#prateleira-1").insertAdjacentHTML("afterbegin", lombadas(13, 3));
$("#prateleira-2").insertAdjacentHTML("beforeend", lombadas(11, 7));

const novidades = $("#novidades");
ligarAcoesProdutos(novidades);

async function carregarNovidades() {
  novidades.innerHTML = `<p class="texto-suave">Abrindo as caixas que chegaram…</p>`;
  try {
    const pagina = await api("/api/catalogo/produtos?ordem=recentes&por_pagina=5");
    novidades.innerHTML = pagina.itens.length
      ? pagina.itens.map(cartaoProduto).join("")
      : `<p class="vazio"><span class="frase">Há livros esperando por alguém que os descubra.</span>Novos exemplares chegam em breve.</p>`;
  } catch (erro) {
    novidades.innerHTML = `<div class="alert alert-warning">${escapar(erro.message)}</div>`;
  }
}

const FUNDOS = [["#E86A4A", "#1F1712"], ["#3D6B8C", "#F4EBDD"], ["#D9B26A", "#1F1712"]];
async function carregarIndependentes() {
  const area = $("#independentes");
  try {
    const pagina = await api("/api/catalogo/produtos?tipo=independente&por_pagina=3");
    registrarProdutos(pagina.itens);
    area.innerHTML = pagina.itens.map((p, i) => `
      <a href="/produto.html?id=${p.id}" aria-label="${escapar(p.titulo)}, de ${escapar(p.autor)}">
        ${p.fotos.length
          ? `<img class="capa-grafite p-0 w-100" style="object-fit:cover" src="${escapar(p.fotos[0])}" alt="">`
          : `<div class="capa-grafite grafite" style="background:${FUNDOS[i][0]};color:${FUNDOS[i][1]}">${escapar(p.titulo)}</div>`}
      </a>`).join("");
  } catch {
    area.innerHTML = "";
  }
}

carregarNovidades();
carregarIndependentes();
document.addEventListener("aletheia:sessao", carregarNovidades);
