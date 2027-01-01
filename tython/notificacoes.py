"""Notificações: dados PRIVADOS, um arquivo JSON por aviso, em
dados/usuarios/<usuario>/notificacoes/<milissegundos>.json"""
import json
import os
import tempfile
import time

from tython.config import PASTA_DADOS
from tython.repositorio import NOME_SEGURO, ErroValidacao, carregar_lexicon, validar
from tython.util import agora

PASTA_USUARIOS = PASTA_DADOS / "usuarios"


def _pasta(usuario):
    if not isinstance(usuario, str) or not NOME_SEGURO.match(usuario):
        raise ErroValidacao("usuário inválido")
    return PASTA_USUARIOS / usuario / "notificacoes"


class NotificacaoJaExiste(Exception):
    pass


def _microssegundos():
    return time.time_ns() // 1_000_000


def criar_notificacao(usuario, tipo, conteudo):
    """Grava uma notificação não lida e devolve o nome dela (sem .json).
    Se o nome já estiver em uso, não grava e levanta NotificacaoJaExiste."""
    pasta = _pasta(usuario)
    lexicon = carregar_lexicon("notificacao")
    registro = {"criadoEm": agora(), "naoLida": True, "tipo": tipo, "conteudo": conteudo}
    validar(registro, lexicon["defs"]["main"]["record"])

    pasta.mkdir(parents=True, exist_ok=True)
    chave = str(_microssegundos())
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
            notificacao = json.load(f)
            notificacao["chave"] = arquivo.stem
            lista.append(notificacao)

    return lista

def _arquivo_notificacao(usuario, chave):
    """Retorna o Path do arquivo de notificação, validando os nomes."""
    if not isinstance(chave, str) or not NOME_SEGURO.match(chave):
        raise ErroValidacao("chave de notificação inválida")
    arquivo = _pasta(usuario) / f"{chave}.json"
    if not arquivo.exists():
        raise FileNotFoundError(f"notificação {chave} não encontrada")
    return arquivo


def marcar_notificacao(usuario, chave):
    """Marca a notificação como lida (naoLida = False)."""
    arquivo = _arquivo_notificacao(usuario, chave)
    with open(arquivo, encoding="utf-8") as f:
        registro = json.load(f)
    registro["naoLida"] = not registro["naoLida"]

    fd, temporario = tempfile.mkstemp(dir=arquivo.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(registro, f, ensure_ascii=False, indent=2)
        os.replace(temporario, arquivo)
    finally:
        if os.path.exists(temporario):
            os.unlink(temporario)


def apagar_notificacao(usuario, chave):
    """Apaga o arquivo da notificação."""
    _arquivo_notificacao(usuario, chave).unlink()