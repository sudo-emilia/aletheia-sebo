"""Configuração do serviço, lida das variáveis de ambiente."""

from pydantic import Field
from pydantic_settings import BaseSettings


class Configuracao(BaseSettings):
    # Identificação da réplica (enviada no cabeçalho X-Servidor)
    servidor_nome: str = "catalogo"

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

    # Tempo de vida das entradas do cache, em segundos
    cache_ttl: int = 300

    # Segredo compartilhado com o serviço de usuários, usado para conferir o JWT
    jwt_segredo: str = Field(min_length=32)


config = Configuracao()
