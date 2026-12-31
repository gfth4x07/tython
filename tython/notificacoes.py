"""Notificações: dados PRIVADOS, um arquivo JSON por aviso, em
dados/privado/usuarios/<usuario>/notificacao/<milissegundos>.json"""
import json
import os
import tempfile
import time

from tython.config import PASTA_PRIVADO
from tython.repositorio import NOME_SEGURO, ErroValidacao, carregar_lexicon, validar
from tython.util import agora

PASTA_USUARIOS = PASTA_PRIVADO / "usuarios"


def _pasta(usuario):
    if not isinstance(usuario, str) or not NOME_SEGURO.match(usuario):
        raise ErroValidacao("usuário inválido")
    return PASTA_USUARIOS / usuario / "notificacao"


class NotificacaoJaExiste(Exception):
    pass


def _milissegundos():
    return time.time_ns() // 1_000_000


def criar_notificacao(usuario, tipo, conteudo):
    """Grava uma notificação não lida e devolve o nome dela (sem .json).
    Se o nome já estiver em uso, não grava e levanta NotificacaoJaExiste."""
    pasta = _pasta(usuario)
    lexicon = carregar_lexicon("notificacao")
    registro = {"criadoEm": agora(), "naoLida": True, "tipo": tipo, "conteudo": conteudo}
    validar(registro, lexicon["defs"]["main"]["record"])

    pasta.mkdir(parents=True, exist_ok=True)
    chave = str(_milissegundos())
    # Grava num temporário (já com permissão 600) e só depois dá o nome final.
    fd, temporario = tempfile.mkstemp(dir=pasta, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"$type": lexicon["id"], **registro}, f, ensure_ascii=False, indent=2)
        os.link(temporario, pasta / f"{chave}.json")   # falha se o nome já existe
    except FileExistsError:
        raise NotificacaoJaExiste(f"já existe uma notificação com o nome {chave}")
    finally:
        os.unlink(temporario)
    return chave


def listar_notificacoes(usuario):
    """Notificações de `usuario`, da mais nova para a mais antiga."""
    lista = []
    for arquivo in sorted(_pasta(usuario).glob("*.json"), reverse=True):
        with open(arquivo, encoding="utf-8") as f:
            lista.append(json.load(f))
    return lista
