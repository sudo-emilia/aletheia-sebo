"""Configuração do serviço, lida das variáveis de ambiente."""

from pydantic import Field
from pydantic_settings import BaseSettings


class Configuracao(BaseSettings):
    servidor_nome: str = "painel"
    tz: str = "America/Sao_Paulo"

    # MySQL
    mysql_host: str = "mysql"
    mysql_port: int = 3306
    mysql_database: str
    mysql_user: str
    mysql_password: str

    # Redis
    redis_host: str = "redis"
    redis_port: int = 6379
    redis_password: str = ""

    # API de gerenciamento do RabbitMQ (filas, mensagens e consumidores)
    rabbitmq_host: str = "rabbitmq"
    rabbitmq_api_porta: int = 15672
    rabbitmq_user: str
    rabbitmq_password: str

    # Segredo compartilhado com o serviço de usuários, usado para conferir o JWT
    jwt_segredo: str = Field(min_length=32)

    # Tempo máximo de resposta de cada serviço na verificação, em segundos
    verificacao_timeout: float = 1.5

    # Produtos com estoque (não exemplar único) a partir do qual o estoque é "baixo"
    estoque_baixo: int = 2


config = Configuracao()
