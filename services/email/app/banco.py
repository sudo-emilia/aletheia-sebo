"""Conexão com o MySQL (fonte oficial dos dados)."""

from urllib.parse import quote_plus

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from .config import config

URL_BANCO = (
    f"mysql+aiomysql://{config.mysql_user}:{quote_plus(config.mysql_password)}"
    f"@{config.mysql_host}:{config.mysql_port}/{config.mysql_database}?charset=utf8mb4"
)

# pool_pre_ping descarta conexões que caíram (por exemplo, após reinício do MySQL)
motor = create_async_engine(URL_BANCO, pool_pre_ping=True, pool_recycle=1800)
Sessao = async_sessionmaker(motor, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def obter_sessao() -> AsyncSession:
    async with Sessao() as sessao:
        yield sessao
