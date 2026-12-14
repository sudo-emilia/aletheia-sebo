// Página do produto: fotos, preço, estado, selos, história do exemplar e ações
// (comprar, lista de desejos e, para livros, propor troca).

import { api, escapar, reais, ROTULOS } from "/js/api.js";
import {
  iniciarPagina, capa, cartaoProduto, ligarAcoesProdutos, registrarProdutos, adicionarAoCarrinho,
  alternarDesejo, estaDesejado, ehLivro, $, $$,
} from "/js/site.js";

const id = Number(new URLSearchParams(location.search).get("id"));
const area = $("#produto");
let produto = null;

function chaveMenu(tipo) {
  if (tipo === "independente") return "independente";
  if (ehLivro(tipo)) return "livros";
  return tipo;
}

function botaoDesejo() {
  const ativo = estaDesejado(produto.id);
  const esgotado = produto.estoque <= 0;
  const texto = ativo ? "Na sua lista de desejos" : esgotado ? "Avise-me quando chegar" : "Lista de desejos";
  return `<button type="button" class="btn ${ativo ? "btn-vinho" : "btn-contorno"}" id="botao-desejo" data-desejo="${produto.id}" data-rotulo-fixo="1" aria-pressed="${ativo}">
    <i class="bi ${ativo ? "bi-heart-fill" : "bi-heart"}" aria-hidden="true"></i> ${texto}</button>`;
}

function render() {
  const p = produto;
  const esgotado = p.estoque <= 0;
  const livro = ehLivro(p.tipo);
  const maxQtd = Math.min(p.estoque, 10);
  document.title = `${p.titulo} — Aletheia Sebo`;
  $("#caminho").insertAdjacentHTML("beforeend",
    `<li class="breadcrumb-item"><a href="/catalogo.html?tipo=${p.tipo}">${escapar(ROTULOS.tipo[p.tipo])}</a></li>
     <li class="breadcrumb-item active" aria-current="page">${escapar(p.titulo)}</li>`);

  area.innerHTML = `
    <div class="row g-5">
      <div class="col-md-5">
        <div class="produto-capa position-relative">
          ${p.exemplar_unico && !esgotado ? `<span class="selo-unico">EXEMPLAR ÚNICO</span>` : ""}
          <div id="foto-principal">${capa(p, { alt: p.fotos.length ? `Foto de ${p.titulo}` : p.isbn ? `Capa da edição de ${p.titulo}` : `Capa ilustrativa de ${p.titulo}` })}</div>
        </div>
        ${!p.fotos.length && p.isbn ? `<p class="small texto-suave mt-2 mb-0">Capa da edição (ISBN ${escapar(p.isbn)}) via Open Library. Imagem ilustrativa; o exemplar pode ter marcas de uso.</p>` : ""}
        ${p.fotos.length > 1 ? `
          <div class="miniaturas" role="group" aria-label="Fotos do exemplar">
            ${p.fotos.map((f, i) => `<button type="button" data-foto="${i}" aria-current="${i === 0}" aria-label="Foto ${i + 1} de ${p.fotos.length}">
              <img src="${escapar(f)}" alt=""></button>`).join("")}
          </div>` : ""}
      </div>

      <div class="col-md-7">
        <p class="sobretitulo mb-1">${escapar(ROTULOS.tipo[p.tipo])}${p.genero ? ` · ${escapar(p.genero)}` : ""}</p>
        <h1 class="mb-1">${escapar(p.titulo)}</h1>
        <p class="fs-5 texto-suave">${escapar(p.autor)}</p>

        <p class="preco-grande mb-1">${reais(p.preco)}</p>
        <p class="mb-3">
          <span class="fw-semibold" style="color: var(--verde-medio)">Estado: ${escapar(ROTULOS.estado[p.estado])}</span>
          <span class="texto-suave"> · ${esgotado
            ? "Este exemplar já encontrou um novo leitor."
            : p.exemplar_unico ? "Exemplar único: não há outro igual no acervo." : `${p.estoque} em estoque`}</span>
        </p>
        ${p.selos.length ? `<div class="mb-3" aria-label="Características">${p.selos.map((s) => `<span class="selo">${escapar(ROTULOS.selo[s] || s)}</span>`).join("")}</div>` : ""}

        ${esgotado ? `
          <div class="aviso-reserva mb-3"><i class="bi bi-bookmark-heart fs-3" style="color: var(--vinho)" aria-hidden="true"></i>
            <div>Quer este item? Coloque na sua lista de desejos: avisamos na hora em que chegar outro exemplar.</div></div>
          <div class="d-flex flex-wrap gap-2">${botaoDesejo()}</div>` : `
          <form id="form-compra" class="d-flex flex-wrap gap-2 align-items-end">
            ${p.exemplar_unico ? "" : `
              <div><label for="quantidade" class="form-label small mb-1">Quantidade</label>
                <select id="quantidade" class="form-select" style="width: 5.5rem">
                  ${Array.from({ length: maxQtd }, (_, i) => `<option>${i + 1}</option>`).join("")}
                </select></div>`}
            <button type="submit" class="btn btn-vinho btn-lg" data-acao="comprar">Comprar</button>
            <button type="submit" class="btn btn-contorno btn-lg" data-acao="adicionar"><i class="bi bi-bag-plus" aria-hidden="true"></i> Adicionar ao carrinho</button>
          </form>
          <div class="d-flex flex-wrap gap-2 mt-2">
            ${botaoDesejo()}
            ${livro ? `<a class="btn btn-verde" href="/trocas.html?produto=${p.id}"><i class="bi bi-arrow-left-right" aria-hidden="true"></i> Propor troca</a>` : ""}
          </div>
          <p class="small texto-suave mt-3 mb-0"><i class="bi bi-clock" aria-hidden="true"></i>
            ${p.exemplar_unico ? "No carrinho, o exemplar fica reservado para você enquanto finaliza a compra." : "Envio pelos Correios, com frete fixo por região."}
            ${livro ? " Este livro também pode ser recebido em uma troca." : ""}</p>`}

        ${p.historia ? `
          <aside class="historia mt-4" aria-labelledby="titulo-historia">
            <h2 id="titulo-historia" class="mb-2">História do exemplar</h2>
            <p class="mb-0">${escapar(p.historia)}</p>
          </aside>` : ""}

        ${p.descricao ? `<h2 class="h5 mt-4">Descrição</h2><p>${escapar(p.descricao)}</p>` : ""}

        <dl class="row ficha small mt-4 mb-0">
          <dt class="col-sm-4">Tipo</dt><dd class="col-sm-8">${escapar(ROTULOS.tipo[p.tipo])}</dd>
          ${p.genero ? `<dt class="col-sm-4">Gênero</dt><dd class="col-sm-8">${escapar(p.genero)}</dd>` : ""}
          <dt class="col-sm-4">Conservação</dt><dd class="col-sm-8">${escapar(ROTULOS.estado[p.estado])}</dd>
          <dt class="col-sm-4">Código</dt><dd class="col-sm-8">#${p.id}</dd>
        </dl>
        <p class="frase mt-4 mb-0">Cada página guarda uma descoberta.</p>
      </div>
    </div>`;

  for (const b of $$("[data-foto]", area)) {
    b.addEventListener("click", () => {
      const i = Number(b.dataset.foto);
      $("#foto-principal img").src = p.fotos[i];
      $$("[data-foto]", area).forEach((x) => x.setAttribute("aria-current", x === b));
    });
  }
  const form = $("#form-compra");
  if (form) {
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const botoes = $$("button", form);
      botoes.forEach((b) => { b.disabled = true; });
      const quantidade = Number($("#quantidade")?.value || 1);
      const ok = await adicionarAoCarrinho(p.id, quantidade);
      botoes.forEach((b) => { b.disabled = false; });
      if (ok && e.submitter && e.submitter.dataset.acao === "comprar") location.href = "/carrinho.html";
    });
  }
}

function atualizarDesejo() {
  const atual = $("#botao-desejo");
  if (atual) atual.outerHTML = botaoDesejo();
}

async function relacionados() {
  try {
    const pagina = await api(`/api/catalogo/produtos?tipo=${produto.tipo}&por_pagina=5`);
    const itens = pagina.itens.filter((x) => x.id !== produto.id).slice(0, 4);
    if (!itens.length) return;
    registrarProdutos(itens);
    $("#relacionados").innerHTML = itens.map(cartaoProduto).join("");
    $("#relacionados-secao").classList.remove("d-none");
  } catch { /* seção opcional */ }
}

async function carregar() {
  if (!id) {
    iniciarPagina();
    area.innerHTML = `<div class="vazio"><span class="frase">Este item não está mais no acervo.</span><a href="/catalogo.html">Ver o acervo</a></div>`;
    return;
  }
  try {
    produto = await api(`/api/catalogo/produtos/${id}`);
  } catch (erro) {
    iniciarPagina();
    area.innerHTML = erro.status === 404
      ? `<div class="vazio"><span class="frase">Este item não está mais no acervo.</span>Talvez ele já tenha encontrado um novo leitor. <a href="/catalogo.html">Ver o acervo</a></div>`
      : `<div class="alert alert-warning">${escapar(erro.message)}</div>`;
    return;
  }
  registrarProdutos([produto]);
  iniciarPagina({ ativo: chaveMenu(produto.tipo) });
  render();
  area.addEventListener("click", (e) => {
    if (e.target.closest("#botao-desejo")) alternarDesejo(produto.id);
  });
  ligarAcoesProdutos($("#relacionados"));
  relacionados();
}

document.addEventListener("aletheia:desejos", atualizarDesejo);
document.addEventListener("aletheia:sessao", atualizarDesejo);
carregar();
