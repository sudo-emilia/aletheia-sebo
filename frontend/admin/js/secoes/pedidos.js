// Pedidos: filtro por status, detalhes e avanço do status
// (Pago → Separando → Enviado → Saiu para entrega). "Saiu para entrega" faz o papel
// dos Correios na demonstração. "Entregue" chega sozinho: é registrado pelos Correios
// (simulados) ou pelo cliente, e o painel só acompanha.

import { dataCurta, dataHora, escapar, reais, ROTULOS } from "/js/api.js";
import { abrirJanela, atualizarContadores, avisar, chamar } from "../painel.js";

const PROXIMOS = { pago: ["separando"], separando: ["enviado"], enviado: ["saiu_entrega"] };
const ACAO = { separando: "Marcar como separando", enviado: "Marcar como enviado", saiu_entrega: "Saiu para entrega (Correios)" };
const AVISO = {
  separando: "O cliente foi avisado.", enviado: "Código de rastreio gerado e cliente avisado.",
  saiu_entrega: "O cliente foi avisado. A entrega será confirmada pelo cliente ou pelos Correios.",
};
let alvo = null;
let filtro = "pago";

const etiqueta = (status) => `<span class="status-pedido st-${status}">${ROTULOS.pedido[status]}</span>`;

const botoes = (pedido, tamanho = "") => (PROXIMOS[pedido.status] || []).map((novo, i) => `
  <button type="button" class="btn ${tamanho} ${i === 0 ? "btn-verde" : "btn-outline-secondary"} text-nowrap"
    data-avancar="${pedido.id}" data-novo="${novo}">${ACAO[novo]}</button>`).join(" ");

async function avancar(pedido, novo, aoTerminar) {
  try {
    await chamar(`/api/pedidos/admin/pedidos/${pedido.id}/status`, { metodo: "PUT", corpo: { status: novo } });
    avisar(`Pedido nº ${pedido.id}: ${ROTULOS.pedido[novo]}. ${AVISO[novo]}`);
  } catch (erro) {
    // 409: outro administrador alterou o pedido antes
    avisar(erro.message, "erro");
  }
  atualizarContadores();
  if (aoTerminar) aoTerminar();
  listar();
}

function detalhes(pedido) {
  const e = pedido.endereco;
  const itens = pedido.itens.map((i) => `
    <tr><td>${escapar(i.titulo)}<div class="small text-secundario">${escapar(i.autor)} · ${ROTULOS.tipo[i.tipo] || i.tipo}</div></td>
    <td class="text-center">${i.quantidade}</td><td class="text-end">${reais(i.preco_unitario * i.quantidade)}</td></tr>`).join("");
  const historico = pedido.historico.map((h) => `
    <li><strong>${ROTULOS.pedido[h.status]}</strong>
      <div class="quem">${h.alterado_por_nome ? `por ${escapar(h.alterado_por_nome)} · ` : ""}${dataHora(h.alterado_em)}</div></li>`).join("");
  const rastreio = pedido.codigo_rastreio ? `
    <h3 class="h6 mt-3">Rastreio (simulação dos Correios)</h3>
    <p class="small mb-2"><span class="rastreio-codigo fw-semibold">${escapar(pedido.codigo_rastreio)}</span><br>
      ${pedido.status === "entregue"
        ? `Entregue · ${pedido.entrega_confirmada_por === "cliente" ? "confirmado pelo cliente" : "informado pelos Correios"}`
        : `Previsão de entrega: ${dataCurta(pedido.previsao_entrega)}`}</p>
    <ul class="rastreio">${pedido.rastreio.map((r) => `
      <li>${escapar(r.descricao)}<div class="quando">${escapar(r.local)} · ${dataHora(r.momento)}</div></li>`).join("")}</ul>` : "";

  const { el, modal } = abrirJanela(`
    <div class="modal-header"><h2 class="modal-title h5">Pedido nº ${pedido.id} ${etiqueta(pedido.status)}</h2>
      <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Fechar"></button></div>
    <div class="modal-body">
      <div class="row g-4">
        <div class="col-md-7">
          <h3 class="h6">Itens</h3>
          <div class="tabela mb-3"><table class="table table-sm"><tbody>${itens}</tbody>
            <tfoot>
              <tr><td colspan="2">Subtotal</td><td class="text-end">${reais(pedido.subtotal)}</td></tr>
              <tr><td colspan="2">Frete</td><td class="text-end">${reais(pedido.frete)}</td></tr>
              ${pedido.credito_usado ? `<tr><td colspan="2">Crédito de troca</td><td class="text-end">− ${reais(pedido.credito_usado)}</td></tr>` : ""}
              <tr class="fw-semibold"><td colspan="2">Total</td><td class="text-end">${reais(pedido.total)}</td></tr>
            </tfoot></table></div>
          <p class="small mb-0">Pagamento: ${ROTULOS.pagamento[pedido.metodo_pagamento]}${pedido.cartao_final ? ` final ${pedido.cartao_final}` : ""} · pago ${reais(pedido.valor_pago)}</p>
        </div>
        <div class="col-md-5">
          <h3 class="h6">Entrega</h3>
          <p class="small">${escapar(e.destinatario)}<br>${escapar(e.logradouro)}, ${escapar(e.numero)}${e.complemento ? ` — ${escapar(e.complemento)}` : ""}<br>
            ${escapar(e.bairro)} · ${escapar(e.cidade)}/${escapar(e.uf)}<br>CEP ${escapar(e.cep)} · ${escapar(e.telefone || "")}</p>
          <h3 class="h6">Histórico</h3>
          <ul class="historico">${historico}</ul>
          ${rastreio}
        </div>
      </div>
    </div>
    <div class="modal-footer">
      <button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">Fechar</button>
      ${botoes(pedido)}
    </div>`);
  el.querySelectorAll("[data-avancar]").forEach((b) => (b.onclick = () => {
    el.querySelectorAll("[data-avancar]").forEach((x) => (x.disabled = true));
    avancar(pedido, b.dataset.novo, () => modal.hide());
  }));
}

async function listar() {
  const consulta = filtro ? `?status=${filtro}&por_pagina=100` : "?por_pagina=100";
  const dados = await chamar(`/api/pedidos/admin/pedidos${consulta}`);
  const caixa = alvo.querySelector("#lista-pedidos");
  if (!dados.itens.length) {
    caixa.innerHTML = `<p class="vazio">Nenhum pedido ${filtro ? `com status "${ROTULOS.pedido[filtro]}"` : ""}.</p>`;
    return;
  }
  caixa.innerHTML = `
    <div class="tabela table-responsive"><table class="table table-hover">
      <thead><tr><th>Nº</th><th>Data</th><th>Cliente</th><th>Itens</th><th class="text-end">Total</th><th>Status</th><th></th></tr></thead>
      <tbody>${dados.itens.map((p) => `
        <tr>
          <td><button class="btn btn-link p-0" data-ver="${p.id}">${p.id}</button></td>
          <td>${dataHora(p.criado_em)}</td>
          <td>${escapar(p.endereco.destinatario)}<div class="small text-secundario">${escapar(p.endereco.cidade)}/${escapar(p.endereco.uf)}</div></td>
          <td>${p.itens.map((i) => escapar(i.titulo)).join(", ")}</td>
          <td class="text-end">${reais(p.total)}</td>
          <td>${etiqueta(p.status)}${p.codigo_rastreio ? `<div class="small rastreio-codigo text-secundario">${escapar(p.codigo_rastreio)}</div>` : ""}</td>
          <td class="text-end">${botoes(p, "btn-sm")}</td>
        </tr>`).join("")}
      </tbody></table></div>`;
  const porId = Object.fromEntries(dados.itens.map((p) => [p.id, p]));
  caixa.querySelectorAll("[data-ver]").forEach((b) => (b.onclick = () => detalhes(porId[b.dataset.ver])));
  caixa.querySelectorAll("[data-avancar]").forEach((b) => (b.onclick = () => {
    caixa.querySelectorAll(`[data-avancar="${b.dataset.avancar}"]`).forEach((x) => (x.disabled = true));
    avancar(porId[b.dataset.avancar], b.dataset.novo);
  }));
}

export async function mostrar(conteudo) {
  alvo = conteudo;
  const filtros = [
    ["pago", "Para separar"], ["separando", "Para enviar"], ["enviado", "Enviados"],
    ["saiu_entrega", "Saíram para entrega"], ["entregue", "Entregues"], ["", "Todos"],
  ];
  conteudo.innerHTML = `
    <div class="btn-group filtros mb-3" role="group" aria-label="Filtrar pedidos">
      ${filtros.map(([v, r]) => `<button class="btn btn-sm ${v === filtro ? "active" : ""}" data-filtro="${v}">${r}</button>`).join("")}
    </div>
    <div id="lista-pedidos"></div>`;
  conteudo.querySelectorAll("[data-filtro]").forEach((b) => (b.onclick = () => {
    filtro = b.dataset.filtro;
    conteudo.querySelectorAll("[data-filtro]").forEach((x) => x.classList.toggle("active", x === b));
    listar();
  }));
  await listar();
}

export function aoNotificar() {
  listar().catch(() => {});
}
