from datetime import timedelta
from unittest.mock import patch

import pytest

from tython import contas
from tython.contas import ErroConta, SenhaIncorreta, UsuarioNaoEncontrado

SENHA_ANA = "senha-da-ana-1"


@pytest.fixture
def conta_ana(pasta_privado):
    return contas.criar_conta("ana", SENHA_ANA)


# ---------- Criar conta ----------

def test_criar_conta_grava_arquivo_sem_senha(pasta_privado):
    """
    DADO uma pasta de contas vazia
    QUANDO a conta "Ana" é criada
    ENTÃO o usuário vira "ana" e o arquivo da conta é gravado sem a senha
    """
    usuario = contas.criar_conta("Ana", SENHA_ANA)  # a maiúscula é normalizada

    assert usuario == "ana"
    arquivo = contas.PASTA_USUARIOS / "ana" / "ana.json"
    assert arquivo.exists()
    assert SENHA_ANA not in arquivo.read_text(encoding="utf-8")


@pytest.mark.parametrize("usuario, senha", [
    pytest.param("ana", "outra-senha-1", id="usuario-repetido"),
    pytest.param("bruno", "123", id="senha-curta"),
    pytest.param("../x", "senha-valida-1", id="usuario-malicioso"),
])
def test_criar_conta_recusa(conta_ana, usuario, senha):
    """
    DADO que a conta "ana" já existe
    QUANDO se tenta criar uma conta com usuário repetido, senha curta
        ou usuário malicioso
    ENTÃO a criação é recusada com ErroConta
    """
    with pytest.raises(ErroConta):
        contas.criar_conta(usuario, senha)


# ---------- Login ----------

@pytest.mark.parametrize("usuario", ["ana", "ANA"])
def test_autenticar(conta_ana, usuario):
    """
    DADO que a conta "ana" existe
    QUANDO ela faz login com a senha certa, em minúsculas ou maiúsculas
    ENTÃO o login devolve "ana"
    """
    assert contas.autenticar(usuario, SENHA_ANA) == "ana"


def test_autenticar_senha_errada(conta_ana):
    """
    DADO que a conta "ana" existe
    QUANDO ela faz login com a senha errada
    ENTÃO o login falha com SenhaIncorreta
    """
    with pytest.raises(SenhaIncorreta):
        contas.autenticar("ana", "errada-errada")


def test_autenticar_usuario_inexistente(conta_ana):
    """
    DADO que só a conta "ana" existe
    QUANDO alguém faz login como "fantasma"
    ENTÃO o login falha com UsuarioNaoEncontrado
    """
    with pytest.raises(UsuarioNaoEncontrado):
        contas.autenticar("fantasma", SENHA_ANA)


# ---------- Sessões ----------

def test_sessao_valida(conta_ana):
    """
    DADO que a conta "ana" existe
    QUANDO uma sessão é criada para ela
    ENTÃO o token da sessão identifica "ana"
    """
    token = contas.criar_sessao("ana")
    assert contas.usuario_da_sessao(token) == "ana"


def test_sessao_token_falso(conta_ana):
    """
    DADO que a conta "ana" existe
    QUANDO se consulta a sessão de um token que não existe
    ENTÃO nenhum usuário é devolvido
    """
    assert contas.usuario_da_sessao("token-falso") is None


def test_token_nao_fica_no_disco(conta_ana):
    """
    DADO que a conta "ana" existe
    QUANDO uma sessão é criada
    ENTÃO a sessão é gravada no disco, mas o token não é usado como nome do arquivo
    """
    token = contas.criar_sessao("ana")
    nomes = [p.stem for p in contas.PASTA_SESSOES.glob("*.json")]
    assert nomes  # a sessão foi gravada...
    assert token not in nomes  # ...mas não com o token como nome


def test_encerrar_sessao(conta_ana):
    """
    DADO uma sessão aberta para "ana"
    QUANDO a sessão é encerrada
    ENTÃO o token deixa de identificar o usuário
    """
    token = contas.criar_sessao("ana")
    contas.encerrar_sessao(token)
    assert contas.usuario_da_sessao(token) is None


def test_sessao_expirada(conta_ana):
    """
    DADO uma sessão criada já expirada
    QUANDO se consulta a sessão pelo token
    ENTÃO nenhum usuário é devolvido
    """
    with patch.object(contas, "SESSAO_DURACAO", timedelta(seconds=-1)):
        expirado = contas.criar_sessao("ana")
    assert contas.usuario_da_sessao(expirado) is None
