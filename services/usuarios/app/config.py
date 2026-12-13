"""Configuração do serviço, lida das variáveis de ambiente."""

from pydantic import EmailStr, Field
from pydantic_settings import BaseSettings


class Configuracao(BaseSettings):
    # Identificação do servidor (enviada no cabeçalho X-Servidor)
    servidor_nome: str = "usuarios"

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

    # JWT: segredo compartilhado com os demais serviços, que conferem a assinatura
    jwt_segredo: str = Field(min_length=32)
    jwt_expiracao_horas: int = 24

    # Administrador inicial, criado na primeira inicialização
    admin_nome: str = "Administrador"
    admin_email: EmailStr
    admin_senha: str = Field(min_length=8)

    # Validade do código de redefinição de senha, em segundos
    redefinicao_ttl: int = 900


config = Configuracao()
