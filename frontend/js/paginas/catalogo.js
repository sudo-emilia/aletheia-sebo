// Catálogo: filtros na lateral (no celular, em um painel), ordenação e paginação.
// Os filtros ficam na URL, então a busca pode ser compartilhada e o "voltar" funciona.

import { api, escapar, ROTULOS } from "/js/api.js";
import { iniciarPagina, cartaoProduto, ligarAcoesProdutos, $, $$ } from "/js/site.js";

const POR_PAGINA = 12;
const TIPOS_LIVROS = ["livro_novo", "livro_usado", "independente"];

const TITULOS = [
  // [tipos exatos, chave do menu, título, frase]
  [["livro_usado"], "livros", "Livros usados", "Algumas histórias merecem ser encontradas mais de uma vez."],
  [["livro_novo"], "livros", "Livros novos", "Toda leitura é o começo de alguma coisa."],
  [["independente"], "independente", "Autores independentes", "Toda voz merece encontrar seus leitores."],
  [TIPOS_LIVROS, "livros", "Livros", "Cada livro guarda um mundo. Cada leitor, uma nova história."],
  [["vinil"], "vinil", "Vinis", "Algumas melodias nunca envelhecem."],
  [["cd"], "cd", "CDs", "Algumas melodias nunca envelhecem."],
  [["cd", "vinil"], null, "Discos", "Há histórias que se leem. Outras se ouvem."],
  [["dvd"], "dvd", "DVDs", "Histórias também vivem na tela."],
];

function lerFiltros() {
  const p = new URLSearchParams(location.search);
  return {
    busca: p.get("busca") || "",
    tipo: p.getAll("tipo"),
    estado: p.getAll("estado"),
    selo: p.getAll("selo"),
    genero: p.get("genero") || "",
    preco_min: p.get("preco_min") || "",
    preco_max: p.get("preco_max") || "",
    disponivel_troca: p.get("disponivel_troca") === "true",
    ordem: p.get("ordem") || "recentes",
    pagina: Math.max(1, Number(p.get("pagina")) || 1),
  };
}

function paraConsulta(f, { pagina = f.pagina } = {}) {
  const p = new URLSearchParams();
  if (f.busca) p.set("busca", f.busca);
  f.tipo.forEach((t) => p.append("tipo", t));
  f.estado.forEach((e) => p.append("estado", e));
  f.selo.forEach((s) => p.append("selo", s));
  if (f.genero) p.set("genero", f.genero);
  if (f.preco_min !== "") p.set("preco_min", f.preco_min);
  if (f.preco_max !== "") p.set("preco_max", f.preco_max);
  if (f.disponivel_troca) p.set("disponivel_troca", "true");
  if (f.ordem !== "recentes") p.set("ordem", f.ordem);
  if (pagina > 1) p.set("pagina", pagina);
  return p;
}

function identificar(f) {
  const tipos = [...f.tipo].sort();
  for (const [lista, chave, titulo, frase] of TITULOS) {
    if (lista.length === tipos.length && [...lista].sort().every((t, i) => t === tipos[i])) return { chave, titulo, frase };
  }
  return { chave: null, titulo: "Todo o acervo", frase: "Entre páginas, novos mundos." };
}

const filtros = lerFiltros();
const pagina = identificar(filtros);
iniciarPagina({ ativo: pagina.chave });

// ---- Montagem do formulário de filtros ------------------------------------

function caixas(nome, opcoes, marcados) {
  return opcoes.map(([valor, rotulo]) => `
    <div class="form-check">
      <input class="form-check-input" type="checkbox" name="${nome}" value="${valor}" id="f-${nome}-${valor}" ${marcados.includes(valor) ? "checked" : ""}>
      <label class="form-check-label" for="f-${nome}-${valor}">${escapar(rotulo)}</label>
    </div>`).join("");
}

$("#filtro-tipo").innerHTML = caixas("tipo", Object.entries(ROTULOS.tipo), filtros.tipo);
$("#filtro-estado").innerHTML = caixas("estado", Object.entries(ROTULOS.estado), filtros.estado);
$("#filtro-selo").innerHTML = caixas("selo", Object.entries(ROTULOS.selo), filtros.selo);
$("#preco-min").value = filtros.preco_min;
$("#preco-max").value = filtros.preco_max;
$("#filtro-troca").checked = filtros.disponivel_troca;
$("#ordem").value = filtros.ordem;

api("/api/catalogo/generos").then((generos) => {
  $("#filtro-genero").insertAdjacentHTML("beforeend",
    generos.map((g) => `<option ${g === filtros.genero ? "selected" : ""}>${escapar(g)}</option>`).join(""));
}).catch(() => {});

const qtdFiltros = filtros.tipo.length + filtros.estado.length + filtros.selo.length
  + (filtros.genero ? 1 : 0) + (filtros.preco_min ? 1 : 0) + (filtros.preco_max ? 1 : 0) + (filtros.disponivel_troca ? 1 : 0);
$("#qtd-filtros").textContent = qtdFiltros || "";

// ---- Cabeçalho da página ---------------------------------------------------

$("#titulo-catalogo").textContent = filtros.busca ? `Resultados para “${filtros.busca}”` : pagina.titulo;
$("#frase-catalogo").textContent = pagina.frase;
document.title = `${filtros.busca ? `Busca: ${filtros.busca}` : pagina.titulo} — Aletheia Sebo`;
if (filtros.busca) {
  $("#busca-ativa").innerHTML = `<span class="selo">Busca: ${escapar(filtros.busca)}
    <a href="?${paraConsulta({ ...filtros, busca: "" }, { pagina: 1 })}" class="ms-1" aria-label="Remover a busca"><i class="bi bi-x-lg"></i></a></span>`;
}

// ---- Aplicação dos filtros ---------------------------------------------------

function aplicar() {
  const form = $("#filtros");
  const novo = {
    ...filtros,
    tipo: $$("input[name=tipo]:checked", form).map((i) => i.value),
    estado: $$("input[name=estado]:checked", form).map((i) => i.value),
    selo: $$("input[name=selo]:checked", form).map((i) => i.value),
    genero: $("#filtro-genero").value,
    preco_min: $("#preco-min").value,
    preco_max: $("#preco-max").value,
    disponivel_troca: $("#filtro-troca").checked,
    ordem: $("#ordem").value,
  };
  location.search = paraConsulta(novo, { pagina: 1 }).toString();
}

// No computador, cada mudança já aplica o filtro; no celular, o botão "Aplicar" confirma
const telaGrande = () => window.matchMedia("(min-width: 992px)").matches;
$("#filtros").addEventListener("change", (e) => {
  if (telaGrande() && e.target.type !== "number") aplicar();
});
$("#filtros").addEventListener("submit", (e) => { e.preventDefault(); aplicar(); });
$("#ordem").addEventListener("change", aplicar);
$("#limpar-filtros").addEventListener("click", () => {
  location.search = filtros.busca ? `busca=${encodeURIComponent(filtros.busca)}` : "";
});

// ---- Resultados ----------------------------------------------------------

const resultados = $("#resultados");
ligarAcoesProdutos(resultados);

function paginacao(total) {
  const paginas = Math.ceil(total / POR_PAGINA);
  if (paginas <= 1) return "";
  const item = (n, rotulo = n, desativado = false) => `
    <li class="page-item ${n === filtros.pagina ? "active" : ""} ${desativado ? "disabled" : ""}">
      <a class="page-link" href="?${paraConsulta(filtros, { pagina: n })}" ${n === filtros.pagina ? 'aria-current="page"' : ""}>${rotulo}</a></li>`;
  let html = item(Math.max(1, filtros.pagina - 1), '<span aria-hidden="true">‹</span><span class="visually-hidden">Anterior</span>', filtros.pagina === 1);
  for (let n = 1; n <= paginas; n++) html += item(n);
  html += item(Math.min(paginas, filtros.pagina + 1), '<span aria-hidden="true">›</span><span class="visually-hidden">Próxima</span>', filtros.pagina === paginas);
  return html;
}

async function carregar() {
  resultados.innerHTML = `<p class="texto-suave">Procurando nas estantes…</p>`;
  const consulta = paraConsulta(filtros, { pagina: filtros.pagina });
  consulta.set("pagina", filtros.pagina);
  consulta.set("por_pagina", POR_PAGINA);
  try {
    const dados = await api(`/api/catalogo/produtos?${consulta}`);
    $("#total").textContent = dados.total === 1 ? "1 item encontrado" : `${dados.total} itens encontrados`;
    resultados.innerHTML = dados.itens.length
      ? dados.itens.map(cartaoProduto).join("")
      : `<div class="vazio" style="grid-column: 1 / -1">
           <span class="frase">Há livros esperando não apenas por alguém que os leia, mas por alguém que os descubra.</span>
           Nenhum item encontrado com esses filtros. <a href="/catalogo.html">Ver todo o acervo</a>
         </div>`;
    $("#paginacao").innerHTML = paginacao(dados.total);
  } catch (erro) {
    resultados.innerHTML = `<div class="alert alert-warning" style="grid-column: 1 / -1">${escapar(erro.message)}</div>`;
  }
}

carregar();
document.addEventListener("aletheia:sessao", carregar);
