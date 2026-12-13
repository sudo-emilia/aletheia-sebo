"""Recebimento das fotos dos produtos cadastrados pelos administradores.

As fotos ficam no volume `uploads`, compartilhado com o Nginx, que as entrega
em /uploads/produtos/. O tipo é conferido pelo conteúdo do arquivo (assinatura
dos primeiros bytes), não pelo nome, e o arquivo recebe um nome aleatório.
"""

import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from .config import config

# Assinaturas dos formatos aceitos
FORMATOS = {
    b"\xff\xd8\xff": "jpg",
    b"\x89PNG\r\n\x1a\n": "png",
}


def _extensao(inicio: bytes) -> str | None:
    for assinatura, extensao in FORMATOS.items():
        if inicio.startswith(assinatura):
            return extensao
    if inicio[:4] == b"RIFF" and inicio[8:12] == b"WEBP":
        return "webp"
    return None


async def salvar(arquivo: UploadFile) -> str:
    conteudo = await arquivo.read(config.foto_tamanho_max + 1)
    if len(conteudo) > config.foto_tamanho_max:
        limite = config.foto_tamanho_max // (1024 * 1024)
        raise HTTPException(413, f"A foto deve ter no máximo {limite} MB.")
    extensao = _extensao(conteudo[:12])
    if extensao is None:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Envie uma foto em JPG, PNG ou WebP.")

    pasta = Path(config.pasta_uploads) / "produtos"
    pasta.mkdir(parents=True, exist_ok=True)
    nome = f"{uuid.uuid4().hex}.{extensao}"
    (pasta / nome).write_bytes(conteudo)
    return f"/uploads/produtos/{nome}"


def existe(url: str) -> bool:
    nome = url.rsplit("/", 1)[-1]
    return (Path(config.pasta_uploads) / "produtos" / nome).is_file()
