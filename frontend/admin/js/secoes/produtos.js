// Produtos: lista com busca, cadastro, alteração e remoção.

import { escapar, reais, ROTULOS, SELOS_DISCO, SELOS_LIVRO, TIPOS_LIVRO } from "/js/api.js";
import { abrirJanela, avisar, chamar, confirmar } from "../painel.js";

const POR_PAGINA = 20;
let alvo = null;
let busca = "";
let pagina = 1;

function miniatura(p) {
  return p.fotos.length
    ? `<img class="miniatura" src="${escapar(p.fotos[0])}" alt="">`
    : `<span class="miniatura miniatura-vazia"><i class="bi bi-image" aria-hidden="true"></i></span>`;
}

function situacaoEstoque(p) {
  if (p.estoque <= 0) return `<span class="badge text-bg-secondary">${p.exemplar_unico ? "Vendido" : "Esgotado"}</span>`;
  if (p.exemplar_unico) return `<span class="badge text-bg-light border">Exemplar único</span>`;
  return `${p.estoque} un.`;
}

async function listar() {
  const parametros = new URLSearchParams({
    incluir_esgotados: "true", ordem: "recentes", pagina, por_pagina: POR_PAGINA,
  });
  if (busca) parametros.set("busca", busca);
  const dados = await chamar(`/api/catalogo/produtos?${parametros}`);
  const paginas = Math.max(1, Math.ceil(dados.total / POR_PAGINA));
  const linhas = dados.itens.map((p) => `
    <tr>
      <td>${miniatura(p)}</td>
      <td><strong>${escapar(p.titulo)}</strong><div class="small text-secundario">${escapar(p.autor)}</div></td>
      <td>${ROTULOS.tipo[p.tipo]}</td>
      <td>${ROTULOS.estado[p.estado]}</td>
      <td class="text-end">${reais(p.preco)}</td>
      <td>${situacaoEstoque(p)}</td>
      <td class="text-end text-nowrap">
        <button class="btn btn-sm btn-outline-secondary" data-editar="${p.id}" aria-label="Editar ${escapar(p.titulo)}"><i class="bi bi-pencil"></i></button>
        <button class="btn btn-sm btn-outline-danger" data-remover="${p.id}" aria-label="Remover ${escapar(p.titulo)}"><i class="bi bi-trash"></i></button>
      </td>
    </tr>`).join("");

  alvo.querySelector("#lista-produtos").innerHTML = dados.itens.length
    ? `<div class="tabela table-responsive"><table class="table table-hover">
        <thead><tr><th></th><th>Título / autor</th><th>Tipo</th><th>Estado</th><th class="text-end">Preço</th><th>Estoque</th><th></th></tr></thead>
        <tbody>${linhas}</tbody></table></div>
       <div class="d-flex justify-content-between align-items-center mt-3 small text-secundario">
         <span>${dados.total} produto(s)</span>
         <div class="btn-group">
           <button class="btn btn-sm btn-outline-secondary" data-pagina="${pagina - 1}" ${pagina <= 1 ? "disabled" : ""}>Anterior</button>
           <span class="btn btn-sm disabled">${pagina} / ${paginas}</span>
           <button class="btn btn-sm btn-outline-secondary" data-pagina="${pagina + 1}" ${pagina >= paginas ? "disabled" : ""}>Próxima</button>
         </div>
       </div>`
    : `<p class="vazio">Nenhum produto encontrado.</p>`;

  const porId = Object.fromEntries(dados.itens.map((p) => [p.id, p]));
  alvo.querySelectorAll("[data-editar]").forEach((b) => (b.onclick = () => formulario(porId[b.dataset.editar])));
  alvo.querySelectorAll("[data-remover]").forEach((b) => (b.onclick = () => remover(porId[b.dataset.remover])));
  alvo.querySelectorAll("[data-pagina]").forEach((b) => (b.onclick = () => { pagina = Number(b.dataset.pagina); listar(); }));
}

async function remover(produto) {
  const ok = await confirmar(`Remover "${produto.titulo}" do acervo? Esta ação não pode ser desfeita.`, { botao: "Remover", perigo: true });
  if (!ok) return;
  try {
    await chamar(`/api/catalogo/produtos/${produto.id}`, { metodo: "DELETE" });
    avisar("Produto removido.");
    listar();
  } catch (erro) {
    avisar(erro.message, "erro");
  }
}

function caixasDeSelos(tipo, marcados) {
  const selos = TIPOS_LIVRO.includes(tipo) ? SELOS_LIVRO : SELOS_DISCO;
  return selos.map((s) => `
    <div class="form-check form-check-inline">
      <input class="form-check-input" type="checkbox" id="selo-${s}" value="${s}" ${marcados.includes(s) ? "checked" : ""}>
      <label class="form-check-label" for="selo-${s}">${ROTULOS.selo[s]}</label>
    </div>`).join("");
}

async function formulario(produto = null) {
  const p = produto || {
    titulo: "", autor: "", tipo: "livro_usado", genero: "", preco: "", estado: "bom", isbn: "",
    descricao: "", historia: "", selos: [], fotos: [], exemplar_unico: true, estoque: 1,
  };
  let fotos = [...p.fotos];
  const generos = await chamar("/api/catalogo/generos").catch(() => []);
  const opcoes = (mapa, atual) => Object.entries(mapa)
    .map(([v, r]) => `<option value="${v}" ${v === atual ? "selected" : ""}>${r}</option>`).join("");

  const { el, modal } = abrirJanela(`
    <form novalidate>
      <div class="modal-header"><h2 class="modal-title h5">${produto ? "Editar produto" : "Cadastrar produto"}</h2>
        <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Fechar"></button></div>
      <div class="modal-body">
        <div class="row g-3">
          <div class="col-md-7"><label class="form-label" for="f-titulo">Título</label>
            <input id="f-titulo" class="form-control" maxlength="200" required value="${escapar(p.titulo)}"></div>
          <div class="col-md-5"><label class="form-label" for="f-autor">Autor, artista ou diretor</label>
            <input id="f-autor" class="form-control" maxlength="200" required value="${escapar(p.autor)}"></div>
          <div class="col-md-4"><label class="form-label" for="f-tipo">Tipo</label>
            <select id="f-tipo" class="form-select">${opcoes(ROTULOS.tipo, p.tipo)}</select></div>
          <div class="col-md-4"><label class="form-label" for="f-genero">Gênero</label>
            <input id="f-genero" class="form-control" list="lista-generos" maxlength="60" value="${escapar(p.genero || "")}">
            <datalist id="lista-generos">${generos.map((g) => `<option value="${escapar(g)}">`).join("")}</datalist></div>
          <div class="col-md-4"><label class="form-label" for="f-estado">Estado de conservação</label>
            <select id="f-estado" class="form-select">${opcoes(ROTULOS.estado, p.estado)}</select></div>
          <div class="col-md-4"><label class="form-label" for="f-preco">Preço (R$)</label>
            <input id="f-preco" type="number" class="form-control" min="0.01" step="0.01" required value="${p.preco}"></div>
          <div class="col-md-4" id="f-isbn-bloco"><label class="form-label" for="f-isbn">ISBN da edição <span class="text-secundario">(opcional)</span></label>
            <input id="f-isbn" class="form-control" inputmode="numeric" maxlength="17" value="${escapar(p.isbn || "")}" aria-describedby="f-isbn-ajuda">
            <div class="form-text" id="f-isbn-ajuda">Sem fotos, o site mostra a capa desta edição (Open Library).</div></div>
          <div class="col-md-4 d-flex align-items-end"><div class="form-check form-switch mb-2">
            <input id="f-unico" class="form-check-input" type="checkbox" role="switch" ${p.exemplar_unico ? "checked" : ""}>
            <label class="form-check-label" for="f-unico">Exemplar único</label></div></div>
          <div class="col-md-4"><label class="form-label" for="f-estoque">Estoque</label>
            <input id="f-estoque" type="number" class="form-control" min="0" step="1" value="${p.estoque}">
            <div class="form-text" id="f-estoque-ajuda"></div></div>
          <div class="col-12"><span class="form-label d-block">Características</span><div id="f-selos">${caixasDeSelos(p.tipo, p.selos)}</div></div>
          <div class="col-12"><label class="form-label" for="f-descricao">Descrição</label>
            <textarea id="f-descricao" class="form-control" rows="2">${escapar(p.descricao || "")}</textarea></div>
          <div class="col-12"><label class="form-label" for="f-historia">História do exemplar <span class="text-secundario">(opcional)</span></label>
            <textarea id="f-historia" class="form-control" rows="3" placeholder="Uma dedicatória, um bilhete esquecido entre as páginas...">${escapar(p.historia || "")}</textarea></div>
          <div class="col-12"><span class="form-label d-block">Fotos</span>
            <div id="f-fotos" class="fotos-produto d-flex flex-wrap gap-2 mb-2"></div>
            <input id="f-arquivo" type="file" class="form-control" accept="image/jpeg,image/png,image/webp" multiple>
            <div class="form-text">JPG, PNG ou WebP, até 5 MB cada.</div></div>
        </div>
        <div class="alert alert-danger mt-3 mb-0 d-none" data-erro role="alert"></div>
      </div>
      <div class="modal-footer">
        <button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">Cancelar</button>
        <button type="submit" class="btn btn-vinho">${produto ? "Salvar alterações" : "Cadastrar"}</button>
      </div>
    </form>`);

  const q = (s) => el.querySelector(s);
  const erro = q("[data-erro]");
  const mostrarErro = (texto) => { erro.textContent = texto; erro.classList.toggle("d-none", !texto); };

  function desenharFotos() {
    q("#f-fotos").innerHTML = fotos.map((url, i) => `
      <span class="foto-envio"><img src="${escapar(url)}" alt="Foto ${i + 1}">
        <button type="button" class="btn btn-sm btn-light" data-tirar="${i}" aria-label="Tirar foto ${i + 1}">&times;</button></span>`).join("");
    q("#f-fotos").querySelectorAll("[data-tirar]").forEach((b) => (b.onclick = () => { fotos.splice(Number(b.dataset.tirar), 1); desenharFotos(); }));
  }
  function ajustarEstoque() {
    const unico = q("#f-unico").checked;
    const estoque = q("#f-estoque");
    estoque.max = unico ? "1" : "";
    if (unico && Number(estoque.value) > 1) estoque.value = "1";
    q("#f-estoque-ajuda").textContent = unico ? "1 = disponível, 0 = vendido." : "Quantidade disponível.";
  }
  desenharFotos();
  ajustarEstoque();
  q("#f-unico").onchange = ajustarEstoque;
  const ajustarIsbn = () => q("#f-isbn-bloco").classList.toggle("d-none", !TIPOS_LIVRO.includes(q("#f-tipo").value));
  ajustarIsbn();
  q("#f-tipo").onchange = () => {
    ajustarIsbn();
    const marcados = [...el.querySelectorAll("#f-selos input:checked")].map((i) => i.value);
    q("#f-selos").innerHTML = caixasDeSelos(q("#f-tipo").value, marcados);
  };
  q("#f-arquivo").onchange = async (evento) => {
    mostrarErro("");
    for (const arquivo of evento.target.files) {
      const dados = new FormData();
      dados.append("arquivo", arquivo);
      try {
        const { url } = await chamar("/api/catalogo/fotos", { metodo: "POST", corpo: dados });
        fotos.push(url);
        desenharFotos();
      } catch (e) {
        mostrarErro(`${arquivo.name}: ${e.message}`);
      }
    }
    evento.target.value = "";
  };

  q("form").onsubmit = async (evento) => {
    evento.preventDefault();
    const tipo = q("#f-tipo").value;
    const permitidos = TIPOS_LIVRO.includes(tipo) ? SELOS_LIVRO : SELOS_DISCO;
    const corpo = {
      titulo: q("#f-titulo").value.trim(),
      autor: q("#f-autor").value.trim(),
      tipo,
      genero: q("#f-genero").value.trim() || null,
      preco: q("#f-preco").value,
      estado: q("#f-estado").value,
      isbn: TIPOS_LIVRO.includes(tipo) ? q("#f-isbn").value.trim() || null : null,
      descricao: q("#f-descricao").value.trim() || null,
      historia: q("#f-historia").value.trim() || null,
      selos: [...el.querySelectorAll("#f-selos input:checked")].map((i) => i.value).filter((s) => permitidos.includes(s)),
      fotos,
      exemplar_unico: q("#f-unico").checked,
      estoque: Number(q("#f-estoque").value || 0),
    };
    if (!corpo.titulo || !corpo.autor || !(Number(corpo.preco) > 0)) {
      mostrarErro("Preencha título, autor e um preço maior que zero.");
      return;
    }
    const botao = evento.submitter;
    botao.disabled = true;
    try {
      if (produto) {
        await chamar(`/api/catalogo/produtos/${produto.id}`, { metodo: "PUT", corpo });
        avisar("Produto atualizado.");
      } else {
        await chamar("/api/catalogo/produtos", { metodo: "POST", corpo });
        avisar("Produto cadastrado. Quem tinha esta obra na lista de desejos será avisado.");
      }
      modal.hide();
      listar();
    } catch (e) {
      mostrarErro(e.message);
    } finally {
      botao.disabled = false;
    }
  };
}

export async function mostrar(conteudo) {
  alvo = conteudo;
  conteudo.innerHTML = `
    <div class="d-flex flex-wrap gap-2 justify-content-between mb-3">
      <form id="busca-produtos" class="d-flex gap-2" role="search">
        <input class="form-control" type="search" placeholder="Título ou autor" aria-label="Buscar produtos" value="${escapar(busca)}">
        <button class="btn btn-outline-secondary" type="submit"><i class="bi bi-search"></i><span class="visually-hidden">Buscar</span></button>
      </form>
      <button class="btn btn-vinho" id="novo-produto"><i class="bi bi-plus-lg"></i> Cadastrar produto</button>
    </div>
    <div id="lista-produtos"></div>`;
  conteudo.querySelector("#busca-produtos").onsubmit = (evento) => {
    evento.preventDefault();
    busca = evento.target.querySelector("input").value.trim();
    pagina = 1;
    listar();
  };
  conteudo.querySelector("#novo-produto").onclick = () => formulario();
  await listar();
}
