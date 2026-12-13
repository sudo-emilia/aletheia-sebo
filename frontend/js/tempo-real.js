// Conexão WebSocket com o serviço de notificações.
// O token vai na primeira mensagem (não na URL). Se a conexão cair, por
// exemplo quando o serviço reinicia, uma nova tentativa é feita com espera
// crescente (1 s, 2 s, 4 s... até 30 s).

export function conectarNotificacoes({ token, aoReceber, aoMudarEstado = () => {} }) {
  let ws = null;
  let espera = 1000;
  let encerrado = false;
  let temporizador = null;

  function abrir() {
    const protocolo = location.protocol === "https:" ? "wss:" : "ws:";
    ws = new WebSocket(`${protocolo}//${location.host}/api/notificacoes/ws`);
    ws.onopen = () => ws.send(JSON.stringify({ token }));
    ws.onmessage = (evento) => {
      const mensagem = JSON.parse(evento.data);
      if (mensagem.tipo === "conectado") {
        espera = 1000;
        aoMudarEstado(true);
      }
      aoReceber(mensagem);
    };
    ws.onclose = (evento) => {
      aoMudarEstado(false);
      // 4401: token recusado; não adianta tentar de novo com o mesmo token
      if (encerrado || evento.code === 4401) return;
      temporizador = setTimeout(abrir, espera);
      espera = Math.min(espera * 2, 30000);
    };
  }

  abrir();
  return {
    encerrar() {
      encerrado = true;
      clearTimeout(temporizador);
      if (ws) ws.close();
    },
  };
}
