// Usuários: consulta das contas e criação de outros administradores.

import { dataHora, escapar } from "/js/api.js";
import { abrirJanela, avisar, chamar } from "../painel.js";

let alvo = null;
let busca = "";
let papel = "";

async function listar() {
  const parametros = new URLSearchParams({ por_pagina: 100 });
  if (busca) parametros.set("busca", busca);
  if (papel) parametros.set("papel", papel);
  const dados = await chamar(`/api/usuarios/usuarios?${parametros}`);
  const nomes = Object.fromEntries(dados.itens.map((u) => [u.id, u.nome]));
  alvo.querySelector("#lista-usuarios").innerHTML = dados.itens.length
    ? `<div class="tabela table-responsive"><table class="table">
        <thead><tr><th>Nome</th><th>E-mail</th><th>Papel</th><th>Conta criada</th></tr></thead>
        <tbody>${dados.itens.map((u) => `
          <tr><td>${escapar(u.nome)}</td><td>${escapar(u.email)}</td>
          <td>${u.papel === "admin" ? '<span class="badge text-bg-dark">Administrador</span>' : "Cliente"}</td>
          <td class="small">${dataHora(u.criado_em)}${u.criado_por ? `<div class="text-secundario">por ${escapar(nomes[u.criado_por] || `#${u.criado_por}`)}</div>` : ""}</td></tr>`).join("")}
        </tbody></table></div>
       <p class="small text-secundario mt-2">${dados.total} conta(s)</p>`
    : `<p class="vazio">Nenhuma conta encontrada.</p>`;
}

function novoAdmin() {
  const { el, modal } = abrirJanela(`
    <form novalidate>
      <div class="modal-header"><h2 class="modal-title h5">Novo administrador</h2>
        <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Fechar"></button></div>
      <div class="modal-body">
        <div class="mb-3"><label class="form-label" for="a-nome">Nome</label><input id="a-nome" class="form-control" maxlength="120" required></div>
        <div class="mb-3"><label class="form-label" for="a-email">E-mail</label><input id="a-email" type="email" class="form-control" required></div>
        <div class="mb-3"><label class="form-label" for="a-senha">Senha inicial</label>
          <input id="a-senha" type="password" class="form-control" minlength="8" autocomplete="new-password" required>
          <div class="form-text">Pelo menos 8 caracteres. A pessoa pode trocar depois.</div></div>
        <div class="alert alert-danger mb-0 d-none" data-erro role="alert"></div>
      </div>
      <div class="modal-footer">
        <button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">Cancelar</button>
        <button type="submit" class="btn btn-vinho">Criar administrador</button>
      </div>
    </form>`, { tamanho: "" });
  el.querySelector("form").onsubmit = async (evento) => {
    evento.preventDefault();
    const erro = el.querySelector("[data-erro]");
    const botao = evento.submitter;
    botao.disabled = true;
    try {
      await chamar("/api/usuarios/usuarios/admins", {
        metodo: "POST",
        corpo: {
          nome: el.querySelector("#a-nome").value.trim(),
          email: el.querySelector("#a-email").value.trim(),
          senha: el.querySelector("#a-senha").value,
        },
      });
      avisar("Administrador criado.");
      modal.hide();
      listar();
    } catch (e) {
      erro.textContent = e.message;
      erro.classList.remove("d-none");
    } finally {
      botao.disabled = false;
    }
  };
}

export async function mostrar(conteudo) {
  alvo = conteudo;
  conteudo.innerHTML = `
    <div class="d-flex flex-wrap gap-2 justify-content-between mb-3">
      <form id="busca-usuarios" class="d-flex gap-2" role="search">
        <input class="form-control" type="search" placeholder="Nome ou e-mail" aria-label="Buscar contas" value="${escapar(busca)}">
        <select class="form-select" aria-label="Papel">
          <option value="">Todos</option>
          <option value="cliente" ${papel === "cliente" ? "selected" : ""}>Clientes</option>
          <option value="admin" ${papel === "admin" ? "selected" : ""}>Administradores</option>
        </select>
        <button class="btn btn-outline-secondary" type="submit"><i class="bi bi-search"></i><span class="visually-hidden">Buscar</span></button>
      </form>
      <button class="btn btn-vinho" id="novo-admin"><i class="bi bi-person-plus"></i> Novo administrador</button>
    </div>
    <div id="lista-usuarios"></div>`;
  conteudo.querySelector("#busca-usuarios").onsubmit = (evento) => {
    evento.preventDefault();
    busca = evento.target.querySelector("input").value.trim();
    papel = evento.target.querySelector("select").value;
    listar();
  };
  conteudo.querySelector("#novo-admin").onclick = novoAdmin;
  await listar();
}
