"""Envio de e-mails por SMTP.

No ambiente do trabalho o servidor SMTP é o Mailpit: ele recebe as mensagens
de verdade e as mostra numa caixa de entrada web, sem entregá-las a ninguém.
"""

from email.message import EmailMessage
from email.utils import formataddr, make_msgid

import aiosmtplib

from . import textos
from .config import config

# Situação do último envio, exibida em /estatisticas
estado = {"smtp": "sem envios", "enviados": 0}


async def enviar(para_nome: str, para_email: str, email: textos.Email) -> None:
    mensagem = EmailMessage()
    mensagem["From"] = config.email_remetente
    mensagem["To"] = formataddr((para_nome, para_email))
    mensagem["Subject"] = email.assunto
    mensagem["Message-ID"] = make_msgid(domain="aletheia-sebo.com")
    mensagem.set_content(textos.texto_simples(email, para_nome))
    mensagem.add_alternative(textos.html(email, para_nome), subtype="html")
    try:
        await aiosmtplib.send(
            mensagem,
            hostname=config.smtp_host,
            port=config.smtp_port,
            start_tls=False,
            use_tls=False,
            timeout=10,
        )
    except Exception:
        estado["smtp"] = "indisponivel"
        raise
    estado["smtp"] = "ok"
    estado["enviados"] += 1
