"""Configuração do serviço, lida das variáveis de ambiente."""

from urllib.parse import quote

from pydantic_settings import BaseSettings


class Configuracao(BaseSettings):
    servidor_nome: str = "email"
    tz: str = "America/Sao_Paulo"

    # MySQL
    mysql_host: str = "mysql"
    mysql_port: int = 3306
    mysql_database: str
    mysql_user: str
    mysql_password: str

    # Redis (leitura do código de redefinição de senha gerado pelo serviço de usuários)
    redis_host: str = "redis"
    redis_port: int = 6379
    redis_password: str = ""

    # RabbitMQ
    rabbitmq_host: str = "rabbitmq"
    rabbitmq_port: int = 5672
    rabbitmq_user: str
    rabbitmq_password: str

    # Servidor SMTP (Mailpit no ambiente do trabalho)
    smtp_host: str = "mailpit"
    smtp_port: int = 1025
    email_remetente: str = "Aletheia — Sebo <nao-responda@aletheia-sebo.com>"

    # Endereço público do site, usado nos links dos e-mails
    site_url: str = "http://localhost"

    @property
    def rabbitmq_url(self) -> str:
        return (
            f"amqp://{quote(self.rabbitmq_user, safe='')}:{quote(self.rabbitmq_password, safe='')}"
            f"@{self.rabbitmq_host}:{self.rabbitmq_port}/"
        )


config = Configuracao()
