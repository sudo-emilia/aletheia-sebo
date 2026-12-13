// Painel administrativo: login, menu, avisos em tempo real e troca de seções.

import { api, criarSessao, escapar, ErroApi } from "/js/api.js";
import { conectarNotificacoes } from "/js/tempo-real.js";
import * as visaoGeral from "./secoes/visao-geral.js";
import * as produtos from "./secoes/produtos.js";
import * as pedidos from "./secoes/pedidos.js";
import * as trocas from "./secoes/trocas.js";
import * as usuarios from "./secoes/usuarios.js";

const SECOES = {
  "visao-geral": { titulo: "Visão geral", modulo: visaoGeral },
  produtos: { titulo: "Produtos", modulo: produtos },
  pedidos: { titulo: "Pedidos", modulo: pedidos },
  trocas: { titulo: "Trocas", modulo: trocas },
  usuarios: { titulo: "Usuários", modulo: usuarios },
};

export const sessao = criarSessao("aletheia.admin");
const $ = (id) => document.getElementById(id);
let conexao = null;
let secaoAtual = null;

// ---- Avisos (toasts) ----------------------------------------------------

export function avisar(texto, tipo = "sucesso", titulo = null) {
  const cores = { sucesso: "text-bg-success", erro: "text-bg-danger", info: "text-bg-light" };
  const el = document.createElement("div");
  el.className = `toast align-items-center border-0 ${cores[tipo] || cores.info}`;
  el.setAttribute("role", tipo === "erro" ? "alert" : "status");
  el.innerHTML = `
    <div class="d-flex">
      <div class="toast-body">${titulo ? `<strong>${escapar(titulo)}</strong><br>` : ""}${escapar(texto)}</div>
      <button type="button" class="btn-close ${tipo === "info" ? "" : "btn-close-white"} me-2 m-auto" data-bs-dismiss="toast" aria-label="Fechar"></button>
    </div>`;
  $("avisos").appendChild(el);
  const toast = new bootstrap.Toast(el, { delay: tipo === "erro" ? 8000 : 5000 });
  el.addEventListener("hidden.bs.toast", () => el.remove());
  toast.show();
}

// ---- Janela de confirmação ----------------------------------------------

export function confirmar(texto, { botao = "Confirmar", perigo = false } = {}) {
  return new Promise((resolver) => {
    const el = document.createElement("div");
    el.className = "modal fade";
    el.tabIndex = -1;
    el.innerHTML = `
      <div class="modal-dialog modal-dialog-centered"><div class="modal-content">
        <div class="modal-body">${escapar(texto)}</div>
        <div class="modal-footer">
          <button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">Voltar</button>
          <button type="button" class="btn ${perigo ? "btn-danger" : "btn-vinho"}" data-ok>${escapar(botao)}</button>
        </div>
      </div></div>`;
    document.body.appendChild(el);
    const modal = new bootstrap.Modal(el);
    let ok = false;
    el.querySelector("[data-ok]").onclick = () => { ok = true; modal.hide(); };
    el.addEventListener("hidden.bs.modal", () => { el.remove(); resolver(ok); });
    modal.show();
  });
}

// Janela com conteúdo próprio; devolve o elemento e o objeto Modal
export function abrirJanela(html, { tamanho = "modal-lg" } = {}) {
  const el = document.createElement("div");
  el.className = "modal fade";
  el.tabIndex = -1;
  el.innerHTML = `<div class="modal-dialog ${tamanho} modal-dialog-scrollable"><div class="modal-content">${html}</div></div>`;
  document.body.appendChild(el);
  const modal = new bootstrap.Modal(el);
  el.addEventListener("hidden.bs.modal", () => el.remove());
  modal.show();
  return { el, modal };
}

// ---- Acesso à API com o token do administrador ---------------------------

export async function chamar(caminho, opcoes = {}) {
  const atual = sessao.ler();
  if (!atual) {
    sair("Sua sessão expirou. Entre novamente.");
    throw new ErroApi(401, "Sessão expirada.");
  }
  try {
    return await api(caminho, { ...opcoes, token: atual.token });
  } catch (erro) {
    if (erro.status === 401) sair("Sua sessão expirou. Entre novamente.");
    throw erro;
  }
}

// ---- Contadores do menu ---------------------------------------------------

export async function atualizarContadores() {
  try {
    const v = await chamar("/api/painel/visao-geral");
    $("contador-pedidos").textContent = v.pedidos_para_separar || "";
    $("contador-trocas").textContent = v.trocas_aguardando || "";
    return v;
  } catch {
    return null;
  }
}

// ---- Navegação ----------------------------------------------------------

async function mostrarSecao() {
  const nome = location.hash.slice(1) || "visao-geral";
  const secao = SECOES[nome] || SECOES["visao-geral"];
  if (secaoAtual && secaoAtual.modulo.sair) secaoAtual.modulo.sair();
  secaoAtual = secao;
  $("titulo-secao").textContent = secao.titulo;
  document.title = `${secao.titulo} — Painel Aletheia`;
  document.querySelectorAll("#menu .nav-link").forEach((a) => {
    const ativo = a.getAttribute("href") === `#${nome}`;
    a.classList.toggle("ativo", ativo);
    if (ativo) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  const conteudo = $("conteudo");
  conteudo.innerHTML = `<div class="text-center py-5"><div class="spinner-border text-secondary" role="status"><span class="visually-hidden">Carregando</span></div></div>`;
  try {
    await secao.modulo.mostrar(conteudo);
  } catch (erro) {
    if (erro.status !== 401) {
      conteudo.innerHTML = `<div class="alert alert-warning">${escapar(erro.message)}</div>`;
    }
  }
}

// ---- Tempo real -----------------------------------------------------------

function ligarTempoReal(token) {
  const indicador = $("tempo-real");
  conexao = conectarNotificacoes({
    token,
    aoMudarEstado(ligado) {
      indicador.classList.toggle("ligado", ligado);
      indicador.querySelector("span").textContent = ligado ? "Tempo real" : "Reconectando…";
    },
    aoReceber(mensagem) {
      if (mensagem.tipo !== "notificacao") return;
      const n = mensagem.notificacao;
      avisar(n.mensagem, "info", n.titulo);
      atualizarContadores();
      // A seção aberta é atualizada quando o aviso é sobre ela
      if (secaoAtual && secaoAtual.modulo.aoNotificar) secaoAtual.modulo.aoNotificar(n);
    },
  });
}

// ---- Login e saída ------------------------------------------------------

function entrarNoPainel(dados) {
  $("tela-login").classList.add("d-none");
  $("tela-painel").classList.remove("d-none");
  $("admin-nome").textContent = dados.usuario.nome;
  ligarTempoReal(dados.token);
  atualizarContadores();
  mostrarSecao();
}

export function sair(mensagem = null) {
  sessao.apagar();
  if (conexao) { conexao.encerrar(); conexao = null; }
  $("tela-painel").classList.add("d-none");
  $("tela-login").classList.remove("d-none");
  const erro = $("login-erro");
  erro.classList.toggle("d-none", !mensagem);
  erro.textContent = mensagem || "";
  $("login-email").focus();
}

$("form-login").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const erro = $("login-erro");
  const botao = evento.submitter;
  erro.classList.add("d-none");
  botao.disabled = true;
  try {
    const resposta = await api("/api/usuarios/login", {
      metodo: "POST",
      corpo: { email: $("login-email").value, senha: $("login-senha").value },
    });
    if (resposta.usuario.papel !== "admin") {
      throw new Error("Esta conta não tem acesso ao painel administrativo.");
    }
    const dados = { token: resposta.access_token, expira_em: resposta.expira_em, usuario: resposta.usuario };
    sessao.gravar(dados);
    $("login-senha").value = "";
    entrarNoPainel(dados);
  } catch (e) {
    erro.textContent = e.message;
    erro.classList.remove("d-none");
  } finally {
    botao.disabled = false;
  }
});

$("botao-sair").addEventListener("click", () => sair());
window.addEventListener("hashchange", mostrarSecao);

const atual = sessao.ler();
if (atual) entrarNoPainel(atual); else sair();
