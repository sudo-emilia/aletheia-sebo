"""Configuração do serviço, lida das variáveis de ambiente."""

from decimal import Decimal

from pydantic import Field
from pydantic_settings import BaseSettings


class Configuracao(BaseSettings):
    # Identificação da réplica (enviada no cabeçalho X-Servidor)
    servidor_nome: str = "pedidos"
    # Fuso horário usado nos avisos ("reservados até 14:30")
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

    # Segredo compartilhado com o serviço de usuários, usado para conferir o JWT
    jwt_segredo: str = Field(min_length=32)

    # Tempo de reserva dos exemplares únicos no carrinho, em segundos
    reserva_ttl: int = 3600
    # Tempo que o carrinho fica guardado sem alterações, em segundos
    carrinho_ttl: int = 7 * 24 * 3600

    # Origem dos envios e tabela de frete por região
    sebo_cidade: str = "Januária"
    sebo_uf: str = "MG"
    frete_mesma_cidade: Decimal = Decimal("10.00")
    frete_mesmo_estado: Decimal = Decimal("18.00")
    frete_outros_estados: Decimal = Decimal("28.00")


config = Configuracao()
