"""Configuração do serviço, lida das variáveis de ambiente."""

from urllib.parse import quote

from pydantic import Field
from pydantic_settings import BaseSettings


class Configuracao(BaseSettings):
    servidor_nome: str = "notificacoes"
    tz: str = "America/Sao_Paulo"

    # MySQL
    mysql_host: str = "mysql"
    mysql_port: int = 3306
    mysql_database: str
    mysql_user: str
    mysql_password: str

    # RabbitMQ
    rabbitmq_host: str = "rabbitmq"
    rabbitmq_port: int = 5672
    rabbitmq_user: str
    rabbitmq_password: str

    # Segredo compartilhado com o serviço de usuários, usado para conferir o JWT
    jwt_segredo: str = Field(min_length=32)

    # Prazo para o navegador enviar o token depois de abrir o WebSocket, em segundos
    ws_prazo_token: float = 5.0

    @property
    def rabbitmq_url(self) -> str:
        return (
            f"amqp://{quote(self.rabbitmq_user, safe='')}:{quote(self.rabbitmq_password, safe='')}"
            f"@{self.rabbitmq_host}:{self.rabbitmq_port}/"
        )


config = Configuracao()
