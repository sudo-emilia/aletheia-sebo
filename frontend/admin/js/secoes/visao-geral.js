// Visão geral: números do dia, estoque baixo, obras mais desejadas e aviso sobre o site.

import { escapar, ROTULOS } from "/js/api.js";
import { atualizarContadores, chamar } from "../painel.js";

const ICONES = { ok: "bi-check-circle-fill", alerta: "bi-exclamation-triangle-fill", falha: "bi-x-octagon-fill" };
let temporizador = null;
let alvo = null;

function cartao(numero, rotulo, link, icone) {
  return `
    <div class="col-6 col-lg-3">
      <a class="cartao h-100" href="${link}">
        <div class="d-flex justify-content-between align-items-start">
          <div class="numero">${numero}</div><i class="bi ${icone} fs-4 text-secundario" aria-hidden="true"></i>
        </div>
        <div class="numero-rotulo">${rotulo}</div>
      </a>
    </div>`;
}

async function desenhar() {
  const [v, desejados] = await Promise.all([
    atualizarContadores(),
    chamar("/api/desejos/admin/mais-desejados?limite=5").catch(() => null),
  ]);
  if (!v) throw new Error("Não foi possível carregar a visão geral.");
  const r = v.reservados_agora;
  const reservas = r ? `${r.total}` : "—";
  const detalheReservas = r ? `${r.carrinho} em carrinhos · ${r.troca} separados para trocas` : "Redis indisponível";

  const estoque = v.estoque_baixo.length
    ? `<div class="tabela"><table class="table table-sm">
        <thead><tr><th>Produto</th><th>Tipo</th><th class="text-end">Estoque</th></tr></thead>
        <tbody>${v.estoque_baixo.map((p) => `
          <tr><td>${escapar(p.titulo)}<div class="small text-secundario">${escapar(p.autor)}</div></td>
          <td>${ROTULOS.tipo[p.tipo] || p.tipo}</td>
          <td class="text-end"><span class="badge ${p.estoque === 0 ? "text-bg-danger" : "text-bg-warning"}">${p.estoque}</span></td></tr>`).join("")}
        </tbody></table></div>`
    : `<p class="vazio">Nenhum produto com estoque baixo.</p>`;

  const desejos = desejados && desejados.length
    ? `<div class="tabela"><table class="table table-sm">
        <thead><tr><th>Obra</th><th class="text-end">Leitores à espera</th></tr></thead>
        <tbody>${desejados.map((d) => `
          <tr><td>${escapar(d.titulo)}<div class="small text-secundario">${escapar(d.autor)}</div></td>
          <td class="text-end">${d.leitores} ${d.disponivel ? '<span class="badge text-bg-success ms-1">no acervo</span>' : ""}</td></tr>`).join("")}
        </tbody></table></div>`
    : `<p class="vazio">Há livros que escolhem ficar conosco.</p>`;

  alvo.innerHTML = `
    <div class="aviso-site ${v.site.situacao} mb-4" role="status">
      <i class="bi ${ICONES[v.site.situacao]} fs-5" aria-hidden="true"></i><span>${escapar(v.site.mensagem)}</span>
    </div>
    <div class="row g-3 mb-4">
      ${cartao(v.trocas_aguardando, "Propostas de troca aguardando", "#trocas", "bi-arrow-left-right")}
      ${cartao(v.pedidos_para_separar, "Pedidos para separar", "#pedidos", "bi-box-seam")}
      ${cartao(v.pedidos_para_enviar, "Pedidos para enviar", "#pedidos", "bi-truck")}
      ${cartao(reservas, `Exemplares reservados agora<br><span class="small">${detalheReservas}</span>`, "#produtos", "bi-lock")}
    </div>
    <div class="row g-4">
      <section class="col-lg-6"><h2 class="h5 mb-3">Estoque baixo</h2>${estoque}</section>
      <section class="col-lg-6"><h2 class="h5 mb-3">Mais desejados</h2>${desejos}</section>
    </div>
    <p class="small text-secundario mt-4 mb-0"><i class="bi bi-arrow-repeat"></i> Atualizado automaticamente a cada 15 segundos.</p>`;
}

export async function mostrar(conteudo) {
  alvo = conteudo;
  await desenhar();
  temporizador = setInterval(() => desenhar().catch(() => {}), 15000);
}

export function sair() {
  clearInterval(temporizador);
}

export function aoNotificar() {
  desenhar().catch(() => {});
}
