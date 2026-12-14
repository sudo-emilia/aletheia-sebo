// Formulário de proposta de troca: sobre o livro, localização (frete) e o que o leitor quer em troca.
// Quando a proposta parte da página de um livro (?produto=ID), ele já vem escolhido.

import { api, escapar, reais, ROTULOS, SELOS_LIVRO, TIPOS_LIVRO } from "/js/api.js";
import {
  iniciarPagina, usuario, chamar, abrirLogin, avisar, capa, formularioEndereco, lerEndereco, $, $$,
} from "/js/site.js";

iniciarPagina({ ativo: "trocas" });

const area = $("#area-troca");
const MAX_FOTOS = 5;
const LIMITE_PROPOSTAS = 3;
const produtoInicial = Number(new URLSearchParams(location.search).get("produto")) || null;

const estado = { fotos: [], enderecos: [], escolhido: null };

async function mostrar() {
  if (!usuario()) {
    area.innerHTML = `
      <div class="caixa text-center py-5">
        <i class="bi bi-arrow-left-right fs-1" style="color: var(--verde-medio)" aria-hidden="true"></i>
        <p class="fs-5 mt-2">Entre na sua conta para propor uma troca.</p>
        <button class="btn btn-vinho" type="button" id="entrar-troca">Entrar ou criar conta</button>
      </div>`;
    $("#entrar-troca").onclick = () => abrirLogin({ motivo: "Entre para propor uma troca ao sebo." });
    return;
  }
  area.innerHTML = `<p class="texto-suave">Preparando o formulário…</p>`;
  try {
    const [trocas, enderecos] = await Promise.all([chamar("/api/trocas/trocas"), chamar("/api/pedidos/enderecos")]);
    const abertas = trocas.filter((t) => ["enviada", "em_analise", "contraproposta"].includes(t.status)).length;
    if (abertas >= LIMITE_PROPOSTAS) {
      area.innerHTML = `<div class="caixa"><p class="mb-2">Você já tem ${LIMITE_PROPOSTAS} propostas em análise, o limite por leitor.</p>
        <p class="texto-suave">Assim que o sebo responder a uma delas, você pode enviar outra.</p>
        <a class="btn btn-vinho" href="/minha-conta.html?aba=trocas">Ver minhas trocas</a></div>`;
      return;
    }
    estado.enderecos = enderecos;
    if (produtoInicial && !estado.escolhido) {
      try {
        const p = await api(`/api/catalogo/produtos/${produtoInicial}`);
        if (TIPOS_LIVRO.includes(p.tipo) && p.estoque > 0) estado.escolhido = p;
      } catch { /* livro indisponível: o leitor escolhe outro */ }
    }
    formulario();
  } catch (erro) {
    if (erro.status !== 401) area.innerHTML = `<div class="alert alert-warning">${escapar(erro.message)}</div>`;
  }
}

// ---- Formulário ----------------------------------------------------------------

function formulario() {
  const temEndereco = estado.enderecos.length > 0;
  area.innerHTML = `
    <form class="form-troca" id="form-troca" novalidate>
      <section class="caixa mb-3 bloco-form" aria-labelledby="b1">
        <h2 id="b1">Sobre o livro</h2>
        <div class="row g-3">
          <div class="col-md-7"><label class="form-label" for="t-titulo">Título</label>
            <input class="form-control" id="t-titulo" required maxlength="200"></div>
          <div class="col-md-5"><label class="form-label" for="t-autor">Autor</label>
            <input class="form-control" id="t-autor" required maxlength="200"></div>
          <div class="col-md-5"><label class="form-label" for="t-estado">Estado de conservação</label>
            <select class="form-select" id="t-estado" required>
              <option value="">Escolha</option>
              ${Object.entries(ROTULOS.estado).map(([v, r]) => `<option value="${v}">${r}</option>`).join("")}
            </select></div>
          <div class="col-12"><fieldset><legend class="form-label">Características <span class="texto-suave fw-normal">(opcional)</span></legend>
            <div class="d-flex flex-wrap gap-3">${SELOS_LIVRO.map((s) => `
              <div class="form-check"><input class="form-check-input" type="checkbox" name="selo" value="${s}" id="s-${s}">
                <label class="form-check-label" for="s-${s}">${ROTULOS.selo[s]}</label></div>`).join("")}</div>
          </fieldset></div>
          <div class="col-12"><span class="form-label d-block" id="rotulo-fotos">Fotos <span class="texto-suave fw-normal">(até ${MAX_FOTOS}; JPG, PNG ou WebP de até 5 MB)</span></span>
            <div class="fotos-envio" id="fotos" aria-labelledby="rotulo-fotos"></div></div>
          <div class="col-12"><label class="form-label" for="t-historia">Conte a história desse livro <span class="texto-suave fw-normal">(opcional)</span></label>
            <textarea class="form-control" id="t-historia" rows="3" maxlength="2000" placeholder="De onde ele veio, quem o leu, alguma dedicatória…"></textarea></div>
        </div>
      </section>

      <section class="caixa mb-3 bloco-form" aria-labelledby="b2">
        <h2 id="b2">De onde o livro sai</h2>
        <p class="small texto-suave">O endereço define o frete do envio do seu livro até o sebo. Você paga o envio, e esse valor volta como crédito quando o livro chega.</p>
        ${temEndereco ? `
          <fieldset class="d-grid gap-2 mb-3"><legend class="visually-hidden">Endereço de origem</legend>
            ${estado.enderecos.map((e, i) => `
              <label class="opcao"><div class="d-flex gap-2">
                <input class="form-check-input mt-1" type="radio" name="endereco" value="${e.id}" ${i === estado.enderecos.length - 1 ? "checked" : ""}>
                <span class="flex-fill">${escapar(e.cidade)}/${escapar(e.uf)} · CEP ${escapar(e.cep.replace(/(\d{5})(\d{3})/, "$1-$2"))}<br><span class="small texto-suave">${escapar(e.logradouro)}, ${escapar(e.numero)}</span></span>
                <span class="small text-nowrap">Frete ${reais(e.frete)}</span></div></label>`).join("")}
            <label class="opcao"><input class="form-check-input me-2" type="radio" name="endereco" value="novo"> Outro endereço</label>
          </fieldset>` : ""}
        <div id="novo-endereco" class="${temEndereco ? "d-none" : ""}">${formularioEndereco("troca")}</div>
      </section>

      <section class="caixa mb-3 bloco-form" aria-labelledby="b3">
        <h2 id="b3">O que você quer em troca</h2>
        <fieldset class="d-grid gap-2 mb-3"><legend class="visually-hidden">Forma de retorno</legend>
          <label class="opcao"><input class="form-check-input me-2" type="radio" name="retorno" value="item" ${estado.escolhido ? "checked" : ""}>
            <strong>Um livro do acervo</strong> <span class="small texto-suave d-block ms-4">Fica separado para você quando a troca for aceita.</span></label>
          <label class="opcao"><input class="form-check-input me-2" type="radio" name="retorno" value="credito" ${estado.escolhido ? "" : "checked"}>
            <strong>Crédito na loja</strong> <span class="small texto-suave d-block ms-4">Para usar em qualquer compra, quando quiser.</span></label>
        </fieldset>
        <div id="escolha-livro" class="${estado.escolhido ? "" : "d-none"} mb-3"></div>
        <label class="form-label" for="t-mensagem">Mensagem para o sebo <span class="texto-suave fw-normal">(opcional)</span></label>
        <textarea class="form-control" id="t-mensagem" rows="3" maxlength="2000" aria-describedby="ajuda-mensagem"></textarea>
        <div class="form-text" id="ajuda-mensagem">Se quiser, diga quanto espera receber pelo seu livro. O sebo avalia e responde com o valor.</div>
      </section>

      <div id="erro-troca" class="alert alert-danger d-none" role="alert"></div>
      <button class="btn btn-vinho btn-lg" type="submit">Enviar proposta</button>
    </form>`;
  desenharFotos();
  desenharEscolha();
}

// ---- Fotos ------------------------------------------------------------------------

function desenharFotos() {
  $("#fotos").innerHTML = estado.fotos.map((url, i) => `
    <figure><img src="${escapar(url)}" alt="Foto ${i + 1} do livro">
      <button type="button" data-remover-foto="${i}" aria-label="Remover foto ${i + 1}"><i class="bi bi-x-lg" aria-hidden="true"></i></button></figure>`).join("")
    + (estado.fotos.length < MAX_FOTOS ? `
      <label class="adicionar-foto"><span><i class="bi bi-camera fs-4 d-block" aria-hidden="true"></i>Adicionar foto</span>
        <input type="file" accept="image/jpeg,image/png,image/webp" class="visually-hidden" id="entrada-foto" multiple></label>` : "");
}

async function enviarFotos(arquivos) {
  const livres = MAX_FOTOS - estado.fotos.length;
  const lista = [...arquivos].slice(0, livres);
  if (arquivos.length > livres) avisar(`Só cabem mais ${livres} foto(s).`, "info");
  for (const arquivo of lista) {
    if (arquivo.size > 5 * 1024 * 1024) {
      avisar(`“${arquivo.name}” passa de 5 MB.`, "erro");
      continue;
    }
    const corpo = new FormData();
    corpo.append("arquivo", arquivo);
    try {
      const { url } = await chamar("/api/trocas/fotos", { metodo: "POST", corpo });
      estado.fotos.push(url);
      desenharFotos();
    } catch (erro) {
      avisar(`${arquivo.name}: ${erro.message}`, "erro");
    }
  }
}

// ---- Escolha do livro do acervo -------------------------------------------------

function desenharEscolha() {
  const caixa = $("#escolha-livro");
  if (estado.escolhido) {
    const p = estado.escolhido;
    caixa.innerHTML = `
      <div class="escolhido">${capa(p)}
        <div class="flex-fill"><strong>${escapar(p.titulo)}</strong><br><span class="small texto-suave">${escapar(p.autor)} · ${escapar(ROTULOS.estado[p.estado])} · ${reais(p.preco)}</span></div>
        <button type="button" class="btn btn-link btn-sm" id="trocar-escolha">Escolher outro</button>
      </div>`;
    return;
  }
  caixa.innerHTML = `
    <label class="form-label" for="busca-acervo">Buscar livro no acervo</label>
    <input class="form-control" id="busca-acervo" type="search" placeholder="Título ou autor" autocomplete="off" aria-controls="resultado-acervo">
    <div class="list-group resultado-busca mt-2" id="resultado-acervo" aria-live="polite"></div>`;
  buscarLivros("");
}

let temporizadorBusca = null;
async function buscarLivros(termo) {
  const destino = $("#resultado-acervo");
  if (!destino) return;
  const consulta = new URLSearchParams({ por_pagina: "6" });
  TIPOS_LIVRO.forEach((t) => consulta.append("tipo", t));
  if (termo) consulta.set("busca", termo);
  try {
    const pagina = await api(`/api/catalogo/produtos?${consulta}`);
    destino.innerHTML = pagina.itens.length
      ? pagina.itens.map((p) => `
          <button type="button" class="list-group-item list-group-item-action d-flex justify-content-between gap-2" data-escolher="${p.id}">
            <span><strong>${escapar(p.titulo)}</strong> <span class="small texto-suave">· ${escapar(p.autor)}</span></span>
            <span class="small">${reais(p.preco)}</span></button>`).join("")
      : `<p class="small texto-suave mb-0">Nenhum livro disponível com essa busca.</p>`;
    destino.dataset.itens = JSON.stringify(pagina.itens);
  } catch (erro) {
    destino.innerHTML = `<p class="small text-danger mb-0">${escapar(erro.message)}</p>`;
  }
}

// ---- Eventos do formulário ----------------------------------------------------

area.addEventListener("change", (e) => {
  if (e.target.id === "entrada-foto") enviarFotos(e.target.files);
  if (e.target.name === "endereco") $("#novo-endereco").classList.toggle("d-none", e.target.value !== "novo");
  if (e.target.name === "retorno") $("#escolha-livro").classList.toggle("d-none", e.target.value !== "item");
});

area.addEventListener("input", (e) => {
  if (e.target.id !== "busca-acervo") return;
  clearTimeout(temporizadorBusca);
  temporizadorBusca = setTimeout(() => buscarLivros(e.target.value.trim()), 300);
});

area.addEventListener("click", (e) => {
  const remover = e.target.closest("[data-remover-foto]");
  if (remover) {
    estado.fotos.splice(Number(remover.dataset.removerFoto), 1);
    return desenharFotos();
  }
  const escolher = e.target.closest("[data-escolher]");
  if (escolher) {
    const itens = JSON.parse($("#resultado-acervo").dataset.itens || "[]");
    estado.escolhido = itens.find((p) => p.id === Number(escolher.dataset.escolher));
    desenharEscolha();
    $("#trocar-escolha").focus();
    return;
  }
  if (e.target.closest("#trocar-escolha")) {
    estado.escolhido = null;
    desenharEscolha();
    $("#busca-acervo").focus();
  }
});

area.addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target;
  const erro = $("#erro-troca");
  erro.classList.add("d-none");
  const falhar = (texto) => {
    erro.textContent = texto;
    erro.classList.remove("d-none");
    erro.scrollIntoView({ block: "center", behavior: "smooth" });
  };

  const escolhaEndereco = $("input[name=endereco]:checked", form);
  const novoEndereco = !escolhaEndereco || escolhaEndereco.value === "novo";
  const camposObrigatorios = [$("#t-titulo"), $("#t-autor"), $("#t-estado"),
    ...(novoEndereco ? $$("#novo-endereco input, #novo-endereco select") : [])];
  const invalido = camposObrigatorios.find((c) => !c.checkValidity());
  if (invalido) return invalido.reportValidity();

  const retorno = $("input[name=retorno]:checked", form).value;
  if (retorno === "item" && !estado.escolhido) return falhar("Escolha o livro do acervo que você quer em troca.");

  const botao = e.submitter;
  botao.disabled = true;
  try {
    let enderecoId = escolhaEndereco && !novoEndereco ? Number(escolhaEndereco.value) : null;
    if (novoEndereco) {
      const novo = await chamar("/api/pedidos/enderecos", { metodo: "POST", corpo: lerEndereco($("#novo-endereco")) });
      estado.enderecos.push(novo);
      enderecoId = novo.id;
    }
    const troca = await chamar("/api/trocas/trocas", {
      metodo: "POST",
      corpo: {
        titulo: $("#t-titulo").value,
        autor: $("#t-autor").value,
        estado: $("#t-estado").value,
        selos: $$("input[name=selo]:checked", form).map((c) => c.value),
        fotos: estado.fotos,
        historia: $("#t-historia").value.trim() || null,
        endereco_id: enderecoId,
        retorno,
        produto_id: retorno === "item" ? estado.escolhido.id : null,
        mensagem: $("#t-mensagem").value.trim() || null,
      },
    });
    estado.fotos = [];
    area.innerHTML = `
      <div class="caixa confirmado">
        <i class="bi bi-send-check" aria-hidden="true"></i>
        <h2 class="mt-2">Uma troca pode começar uma nova história.</h2>
        <p>Sua proposta nº ${troca.id} (“${escapar(troca.titulo)}”) foi enviada. Situação: <span class="status cinza">Enviada</span></p>
        <p class="texto-suave">Você é avisado aqui no site e por e-mail quando o sebo responder.</p>
        <a class="btn btn-vinho" href="/minha-conta.html?aba=trocas#troca-${troca.id}">Acompanhar a troca</a>
      </div>`;
    area.scrollIntoView({ block: "start" });
  } catch (err) {
    botao.disabled = false;
    if (err.status !== 401) falhar(err.message);
  }
});

document.addEventListener("aletheia:sessao", mostrar);
mostrar();
