// Comunicação com a API REST (sempre por URLs relativas: /api/...)
// e funções de formatação usadas pelas páginas.

export class ErroApi extends Error {
  constructor(status, mensagem, dados) {
    super(mensagem);
    this.status = status;
    this.dados = dados;
  }
}

// Sessão guardada no navegador. O painel usa sessionStorage: cada aba tem o
// seu login, o que permite dois administradores em duas abas ao mesmo tempo.
export function criarSessao(chave, armazenamento = sessionStorage) {
  return {
    ler() {
      try {
        const dados = JSON.parse(armazenamento.getItem(chave) || "null");
        if (dados && new Date(dados.expira_em) > new Date()) return dados;
      } catch { /* sessão inválida */ }
      armazenamento.removeItem(chave);
      return null;
    },
    gravar(dados) { armazenamento.setItem(chave, JSON.stringify(dados)); },
    apagar() { armazenamento.removeItem(chave); },
  };
}

// Mensagem legível a partir da resposta de erro do FastAPI
function mensagemDeErro(status, corpo) {
  const detalhe = corpo && corpo.detail;
  if (typeof detalhe === "string") return detalhe;
  if (Array.isArray(detalhe)) {
    return detalhe.map((d) => (d.msg || "").replace(/^Value error, /, "")).join(" ");
  }
  if (detalhe && typeof detalhe === "object" && detalhe.mensagem) return detalhe.mensagem;
  if (status === 0) return "Sem conexão com o servidor.";
  if (status >= 500) return "O serviço está temporariamente indisponível. Tente novamente em instantes.";
  return `Erro ${status}.`;
}

// Requisição à API. Corpo em JSON, ou FormData para envio de arquivos.
export async function api(caminho, { metodo = "GET", corpo, token, sinal } = {}) {
  const cabecalhos = {};
  if (token) cabecalhos.Authorization = `Bearer ${token}`;
  let body;
  if (corpo instanceof FormData) {
    body = corpo;
  } else if (corpo !== undefined) {
    cabecalhos["Content-Type"] = "application/json";
    body = JSON.stringify(corpo);
  }
  let resposta;
  try {
    resposta = await fetch(caminho, { method: metodo, headers: cabecalhos, body, signal: sinal });
  } catch (erro) {
    if (erro.name === "AbortError") throw erro;
    throw new ErroApi(0, mensagemDeErro(0));
  }
  const texto = await resposta.text();
  let dados = null;
  try { dados = texto ? JSON.parse(texto) : null; } catch { dados = null; }
  if (!resposta.ok) throw new ErroApi(resposta.status, mensagemDeErro(resposta.status, dados), dados);
  return dados;
}

// ---- Formatação ---------------------------------------------------------

const moeda = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
export const reais = (valor) => (valor === null || valor === undefined ? "—" : moeda.format(valor));

export function dataHora(iso) {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
}

// Data sem hora (2026-12-18 → 18/12/2026), sem conversão de fuso
export function dataCurta(iso) {
  if (!iso) return "—";
  const [ano, mes, dia] = String(iso).slice(0, 10).split("-");
  return `${dia}/${mes}/${ano}`;
}

export function escapar(texto) {
  return String(texto ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
  ));
}

export const ROTULOS = {
  tipo: {
    livro_novo: "Livro novo", livro_usado: "Livro usado", independente: "Autor independente",
    vinil: "Vinil", cd: "CD", dvd: "DVD",
  },
  estado: { novo: "Novo", muito_bom: "Muito bom", bom: "Bom", regular: "Regular" },
  selo: {
    com_dedicatoria: "Com dedicatória", com_anotacoes: "Com anotações", marcas_leitura: "Marcas de leitura",
    paginas_amareladas: "Páginas amareladas", capa_original: "Capa original", primeira_edicao: "Primeira edição",
    encarte: "Encarte", riscos_leves: "Riscos leves", edicao_nacional: "Edição nacional",
    edicao_importada: "Edição importada",
  },
  pedido: {
    pago: "Pago", separando: "Separando", enviado: "Enviado", saiu_entrega: "Saiu para entrega", entregue: "Entregue",
  },
  troca: {
    enviada: "Enviada", em_analise: "Em análise", contraproposta: "Contraproposta", aceita: "Aceita",
    recusada: "Recusada", recebida: "Recebida", concluida: "Concluída", cancelada: "Cancelada",
  },
  pagamento: { pix: "Pix", cartao: "Cartão", credito: "Crédito de troca" },
};

export const TIPOS_LIVRO = ["livro_novo", "livro_usado", "independente"];
export const SELOS_LIVRO = [
  "com_dedicatoria", "com_anotacoes", "marcas_leitura", "paginas_amareladas", "capa_original", "primeira_edicao",
];
export const SELOS_DISCO = ["capa_original", "encarte", "riscos_leves", "edicao_nacional", "edicao_importada"];
