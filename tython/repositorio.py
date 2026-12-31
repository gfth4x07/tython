import json
import os
import re
from datetime import datetime
from pathlib import Path

from tython.config import PASTA_DADOS

PASTA_LEXICONS = Path(__file__).resolve().parent / "lexicons"

# Quais coleções existem, qual lexicon valida cada uma e onde ficam.
COLECOES = {
    "conhecimentos": {"lexicon": "conhecimento", "por_usuario": False},
    "aprender": {"lexicon": "interesse", "por_usuario": True},
    "ensinar": {"lexicon": "interesse", "por_usuario": True},
}

# Nomes de pasta/arquivo permitidos: letras minúsculas, números e hífen.
NOME_SEGURO = re.compile(r"^[A-Za-z0-9][a-z0-9-]{0,63}$")


class ErroValidacao(Exception):
    pass


class RegistroNaoEncontrado(Exception):
    pass


def _nome_seguro(nome, o_que):
    if not isinstance(nome, str) or not NOME_SEGURO.match(nome):
        raise ErroValidacao(
            f"{o_que} inválido: use só letras minúsculas, números e hífen"
        )
    return nome


def carregar_lexicon(nome):
    caminho = PASTA_LEXICONS / f"{_nome_seguro(nome, 'lexicon')}.json"
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def validar(valor, esquema, onde="registro"):
    tipo = esquema["type"]

    if tipo == "object":
        if not isinstance(valor, dict):
            raise ErroValidacao(f"{onde} deve ser um objeto")
        for campo in esquema.get("required", []):
            if campo not in valor:
                raise ErroValidacao(f"{onde}.{campo} é obrigatório")
        for campo, sub in esquema.get("properties", {}).items():
            if campo in valor:
                validar(valor[campo], sub, f"{onde}.{campo}")

    elif tipo == "string":
        if not isinstance(valor, str):
            raise ErroValidacao(f"{onde} deve ser texto")
        if len(valor) > esquema.get("maxLength", float("inf")):
            raise ErroValidacao(f"{onde} é longo demais")
        if "enum" in esquema and valor not in esquema["enum"]:
            raise ErroValidacao(f"{onde} deve ser um de {esquema['enum']}")
        if esquema.get("format") == "datetime":
            try:
                datetime.fromisoformat(valor.replace("Z", "+00:00"))
            except ValueError:
                raise ErroValidacao(f"{onde} não é uma data/hora válida")

    elif tipo == "array":
        if not isinstance(valor, list):
            raise ErroValidacao(f"{onde} deve ser uma lista")
        if len(valor) > esquema.get("maxLength", float("inf")):
            raise ErroValidacao(f"{onde} tem itens demais")
        for i, item in enumerate(valor):
            validar(item, esquema["items"], f"{onde}[{i}]")

    elif tipo == "integer":
        if not isinstance(valor, int) or isinstance(valor, bool):
            raise ErroValidacao(f"{onde} deve ser um número inteiro")

    elif tipo == "boolean":
        if not isinstance(valor, bool):
            raise ErroValidacao(f"{onde} deve ser verdadeiro ou falso")

    else:
        raise ErroValidacao(f"tipo de lexicon não suportado: {tipo}")


def _pasta_da_colecao(colecao, usuario=None):
    if colecao not in COLECOES:
        raise ErroValidacao(f"coleção desconhecida: {colecao}")
    if COLECOES[colecao]["por_usuario"]:
        if usuario is None:
            raise ErroValidacao(f"a coleção {colecao} exige um usuário")
        return PASTA_DADOS / "usuarios" / _nome_seguro(usuario, "usuário") / colecao
    return PASTA_DADOS / colecao


def _caminho(colecao, chave, usuario=None):
    pasta = _pasta_da_colecao(colecao, usuario)
    return pasta / f"{_nome_seguro(chave, 'chave')}.json"


def salvar_registro(colecao, chave, registro, usuario=None):
    caminho = _caminho(colecao, chave, usuario)
    lexicon = carregar_lexicon(COLECOES[colecao]["lexicon"])
    validar(registro, lexicon["defs"]["main"]["record"])

    completo = {"$type": lexicon["id"], **registro}

    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_suffix(".tmp")
    with open(temporario, "w", encoding="utf-8") as f:
        json.dump(completo, f, ensure_ascii=False, indent=2)
    os.replace(temporario, caminho)
    return completo


def ler_registro(colecao, chave, usuario=None):
    caminho = _caminho(colecao, chave, usuario)
    if not caminho.exists():
        raise RegistroNaoEncontrado(f"{colecao}/{chave}")
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def apagar_registro(colecao, chave, usuario=None):
    """Apaga um registro. Levanta RegistroNaoEncontrado se ele não existir."""
    caminho = _caminho(colecao, chave, usuario)
    try:
        caminho.unlink()
    except FileNotFoundError:
        raise RegistroNaoEncontrado(f"{colecao}/{chave}")


def listar_registros(colecao, usuario=None):
    pasta = _pasta_da_colecao(colecao, usuario)
    if not pasta.exists():
        return {}
    resultado = {}
    for arquivo in sorted(pasta.glob("*.json")):
        with open(arquivo, encoding="utf-8") as f:
            resultado[arquivo.stem] = json.load(f)
    return resultado


def mover_registro(colecao_origem, colecao_destino, chave, usuario=None):
    """Move um registro de uma coleção para outra, ex.: aprender -> ensinar."""
    origem = _caminho(colecao_origem, chave, usuario)
    destino = _caminho(colecao_destino, chave, usuario)
    if not origem.exists():
        raise RegistroNaoEncontrado(f"{colecao_origem}/{chave}")
    if destino.exists():
        raise ErroValidacao(f"{colecao_destino}/{chave} já existe")
    destino.parent.mkdir(parents=True, exist_ok=True)
    os.replace(origem, destino)


def listar_usuarios():
    pasta = PASTA_DADOS / "usuarios"
    if not pasta.exists():
        return []
    return sorted(
        p.name for p in pasta.iterdir()
        if p.is_dir() and NOME_SEGURO.match(p.name)
    )


def usuarios_com_registro(colecao, chave):
    """Quais usuários têm este registro? Ex.: quem quer aprender 'openscad'."""
    return [u for u in listar_usuarios() if _caminho(colecao, chave, u).exists()]
