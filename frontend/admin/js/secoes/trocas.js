// Trocas: fila de propostas, negociação (aceitar, recusar, contraproposta),
// recebimento do livro e cadastro do livro recebido no acervo.

import { dataHora, escapar, reais, ROTULOS } from "/js/api.js";
import { abrirJanela, atualizarContadores, avisar, chamar, confirmar } from "../painel.js";

const GRUPOS = {
  aguardando: { rotulo: "Aguardando o sebo", status: ["enviada", "em_analise"] },
  cliente: { rotulo: "Com o cliente", status: ["contraproposta"] },
  aceitas: { rotulo: "Aguardando o livro", status: ["aceita"] },
  recebidas: { rotulo: "Recebidas", status: ["recebida"] },
  encerradas: { rotulo: "Encerradas", status: ["concluida", "recusada", "cancelada"] },
};
const ACOES = {
  proposta: "Proposta enviada", em_analise: "Abriu a proposta", aceite: "Aceitou", recusa: "Recusou",
  contraproposta: "Contraproposta", cancelamento: "Cancelou", recebimento: "Livro recebido",
  conclusao: "Troca concluída", catalogo: "Adicionado ao acervo",
};
let alvo = null;
let grupo = "aguardando";

const etiqueta = (status) => `<span class="status-troca st-${status}">${ROTULOS.troca[status]}</span>`;

function oferta(o) {
  if (!o) return "";
  const partes = [o.retorno === "item" ? `Livro do acervo: ${escapar(o.produto_titulo || `#${o.produto_id}`)}` : "Crédito na loja"];
  if (o.valor_credito !== null && o.valor_credito !== undefined) partes.push(`valor ${reais(o.valor_credito)}`);
  return `<div class="small">${partes.join(" · ")}</div>`;
}

function quem(m) {
  if (m.autor === "sistema") return "Sistema";
  if (m.autor === "admin") return `${escapar(m.autor_nome || "Administrador")} (sebo)`;
  return `${escapar(m.autor_nome || "Cliente")} (cliente)`;
}

// ---- Detalhes e decisões --------------------------------------------------

function formularioDecisao(t) {
  if (["enviada", "em_analise"].includes(t.status)) {
    return `
      <h3 class="h6 mt-4">Decisão</h3>
      <div class="row g-2">
        <div class="col-md-4"><label class="form-label small" for="d-valor">Valor do livro em crédito (R$)</label>
          <input id="d-valor" type="number" class="form-control" min="0.01" step="0.01" value="${t.valor_credito ?? ""}"></div>
        <div class="col-md-8"><label class="form-label small" for="d-mensagem">Mensagem ao cliente <span class="text-secundario">(obrigatória na contraproposta)</span></label>
          <textarea id="d-mensagem" class="form-control" rows="2" maxlength="2000"></textarea></div>
        <div class="col-12">
          <details><summary class="small">Mudar o que o cliente recebe (contraproposta)</summary>
            <div class="row g-2 mt-1">
              <div class="col-md-4"><select id="d-retorno" class="form-select form-select-sm">
                <option value="">Manter: ${t.retorno === "item" ? "livro do acervo" : "crédito"}</option>
                <option value="credito">Crédito na loja</option><option value="item">Livro do acervo</option></select></div>
              <div class="col-md-4"><input id="d-produto" type="number" min="1" class="form-control form-control-sm" placeholder="Nº do livro no acervo"></div>
            </div>
          </details>
        </div>
      </div>
      <div class="d-flex gap-2 justify-content-end mt-3">
        <button class="btn btn-outline-danger" data-decidir="recusar">Recusar</button>
        <button class="btn btn-outline-secondary" data-decidir="contrapropor">Enviar contraproposta</button>
        <button class="btn btn-verde" data-decidir="aceitar">Aceitar</button>
      </div>`;
  }
  if (t.status === "aceita") {
    return `
      <div class="d-flex gap-2 justify-content-end mt-4">
        <button class="btn btn-outline-danger" data-cancelar>Cancelar troca (livro não chegou)</button>
        <button class="btn btn-verde" data-receber>Marcar como recebido</button>
      </div>`;
  }
  if (["recebida", "concluida"].includes(t.status) && !t.produto_criado_id) {
    return `
      <h3 class="h6 mt-4">Adicionar o livro recebido ao acervo</h3>
      <div class="row g-2">
        <div class="col-md-3"><label class="form-label small" for="c-preco">Preço de venda (R$)</label>
          <input id="c-preco" type="number" class="form-control" min="0.01" step="0.01"></div>
        <div class="col-md-3"><label class="form-label small" for="c-genero">Gênero</label>
          <input id="c-genero" class="form-control" maxlength="60"></div>
        <div class="col-md-6"><label class="form-label small" for="c-descricao">Descrição</label>
          <input id="c-descricao" class="form-control"></div>
      </div>
      <div class="d-flex justify-content-end mt-3"><button class="btn btn-vinho" data-catalogo>Adicionar ao acervo</button></div>`;
  }
  if (t.produto_criado_id) {
    return `<p class="small text-secundario mt-4 mb-0"><i class="bi bi-check2"></i> Livro no acervo como produto nº ${t.produto_criado_id}.</p>`;
  }
  return "";
}

async function abrir(id) {
  let t;
  try {
    // A primeira abertura coloca a proposta "Em análise" (e avisa o cliente)
    t = await chamar(`/api/trocas/admin/trocas/${id}`);
  } catch (erro) {
    avisar(erro.message, "erro");
    return;
  }
  listar().catch(() => {});
  atualizarContadores();

  const end = t.endereco || {};
  const fotos = t.fotos.length
    ? `<div class="fotos-troca d-flex flex-wrap gap-2 mb-3">${t.fotos.map((f) => `<a href="${escapar(f)}" target="_blank" rel="noopener"><img src="${escapar(f)}" alt="Foto do livro oferecido"></a>`).join("")}</div>`
    : `<p class="small text-secundario">Sem fotos.</p>`;
  const mensagens = t.mensagens.map((m) => `
    <li><strong>${ACOES[m.acao] || m.acao}</strong> ${etiqueta(m.status)}
      <div class="quem">${quem(m)} · ${dataHora(m.criado_em)}</div>
      ${m.mensagem ? `<div class="small fst-italic">“${escapar(m.mensagem)}”</div>` : ""}${oferta(m.oferta)}</li>`).join("");

  const { el, modal } = abrirJanela(`
    <div class="modal-header"><h2 class="modal-title h5">Troca nº ${t.id} ${etiqueta(t.status)}</h2>
      <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Fechar"></button></div>
    <div class="modal-body">
      <div class="row g-4">
        <div class="col-md-7">
          <h3 class="h5 mb-1">${escapar(t.titulo)}</h3>
          <p class="text-secundario mb-2">${escapar(t.autor)} · ${ROTULOS.estado[t.estado]}</p>
          <p class="mb-2">${t.selos.map((s) => `<span class="badge text-bg-light border me-1">${ROTULOS.selo[s] || s}</span>`).join("")}</p>
          ${fotos}
          ${t.historia ? `<h4 class="h6">História do exemplar</h4><p class="small">${escapar(t.historia)}</p>` : ""}
          <h4 class="h6">O que o cliente quer</h4>
          <p class="small mb-1">${t.retorno === "item" ? `Livro do acervo: <strong>${escapar(t.produto_titulo || `#${t.produto_id}`)}</strong>` : "Crédito na loja"}
            ${t.valor_credito !== null ? ` · valor combinado ${reais(t.valor_credito)}` : ""}</p>
          <p class="small text-secundario">Cliente: ${escapar(t.usuario_nome)} · envia de ${escapar(end.cidade || "")}/${escapar(end.uf || "")} · frete pago ${reais(t.frete_envio)}</p>
        </div>
        <div class="col-md-5"><h4 class="h6">Negociação</h4><ul class="historico">${mensagens}</ul></div>
      </div>
      ${formularioDecisao(t)}
      <div class="alert alert-danger mt-3 mb-0 d-none" data-erro role="alert"></div>
    </div>`, { tamanho: "modal-xl" });

  const q = (s) => el.querySelector(s);
  const erro = q("[data-erro]");
  const falhar = (texto) => { erro.textContent = texto; erro.classList.remove("d-none"); };

  async function executar(caminho, corpo, sucesso) {
    el.querySelectorAll("button").forEach((b) => (b.disabled = true));
    try {
      await chamar(`/api/trocas/admin/trocas/${t.id}/${caminho}`, { metodo: "POST", corpo });
      avisar(sucesso);
      modal.hide();
    } catch (e) {
      // 409: outro administrador decidiu antes ("Esta proposta já foi avaliada por Maria.")
      falhar(e.message);
      el.querySelectorAll("button").forEach((b) => (b.disabled = false));
    }
    atualizarContadores();
    listar().catch(() => {});
  }

  el.querySelectorAll("[data-decidir]").forEach((b) => (b.onclick = () => {
    const acao = b.dataset.decidir;
    const mensagem = q("#d-mensagem").value.trim() || null;
    const valor = q("#d-valor").value ? q("#d-valor").value : null;
    const corpo = { acao, mensagem };
    if (acao === "aceitar") {
      if (!valor && t.valor_credito === null) return falhar("Informe o valor do livro em crédito para aceitar.");
      corpo.valor_credito = valor;
    }
    if (acao === "contrapropor") {
      if (!mensagem) return falhar("Escreva uma mensagem para a contraproposta.");
      const retorno = q("#d-retorno").value;
      if (retorno || valor) {
        corpo.oferta = { retorno: retorno || t.retorno, valor_credito: valor };
        if (corpo.oferta.retorno === "item") {
          corpo.oferta.produto_id = Number(q("#d-produto").value) || t.produto_id;
          if (!corpo.oferta.produto_id) return falhar("Informe o número do livro do acervo.");
        }
      }
    }
    const textos = { aceitar: "Troca aceita.", recusar: "Proposta recusada.", contrapropor: "Contraproposta enviada." };
    executar("responder", corpo, `${textos[acao]} O cliente foi avisado.`);
  }));
  if (q("[data-receber]")) q("[data-receber]").onclick = () =>
    executar("receber", undefined, "Livro recebido. O crédito foi liberado para o cliente.");
  if (q("[data-cancelar]")) q("[data-cancelar]").onclick = async () => {
    if (await confirmar("Cancelar esta troca? O livro do acervo reservado volta a ficar disponível.", { botao: "Cancelar troca", perigo: true })) {
      executar("cancelar", { mensagem: null }, "Troca cancelada.");
    }
  };
  if (q("[data-catalogo]")) q("[data-catalogo]").onclick = () => {
    const preco = q("#c-preco").value;
    if (!(Number(preco) > 0)) return falhar("Informe o preço de venda.");
    executar("catalogo", { preco, genero: q("#c-genero").value.trim() || null, descricao: q("#c-descricao").value.trim() || null },
      "Livro adicionado ao acervo. Quem tinha esta obra na lista de desejos será avisado.");
  };
}

// ---- Lista ----------------------------------------------------------------

async function listar() {
  const dados = await chamar("/api/trocas/admin/trocas?por_pagina=100");
  const permitidos = GRUPOS[grupo].status;
  const itens = dados.itens.filter((t) => permitidos.includes(t.status));
  const caixa = alvo.querySelector("#lista-trocas");
  alvo.querySelectorAll("[data-grupo]").forEach((b) => {
    const n = dados.itens.filter((t) => GRUPOS[b.dataset.grupo].status.includes(t.status)).length;
    b.querySelector("span").textContent = n ? ` (${n})` : "";
  });
  if (!itens.length) {
    caixa.innerHTML = `<p class="vazio">Nenhuma proposta aqui. Uma troca pode começar uma nova história.</p>`;
    return;
  }
  caixa.innerHTML = `
    <div class="tabela table-responsive"><table class="table table-hover">
      <thead><tr><th>Nº</th><th>Livro oferecido</th><th>Cliente</th><th>Quer receber</th><th>Status</th><th>Desde</th><th></th></tr></thead>
      <tbody>${itens.map((t) => `
        <tr>
          <td>${t.id}</td>
          <td><strong>${escapar(t.titulo)}</strong><div class="small text-secundario">${escapar(t.autor)} · ${ROTULOS.estado[t.estado]}</div></td>
          <td>${escapar(t.usuario_nome)}</td>
          <td class="small">${t.retorno === "item" ? escapar(t.produto_titulo || "Livro do acervo") : "Crédito"}${t.valor_credito !== null ? `<br>${reais(t.valor_credito)}` : ""}</td>
          <td>${etiqueta(t.status)}</td>
          <td class="small">${dataHora(t.criado_em)}</td>
          <td class="text-end"><button class="btn btn-sm btn-outline-secondary" data-abrir="${t.id}">Abrir</button></td>
        </tr>`).join("")}
      </tbody></table></div>`;
  caixa.querySelectorAll("[data-abrir]").forEach((b) => (b.onclick = () => abrir(b.dataset.abrir)));
}

export async function mostrar(conteudo) {
  alvo = conteudo;
  conteudo.innerHTML = `
    <div class="btn-group filtros mb-3 flex-wrap" role="group" aria-label="Filtrar trocas">
      ${Object.entries(GRUPOS).map(([v, g]) => `<button class="btn btn-sm ${v === grupo ? "active" : ""}" data-grupo="${v}">${g.rotulo}<span></span></button>`).join("")}
    </div>
    <div id="lista-trocas"></div>`;
  conteudo.querySelectorAll("[data-grupo]").forEach((b) => (b.onclick = () => {
    grupo = b.dataset.grupo;
    conteudo.querySelectorAll("[data-grupo]").forEach((x) => x.classList.toggle("active", x === b));
    listar();
  }));
  await listar();
}

export function aoNotificar(notificacao) {
  if (notificacao.ref_tipo === "troca") listar().catch(() => {});
}
