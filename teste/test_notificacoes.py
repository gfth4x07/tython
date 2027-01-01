import pytest

from tython import contas, notificacoes
from tython.repositorio import ErroValidacao


def test_mesmo_nome_nao_sobrescreve(monkeypatch):
    monkeypatch.setattr(notificacoes, "_microssegundos", lambda: 1000)
    assert notificacoes.criar_notificacao("ana", "mensagem", "um") == "1000"
    with pytest.raises(notificacoes.NotificacaoJaExiste):
        notificacoes.criar_notificacao("ana", "mensagem", "dois")
    assert [n["conteudo"] for n in notificacoes.listar_notificacoes("ana")] == ["um"]


def test_tipo_desconhecido_e_recusado():
    with pytest.raises(ErroValidacao):
        notificacoes.criar_notificacao("ana", "outro", "x")


def test_usuario_invalido_e_recusado():
    with pytest.raises(ErroValidacao):
        notificacoes.criar_notificacao("../ana", "mensagem", "x")


def test_pagina_exige_login(cliente):
    resposta = cliente.get("/ui/notificacoes", follow_redirects=False)
    assert resposta.headers["location"] == "/ui/login"


def test_cada_um_ve_so_as_suas(logar):
    contas.criar_conta("ana", "senha-da-ana")
    notificacoes.criar_notificacao("ana", "mensagem", "<i>oi ana</i>")
    notificacoes.criar_notificacao("bruno", "mensagem", "oi bruno")
    pagina = logar("ana", "senha-da-ana").get("/ui/notificacoes").text
    assert "&lt;i&gt;oi ana&lt;/i&gt;" in pagina
    assert "oi bruno" not in pagina
