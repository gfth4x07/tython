from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from tython import contas
from tython import notificacoes
from tython import repositorio
from tython.main import app


@pytest.fixture(autouse=True)
def scrypt_rapido():
    """Nos testes, o hash de senha usa o custo mínimo, para a suíte rodar rápido
    (principalmente no Raspberry Pi). O custo real continua valendo fora dos testes.

    O custo fica gravado dentro de cada hash, então conferir_hash funciona igual."""
    with patch.object(contas, "SCRYPT_N", 2**4):
        yield


@pytest.fixture(autouse=True)
def pasta_privado(tmp_path):
    """Faz o módulo contas gravar contas e sessões numa pasta temporária,
    sem tocar em dados/privado/.

    É preciso trocar os valores dentro do próprio módulo contas: ele copiou
    os caminhos de config.py quando foi importado."""
    with (
        patch.object(contas, "PASTA_CONTAS", tmp_path / "contas"),
        patch.object(contas, "PASTA_SESSOES", tmp_path / "sessoes"),
        patch.object(notificacoes, "PASTA_USUARIOS", tmp_path / "usuarios"),
    ):
        yield tmp_path


@pytest.fixture(autouse=True)
def pasta_dados(tmp_path):
    """Faz o repositorio usar uma pasta temporária,
    sem tocar em dados/publico/."""
    pasta = tmp_path / "publico"
    with patch.object(repositorio, "PASTA_DADOS", pasta):
        yield pasta


@pytest.fixture
def cliente(pasta_dados, pasta_privado):
    """Cliente HTTP de teste, sem login, ligado ao app e às pastas temporárias."""
    return TestClient(app)


@pytest.fixture
def logar(pasta_dados, pasta_privado):
    """Fábrica de clientes já logados: logar("ana", senha) devolve um cliente
    com os cookies dela. Cada chamada cria um cliente novo, então dá para ter
    várias pessoas logadas ao mesmo tempo no mesmo teste.

    A conta precisa existir antes (contas.criar_conta)."""
    def _logar(usuario, senha):
        novo = TestClient(app)
        resposta = novo.post("/login", json={"usuario": usuario, "senha": senha})
        assert resposta.status_code == 200, resposta.text
        return novo
    return _logar


@pytest.fixture
def conhecimento_openscad(pasta_dados):
    """Um conhecimento já cadastrado, para os testes que precisam dele."""
    repositorio.salvar_registro("conhecimentos", "openscad", {
        "nome": "OpenSCAD",
        "criadoEm": "2026-01-01T00:00:00Z",
    })
    return "openscad"
