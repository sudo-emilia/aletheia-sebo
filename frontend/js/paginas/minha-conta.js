// Minha conta: pedidos, trocas, lista de desejos, crédito, endereços, dados e notificações.
// A aba aberta fica na URL (?aba=...), usada também nos links dos e-mails.

import { escapar, reais, dataHora, dataCurta, ROTULOS } from "/js/api.js";
import {
  iniciarPagina, usuario, chamar, abrirLogin, avisar, confirmar, abrirJanela, capa, adicionarAoCarrinho,
  formularioEndereco, lerEndereco, resumoEndereco, atualizarSessao, sair, linkNotificacao,
  STATUS_TROCA_COR, data, $, $$,
} from "/js/site.js";

iniciarPagina();

const ABAS = {
  pedidos: { nome: "Meus pedidos", icone: "bi-box-seam", mostrar: abaPedidos },
  trocas: { nome: "Minhas trocas", icone: "bi-arrow-left-right", mostrar: abaTrocas },
  desejos: { nome: "Lista de desejos", icone: "bi-heart", mostrar: abaDesejos },
  credito: { nome: "Crédito", icone: "bi-wallet2", mostrar: abaCredito },
  enderecos: { nome: "Endereços", icone: "bi-geo-alt", mostrar: abaEnderecos },
  dados: { nome: "Meus dados", icone: "bi-person", mostrar: abaDados },
  notificacoes: { nome: "Notificações", icone: "bi-bell", mostrar: abaNotificacoes },
};
const area = $("#aba");
let abaAtual = null;

const carregando = () => { area.innerHTML = `<p class="texto-suave">Carregando…</p>`; };
const falha = (erro) => { if (erro.status !== 401) area.innerHTML = `<div class="alert alert-warning">${escapar(erro.message)}</div>`; };

// ---- Navegação entre abas -----------------------------------------------------

function nomeAba() {
  const aba = new URLSearchParams(location.search).get("aba");
  return ABAS[aba] ? aba : "pedidos";
}

async function mostrar() {
  const u = usuario();
  $("#abas").innerHTML = Object.entries(ABAS).map(([chave, a]) => `
    <li class="nav-item"><a class="nav-link ${chave === nomeAba() ? "active" : ""}" href="?aba=${chave}" data-aba="${chave}"
      ${chave === nomeAba() ? 'aria-current="page"' : ""}><i class="bi ${a.icone}" aria-hidden="true"></i> ${a.nome}</a></li>`).join("");
  if (!u) {
    $("#saudacao").textContent = "Minha conta";
    area.innerHTML = `
      <div class="caixa text-center py-5">
        <p class="frase fs-5">Entre para acompanhar pedidos, trocas e a sua lista de desejos.</p>
        <button class="btn btn-vinho" type="button" id="entrar-conta">Entrar</button>
      </div>`;
    $("#entrar-conta").onclick = () => abrirLogin();
    return;
  }
  $("#saudacao").textContent = `Olá, ${u.nome.split(" ")[0]}`;
  abaAtual = nomeAba();
  document.title = `${ABAS[abaAtual].nome} — Aletheia Sebo`;
  carregando();
  try {
    await ABAS[abaAtual].mostrar();
    // Leva até o pedido ou troca indicado no link (#pedido-12, #troca-3)
    if (location.hash) {
      const alvo = document.getElementById(location.hash.slice(1));
      if (alvo) {
        alvo.scrollIntoView({ block: "start" });
        alvo.classList.add("border-warning");
        const detalhes = $(".collapse", alvo);
        if (detalhes) bootstrap.Collapse.getOrCreateInstance(detalhes).show();
      }
    }
  } catch (erro) {
    falha(erro);
  }
}

$("#abas").addEventListener("click", (e) => {
  const a = e.target.closest("[data-aba]");
  if (!a) return;
  e.preventDefault();
  history.pushState(null, "", `?aba=${a.dataset.aba}`);
  mostrar();
});
window.addEventListener("popstate", mostrar);
window.addEventListener("hashchange", mostrar);
document.addEventListener("aletheia:sessao", mostrar);

// Avisos em tempo real atualizam a aba aberta quando tratam dela
document.addEventListener("aletheia:notificacao", (e) => {
  const tipo = e.detail.ref_tipo;
  const relacionadas = { pedido: "pedidos", troca: "trocas", credito: "credito", produto: "desejos" };
  if (relacionadas[tipo] === abaAtual || abaAtual === "notificacoes") ABAS[abaAtual].mostrar().catch(falha);
});

// ---- Pedidos ------------------------------------------------------------------

const ETAPAS_PEDIDO = ["pago", "separando", "enviado", "saiu_entrega", "entregue"];

// Etapas mostradas na linha do tempo: "Saiu para entrega" some quando a entrega foi registrada direto
function etapas(p, quando) {
  return ETAPAS_PEDIDO.filter((s) => !(s === "saiu_entrega" && p.status === "entregue" && !quando[s]));
}

// Rastreio simulado: aparece depois do envio, com o comprovante quando entregue
function blocoRastreio(p) {
  if (!p.codigo_rastreio) return "";
  const entregue = p.status === "entregue";
  const ultima = p.rastreio[0];
  const cabecalho = entregue
    ? `<strong>Entregue em ${escapar(dataHora(ultima.momento))}</strong>
       <span class="small texto-suave d-block">${p.entrega_confirmada_por === "cliente" ? "Recebimento confirmado por você" : "Entrega informada pelos Correios"}</span>`
    : `<strong>${escapar(ultima.descricao)}</strong>
       <span class="small texto-suave d-block">${escapar(ultima.local)} · ${escapar(dataHora(ultima.momento))}</span>`;
  return `
    <div class="rastreio-caixa mb-3">
      <div class="d-flex flex-wrap justify-content-between gap-2">
        <div><i class="bi ${entregue ? "bi-box2-heart" : "bi-truck"}" aria-hidden="true"></i> ${cabecalho}</div>
        <div class="text-md-end small">Código de rastreio<br><span class="codigo-rastreio">${escapar(p.codigo_rastreio)}</span>
          ${entregue ? "" : `<br>Previsão: <strong>${escapar(dataCurta(p.previsao_entrega))}</strong>`}</div>
      </div>
      ${p.rastreio.length > 1 ? `
        <ol class="rastreio-lista mt-2 mb-0" aria-label="Posições do rastreio">
          ${p.rastreio.map((r) => `<li>${escapar(r.descricao)} <span class="texto-suave">· ${escapar(r.local)} · ${escapar(dataHora(r.momento))}</span></li>`).join("")}
        </ol>` : ""}
      ${entregue ? `<p class="small texto-suave mb-0 mt-2">Comprovante: pedido nº ${p.id} · ${escapar(p.codigo_rastreio)} · ${escapar(dataHora(ultima.momento))}</p>` : ""}
      ${["enviado", "saiu_entrega"].includes(p.status) ? `
        <button class="btn btn-verde btn-sm mt-2" type="button" data-recebi="${p.id}">Recebi meu pedido</button>` : ""}
    </div>`;
}

async function abaPedidos() {
  const pedidos = await chamar("/api/pedidos/pedidos");
  if (!pedidos.length) {
    area.innerHTML = `<div class="vazio caixa"><span class="frase">Sua próxima história pode estar a uma página de distância.</span>
      Você ainda não fez pedidos. <a href="/catalogo.html">Explorar o acervo</a></div>`;
    return;
  }
  area.innerHTML = pedidos.map((p) => {
    const quando = Object.fromEntries(p.historico.map((h) => [h.status, h.alterado_em]));
    const lista = etapas(p, quando);
    const indice = lista.indexOf(p.status);
    return `
      <article class="caixa mb-3" id="pedido-${p.id}">
        <div class="d-flex flex-wrap justify-content-between gap-2 mb-3">
          <div><h2 class="h5 mb-0">Pedido nº ${p.id}</h2><span class="small texto-suave">${escapar(dataHora(p.criado_em))}</span></div>
          <div class="text-end"><strong class="fs-5">${reais(p.total)}</strong><br>
            <span class="small texto-suave">${escapar(ROTULOS.pagamento[p.metodo_pagamento])}${p.cartao_final ? ` final ${escapar(p.cartao_final)}` : ""}</span></div>
        </div>
        <ol class="linha-tempo mb-3" aria-label="Situação do pedido: ${escapar(ROTULOS.pedido[p.status])}">
          ${lista.map((s, i) => `<li class="${i <= indice ? "feito" : ""}">${ROTULOS.pedido[s]}${quando[s] ? `<br><span class="fw-normal">${escapar(data(quando[s]))}</span>` : ""}</li>`).join("")}
        </ol>
        ${blocoRastreio(p)}
        <button class="btn btn-link btn-sm p-0" type="button" data-bs-toggle="collapse" data-bs-target="#det-pedido-${p.id}" aria-expanded="false" aria-controls="det-pedido-${p.id}">Ver detalhes</button>
        <div class="collapse" id="det-pedido-${p.id}">
          <ul class="list-unstyled mt-3 mb-2">
            ${p.itens.map((i) => `<li class="d-flex justify-content-between gap-2 py-1 border-bottom">
              <span><a href="/produto.html?id=${i.produto_id}">${escapar(i.titulo)}</a> <span class="texto-suave small">· ${escapar(i.autor)}${i.quantidade > 1 ? ` · ${i.quantidade} un.` : ""}</span></span>
              <span>${reais(i.preco_unitario * i.quantidade)}</span></li>`).join("")}
          </ul>
          <div class="row small">
            <div class="col-md-7"><strong>Entrega</strong><br>${escapar(p.endereco.destinatario || "")}<br>${escapar(resumoEndereco(p.endereco))}</div>
            <div class="col-md-5 resumo"><dl class="mt-2 mt-md-0">
              <dt class="fw-normal">Subtotal</dt><dd>${reais(p.subtotal)}</dd>
              <dt class="fw-normal">Frete</dt><dd>${reais(p.frete)}</dd>
              ${p.credito_usado ? `<dt class="fw-normal">Crédito de troca</dt><dd>− ${reais(p.credito_usado)}</dd>` : ""}
              <dt class="fw-semibold">Valor pago</dt><dd class="fw-semibold">${reais(p.valor_pago)}</dd></dl></div>
          </div>
        </div>
      </article>`;
  }).join("");
  $$("[data-recebi]", area).forEach((b) => (b.onclick = async () => {
    const ok = await confirmar("Confirmar que o pedido chegou? A entrega fica registrada com a data e a hora de agora.",
      { botao: "Recebi meu pedido" });
    if (!ok) return;
    b.disabled = true;
    try {
      await chamar(`/api/pedidos/pedidos/${b.dataset.recebi}/recebido`, { metodo: "POST" });
      avisar("Entrega confirmada. Boas leituras!");
    } catch (erro) {
      avisar(erro.message, "erro");
    }
    abaPedidos().catch(falha);
  }));
}

// ---- Trocas ---------------------------------------------------------------------

const ACOES_TROCA = {
  proposta: "enviou a proposta", em_analise: "começou a avaliar", contraproposta: "fez uma contraproposta",
  aceite: "aceitou", recusa: "recusou", cancelamento: "cancelou", recebimento: "recebeu o livro", conclusao: "Troca concluída",
};

function descreverOferta(o) {
  if (!o) return "";
  const parte = o.retorno === "item" ? `livro do acervo: “${o.produto_titulo || "—"}”` : "crédito na loja";
  return `${parte}${o.valor_credito ? ` · livro avaliado em ${reais(o.valor_credito)}` : ""}`;
}

function etapaTroca(t) {
  const fluxo = ["enviada", "em_analise", "aceita", "recebida", "concluida"];
  const nomes = { enviada: "Enviada", em_analise: "Em análise", aceita: "Aceita", recebida: "Recebida", concluida: "Concluída" };
  if (["recusada", "cancelada"].includes(t.status)) return "";
  const atual = t.status === "contraproposta" ? 1 : fluxo.indexOf(t.status);
  return `<ol class="linha-tempo my-3" aria-hidden="true">${fluxo.map((s, i) => `<li class="${i <= atual ? "feito" : ""}">${nomes[s]}</li>`).join("")}</ol>`;
}

function proximoPasso(t) {
  const credito = t.valor_credito ? reais(t.valor_credito + t.frete_envio) : null;
  switch (t.status) {
    case "enviada": return "Sua proposta chegou ao sebo. Enquanto ninguém começar a avaliá-la, você ainda pode cancelar.";
    case "em_analise": return "O sebo está avaliando o seu livro. Você é avisado aqui assim que houver resposta.";
    case "contraproposta": return "O sebo respondeu com uma contraproposta. Agora é a sua vez.";
    case "aceita": return `Troca aceita! Envie o livro pelos Correios para o sebo (envio simulado). Quando ele chegar, ${credito ? `o crédito de ${credito} (livro + frete do envio) é liberado` : "o crédito é liberado"}${t.retorno === "item" ? ` e “${t.produto_titulo}” fica liberado para você` : ""}.`;
    case "recebida": return t.retorno === "item"
      ? `O sebo recebeu o seu livro e o crédito foi liberado. “${t.produto_titulo}” está separado para você: finalize a compra usando o crédito.`
      : "O sebo recebeu o seu livro e o crédito já está disponível para usar em qualquer compra.";
    case "concluida": return "Troca concluída. Uma troca pode começar uma nova história.";
    case "recusada": return "A proposta não foi aceita.";
    case "cancelada": return "Esta troca foi cancelada.";
    default: return "";
  }
}

function cartaoTroca(t) {
  return `
    <article class="caixa mb-3" id="troca-${t.id}">
      <div class="d-flex flex-wrap justify-content-between gap-2">
        <div>
          <h2 class="h5 mb-0">${escapar(t.titulo)} <span class="small fw-normal texto-suave">· ${escapar(t.autor)}</span></h2>
          <span class="small texto-suave">Proposta nº ${t.id} · ${escapar(dataHora(t.criado_em))} · em troca: ${escapar(t.retorno === "item" ? `“${t.produto_titulo}”` : "crédito na loja")}</span>
        </div>
        <span class="status ${STATUS_TROCA_COR[t.status]} align-self-start">${escapar(ROTULOS.troca[t.status])}</span>
      </div>
      ${etapaTroca(t)}
      <p class="mb-2 ${t.status === "contraproposta" ? "fw-semibold" : ""}">${escapar(proximoPasso(t))}</p>
      ${t.valor_credito ? `<p class="small mb-2">Livro avaliado em <strong>${reais(t.valor_credito)}</strong> + frete do envio ${reais(t.frete_envio)} = crédito de <strong>${reais(t.valor_credito + t.frete_envio)}</strong>.</p>` : ""}
      <div class="d-flex flex-wrap gap-2">
        ${t.status === "contraproposta" ? `<button class="btn btn-vinho btn-sm" type="button" data-responder="${t.id}">Responder</button>` : ""}
        ${t.status === "enviada" ? `<button class="btn btn-contorno btn-sm" type="button" data-cancelar="${t.id}">Cancelar proposta</button>` : ""}
        ${t.status === "recebida" && t.retorno === "item" ? `<button class="btn btn-verde btn-sm" type="button" data-comprar-troca="${t.produto_id}">Adicionar “${escapar(t.produto_titulo)}” ao carrinho</button>` : ""}
        <button class="btn btn-link btn-sm p-0" type="button" data-bs-toggle="collapse" data-bs-target="#det-troca-${t.id}" aria-expanded="false" aria-controls="det-troca-${t.id}">Conversa e detalhes</button>
      </div>
      <div class="collapse" id="det-troca-${t.id}">
        <div class="row g-3 mt-1">
          <div class="col-md-5">
            ${t.fotos.length ? `<div class="d-flex flex-wrap gap-2 mb-2">${t.fotos.map((f) => `<a href="${escapar(f)}" target="_blank" rel="noopener"><img src="${escapar(f)}" alt="Foto do livro oferecido" style="width:72px;height:96px;object-fit:cover;border-radius:4px"></a>`).join("")}</div>` : ""}
            <p class="small mb-1"><strong>Estado:</strong> ${escapar(ROTULOS.estado[t.estado])}</p>
            ${t.selos.length ? `<div>${t.selos.map((s) => `<span class="selo">${escapar(ROTULOS.selo[s])}</span>`).join("")}</div>` : ""}
            ${t.historia ? `<p class="small fst-italic mb-1">“${escapar(t.historia)}”</p>` : ""}
            <p class="small texto-suave mb-0">Envio de ${escapar(t.endereco.cidade)}/${escapar(t.endereco.uf)} · frete ${reais(t.frete_envio)}</p>
          </div>
          <div class="col-md-7">
            <ol class="conversa">
              ${t.mensagens.map((m) => `
                <li class="${m.autor}">
                  <span class="small"><strong>${escapar(m.autor === "usuario" ? "Você" : m.autor === "admin" ? (m.autor_nome || "Sebo") : "Sistema")}</strong>
                    ${m.acao === "conclusao" ? escapar(ACOES_TROCA[m.acao]) : escapar(ACOES_TROCA[m.acao] || m.acao)}
                    <span class="texto-suave">· ${escapar(dataHora(m.criado_em))}</span></span>
                  ${m.mensagem || m.oferta ? `<div class="balao small">${m.mensagem ? escapar(m.mensagem) : ""}${m.oferta ? `<div class="texto-suave ${m.mensagem ? "mt-1" : ""}">${escapar(descreverOferta(m.oferta))}</div>` : ""}</div>` : ""}
                </li>`).join("")}
            </ol>
          </div>
        </div>
      </div>
    </article>`;
}

async function abaTrocas() {
  const trocas = await chamar("/api/trocas/trocas");
  const abertas = trocas.filter((t) => ["enviada", "em_analise", "contraproposta"].includes(t.status)).length;
  area.innerHTML = `
    <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
      <p class="frase mb-0">Uma troca pode começar uma nova história.</p>
      <a href="/trocas.html" class="btn btn-verde ${abertas >= 3 ? "disabled" : ""}" ${abertas >= 3 ? 'aria-disabled="true"' : ""}><i class="bi bi-plus-lg" aria-hidden="true"></i> Nova proposta</a>
    </div>
    ${abertas >= 3 ? `<p class="small texto-suave">Você tem 3 propostas em análise, o limite por leitor. Aguarde a resposta do sebo para enviar outra.</p>` : ""}
    ${trocas.length ? trocas.map(cartaoTroca).join("") : `<div class="vazio caixa"><span class="frase">Não deixe uma boa história parada na estante.</span>
      Você ainda não propôs trocas. <a href="/trocas.html">Como funciona a troca</a></div>`}`;
}

function responderTroca(t) {
  const { el, modal } = abrirJanela(`
    <form novalidate>
      <div class="modal-header"><h2 class="modal-title h5">Responder ao sebo · ${escapar(t.titulo)}</h2>
        <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Fechar"></button></div>
      <div class="modal-body">
        ${t.mensagens.filter((m) => m.acao === "contraproposta" && m.autor === "admin").slice(-1).map((m) => `
          <div class="historia mb-3" style="font-size:1rem"><strong class="d-block fst-normal small mb-1">${escapar(m.autor_nome || "Sebo")} escreveu:</strong>${escapar(m.mensagem || "")}
            ${m.oferta ? `<div class="small fst-normal mt-2">${escapar(descreverOferta(m.oferta))}</div>` : ""}</div>`).join("")}
        <fieldset class="d-grid gap-2 mb-3"><legend class="form-label">Sua resposta</legend>
          <label class="opcao"><input class="form-check-input me-2" type="radio" name="acao" value="aceitar" checked> Aceitar os termos</label>
          <label class="opcao"><input class="form-check-input me-2" type="radio" name="acao" value="contrapropor"> Fazer outra proposta</label>
          <label class="opcao"><input class="form-check-input me-2" type="radio" name="acao" value="recusar"> Recusar e encerrar a troca</label>
        </fieldset>
        <div class="mb-3"><label class="form-label" for="r-mensagem">Mensagem <span class="texto-suave fw-normal" id="r-obrigatoria">(opcional)</span></label>
          <textarea class="form-control" id="r-mensagem" rows="3" maxlength="2000"></textarea></div>
        <div class="mb-1 d-none" id="r-valor-bloco"><label class="form-label" for="r-valor">Valor que você pede pelo livro (R$) <span class="texto-suave fw-normal">(opcional)</span></label>
          <input class="form-control" id="r-valor" type="number" min="1" step="0.01" inputmode="decimal" style="max-width: 12rem"></div>
        <div id="r-erro" class="alert alert-danger d-none mt-3" role="alert"></div>
      </div>
      <div class="modal-footer"><button type="button" class="btn btn-contorno" data-bs-dismiss="modal">Voltar</button>
        <button type="submit" class="btn btn-vinho">Enviar resposta</button></div>
    </form>`, { tamanho: "" });
  const form = $("form", el);
  form.addEventListener("change", () => {
    const acao = $("input[name=acao]:checked", form).value;
    $("#r-valor-bloco", el).classList.toggle("d-none", acao !== "contrapropor");
    $("#r-obrigatoria", el).textContent = acao === "contrapropor" ? "(obrigatória)" : "(opcional)";
  });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const acao = $("input[name=acao]:checked", form).value;
    const mensagem = $("#r-mensagem", el).value.trim();
    const erro = $("#r-erro", el);
    if (acao === "contrapropor" && !mensagem) {
      erro.textContent = "Escreva uma mensagem para o sebo explicando a sua proposta.";
      return erro.classList.remove("d-none");
    }
    const corpo = { acao, mensagem: mensagem || null };
    const valor = Number($("#r-valor", el).value);
    if (acao === "contrapropor" && valor > 0) corpo.oferta = { retorno: t.retorno, produto_id: t.produto_id, valor_credito: valor };
    const botao = e.submitter;
    botao.disabled = true;
    try {
      await chamar(`/api/trocas/trocas/${t.id}/responder`, { metodo: "POST", corpo });
      modal.hide();
      avisar({ aceitar: "Você aceitou os termos da troca.", recusar: "Você recusou a contraproposta.", contrapropor: "Sua proposta foi enviada ao sebo." }[acao], "sucesso");
      await abaTrocas();
    } catch (err) {
      erro.textContent = err.message;
      erro.classList.remove("d-none");
      botao.disabled = false;
    }
  });
}

area.addEventListener("click", async (e) => {
  const responder = e.target.closest("[data-responder]");
  const cancelar = e.target.closest("[data-cancelar]");
  const comprar = e.target.closest("[data-comprar-troca]");
  if (responder) {
    try { responderTroca(await chamar(`/api/trocas/trocas/${responder.dataset.responder}`)); } catch (erro) { avisar(erro.message, "erro"); }
  } else if (cancelar) {
    if (!(await confirmar("Cancelar esta proposta de troca?", { botao: "Cancelar proposta", perigo: true }))) return;
    try {
      await chamar(`/api/trocas/trocas/${cancelar.dataset.cancelar}/cancelar`, { metodo: "POST" });
      avisar("Proposta cancelada.", "info");
    } catch (erro) { avisar(erro.message, "erro"); }
    await abaTrocas();
  } else if (comprar) {
    if (await adicionarAoCarrinho(Number(comprar.dataset.comprarTroca))) location.href = "/carrinho.html";
  }
});

// ---- Lista de desejos ---------------------------------------------------------

async function abaDesejos() {
  const lista = await chamar("/api/desejos/desejos");
  if (!lista.length) {
    area.innerHTML = `<div class="vazio caixa"><i class="bi bi-heart fs-1" aria-hidden="true"></i>
      <span class="frase mt-2">Há livros que escolhem ficar conosco.</span>
      Sua lista está vazia. Toque no ♥ de um item para guardá-lo aqui e ser avisado quando ele voltar.</div>`;
    return;
  }
  const situacoes = { disponivel: ["verde", "Disponível"], esgotado: ["dourado", "Aguardando um exemplar"], removido: ["cinza", "Fora do acervo"] };
  area.innerHTML = `
    <p class="texto-suave">Avisamos aqui e por e-mail quando um item esgotado voltar ou quando chegar outro exemplar da mesma obra.</p>
    <div class="grade-produtos">
      ${lista.map((d) => {
        const [cor, rotulo] = situacoes[d.situacao];
        const p = { id: d.produto_id, titulo: d.titulo, tipo: d.tipo, fotos: d.foto ? [d.foto] : [] };
        return `
          <article class="cartao-produto ${d.situacao !== "disponivel" ? "esgotado" : ""}">
            ${capa(p)}
            <div class="corpo">
              <span class="tipo">${escapar(ROTULOS.tipo[d.tipo] || d.tipo)}</span>
              <h3>${d.situacao === "removido" ? escapar(d.titulo) : `<a href="/produto.html?id=${d.produto_id}">${escapar(d.titulo)}</a>`}</h3>
              <span class="autor">${escapar(d.autor)}</span>
              <span class="status ${cor} align-self-start mt-1">${rotulo}</span>
              ${d.novo_exemplar ? `<a class="small fw-semibold position-relative" style="z-index:1" href="/produto.html?id=${d.novo_exemplar.produto_id}">
                Outro exemplar disponível: ${escapar(ROTULOS.estado[d.novo_exemplar.estado] || "")}, ${reais(d.novo_exemplar.preco)} →</a>` : ""}
              <div class="rodape-cartao">
                <strong>${d.preco !== null ? reais(d.preco) : ""}</strong>
                <button type="button" class="btn btn-link btn-sm text-danger" data-remover-desejo="${d.produto_id}" aria-label="Remover ${escapar(d.titulo)} da lista">Remover</button>
              </div>
            </div>
          </article>`;
      }).join("")}
    </div>`;
}

area.addEventListener("click", async (e) => {
  const b = e.target.closest("[data-remover-desejo]");
  if (!b) return;
  try {
    await chamar(`/api/desejos/desejos/${b.dataset.removerDesejo}`, { metodo: "DELETE" });
    avisar("Item removido da lista de desejos.", "info");
    await abaDesejos();
  } catch (erro) { avisar(erro.message, "erro"); }
});

// ---- Crédito ------------------------------------------------------------------

async function abaCredito() {
  const c = await chamar("/api/trocas/credito");
  area.innerHTML = `
    <div class="row g-4">
      <div class="col-md-4"><div class="caixa">
        <p class="sobretitulo mb-1">Saldo disponível</p>
        <p class="saldo mb-2">${reais(c.saldo)}</p>
        <p class="small texto-suave mb-0">O crédito vem das suas trocas (valor do livro + frete do envio) e pode pagar parte ou todo um pedido.</p>
        ${c.saldo > 0 ? `<a class="btn btn-vinho btn-sm mt-3" href="/catalogo.html">Usar no acervo</a>` : `<a class="btn btn-verde btn-sm mt-3" href="/trocas.html">Propor uma troca</a>`}
      </div></div>
      <div class="col-md-8"><div class="caixa">
        <h2 class="h5">Extrato</h2>
        ${c.movimentos.length ? `
          <div class="table-responsive"><table class="table table-sm align-middle mb-0" style="--bs-table-bg: transparent">
            <thead><tr><th scope="col">Data</th><th scope="col">Descrição</th><th scope="col" class="text-end">Valor</th></tr></thead>
            <tbody>${c.movimentos.map((m) => `
              <tr><td class="text-nowrap small">${escapar(data(m.criado_em))}</td>
                <td class="small"><a href="/minha-conta.html?aba=${m.origem === "troca" ? "trocas" : "pedidos"}#${m.origem}-${m.referencia_id}">${escapar(m.descricao)}</a></td>
                <td class="text-end text-nowrap fw-semibold" style="color: ${m.valor >= 0 ? "var(--verde-medio)" : "var(--vinho)"}">${m.valor >= 0 ? "+" : "−"} ${reais(Math.abs(m.valor))}</td></tr>`).join("")}
            </tbody></table></div>` : `<p class="texto-suave mb-0">Nenhuma movimentação ainda.</p>`}
      </div></div>
    </div>`;
}

// ---- Endereços ----------------------------------------------------------------

async function abaEnderecos() {
  const lista = await chamar("/api/pedidos/enderecos");
  area.innerHTML = `
    <div class="d-flex justify-content-between align-items-center gap-2 mb-3">
      <p class="texto-suave mb-0">Usados nas compras e para calcular o frete das trocas.</p>
      <button class="btn btn-verde btn-sm" type="button" data-endereco-novo><i class="bi bi-plus-lg" aria-hidden="true"></i> Novo endereço</button>
    </div>
    ${lista.length ? `<div class="row g-3">${lista.map((e) => `
      <div class="col-md-6"><div class="caixa h-100">
        <strong>${escapar(e.destinatario)}</strong>
        <p class="small mb-1">${escapar(resumoEndereco(e))}<br>CEP ${escapar(e.cep.replace(/(\d{5})(\d{3})/, "$1-$2"))} · ${escapar(e.telefone)}</p>
        <p class="small texto-suave">Frete para este endereço: ${reais(e.frete)}</p>
        <button class="btn btn-contorno btn-sm" type="button" data-endereco-editar="${e.id}">Editar</button>
        <button class="btn btn-link btn-sm text-danger" type="button" data-endereco-remover="${e.id}">Remover</button>
      </div></div>`).join("")}</div>`
      : `<div class="vazio caixa">Nenhum endereço salvo. O endereço também pode ser cadastrado na primeira compra.</div>`}`;
  area.dataset.enderecos = JSON.stringify(lista);
}

function janelaEndereco(endereco = null) {
  const { el, modal } = abrirJanela(`
    <form novalidate>
      <div class="modal-header"><h2 class="modal-title h5">${endereco ? "Editar endereço" : "Novo endereço"}</h2>
        <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Fechar"></button></div>
      <div class="modal-body">${formularioEndereco("jan", endereco || {})}
        <div class="alert alert-danger d-none mt-3" role="alert" data-erro></div></div>
      <div class="modal-footer"><button type="button" class="btn btn-contorno" data-bs-dismiss="modal">Voltar</button>
        <button type="submit" class="btn btn-vinho">Salvar</button></div>
    </form>`);
  $("form", el).addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!e.target.checkValidity()) return e.target.reportValidity();
    e.submitter.disabled = true;
    try {
      await chamar(endereco ? `/api/pedidos/enderecos/${endereco.id}` : "/api/pedidos/enderecos",
        { metodo: endereco ? "PUT" : "POST", corpo: lerEndereco(e.target) });
      modal.hide();
      avisar("Endereço salvo.", "sucesso");
      await abaEnderecos();
    } catch (erro) {
      const caixa = $("[data-erro]", el);
      caixa.textContent = erro.message;
      caixa.classList.remove("d-none");
      e.submitter.disabled = false;
    }
  });
}

area.addEventListener("click", async (e) => {
  if (e.target.closest("[data-endereco-novo]")) return janelaEndereco();
  const editar = e.target.closest("[data-endereco-editar]");
  const remover = e.target.closest("[data-endereco-remover]");
  const lista = JSON.parse(area.dataset.enderecos || "[]");
  if (editar) return janelaEndereco(lista.find((x) => x.id === Number(editar.dataset.enderecoEditar)));
  if (remover) {
    if (!(await confirmar("Remover este endereço? Os pedidos já feitos guardam uma cópia dele.", { botao: "Remover", perigo: true }))) return;
    try {
      await chamar(`/api/pedidos/enderecos/${remover.dataset.enderecoRemover}`, { metodo: "DELETE" });
      await abaEnderecos();
    } catch (erro) { avisar(erro.message, "erro"); }
  }
});

// ---- Meus dados -----------------------------------------------------------------

async function abaDados() {
  const eu = await chamar("/api/usuarios/me");
  area.innerHTML = `
    <div class="row g-4">
      <div class="col-md-6"><form class="caixa h-100" id="form-nome" novalidate>
        <h2 class="h5">Dados da conta</h2>
        <div class="mb-3"><label class="form-label" for="d-nome">Nome</label>
          <input class="form-control" id="d-nome" maxlength="120" required value="${escapar(eu.nome)}" autocomplete="name"></div>
        <div class="mb-3"><label class="form-label" for="d-email">E-mail</label>
          <input class="form-control" id="d-email" value="${escapar(eu.email)}" readonly aria-describedby="d-email-ajuda">
          <div class="form-text" id="d-email-ajuda">O e-mail identifica a conta e não pode ser alterado.</div></div>
        <p class="small texto-suave">Leitor(a) desde ${escapar(data(eu.criado_em))}.</p>
        <button class="btn btn-vinho" type="submit">Salvar nome</button>
      </form></div>
      <div class="col-md-6"><form class="caixa h-100" id="form-senha" novalidate>
        <h2 class="h5">Trocar a senha</h2>
        <div class="mb-3"><label class="form-label" for="d-atual">Senha atual</label>
          <input class="form-control" id="d-atual" type="password" required autocomplete="current-password"></div>
        <div class="mb-3"><label class="form-label" for="d-nova">Nova senha</label>
          <input class="form-control" id="d-nova" type="password" required minlength="8" autocomplete="new-password" aria-describedby="d-nova-ajuda">
          <div class="form-text" id="d-nova-ajuda">Pelo menos 8 caracteres.</div></div>
        <button class="btn btn-vinho" type="submit">Trocar senha</button>
      </form></div>
    </div>
    <p class="mt-4"><button class="btn btn-contorno" type="button" id="sair-conta">Sair da conta</button></p>`;

  $("#form-nome").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!e.target.checkValidity()) return e.target.reportValidity();
    try {
      const resposta = await chamar("/api/usuarios/me", { metodo: "PUT", corpo: { nome: $("#d-nome").value } });
      atualizarSessao(resposta);
      $("#saudacao").textContent = `Olá, ${resposta.usuario.nome.split(" ")[0]}`;
      avisar("Nome atualizado.", "sucesso");
    } catch (erro) { avisar(erro.message, "erro"); }
  });
  $("#form-senha").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!e.target.checkValidity()) return e.target.reportValidity();
    try {
      await chamar("/api/usuarios/me/senha", { metodo: "PUT", corpo: { senha_atual: $("#d-atual").value, nova_senha: $("#d-nova").value } });
      e.target.reset();
      avisar("Senha alterada.", "sucesso");
    } catch (erro) { avisar(erro.message, "erro"); }
  });
  $("#sair-conta").addEventListener("click", sair);
}

// ---- Notificações ----------------------------------------------------------------

async function abaNotificacoes(pagina = 1) {
  const dados = await chamar(`/api/notificacoes/notificacoes?pagina=${pagina}&por_pagina=20`);
  const paginas = Math.ceil(dados.total / dados.por_pagina);
  area.innerHTML = `
    <div class="d-flex justify-content-between align-items-center gap-2 mb-3">
      <p class="texto-suave mb-0">${dados.nao_lidas ? `${dados.nao_lidas} não lida(s)` : "Tudo lido."}</p>
      ${dados.nao_lidas ? `<button class="btn btn-contorno btn-sm" type="button" id="todas-lidas">Marcar todas como lidas</button>` : ""}
    </div>
    ${dados.itens.length ? `<div class="caixa p-0 painel-notificacoes w-100">${dados.itens.map((n) => `
      <a class="notificacao ${n.lida_em ? "" : "nao-lida"}" href="${escapar(linkNotificacao(n))}" data-lida="${n.id}">
        <strong class="d-block">${escapar(n.titulo)}</strong><span class="d-block">${escapar(n.mensagem)}</span>
        <small>${escapar(dataHora(n.criado_em))}</small></a>`).join("")}</div>`
      : `<div class="vazio caixa">Nenhuma notificação por enquanto.</div>`}
    ${paginas > 1 ? `<nav class="mt-3" aria-label="Páginas de notificações"><ul class="pagination justify-content-center">
      ${Array.from({ length: paginas }, (_, i) => `<li class="page-item ${i + 1 === pagina ? "active" : ""}"><button class="page-link" type="button" data-pagina-notif="${i + 1}">${i + 1}</button></li>`).join("")}
    </ul></nav>` : ""}`;
}

area.addEventListener("click", async (e) => {
  if (e.target.closest("#todas-lidas")) {
    await chamar("/api/notificacoes/notificacoes/lidas", { metodo: "POST" }).catch(() => {});
    return abaNotificacoes();
  }
  const pag = e.target.closest("[data-pagina-notif]");
  if (pag) return abaNotificacoes(Number(pag.dataset.paginaNotif)).catch(falha);
  const lida = e.target.closest("[data-lida]");
  if (lida && lida.classList.contains("nao-lida")) {
    e.preventDefault();
    await chamar(`/api/notificacoes/notificacoes/${lida.dataset.lida}/lida`, { metodo: "POST" }).catch(() => {});
    location.href = lida.href;
  }
});

mostrar();
