"""Configuração do serviço, lida das variáveis de ambiente."""

from decimal import Decimal

from pydantic import Field
from pydantic_settings import BaseSettings


class Configuracao(BaseSettings):
    servidor_nome: str = "trocas"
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

    # RabbitMQ
    rabbitmq_host: str = "rabbitmq"
    rabbitmq_port: int = 5672
    rabbitmq_user: str
    rabbitmq_password: str

    # Segredo compartilhado com o serviço de usuários, usado para conferir o JWT
    jwt_segredo: str = Field(min_length=32)

    # Propostas abertas (enviada, em análise ou em contraproposta) por usuário
    limite_propostas: int = 3

    # Fotos enviadas pelos usuários (volume compartilhado com o Nginx)
    pasta_uploads: str = "/dados/uploads"
    foto_tamanho_max: int = 5 * 1024 * 1024

    # Origem dos envios e tabela de frete por região (a mesma dos pedidos)
    sebo_cidade: str = "Januária"
    sebo_uf: str = "MG"
    frete_mesma_cidade: Decimal = Decimal("10.00")
    frete_mesmo_estado: Decimal = Decimal("18.00")
    frete_outros_estados: Decimal = Decimal("28.00")


config = Configuracao()
