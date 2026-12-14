// Base comum às páginas do site: cabeçalho, rodapé, login em janela,
// carrinho do visitante, lista de desejos, notificações em tempo real e avisos.
//
// A sessão do leitor fica no localStorage (vale para todas as abas). O painel
// administrativo usa uma sessão separada, no sessionStorage.
//
// Eventos disparados em `document` para as páginas reagirem:
//   aletheia:sessao        login ou saída
//   aletheia:carrinho      o carrinho mudou
//   aletheia:desejos       a lista de desejos mudou
//   aletheia:notificacao   chegou uma notificação em tempo real (detail = notificação)

import { api, criarSessao, escapar, reais, ROTULOS, TIPOS_LIVRO, ErroApi } from "/js/api.js";
import { conectarNotificacoes } from "/js/tempo-real.js";
import { LOJA } from "/js/config.js";

export const sessao = criarSessao("aletheia.site", localStorage);
const CHAVE_CARRINHO = "aletheia.carrinho";
const CHAVE_AVISO_RESERVA = "aletheia.aviso-reserva";

const estado = {
  desejos: new Set(),
  conexao: null,
  naoLidas: 0,
  temporizadorReserva: null,
};
const produtosConhecidos = new Map();

export const $ = (seletor, raiz = document) => raiz.querySelector(seletor);
export const $$ = (seletor, raiz = document) => [...raiz.querySelectorAll(seletor)];
const emitir = (nome, detail) => document.dispatchEvent(new CustomEvent(`aletheia:${nome}`, { detail }));

export function usuario() {
  const atual = sessao.ler();
  return atual ? atual.usuario : null;
}

// ---- Avisos (toasts), confirmação e janelas -------------------------------

export function avisar(texto, tipo = "sucesso", { titulo = null, link = null } = {}) {
  const cores = { sucesso: "text-bg-success", erro: "text-bg-danger", info: "aviso-info" };
  const claro = tipo === "info";
  const el = document.createElement("div");
  el.className = `toast align-items-center border-0 ${cores[tipo] || cores.info}`;
  el.setAttribute("role", tipo === "erro" ? "alert" : "status");
  el.innerHTML = `
    <div class="d-flex">
      <div class="toast-body">
        ${titulo ? `<strong>${escapar(titulo)}</strong><br>` : ""}${escapar(texto)}
        ${link ? `<div class="mt-1"><a href="${escapar(link.href)}" class="${claro ? "" : "link-light"} fw-semibold">${escapar(link.texto)}</a></div>` : ""}
      </div>
      <button type="button" class="btn-close ${claro ? "" : "btn-close-white"} me-2 m-auto" data-bs-dismiss="toast" aria-label="Fechar"></button>
    </div>`;
  $("#avisos").appendChild(el);
  const toast = new bootstrap.Toast(el, { delay: tipo === "erro" ? 8000 : 6000 });
  el.addEventListener("hidden.bs.toast", () => el.remove());
  toast.show();
}

export function confirmar(texto, { botao = "Confirmar", perigo = false } = {}) {
  return new Promise((resolver) => {
    const { el, modal } = abrirJanela(`
      <div class="modal-body py-4">${escapar(texto)}</div>
      <div class="modal-footer">
        <button type="button" class="btn btn-contorno" data-bs-dismiss="modal">Voltar</button>
        <button type="button" class="btn ${perigo ? "btn-danger" : "btn-vinho"}" data-ok>${escapar(botao)}</button>
      </div>`, { tamanho: "" });
    let ok = false;
    $("[data-ok]", el).onclick = () => { ok = true; modal.hide(); };
    el.addEventListener("hidden.bs.modal", () => resolver(ok));
  });
}

export function abrirJanela(html, { tamanho = "modal-lg", classe = "" } = {}) {
  const el = document.createElement("div");
  el.className = `modal fade ${classe}`;
  el.tabIndex = -1;
  el.innerHTML = `<div class="modal-dialog ${tamanho} modal-dialog-centered modal-dialog-scrollable"><div class="modal-content">${html}</div></div>`;
  document.body.appendChild(el);
  const modal = new bootstrap.Modal(el);
  el.addEventListener("hidden.bs.modal", () => el.remove());
  modal.show();
  return { el, modal };
}

// ---- API com o token do leitor --------------------------------------------

export async function chamar(caminho, opcoes = {}) {
  const atual = sessao.ler();
  if (!atual) throw new ErroApi(401, "Entre na sua conta para continuar.");
  try {
    return await api(caminho, { ...opcoes, token: atual.token });
  } catch (erro) {
    if (erro.status === 401) {
      encerrarSessao();
      avisar("Sua sessão expirou. Entre novamente.", "erro");
    }
    throw erro;
  }
}

// ---- Capas e cartões de produto -------------------------------------------

const CORES_CAPA = ["#7A2E2E", "#2F4A3A", "#3D5A6C", "#6E4E38", "#5B3A4A", "#8C5A3C", "#2A3B30", "#4B4A6B"];
const CORES_GRAFITE = ["#E86A4A", "#3D6B8C", "#D9B26A", "#8FB573"];

export function registrarProdutos(lista) {
  for (const p of lista) produtosConhecidos.set(p.id, p);
}

// Endereço da capa de uma edição no Open Library, pelo ISBN. Com default=false, uma
// edição sem capa responde 404 e a imagem é retirada, deixando a capa ilustrada à mostra.
// O Open Library limita muitas consultas por ISBN ao mesmo tempo, então as capas são
// carregadas poucas de cada vez (fila abaixo); o navegador guarda as já carregadas.
export const capaPorIsbn = (isbn) => `https://covers.openlibrary.org/b/isbn/${encodeURIComponent(isbn)}-L.jpg?default=false`;

// Foto do produto; sem foto, a capa da edição (ISBN) sobre uma capa ilustrada conforme o tipo
export function capa(p, { alt = "" } = {}) {
  if (p.fotos && p.fotos.length) {
    return `<div class="capa"><img src="${escapar(p.fotos[0])}" alt="${escapar(alt)}" loading="lazy"></div>`;
  }
  if (p.isbn) {
    return capaIlustrada(p, alt).replace(/<\/div>$/,
      `<img class="capa-edicao" data-capa-isbn="${escapar(capaPorIsbn(p.isbn))}" alt="${escapar(alt)}"></div>`);
  }
  return capaIlustrada(p, alt);
}

// Fila das capas por ISBN: até 3 requisições ao mesmo tempo, com uma nova tentativa em caso de falha
const filaCapas = [];
const SIMULTANEAS = 3;
let emAndamento = 0;

function proximaCapa() {
  while (emAndamento < SIMULTANEAS && filaCapas.length) {
    const img = filaCapas.shift();
    if (!img.isConnected) continue;
    emAndamento += 1;
    let tentativas = 0;
    const seguir = () => { emAndamento -= 1; setTimeout(proximaCapa, 100); };
    img.onload = () => { img.classList.add("carregada"); seguir(); };
    img.onerror = () => {
      if (tentativas++ === 0) {
        setTimeout(() => { img.src = `${img.dataset.capaIsbn}&nova=1`; }, 2500);
        return;
      }
      img.remove();
      seguir();
    };
    img.src = img.dataset.capaIsbn;
  }
}

new MutationObserver(() => {
  for (const img of document.querySelectorAll("img[data-capa-isbn]:not([data-na-fila])")) {
    img.dataset.naFila = "1";
    filaCapas.push(img);
  }
  proximaCapa();
}).observe(document.documentElement, { childList: true, subtree: true });

function capaIlustrada(p, alt) {
  const cor = CORES_CAPA[p.id % CORES_CAPA.length];
  const titulo = escapar(p.titulo);
  const descricao = alt ? `role="img" aria-label="${escapar(alt)}"` : `aria-hidden="true"`;
  if (p.tipo === "vinil" || p.tipo === "cd") {
    return `<div class="capa ${p.tipo}" style="background:${cor}" ${descricao}>
      <div class="disco"><span></span></div><span class="rotulo-capa">${titulo}</span></div>`;
  }
  if (p.tipo === "dvd") {
    return `<div class="capa dvd" style="background:${cor}" ${descricao}><div class="fita"></div><span class="titulo-capa">${titulo}</span></div>`;
  }
  if (p.tipo === "independente") {
    const fundo = CORES_GRAFITE[p.id % CORES_GRAFITE.length];
    return `<div class="capa livro" style="background:${fundo}" ${descricao}><span class="titulo-capa grafite" style="color:#1F1712">${titulo}</span></div>`;
  }
  return `<div class="capa livro" style="background:${cor}" ${descricao}><span class="titulo-capa">${titulo}</span></div>`;
}

export function descricaoEstado(p) {
  const partes = [ROTULOS.estado[p.estado]];
  if (p.selos && p.selos.length) partes.push(ROTULOS.selo[p.selos[0]].toLowerCase());
  return partes.join(" · ");
}

export function cartaoProduto(p) {
  produtosConhecidos.set(p.id, p);
  const esgotado = p.estoque <= 0;
  const desejado = estado.desejos.has(p.id);
  return `
    <article class="cartao-produto ${esgotado ? "esgotado" : ""}">
      <div class="position-relative">
        ${p.exemplar_unico && !esgotado ? `<span class="selo-unico">EXEMPLAR ÚNICO</span>` : ""}
        ${esgotado ? `<span class="selo-esgotado">ENCONTROU UM NOVO LEITOR</span>` : ""}
        ${capa(p)}
      </div>
      <div class="corpo">
        <span class="tipo">${escapar(ROTULOS.tipo[p.tipo])}</span>
        <h3><a href="/produto.html?id=${p.id}">${escapar(p.titulo)}</a></h3>
        <span class="autor">${escapar(p.autor)}</span>
        <span class="estado">${escapar(descricaoEstado(p))}</span>
        <div class="rodape-cartao">
          <strong>${reais(p.preco)}</strong>
          <button type="button" class="btn-desejo ${desejado ? "ativo" : ""}" data-desejo="${p.id}"
            aria-pressed="${desejado}" aria-label="${desejado ? "Remover da" : "Adicionar à"} lista de desejos: ${escapar(p.titulo)}">
            <i class="bi ${desejado ? "bi-heart-fill" : "bi-heart"}" aria-hidden="true"></i></button>
          ${esgotado ? "" : `<button type="button" class="btn btn-vinho btn-sm" data-adicionar="${p.id}" aria-label="Adicionar ao carrinho: ${escapar(p.titulo)}">Adicionar</button>`}
        </div>
      </div>
    </article>`;
}

// Botões ♥ e "Adicionar" dentro de um contêiner de cartões
export function ligarAcoesProdutos(raiz) {
  raiz.addEventListener("click", async (evento) => {
    const desejo = evento.target.closest("[data-desejo]");
    const adicionar = evento.target.closest("[data-adicionar]");
    if (desejo) {
      evento.preventDefault();
      await alternarDesejo(Number(desejo.dataset.desejo));
    } else if (adicionar) {
      evento.preventDefault();
      adicionar.disabled = true;
      await adicionarAoCarrinho(Number(adicionar.dataset.adicionar));
      adicionar.disabled = false;
    }
  });
}

function atualizarBotoesDesejo() {
  for (const botao of $$("[data-desejo]")) {
    const id = Number(botao.dataset.desejo);
    const ativo = estado.desejos.has(id);
    const p = produtosConhecidos.get(id);
    botao.classList.toggle("ativo", ativo);
    botao.setAttribute("aria-pressed", ativo);
    if (p && !botao.dataset.rotuloFixo) {
      botao.setAttribute("aria-label", `${ativo ? "Remover da" : "Adicionar à"} lista de desejos: ${p.titulo}`);
    }
    const icone = $("i", botao);
    if (icone) icone.className = `bi ${ativo ? "bi-heart-fill" : "bi-heart"}`;
  }
}

// ---- Lista de desejos ------------------------------------------------------

async function carregarDesejos() {
  estado.desejos.clear();
  if (!usuario()) return;
  try {
    const lista = await chamar("/api/desejos/desejos");
    for (const d of lista) estado.desejos.add(d.produto_id);
  } catch { /* lista indisponível: os corações ficam vazios */ }
  atualizarBotoesDesejo();
  emitir("desejos");
}

export function estaDesejado(id) { return estado.desejos.has(id); }

export async function alternarDesejo(id) {
  if (!usuario() && !(await abrirLogin({ motivo: "Entre para guardar itens na sua lista de desejos." }))) return;
  const p = produtosConhecidos.get(id);
  const nome = p ? `“${p.titulo}”` : "O item";
  try {
    if (estado.desejos.has(id)) {
      await chamar(`/api/desejos/desejos/${id}`, { metodo: "DELETE" });
      estado.desejos.delete(id);
      avisar(`${nome} saiu da sua lista de desejos.`, "info");
    } else {
      await chamar("/api/desejos/desejos", { metodo: "POST", corpo: { produto_id: id } });
      estado.desejos.add(id);
      const esgotado = p && p.estoque <= 0;
      avisar(esgotado
        ? `${nome} está na sua lista. Avisaremos quando chegar um exemplar.`
        : `${nome} está na sua lista de desejos.`, "info");
    }
    atualizarBotoesDesejo();
    emitir("desejos");
  } catch (erro) {
    if (erro.status !== 401) avisar(erro.message, "erro");
  }
}

// ---- Carrinho ----------------------------------------------------------------

export function lerCarrinhoLocal() {
  try {
    const itens = JSON.parse(localStorage.getItem(CHAVE_CARRINHO) || "[]");
    return Array.isArray(itens) ? itens.filter((i) => i && i.produto_id > 0 && i.quantidade > 0) : [];
  } catch {
    return [];
  }
}

export function gravarCarrinhoLocal(itens) {
  if (itens.length) localStorage.setItem(CHAVE_CARRINHO, JSON.stringify(itens));
  else localStorage.removeItem(CHAVE_CARRINHO);
  atualizarContadorCarrinho();
  emitir("carrinho");
}

async function buscarProduto(id) {
  if (produtosConhecidos.has(id)) return produtosConhecidos.get(id);
  const p = await api(`/api/catalogo/produtos/${id}`);
  produtosConhecidos.set(id, p);
  return p;
}

// Adiciona ao carrinho. O leitor logado reserva o exemplar na hora (Redis);
// o visitante guarda o item no navegador, sem reserva.
export async function adicionarAoCarrinho(id, quantidade = 1) {
  try {
    if (usuario()) {
      const carrinho = await chamar("/api/pedidos/carrinho/itens", {
        metodo: "POST", corpo: { produto_id: id, quantidade },
      });
      definirCarrinho(carrinho);
      const item = carrinho.itens.find((i) => i.produto_id === id);
      const titulo = item && item.produto ? item.produto.titulo : "Item";
      const prazo = item && item.reserva_expira_em ? ` Reservado para você até ${hora(item.reserva_expira_em)}.` : "";
      avisar(`“${titulo}” está no carrinho.${prazo}`, "sucesso",
        { link: { href: "/carrinho.html", texto: "Ver carrinho" } });
    } else {
      const p = await buscarProduto(id);
      if (p.estoque <= 0) throw new Error("Este exemplar acabou de encontrar um novo leitor.");
      const itens = lerCarrinhoLocal();
      const existente = itens.find((i) => i.produto_id === id);
      if (existente) {
        if (p.exemplar_unico) throw new Error("Este exemplar único já está no seu carrinho.");
        if (existente.quantidade + quantidade > p.estoque) throw new Error(`Restam apenas ${p.estoque} unidade(s).`);
        existente.quantidade += quantidade;
      } else {
        itens.push({ produto_id: id, quantidade: p.exemplar_unico ? 1 : quantidade });
      }
      gravarCarrinhoLocal(itens);
      avisar(`“${p.titulo}” está no carrinho. A reserva do exemplar acontece quando você entra na sua conta.`,
        "sucesso", { link: { href: "/carrinho.html", texto: "Ver carrinho" } });
    }
    return true;
  } catch (erro) {
    if (erro.status !== 401) avisar(erro.message, "erro");
    return false;
  }
}

// Atualiza o contador do cabeçalho e o aviso de reserva a partir do carrinho do servidor
export function definirCarrinho(carrinho) {
  const contador = $("#contador-carrinho");
  if (contador) contador.textContent = carrinho.itens.length || "";
  ajustarRotuloCarrinho(carrinho.itens.length);
  agendarAvisoReserva(carrinho.reserva_expira_em);
  emitir("carrinho", carrinho);
}

function ajustarRotuloCarrinho(quantidade) {
  const link = $("#link-carrinho");
  if (link) link.setAttribute("aria-label", `Carrinho, ${quantidade} ${quantidade === 1 ? "item" : "itens"}`);
}

export async function atualizarContadorCarrinho() {
  const contador = $("#contador-carrinho");
  if (!contador) return;
  if (!usuario()) {
    const n = lerCarrinhoLocal().length;
    contador.textContent = n || "";
    ajustarRotuloCarrinho(n);
    return;
  }
  try {
    const carrinho = await chamar("/api/pedidos/carrinho");
    contador.textContent = carrinho.itens.length || "";
    ajustarRotuloCarrinho(carrinho.itens.length);
    agendarAvisoReserva(carrinho.reserva_expira_em);
  } catch { /* contador fica como está */ }
}

// Aviso 10 minutos antes de a reserva do carrinho expirar
function agendarAvisoReserva(expiraEm) {
  clearTimeout(estado.temporizadorReserva);
  if (!expiraEm) return;
  const expira = new Date(expiraEm).getTime();
  const falta = expira - 10 * 60 * 1000 - Date.now();
  const mostrar = () => {
    if (sessionStorage.getItem(CHAVE_AVISO_RESERVA) === String(expira)) return;
    sessionStorage.setItem(CHAVE_AVISO_RESERVA, String(expira));
    avisar(`Seus exemplares estão reservados até ${hora(expiraEm)}. Finalize a compra para não perdê-los.`,
      "info", { titulo: "A reserva termina em breve", link: { href: "/carrinho.html", texto: "Ir para o carrinho" } });
  };
  if (expira <= Date.now()) return;
  if (falta <= 0) mostrar();
  else estado.temporizadorReserva = setTimeout(mostrar, Math.min(falta, 2 ** 31 - 1));
}

// Depois do login, o carrinho montado no navegador vai para o servidor e os exemplares são reservados
async function sincronizarCarrinho() {
  const itens = lerCarrinhoLocal();
  if (!itens.length) return;
  try {
    const carrinho = await chamar("/api/pedidos/carrinho/sincronizar", { metodo: "POST", corpo: { itens } });
    localStorage.removeItem(CHAVE_CARRINHO);
    for (const recusado of carrinho.nao_adicionados || []) {
      const p = produtosConhecidos.get(recusado.produto_id);
      avisar(recusado.mensagem, "erro", { titulo: p ? p.titulo : "Item não adicionado" });
    }
    definirCarrinho(carrinho);
  } catch (erro) {
    if (erro.status !== 401) avisar(`Não foi possível reservar os itens do carrinho: ${erro.message}`, "erro");
  }
}

// ---- Formatação ----------------------------------------------------------

export function hora(iso) {
  return new Date(iso).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
}

export function data(iso) {
  return new Date(iso).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit", year: "numeric" });
}

export const STATUS_TROCA_COR = {
  enviada: "cinza", em_analise: "dourado", contraproposta: "vinho", aceita: "verde",
  recusada: "cinza", recebida: "verde", concluida: "verde", cancelada: "cinza",
};

export const ehLivro = (tipo) => TIPOS_LIVRO.includes(tipo);

// ---- Endereço (checkout e proposta de troca) -----------------------------

const UFS = ["AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA",
  "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO"];

export function formularioEndereco(prefixo, v = {}) {
  const campo = (nome, rotulo, extra = "", col = "col-md-6") => `
    <div class="${col}">
      <label class="form-label" for="${prefixo}-${nome}">${rotulo}</label>
      <input class="form-control" id="${prefixo}-${nome}" name="${nome}" value="${escapar(v[nome] || "")}" ${extra}>
    </div>`;
  return `
    <div class="row g-3" data-endereco="${prefixo}">
      ${campo("destinatario", "Nome de quem recebe", 'required maxlength="120" autocomplete="name"', "col-md-7")}
      ${campo("telefone", "Telefone", 'required inputmode="tel" autocomplete="tel" placeholder="(38) 99999-0000"', "col-md-5")}
      ${campo("cep", "CEP", 'required inputmode="numeric" autocomplete="postal-code" placeholder="00000-000" maxlength="9"', "col-md-4")}
      ${campo("logradouro", "Rua / avenida", 'required maxlength="200" autocomplete="address-line1"', "col-md-8")}
      ${campo("numero", "Número", 'required maxlength="20"', "col-4 col-md-3")}
      ${campo("complemento", "Complemento <span class=\"texto-suave fw-normal\">(opcional)</span>", 'maxlength="100" autocomplete="address-line2"', "col-8 col-md-9")}
      ${campo("bairro", "Bairro", 'required maxlength="100"', "col-md-5")}
      ${campo("cidade", "Cidade", 'required maxlength="100" autocomplete="address-level2"', "col-8 col-md-5")}
      <div class="col-4 col-md-2">
        <label class="form-label" for="${prefixo}-uf">UF</label>
        <select class="form-select" id="${prefixo}-uf" name="uf" required>
          <option value="">—</option>
          ${UFS.map((uf) => `<option ${v.uf === uf ? "selected" : ""}>${uf}</option>`).join("")}
        </select>
      </div>
    </div>`;
}

export function lerEndereco(raiz) {
  const dados = {};
  for (const el of $$("input, select", raiz)) dados[el.name] = el.value.trim();
  if (!dados.complemento) dados.complemento = null;
  return dados;
}

export function resumoEndereco(e) {
  return `${e.logradouro}, ${e.numero}${e.complemento ? ` — ${e.complemento}` : ""}, ${e.bairro}, ${e.cidade}/${e.uf}`;
}

// Máscara simples de CEP (00000-000)
document.addEventListener("input", (evento) => {
  if (evento.target.name !== "cep") return;
  const d = evento.target.value.replace(/\D/g, "").slice(0, 8);
  evento.target.value = d.length > 5 ? `${d.slice(0, 5)}-${d.slice(5)}` : d;
});

// ---- Login, cadastro e "esqueci minha senha" ------------------------------

let loginAberto = null;

// Abre a janela de login. Resolve com true quando o leitor entrou e false se fechou a janela.
// Depois do login, a página continua de onde estava.
export function abrirLogin({ motivo = null, aba = "entrar" } = {}) {
  if (loginAberto) return loginAberto;
  loginAberto = new Promise((resolver) => {
    let entrou = false;
    const { el, modal } = abrirJanela(`
      <div class="modal-header">
        <h2 class="modal-title h5 mb-0"><span class="serifa">ALETHEIA</span> · <span id="titulo-login">Entrar</span></h2>
        <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Fechar"></button>
      </div>
      <div class="modal-body">
        ${motivo ? `<p class="aviso-demo mb-3"><i class="bi bi-info-circle"></i> ${escapar(motivo)}</p>` : ""}
        <ul class="nav nav-tabs mb-3" role="tablist">
          <li class="nav-item" role="presentation"><button class="nav-link" type="button" role="tab" data-aba="entrar">Entrar</button></li>
          <li class="nav-item" role="presentation"><button class="nav-link" type="button" role="tab" data-aba="cadastro">Criar conta</button></li>
        </ul>
        <div id="login-erro" class="alert alert-danger py-2 d-none" role="alert"></div>

        <form data-painel="entrar" novalidate>
          <div class="mb-3"><label class="form-label" for="l-email">E-mail</label>
            <input id="l-email" name="email" type="email" class="form-control" autocomplete="username" required></div>
          <div class="mb-2"><label class="form-label" for="l-senha">Senha</label>
            <input id="l-senha" name="senha" type="password" class="form-control" autocomplete="current-password" required></div>
          <p class="mb-3"><button type="button" class="btn btn-link p-0 small" data-aba="esqueci">Esqueci minha senha</button></p>
          <button class="btn btn-vinho w-100" type="submit">Entrar</button>
        </form>

        <form data-painel="cadastro" novalidate>
          <div class="mb-3"><label class="form-label" for="c-nome">Nome</label>
            <input id="c-nome" name="nome" class="form-control" autocomplete="name" maxlength="120" required></div>
          <div class="mb-3"><label class="form-label" for="c-email">E-mail</label>
            <input id="c-email" name="email" type="email" class="form-control" autocomplete="email" required></div>
          <div class="mb-3"><label class="form-label" for="c-senha">Senha</label>
            <input id="c-senha" name="senha" type="password" class="form-control" autocomplete="new-password" minlength="8" required aria-describedby="c-senha-ajuda">
            <div id="c-senha-ajuda" class="form-text">Pelo menos 8 caracteres.</div></div>
          <p class="small texto-suave">Endereço e telefone são pedidos só na primeira compra.</p>
          <button class="btn btn-vinho w-100" type="submit">Criar conta</button>
        </form>

        <form data-painel="esqueci" novalidate>
          <p>Informe o e-mail da sua conta. Enviaremos um link para criar uma nova senha.</p>
          <div class="mb-3"><label class="form-label" for="e-email">E-mail</label>
            <input id="e-email" name="email" type="email" class="form-control" autocomplete="email" required></div>
          <div id="esqueci-ok" class="alert alert-success py-2 d-none" role="status"></div>
          <button class="btn btn-vinho w-100" type="submit">Enviar link</button>
          <p class="mt-3 mb-0 text-center"><button type="button" class="btn btn-link p-0" data-aba="entrar">Voltar para o login</button></p>
        </form>
      </div>`, { tamanho: "", classe: "janela-login" });

    const erro = $("#login-erro", el);
    const titulos = { entrar: "Entrar", cadastro: "Criar conta", esqueci: "Nova senha" };
    function mostrarAba(nome) {
      erro.classList.add("d-none");
      $("#titulo-login", el).textContent = titulos[nome];
      for (const f of $$("[data-painel]", el)) f.classList.toggle("d-none", f.dataset.painel !== nome);
      for (const b of $$(".nav-link[data-aba]", el)) {
        const ativo = b.dataset.aba === nome;
        b.classList.toggle("active", ativo);
        b.setAttribute("aria-selected", ativo);
      }
      $("[data-painel]:not(.d-none) input", el).focus();
    }
    el.addEventListener("click", (e) => {
      const b = e.target.closest("[data-aba]");
      if (b) mostrarAba(b.dataset.aba);
    });
    el.addEventListener("shown.bs.modal", () => mostrarAba(aba));

    function falhar(mensagem) {
      erro.textContent = mensagem;
      erro.classList.remove("d-none");
    }

    async function enviar(form, executar) {
      if (!form.checkValidity()) {
        form.reportValidity();
        return;
      }
      const botao = $("button[type=submit]", form);
      botao.disabled = true;
      erro.classList.add("d-none");
      try {
        await executar(Object.fromEntries(new FormData(form)));
      } catch (e) {
        falhar(e.message);
      } finally {
        botao.disabled = false;
      }
    }

    $("[data-painel=entrar]", el).addEventListener("submit", (e) => {
      e.preventDefault();
      enviar(e.target, async (dados) => {
        const resposta = await api("/api/usuarios/login", { metodo: "POST", corpo: dados });
        entrou = true;
        await iniciarSessao(resposta);
        modal.hide();
        avisar(`Olá, ${resposta.usuario.nome.split(" ")[0]}!`, "info");
      });
    });
    $("[data-painel=cadastro]", el).addEventListener("submit", (e) => {
      e.preventDefault();
      enviar(e.target, async (dados) => {
        const resposta = await api("/api/usuarios/cadastro", { metodo: "POST", corpo: dados });
        entrou = true;
        await iniciarSessao(resposta);
        modal.hide();
        avisar("Conta criada. Que bom ter você por aqui!", "info", { titulo: "Bem-vindo(a) ao sebo" });
      });
    });
    $("[data-painel=esqueci]", el).addEventListener("submit", (e) => {
      e.preventDefault();
      enviar(e.target, async (dados) => {
        const resposta = await api("/api/usuarios/senha/esqueci", { metodo: "POST", corpo: dados });
        const ok = $("#esqueci-ok", el);
        ok.textContent = resposta.mensagem;
        ok.classList.remove("d-none");
      });
    });

    el.addEventListener("hidden.bs.modal", () => {
      loginAberto = null;
      resolver(entrou);
    });
  });
  return loginAberto;
}

async function iniciarSessao(resposta) {
  sessao.gravar({ token: resposta.access_token, expira_em: resposta.expira_em, usuario: resposta.usuario });
  montarCabecalho();
  ligarTempoReal();
  await Promise.all([sincronizarCarrinho(), carregarDesejos()]);
  await atualizarContadorCarrinho();
  emitir("sessao", resposta.usuario);
}

// Atualiza os dados guardados (por exemplo, depois de mudar o nome)
export function atualizarSessao(resposta) {
  sessao.gravar({ token: resposta.access_token, expira_em: resposta.expira_em, usuario: resposta.usuario });
  montarCabecalho();
}

function encerrarSessao() {
  sessao.apagar();
  if (estado.conexao) { estado.conexao.encerrar(); estado.conexao = null; }
  estado.desejos.clear();
  clearTimeout(estado.temporizadorReserva);
  montarCabecalho();
  atualizarContadorCarrinho();
  atualizarBotoesDesejo();
  emitir("sessao", null);
}

// "Sair" apaga o token guardado no navegador
export function sair() {
  encerrarSessao();
  avisar("Você saiu da sua conta.", "info");
}

// ---- Notificações em tempo real -------------------------------------------

export function linkNotificacao(n) {
  switch (n.ref_tipo) {
    case "pedido": return `/minha-conta.html?aba=pedidos#pedido-${n.ref_id}`;
    case "troca": return `/minha-conta.html?aba=trocas#troca-${n.ref_id}`;
    case "credito": return "/minha-conta.html?aba=credito";
    case "produto": return `/produto.html?id=${n.ref_id}`;
    default: return "/minha-conta.html?aba=notificacoes";
  }
}

function mostrarNaoLidas(n) {
  estado.naoLidas = n;
  const contador = $("#contador-notificacoes");
  if (contador) contador.textContent = n || "";
  const botao = $("#botao-notificacoes");
  if (botao) botao.setAttribute("aria-label", n ? `Notificações, ${n} não lidas` : "Notificações");
}

function ligarTempoReal() {
  const atual = sessao.ler();
  if (!atual || estado.conexao) return;
  estado.conexao = conectarNotificacoes({
    token: atual.token,
    aoMudarEstado(ligado) {
      const indicador = $("#indicador-tempo-real");
      if (indicador) {
        indicador.classList.toggle("ligado", ligado);
        indicador.title = ligado ? "Avisos em tempo real ativos" : "Reconectando os avisos…";
      }
    },
    aoReceber(mensagem) {
      if ("nao_lidas" in mensagem) mostrarNaoLidas(mensagem.nao_lidas);
      if (mensagem.tipo !== "notificacao") return;
      const n = mensagem.notificacao;
      avisar(n.mensagem, "info", { titulo: n.titulo, link: { href: linkNotificacao(n), texto: "Ver" } });
      if (n.ref_tipo === "pedido" || n.ref_tipo === "troca") atualizarContadorCarrinho();
      emitir("notificacao", n);
    },
  });
}

async function carregarPainelNotificacoes() {
  const lista = $("#lista-notificacoes");
  lista.innerHTML = `<p class="p-3 mb-0 texto-suave">Carregando…</p>`;
  try {
    const pagina = await chamar("/api/notificacoes/notificacoes?por_pagina=8");
    mostrarNaoLidas(pagina.nao_lidas);
    lista.innerHTML = pagina.itens.length
      ? pagina.itens.map((n) => `
        <a class="notificacao ${n.lida_em ? "" : "nao-lida"}" href="${escapar(linkNotificacao(n))}" data-notificacao="${n.id}">
          <strong class="d-block">${escapar(n.titulo)}</strong>
          <span class="d-block small">${escapar(n.mensagem)}</span>
          <small>${escapar(data(n.criado_em))} · ${escapar(hora(n.criado_em))}</small>
        </a>`).join("")
      : `<p class="p-3 mb-0 texto-suave">Nenhuma notificação por enquanto.</p>`;
  } catch (erro) {
    lista.innerHTML = `<p class="p-3 mb-0 text-danger">${escapar(erro.message)}</p>`;
  }
}

// ---- Cabeçalho e rodapé ---------------------------------------------------

const CATEGORIAS = [
  ["livros", "Livros", "/catalogo.html?tipo=livro_novo&tipo=livro_usado&tipo=independente"],
  ["vinil", "Vinis", "/catalogo.html?tipo=vinil"],
  ["cd", "CDs", "/catalogo.html?tipo=cd"],
  ["dvd", "DVDs", "/catalogo.html?tipo=dvd"],
  ["independente", "Autores independentes", "/catalogo.html?tipo=independente"],
  ["trocas", "Trocas", "/trocas.html"],
  ["sobre", "Sobre nós", "/sobre.html"],
];
let paginaAtiva = null;

function montarCabecalho() {
  const topo = $("#topo");
  if (!topo) return;
  const u = usuario();
  const busca = new URLSearchParams(location.search).get("busca") || "";
  topo.innerHTML = `
    <a class="pular-conteudo" href="#conteudo">Ir para o conteúdo</a>
    <header class="cabecalho">
      <div class="largura cabecalho-linha">
        <a href="/" class="logo" aria-label="Aletheia Sebo, página inicial">
          <span class="logo-nome">ALETHEIA</span><span class="logo-sub">— SEBO —</span>
        </a>
        <form class="busca" role="search" action="/catalogo.html">
          <label for="busca-topo" class="visually-hidden">Buscar no acervo</label>
          <input id="busca-topo" name="busca" type="search" placeholder="Buscar por título, autor, artista..." value="${escapar(busca)}">
          <button type="submit" aria-label="Buscar"><i class="bi bi-search" aria-hidden="true"></i></button>
        </form>
        <nav class="acoes" aria-label="Sua conta">
          <a href="/minha-conta.html?aba=desejos" class="acao" id="link-desejos" aria-label="Lista de desejos"><i class="bi bi-heart" aria-hidden="true"></i></a>
          ${u ? `
          <div class="dropdown">
            <button class="acao" id="botao-notificacoes" type="button" data-bs-toggle="dropdown" data-bs-auto-close="outside" aria-expanded="false" aria-label="Notificações">
              <i class="bi bi-bell" aria-hidden="true"></i><span class="contador" id="contador-notificacoes"></span>
              <span class="tempo-real" id="indicador-tempo-real" title="Reconectando os avisos…"></span>
            </button>
            <div class="dropdown-menu dropdown-menu-end painel-notificacoes">
              <div class="cabeca"><strong>Notificações</strong>
                <button type="button" class="btn btn-link btn-sm p-0" id="marcar-lidas">Marcar todas como lidas</button></div>
              <div class="lista" id="lista-notificacoes"></div>
              <a class="d-block text-center p-2 small" href="/minha-conta.html?aba=notificacoes">Ver todas</a>
            </div>
          </div>` : ""}
          <a href="/carrinho.html" class="acao" id="link-carrinho" aria-label="Carrinho">
            <i class="bi bi-bag" aria-hidden="true"></i><span class="contador" id="contador-carrinho"></span></a>
          ${u ? `
          <div class="dropdown menu-usuario">
            <button class="dropdown-toggle" type="button" data-bs-toggle="dropdown" aria-expanded="false">
              <i class="bi bi-person-circle" aria-hidden="true"></i> ${escapar(u.nome.split(" ")[0])}</button>
            <ul class="dropdown-menu dropdown-menu-end">
              <li><a class="dropdown-item" href="/minha-conta.html?aba=pedidos">Meus pedidos</a></li>
              <li><a class="dropdown-item" href="/minha-conta.html?aba=trocas">Minhas trocas</a></li>
              <li><a class="dropdown-item" href="/minha-conta.html?aba=desejos">Lista de desejos</a></li>
              <li><a class="dropdown-item" href="/minha-conta.html?aba=credito">Crédito</a></li>
              <li><a class="dropdown-item" href="/minha-conta.html?aba=dados">Meus dados</a></li>
              ${u.papel === "admin" ? `<li><hr class="dropdown-divider"></li><li><a class="dropdown-item" href="/admin/">Painel administrativo</a></li>` : ""}
              <li><hr class="dropdown-divider"></li>
              <li><button class="dropdown-item" type="button" id="botao-sair">Sair</button></li>
            </ul>
          </div>` : `<button type="button" class="botao-entrar" id="botao-entrar">Entrar</button>`}
        </nav>
      </div>
      <div class="categorias">
        <nav class="largura" aria-label="Categorias">
          ${CATEGORIAS.map(([chave, nome, href]) => `<a href="${href}" class="${paginaAtiva === chave ? "ativo" : ""}" ${paginaAtiva === chave ? 'aria-current="page"' : ""}>${nome}</a>`).join("")}
        </nav>
      </div>
    </header>`;

  const entrar = $("#botao-entrar");
  if (entrar) entrar.onclick = () => abrirLogin();
  const botaoSair = $("#botao-sair");
  if (botaoSair) botaoSair.onclick = sair;
  $("#link-desejos").addEventListener("click", async (e) => {
    if (usuario()) return;
    e.preventDefault();
    if (await abrirLogin({ motivo: "Entre para ver a sua lista de desejos." })) location.href = "/minha-conta.html?aba=desejos";
  });
  const sino = $("#botao-notificacoes");
  if (sino) {
    sino.addEventListener("show.bs.dropdown", carregarPainelNotificacoes);
    $("#marcar-lidas").onclick = async () => {
      try {
        await chamar("/api/notificacoes/notificacoes/lidas", { metodo: "POST" });
        mostrarNaoLidas(0);
        $$(".notificacao.nao-lida").forEach((a) => a.classList.remove("nao-lida"));
      } catch (erro) { avisar(erro.message, "erro"); }
    };
    $("#lista-notificacoes").addEventListener("click", (e) => {
      const a = e.target.closest("[data-notificacao]");
      if (!a || !a.classList.contains("nao-lida")) return;
      // Marca como lida sem atrasar a navegação
      fetch(`/api/notificacoes/notificacoes/${a.dataset.notificacao}/lida`, {
        method: "POST", headers: { Authorization: `Bearer ${sessao.ler()?.token}` }, keepalive: true,
      });
    });
    mostrarNaoLidas(estado.naoLidas);
    if (estado.conexao) $("#indicador-tempo-real").classList.add("ligado");
  }
}

function montarRodape() {
  const rodape = $("#rodape");
  if (!rodape) return;
  rodape.innerHTML = `
    <footer class="rodape">
      <div class="largura py-5 d-flex flex-wrap gap-4 justify-content-between">
        <div style="max-width: 22rem">
          <span class="logo-nome">ALETHEIA — SEBO</span>
          <p class="frase mt-2 mb-0" style="color: var(--papel-escuro)">Histórias não terminam quando alguém fecha um livro.</p>
        </div>
        <nav class="d-flex flex-column gap-2" aria-label="Institucional">
          <a href="/sobre.html">Sobre nós</a>
          <a href="/trocas.html">Como funciona a troca</a>
          <a href="mailto:${escapar(LOJA.email)}">Contato</a>
          <a href="https://www.instagram.com/${escapar(LOJA.instagram)}/" class="fw-semibold d-inline-flex align-items-center gap-2 mt-1" rel="noopener" target="_blank">
            <i class="bi bi-instagram fs-5" aria-hidden="true"></i>@${escapar(LOJA.instagram)}<span class="visually-hidden"> no Instagram (abre em nova aba)</span></a>
        </nav>
        <p class="mb-0 small" style="max-width: 20rem; color: #C9D3C5">
          Sebo virtual em ${escapar(LOJA.cidade)}. Envios pelos Correios para todo o Brasil.</p>
      </div>
      <div class="rodape-baixo"><p class="largura py-3 mb-0">Projeto desenvolvido como trabalho final da disciplina de Sistemas Distribuídos.</p></div>
    </footer>`;
}

// ---- Início de cada página -------------------------------------------------

export function iniciarPagina({ ativo = null } = {}) {
  paginaAtiva = ativo;
  if (!$("#avisos")) {
    document.body.insertAdjacentHTML("beforeend",
      `<div class="toast-container position-fixed bottom-0 end-0 p-3" id="avisos" aria-live="polite"></div>`);
  }
  montarCabecalho();
  montarRodape();
  if (usuario()) {
    ligarTempoReal();
    carregarDesejos();
  }
  atualizarContadorCarrinho();

  // Login ou saída em outra aba
  window.addEventListener("storage", (e) => {
    if (e.key === "aletheia.site") location.reload();
    if (e.key === CHAVE_CARRINHO && !usuario()) atualizarContadorCarrinho();
  });
  return usuario();
}
