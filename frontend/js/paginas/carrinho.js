// Carrinho e checkout (endereço → pagamento simulado → confirmação).
//
// Visitante: os itens ficam no navegador, sem reserva. Ao finalizar, o login é
// pedido; depois dele, o carrinho vai para o servidor e os exemplares são reservados.
// Leitor logado: carrinho e reservas vêm do serviço de pedidos (Redis).

import { api, escapar, reais } from "/js/api.js";
import {
  iniciarPagina, usuario, chamar, abrirLogin, avisar, confirmar, capa, registrarProdutos,
  lerCarrinhoLocal, gravarCarrinhoLocal, definirCarrinho, atualizarContadorCarrinho,
  formularioEndereco, lerEndereco, resumoEndereco, hora, $, $$,
} from "/js/site.js";

iniciarPagina();

const vista = $("#vista");
const COMPRAVEIS = new Set(["reservado", "disponivel"]);
const CLASSE_SITUACAO = {
  reservado: "ok", disponivel: "ok", reserva_expirada: "alerta", reservado_por_outro: "alerta",
  aguardando_troca: "alerta", estoque_insuficiente: "alerta", vendido: "erro", esgotado: "erro", indisponivel: "erro",
};
const RISCADOS = new Set(["vendido", "esgotado", "indisponivel"]);

let carrinho = null;
let relogio = null;

function definirCabecalho(titulo, frase) {
  $("#titulo-pagina").textContent = titulo;
  $("#frase-pagina").textContent = frase;
  document.title = `${titulo} — Aletheia Sebo`;
}

function vazio() {
  vista.innerHTML = `
    <div class="vazio caixa">
      <i class="bi bi-bag fs-1" aria-hidden="true"></i>
      <span class="frase mt-2">Não deixe uma boa história parada na estante.</span>
      Seu carrinho está vazio. <a href="/catalogo.html">Explorar o acervo</a>
    </div>`;
}

// ---- Carrinho do visitante --------------------------------------------------

async function carrinhoVisitante() {
  const locais = lerCarrinhoLocal();
  if (!locais.length) return { itens: [], subtotal: 0 };
  const itens = await Promise.all(locais.map(async (i) => {
    try {
      const p = await api(`/api/catalogo/produtos/${i.produto_id}`);
      registrarProdutos([p]);
      const situacao = p.estoque <= 0 ? "vendido" : p.estoque < i.quantidade ? "estoque_insuficiente" : "disponivel";
      return {
        produto_id: p.id, produto: p, quantidade: i.quantidade, situacao,
        mensagem: situacao === "vendido" ? "Este exemplar acabou de encontrar um novo leitor."
          : situacao === "estoque_insuficiente" ? `Restam apenas ${p.estoque} unidade(s).` : null,
        subtotal: p.preco * i.quantidade,
      };
    } catch (erro) {
      if (erro.status !== 404) throw erro;
      return { produto_id: i.produto_id, produto: null, quantidade: i.quantidade, situacao: "indisponivel",
        mensagem: "Este item não está mais no acervo.", subtotal: 0 };
    }
  }));
  const subtotal = itens.filter((i) => COMPRAVEIS.has(i.situacao)).reduce((s, i) => s + i.subtotal, 0);
  return { itens, subtotal };
}

// ---- Exibição do carrinho -------------------------------------------------

function textoSituacao(item, logado) {
  if (item.mensagem) return item.mensagem;
  if (item.situacao === "reservado") return `Reservado para você${item.reserva_expira_em ? ` até ${hora(item.reserva_expira_em)}` : ""}.`;
  if (item.situacao === "disponivel") return logado || !item.produto?.exemplar_unico ? "Disponível." : "Disponível. A reserva começa quando você entrar.";
  return "";
}

function linhaItem(item, logado) {
  const p = item.produto || { id: item.produto_id, titulo: "Item removido", autor: "", tipo: "livro_usado", fotos: [], exemplar_unico: true, estoque: 0, preco: 0 };
  const riscado = RISCADOS.has(item.situacao);
  const qtdEditavel = item.produto && !p.exemplar_unico && p.estoque > 0;
  return `
    <div class="item-carrinho ${riscado ? "indisponivel" : ""}" data-item="${item.produto_id}">
      <a href="/produto.html?id=${p.id}" tabindex="-1" aria-hidden="true">${capa(p)}</a>
      <div>
        <a href="/produto.html?id=${p.id}" class="titulo-item fw-semibold text-decoration-none" style="color: var(--tinta)">${escapar(p.titulo)}</a>
        <div class="small texto-suave">${escapar(p.autor)}${p.exemplar_unico ? " · exemplar único" : ""}</div>
        <div class="situacao ${CLASSE_SITUACAO[item.situacao]} mt-1">
          <i class="bi ${CLASSE_SITUACAO[item.situacao] === "ok" ? "bi-check-circle" : "bi-exclamation-circle"}" aria-hidden="true"></i>
          ${escapar(textoSituacao(item, logado))}</div>
        <div class="d-flex align-items-center gap-2 mt-2">
          ${qtdEditavel ? `
            <label class="small texto-suave" for="qtd-${p.id}">Qtd.</label>
            <select class="form-select form-select-sm w-auto" id="qtd-${p.id}" data-quantidade="${p.id}">
              ${Array.from({ length: Math.min(Math.max(p.estoque, item.quantidade), 10) }, (_, i) => `<option ${i + 1 === item.quantidade ? "selected" : ""}>${i + 1}</option>`).join("")}
            </select>` : `<span class="small texto-suave">Qtd. ${item.quantidade}</span>`}
          <button type="button" class="btn btn-link btn-sm text-danger p-0 ms-2" data-remover="${item.produto_id}" aria-label="Remover ${escapar(p.titulo)} do carrinho">Remover</button>
        </div>
      </div>
      <strong class="text-nowrap">${reais(item.subtotal || p.preco * item.quantidade)}</strong>
    </div>`;
}

function iniciarRelogio(expiraEm) {
  clearInterval(relogio);
  const el = $("#relogio-reserva");
  if (!expiraEm || !el) return;
  const fim = new Date(expiraEm).getTime();
  const atualizar = () => {
    const resta = Math.max(0, Math.round((fim - Date.now()) / 1000));
    const min = Math.floor(resta / 60);
    el.textContent = `${String(min).padStart(2, "0")}:${String(resta % 60).padStart(2, "0")}`;
    el.setAttribute("aria-label", `${min} minutos restantes`);
    if (resta === 0) {
      clearInterval(relogio);
      mostrarCarrinho();
    }
  };
  atualizar();
  relogio = setInterval(atualizar, 1000);
}

async function mostrarCarrinho() {
  definirCabecalho("Carrinho", "Sua próxima história está quase chegando.");
  const logado = Boolean(usuario());
  try {
    carrinho = logado ? await chamar("/api/pedidos/carrinho") : await carrinhoVisitante();
  } catch (erro) {
    vista.innerHTML = `<div class="alert alert-warning">${escapar(erro.message)}</div>`;
    return;
  }
  if (logado) definirCarrinho(carrinho);
  if (!carrinho.itens.length) return vazio();

  const expirados = carrinho.itens.some((i) => i.situacao === "reserva_expirada");
  const problemas = carrinho.itens.filter((i) => !COMPRAVEIS.has(i.situacao));
  vista.innerHTML = `
    <div class="row g-4">
      <div class="col-lg-8">
        ${logado && carrinho.aviso ? `
          <div class="aviso-reserva mb-3">
            <i class="bi bi-hourglass-split fs-3" style="color: var(--vinho)" aria-hidden="true"></i>
            <p class="mb-0 flex-fill">${escapar(carrinho.aviso)}</p>
            <span class="relogio" id="relogio-reserva" role="timer"></span>
          </div>` : ""}
        ${!logado ? `
          <div class="aviso-reserva mb-3">
            <i class="bi bi-info-circle fs-4" style="color: var(--madeira)" aria-hidden="true"></i>
            <p class="mb-0">Os exemplares ainda não estão reservados. Ao finalizar a compra, você entra na sua conta e eles ficam reservados para você.</p>
          </div>` : ""}
        ${expirados ? `
          <div class="alert alert-warning d-flex flex-wrap align-items-center gap-2">
            <span class="flex-fill">A reserva de alguns exemplares expirou. Confirme se eles continuam disponíveis.</span>
            <button type="button" class="btn btn-sm btn-vinho" id="confirmar-disponibilidade">Confirmar disponibilidade</button>
          </div>` : ""}
        <div class="caixa py-2">${carrinho.itens.map((i) => linhaItem(i, logado)).join("")}</div>
        <button type="button" class="btn btn-link btn-sm mt-2 p-0 texto-suave" id="esvaziar">Esvaziar carrinho</button>
      </div>
      <aside class="col-lg-4">
        <div class="caixa resumo">
          <h2 class="h5">Resumo</h2>
          <dl>
            <dt class="fw-normal">Subtotal</dt><dd>${reais(carrinho.subtotal)}</dd>
            <dt class="fw-normal texto-suave">Frete</dt><dd class="texto-suave small">no próximo passo</dd>
          </dl>
          ${problemas.length && !expirados ? `<p class="small text-danger mt-3 mb-0" id="motivo-bloqueio">Remova os itens indisponíveis para continuar.</p>` : ""}
          ${expirados ? `<p class="small text-danger mt-3 mb-0" id="motivo-bloqueio">Confirme a disponibilidade dos itens para continuar.</p>` : ""}
          <button type="button" class="btn btn-vinho btn-lg w-100 mt-3" id="finalizar" ${problemas.length ? 'disabled aria-describedby="motivo-bloqueio"' : ""}>Finalizar compra</button>
          <a href="/catalogo.html" class="btn btn-link w-100 mt-1">Continuar explorando</a>
        </div>
      </aside>
    </div>`;
  iniciarRelogio(logado ? carrinho.reserva_expira_em : null);
}

// ---- Ações no carrinho ----------------------------------------------------

async function executar(acao) {
  try {
    await acao();
  } catch (erro) {
    if (erro.status !== 401) avisar(erro.message, "erro");
  }
  await mostrarCarrinho();
}

vista.addEventListener("change", (e) => {
  const sel = e.target.closest("[data-quantidade]");
  if (!sel) return;
  const id = Number(sel.dataset.quantidade);
  const quantidade = Number(sel.value);
  executar(async () => {
    if (usuario()) {
      await chamar(`/api/pedidos/carrinho/itens/${id}`, { metodo: "PUT", corpo: { quantidade } });
    } else {
      gravarCarrinhoLocal(lerCarrinhoLocal().map((i) => (i.produto_id === id ? { ...i, quantidade } : i)));
    }
  });
});

vista.addEventListener("click", async (e) => {
  const remover = e.target.closest("[data-remover]");
  if (remover) {
    const id = Number(remover.dataset.remover);
    return executar(async () => {
      if (usuario()) await chamar(`/api/pedidos/carrinho/itens/${id}`, { metodo: "DELETE" });
      else gravarCarrinhoLocal(lerCarrinhoLocal().filter((i) => i.produto_id !== id));
      avisar("Item removido do carrinho.", "info");
    });
  }
  if (e.target.closest("#esvaziar")) {
    if (!(await confirmar("Esvaziar o carrinho? As reservas dos exemplares serão liberadas.", { botao: "Esvaziar", perigo: true }))) return;
    return executar(async () => {
      if (usuario()) await chamar("/api/pedidos/carrinho", { metodo: "DELETE" });
      else gravarCarrinhoLocal([]);
    });
  }
  if (e.target.closest("#confirmar-disponibilidade")) {
    return executar(async () => {
      const novo = await chamar("/api/pedidos/carrinho/reservar", { metodo: "POST" });
      const ainda = novo.itens.filter((i) => !COMPRAVEIS.has(i.situacao)).length;
      avisar(ainda ? "Alguns itens não puderam ser reservados." : "Itens reservados novamente.", ainda ? "erro" : "sucesso");
    });
  }
  if (e.target.closest("#finalizar")) {
    if (!usuario()) {
      const entrou = await abrirLogin({ motivo: "Entre para finalizar a compra. Seus exemplares ficam reservados assim que você entrar." });
      if (!entrou) return;
      await mostrarCarrinho();
      // Continua para o checkout se todos os itens puderam ser reservados
      if (carrinho.itens.length && carrinho.itens.every((i) => COMPRAVEIS.has(i.situacao))) location.hash = "checkout";
      return;
    }
    location.hash = "checkout";
  }
});

// ---- Checkout -------------------------------------------------------------------

const checkout = { enderecos: [], enderecoId: null, saldo: 0, usarCredito: false, etapa: 1 };

function valores() {
  const endereco = checkout.enderecos.find((e) => e.id === checkout.enderecoId);
  const frete = endereco ? endereco.frete : null;
  const total = carrinho.subtotal + (frete || 0);
  const credito = checkout.usarCredito ? Math.min(checkout.saldo, total) : 0;
  return { frete, total, credito, aPagar: Math.round((total - credito) * 100) / 100 };
}

function resumoCheckout() {
  const v = valores();
  return `
    <div class="caixa resumo">
      <h2 class="h5">Resumo do pedido</h2>
      <ul class="list-unstyled small mb-3">
        ${carrinho.itens.map((i) => `<li class="d-flex justify-content-between gap-2 py-1"><span>${escapar(i.produto.titulo)}${i.quantidade > 1 ? ` × ${i.quantidade}` : ""}</span><span>${reais(i.subtotal)}</span></li>`).join("")}
      </ul>
      <dl>
        <dt class="fw-normal">Subtotal</dt><dd>${reais(carrinho.subtotal)}</dd>
        <dt class="fw-normal">Frete</dt><dd>${v.frete === null ? "—" : reais(v.frete)}</dd>
        ${v.credito ? `<dt class="fw-normal" style="color: var(--verde-medio)">Crédito de troca</dt><dd style="color: var(--verde-medio)">− ${reais(v.credito)}</dd>` : ""}
        <dt class="total">Total a pagar</dt><dd class="total">${reais(v.aPagar)}</dd>
      </dl>
      ${carrinho.reserva_expira_em ? `<p class="small texto-suave mt-3 mb-0"><i class="bi bi-hourglass-split" aria-hidden="true"></i> Reservado até ${hora(carrinho.reserva_expira_em)}.</p>` : ""}
    </div>`;
}

function etapas() {
  const nomes = ["Endereço", "Pagamento", "Confirmação"];
  return `<ol class="etapas" aria-label="Etapas da compra">${nomes.map((n, i) => {
    const classe = i + 1 < checkout.etapa ? "feita" : i + 1 === checkout.etapa ? "atual" : "";
    return `<li class="${classe}" ${i + 1 === checkout.etapa ? 'aria-current="step"' : ""}>${n}</li>`;
  }).join("")}</ol>`;
}

function blocoEndereco() {
  const lista = checkout.enderecos;
  return `
    <section class="caixa mb-3" aria-labelledby="t-endereco">
      <h2 class="h5" id="t-endereco">Para onde enviamos?</h2>
      ${lista.length ? `
        <fieldset class="d-grid gap-2 mb-3"><legend class="visually-hidden">Endereços salvos</legend>
          ${lista.map((e) => `
            <label class="opcao"><div class="d-flex gap-2">
              <input class="form-check-input mt-1" type="radio" name="endereco" value="${e.id}" ${e.id === checkout.enderecoId ? "checked" : ""}>
              <div class="flex-fill"><strong>${escapar(e.destinatario)}</strong><br><span class="small">${escapar(resumoEndereco(e))} · CEP ${escapar(e.cep.replace(/(\d{5})(\d{3})/, "$1-$2"))}</span></div>
              <span class="small text-nowrap">Frete ${reais(e.frete)}</span></div></label>`).join("")}
          <label class="opcao"><div class="d-flex gap-2">
            <input class="form-check-input mt-1" type="radio" name="endereco" value="novo" ${checkout.enderecoId === "novo" ? "checked" : ""}>
            <span>Cadastrar um novo endereço</span></div></label>
        </fieldset>` : `<p class="texto-suave">Na primeira compra, informe o endereço de entrega. Ele fica salvo para as próximas.</p>`}
      <form id="form-endereco" class="${lista.length && checkout.enderecoId !== "novo" ? "d-none" : ""}" novalidate>
        ${formularioEndereco("novo")}
      </form>
      <p class="small texto-suave mt-3 mb-0"><i class="bi bi-truck" aria-hidden="true"></i> Envio pelos Correios. Frete fixo por região: mesma cidade do sebo, mesmo estado ou outros estados.</p>
      <button type="button" class="btn btn-vinho mt-3" id="ir-pagamento">Continuar para o pagamento</button>
    </section>`;
}

function blocoPagamento() {
  const v = valores();
  const endereco = checkout.enderecos.find((e) => e.id === checkout.enderecoId);
  return `
    <section class="caixa mb-3">
      <div class="d-flex justify-content-between gap-2"><div><h2 class="h6 mb-1">Entrega</h2>
        <p class="small mb-0">${escapar(endereco.destinatario)} · ${escapar(resumoEndereco(endereco))}</p></div>
        <button type="button" class="btn btn-link btn-sm p-0" id="voltar-endereco">Alterar</button></div>
    </section>
    <section class="caixa mb-3" aria-labelledby="t-pagamento">
      <h2 class="h5" id="t-pagamento">Pagamento</h2>
      ${checkout.saldo > 0 ? `
        <div class="form-check form-switch mb-3">
          <input class="form-check-input" type="checkbox" role="switch" id="usar-credito" ${checkout.usarCredito ? "checked" : ""}>
          <label class="form-check-label" for="usar-credito">Usar crédito de troca <span class="texto-suave">(saldo ${reais(checkout.saldo)})</span></label>
        </div>` : ""}
      <div id="formas-pagamento" class="${v.aPagar <= 0 ? "d-none" : ""}">
        <fieldset class="d-grid gap-2"><legend class="visually-hidden">Forma de pagamento</legend>
          <label class="opcao"><div class="d-flex gap-2 align-items-center">
            <input class="form-check-input mt-0" type="radio" name="metodo" value="pix" checked> <i class="bi bi-qr-code" aria-hidden="true"></i> Pix</div></label>
          <label class="opcao"><div class="d-flex gap-2 align-items-center">
            <input class="form-check-input mt-0" type="radio" name="metodo" value="cartao"> <i class="bi bi-credit-card" aria-hidden="true"></i> Cartão de crédito</div>
            <div class="mt-2 d-none" id="campo-cartao">
              <label class="form-label small" for="numero-cartao">Número do cartão</label>
              <input class="form-control" id="numero-cartao" inputmode="numeric" autocomplete="off" placeholder="4111 1111 1111 1111" maxlength="23">
            </div></label>
        </fieldset>
        <p class="aviso-demo mt-3 mb-0"><i class="bi bi-cone-striped" aria-hidden="true"></i> Ambiente de demonstração: nenhum valor é cobrado.
          Pix é sempre aprovado; um cartão de teste terminado em <strong>0002</strong> é recusado.</p>
      </div>
      ${v.aPagar <= 0 ? `<p class="mb-0" style="color: var(--verde-medio)"><i class="bi bi-check-circle" aria-hidden="true"></i> O crédito de troca cobre todo o pedido.</p>` : ""}
      <div id="erro-pedido" class="alert alert-danger mt-3 d-none" role="alert"></div>
      <button type="button" class="btn btn-vinho btn-lg mt-3" id="confirmar-pedido">Confirmar pedido · ${reais(v.aPagar)}</button>
    </section>`;
}

function mostrarCheckout() {
  clearInterval(relogio);
  definirCabecalho("Finalizar compra", "Sua próxima história está quase chegando.");
  vista.innerHTML = `
    ${etapas()}
    <div class="row g-4">
      <div class="col-lg-8">${checkout.etapa === 1 ? blocoEndereco() : blocoPagamento()}</div>
      <aside class="col-lg-4" id="resumo-checkout">${resumoCheckout()}</aside>
    </div>`;
}

async function abrirCheckout() {
  if (!usuario()) {
    location.hash = "";
    return;
  }
  vista.innerHTML = `<p class="texto-suave">Preparando o checkout…</p>`;
  try {
    const [c, enderecos, credito] = await Promise.all([
      chamar("/api/pedidos/carrinho"),
      chamar("/api/pedidos/enderecos"),
      chamar("/api/trocas/credito").catch(() => ({ saldo: 0 })),
    ]);
    carrinho = c;
    definirCarrinho(c);
    if (!c.itens.length || c.itens.some((i) => !COMPRAVEIS.has(i.situacao))) {
      location.hash = "";
      return;
    }
    checkout.enderecos = enderecos;
    checkout.saldo = credito.saldo;
    if (!enderecos.some((e) => e.id === checkout.enderecoId)) checkout.enderecoId = enderecos.length ? enderecos[enderecos.length - 1].id : "novo";
    checkout.etapa = 1;
    mostrarCheckout();
  } catch (erro) {
    vista.innerHTML = `<div class="alert alert-warning">${escapar(erro.message)}</div>`;
  }
}

function concluido(pedido) {
  definirCabecalho("Pedido confirmado!", "Uma boa leitura sempre encontra seu momento.");
  checkout.etapa = 3;
  vista.innerHTML = `
    ${etapas()}
    <div class="caixa confirmado">
      <i class="bi bi-bag-check" aria-hidden="true"></i>
      <h2 class="mt-2">Pedido nº ${pedido.id} confirmado!</h2>
      <p class="fs-5">Sua próxima história está a caminho.</p>
      <p class="texto-suave">Total ${reais(pedido.total)}${pedido.credito_usado ? ` · crédito usado ${reais(pedido.credito_usado)}` : ""} · pago ${reais(pedido.valor_pago)}.<br>
        Você recebe um aviso aqui e por e-mail a cada mudança de status (Pago → Separando → Enviado).</p>
      <div class="d-flex flex-wrap gap-2 justify-content-center mt-3">
        <a class="btn btn-vinho" href="/minha-conta.html?aba=pedidos#pedido-${pedido.id}">Acompanhar pedido</a>
        <a class="btn btn-contorno" href="/catalogo.html">Continuar explorando</a>
      </div>
    </div>`;
  history.replaceState(null, "", "/carrinho.html");
}

vista.addEventListener("change", (e) => {
  if (e.target.name === "endereco") {
    checkout.enderecoId = e.target.value === "novo" ? "novo" : Number(e.target.value);
    $("#form-endereco").classList.toggle("d-none", checkout.enderecoId !== "novo");
    $("#resumo-checkout").innerHTML = resumoCheckout();
  }
  if (e.target.id === "usar-credito") {
    checkout.usarCredito = e.target.checked;
    mostrarCheckout();
  }
  if (e.target.name === "metodo") {
    const cartao = e.target.value === "cartao";
    $("#campo-cartao").classList.toggle("d-none", !cartao);
    if (cartao) $("#numero-cartao").focus();
  }
});

vista.addEventListener("click", async (e) => {
  if (e.target.closest("#voltar-endereco")) {
    checkout.etapa = 1;
    return mostrarCheckout();
  }
  const ir = e.target.closest("#ir-pagamento");
  if (ir) {
    if (checkout.enderecoId === "novo") {
      const form = $("#form-endereco");
      if (!form.checkValidity()) return form.reportValidity();
      ir.disabled = true;
      try {
        const novo = await chamar("/api/pedidos/enderecos", { metodo: "POST", corpo: lerEndereco(form) });
        checkout.enderecos.push(novo);
        checkout.enderecoId = novo.id;
      } catch (erro) {
        ir.disabled = false;
        return avisar(erro.message, "erro");
      }
    }
    checkout.etapa = 2;
    mostrarCheckout();
    return;
  }
  const botao = e.target.closest("#confirmar-pedido");
  if (!botao) return;
  const erroEl = $("#erro-pedido");
  erroEl.classList.add("d-none");
  const v = valores();
  const corpo = { endereco_id: checkout.enderecoId, usar_credito: checkout.usarCredito };
  if (v.aPagar > 0) {
    const metodo = $("input[name=metodo]:checked").value;
    corpo.pagamento = { metodo };
    if (metodo === "cartao") corpo.pagamento.numero_cartao = $("#numero-cartao").value;
  }
  botao.disabled = true;
  botao.textContent = "Processando…";
  try {
    const pedido = await chamar("/api/pedidos/pedidos", { metodo: "POST", corpo });
    atualizarContadorCarrinho();
    concluido(pedido);
  } catch (erro) {
    botao.disabled = false;
    botao.textContent = `Confirmar pedido · ${reais(v.aPagar)}`;
    if (erro.status === 409 && erro.dados?.detail?.itens) {
      erroEl.innerHTML = `${escapar(erro.message)}<ul class="mb-2 mt-2">${erro.dados.detail.itens.map((i) => `<li>${escapar(i.titulo || "Item")}: ${escapar(i.mensagem || "")}</li>`).join("")}</ul>
        <a href="/carrinho.html" class="alert-link" id="voltar-carrinho">Voltar ao carrinho</a>`;
    } else {
      erroEl.textContent = erro.message;
    }
    erroEl.classList.remove("d-none");
    erroEl.scrollIntoView({ block: "center", behavior: "smooth" });
  }
});

// ---- Navegação entre carrinho e checkout ---------------------------------------

function rotear() {
  if (location.hash === "#checkout") abrirCheckout();
  else mostrarCarrinho();
}
window.addEventListener("hashchange", rotear);
document.addEventListener("aletheia:sessao", (e) => {
  // Saída: volta ao carrinho do navegador. Entrada pelo cabeçalho: mostra o carrinho reservado.
  if (!e.detail || location.hash !== "#checkout") rotear();
});
rotear();
