// Página "Status do sistema": estado de réplicas, serviços, banco, cache,
// filas e consumidores, atualizado a cada 3 segundos.

import { api, criarSessao, escapar } from "/js/api.js";

const sessao = criarSessao("aletheia.admin");
const conteudo = document.getElementById("conteudo");
const ICONES = { ok: "bi-check-circle-fill", alerta: "bi-exclamation-triangle-fill", falha: "bi-x-octagon-fill" };
const NOMES = {
  catalogo: "Catálogo", pedidos: "Pedidos", usuarios: "Usuários", trocas: "Trocas",
  notificacoes: "Notificações", desejos: "Lista de desejos", email: "E-mail",
};
let pausado = false;
let temporizador = null;

const numero = (n) => (n === null || n === undefined ? "—" : Number(n).toLocaleString("pt-BR"));
const metrica = (rotulo, valor) => `<div class="metrica"><span>${rotulo}</span><strong>${valor}</strong></div>`;
const ponto = (ok) => `<span class="ponto ${ok ? "no-ar" : "fora"}" aria-hidden="true"></span>`;

function grupo(nome, g) {
  const classe = g.no_ar === g.total ? "completo" : g.no_ar === 0 ? "zero" : "parcial";
  return `
    <div class="col-sm-6 col-lg-3">
      <div class="cartao grupo-servico h-100 ${g.no_ar < g.total ? "com-falha" : ""}">
        <div class="d-flex justify-content-between align-items-baseline mb-2">
          <h3>${NOMES[nome] || nome}</h3>
          <span class="contagem ${classe}" aria-label="${g.no_ar} de ${g.total} no ar">${g.no_ar}/${g.total}</span>
        </div>
        ${g.servidores.map((s) => `
          <div class="servidor ${s.no_ar ? "" : "fora"}">${ponto(s.no_ar)} ${escapar(s.nome)}
            <span class="ms-auto small">${s.no_ar ? "no ar" : "fora do ar"}</span></div>`).join("")}
      </div>
    </div>`;
}

function infraestrutura(s) {
  const itens = [
    ["MySQL", s.banco.mysql === "ok", "banco de dados oficial"],
    ["Redis", s.cache.redis === "ok", "cache e estado compartilhado"],
    ["RabbitMQ", s.mensageria.rabbitmq === "ok", "fila de mensagens"],
  ];
  return `
    <div class="col-sm-6 col-lg-3">
      <div class="cartao h-100">
        <h3 class="h6 mb-2" style="font-family: Inter, sans-serif">Infraestrutura</h3>
        ${itens.map(([n, ok, d]) => `<div class="servidor ${ok ? "" : "fora"}">${ponto(ok)} ${n}<span class="ms-auto small">${ok ? d : "fora do ar"}</span></div>`).join("")}
      </div>
    </div>`;
}

function cache(c) {
  if (c.redis !== "ok") return `<div class="cartao h-100"><p class="mb-0 text-danger">Redis fora do ar: o catálogo responde direto do MySQL.</p></div>`;
  const taxa = Math.round(c.taxa_acerto * 100);
  return `
    <div class="cartao h-100">
      <div class="d-flex justify-content-between align-items-baseline">
        <span>Taxa de acerto</span><span class="contagem completo">${taxa}%</span></div>
      <div class="barra my-2" role="progressbar" aria-valuenow="${taxa}" aria-valuemin="0" aria-valuemax="100"><span style="width:${taxa}%"></span></div>
      ${metrica("Consultas respondidas pelo Redis (hits)", numero(c.hits))}
      ${metrica("Consultas que foram ao MySQL (misses)", numero(c.misses))}
      ${metrica("Chaves do catálogo no Redis", numero(c.chaves))}
    </div>`;
}

function reservas(r) {
  if (!r) return `<div class="cartao h-100"><p class="mb-0 text-danger">Redis fora do ar.</p></div>`;
  return `
    <div class="cartao h-100">
      <div class="d-flex justify-content-between align-items-baseline">
        <span>Exemplares reservados agora</span><span class="contagem completo">${r.total}</span></div>
      ${metrica("Em carrinhos (com prazo)", r.carrinho)}
      ${metrica("Separados para trocas (sem prazo)", r.troca)}
      <p class="nota mt-2 mb-0">Cada reserva é um lock no Redis (reserva:produto:{id}).</p>
    </div>`;
}

function eventos(s) {
  const rt = s.mensageria.retransmissor;
  return `
    <div class="cartao h-100">
      ${metrica("Eventos aguardando publicação (MySQL)", numero(s.banco.eventos_pendentes))}
      ${metrica("Retransmissor", rt ? (rt.rabbitmq === "conectado" ? "conectado" : "aguardando o RabbitMQ") : "fora do ar")}
      ${metrica("Publicados desde o início do serviço", rt ? numero(rt.publicados) : "—")}
      <p class="nota mt-2 mb-0">Com o RabbitMQ parado, os eventos aguardam no MySQL e saem quando ele volta.</p>
    </div>`;
}

function filas(m) {
  if (m.rabbitmq !== "ok") return `<div class="alert alert-warning mb-0">RabbitMQ fora do ar: as decisões continuam sendo gravadas e os eventos aguardam no MySQL.</div>`;
  return `
    <div class="tabela table-responsive"><table class="table table-sm mb-0">
      <thead><tr><th>Fila</th><th class="text-end">Aguardando</th><th class="text-end">Em processamento</th><th class="text-end">Consumidores</th></tr></thead>
      <tbody>${m.filas.map((f) => `
        <tr><td>${escapar(f.nome)}</td><td class="text-end">${numero(f.prontas)}</td><td class="text-end">${numero(f.em_processamento)}</td>
        <td class="text-end">${f.consumidores ? f.consumidores : '<span class="text-danger">0</span>'}</td></tr>`).join("")}
      </tbody></table></div>`;
}

function consumidores(c) {
  const extras = {
    notificacoes: (d) => `${numero(d.conexoes_abertas)} conexões WebSocket`,
    email: (d) => `${numero(d.enviados)} e-mails enviados (SMTP ${escapar(d.smtp)})`,
    desejos: (d) => `${numero(d.avisos_gerados)} avisos gerados`,
  };
  return `
    <div class="tabela table-responsive"><table class="table table-sm mb-0">
      <thead><tr><th>Serviço</th><th class="text-end">Recebidas</th><th class="text-end">Processadas</th><th class="text-end">Repetidas</th><th class="text-end">Falhas</th><th>Detalhe</th></tr></thead>
      <tbody>${Object.entries(c).map(([nome, d]) => d ? `
        <tr><td>${NOMES[nome]}</td><td class="text-end">${numero(d.recebidas)}</td><td class="text-end">${numero(d.processadas)}</td>
        <td class="text-end">${numero(d.repetidas)}</td><td class="text-end">${d.falhas ? `<span class="text-danger">${numero(d.falhas)}</span>` : 0}</td>
        <td class="small">${extras[nome] ? extras[nome](d) : ""}</td></tr>` : `
        <tr><td>${NOMES[nome]}</td><td colspan="5" class="text-danger small">fora do ar: as mensagens aguardam na fila</td></tr>`).join("")}
      </tbody></table></div>
    <p class="nota mt-2 mb-0">Contadores desde o último início de cada serviço.</p>`;
}

function desenhar(s) {
  conteudo.innerHTML = `
    <div class="aviso-site ${s.situacao} mb-4" role="status">
      <i class="bi ${ICONES[s.situacao]} fs-5" aria-hidden="true"></i><span>${escapar(s.mensagem)}</span>
    </div>

    <h2 class="secao-titulo">Servidores</h2>
    <div class="row g-3">${Object.entries(s.servicos).map(([n, g]) => grupo(n, g)).join("")}${infraestrutura(s)}</div>
    <p class="nota mt-2">Cada réplica é consultada diretamente. Uma réplica fora do ar deixa de receber requisições do Nginx, e as outras continuam atendendo.</p>

    <h2 class="secao-titulo">Cache e estado compartilhado (Redis)</h2>
    <div class="row g-3"><div class="col-md-6">${cache(s.cache)}</div><div class="col-md-6">${reservas(s.reservas)}</div></div>

    <h2 class="secao-titulo">Mensageria (RabbitMQ)</h2>
    <div class="row g-3"><div class="col-lg-7">${filas(s.mensageria)}</div><div class="col-lg-5">${eventos(s)}</div></div>

    <h2 class="secao-titulo">Consumidores de eventos</h2>
    ${consumidores(s.consumidores)}`;
}

async function atualizar() {
  const atual = sessao.ler();
  if (!atual) {
    conteudo.innerHTML = `<div class="alert alert-warning">Entre no <a href="/admin/">painel</a> para ver o status do sistema.</div>`;
    return;
  }
  try {
    desenhar(await api("/api/painel/status", { token: atual.token }));
    document.getElementById("atualizado").textContent =
      `Atualizado às ${new Date().toLocaleTimeString("pt-BR")}`;
  } catch (erro) {
    if (erro.status === 401 || erro.status === 403) {
      sessao.apagar();
      conteudo.innerHTML = `<div class="alert alert-warning">Sessão expirada. Entre de novo no <a href="/admin/">painel</a>.</div>`;
      return;
    }
    document.getElementById("atualizado").textContent = `Sem resposta do serviço do painel (${erro.message})`;
  }
  if (!pausado) temporizador = setTimeout(atualizar, 3000);
}

document.getElementById("pausar").addEventListener("click", (evento) => {
  pausado = !pausado;
  evento.currentTarget.innerHTML = pausado
    ? '<i class="bi bi-play-fill"></i> Continuar'
    : '<i class="bi bi-pause-fill"></i> Pausar';
  clearTimeout(temporizador);
  if (!pausado) atualizar();
});

atualizar();
