import json

import pytest

from tython import contas
from tython.contas import (
    ErroConta, SemPermissao, SenhaIncorreta, UsuarioJaExiste, UsuarioNaoEncontrado,
)

SENHA_ANA = "senha-da-ana-1"
SENHA_BRUNO = "senha-do-bruno-1"
SENHA_PROVISORIA = "provisoria-1"


@pytest.fixture
def ana_admin(pasta_privado):
    """Uma conta que pode convidar."""
    contas.criar_conta("ana", SENHA_ANA, pode_convidar=True)
    return "ana"


@pytest.fixture
def dani_convidada(ana_admin):
    """Uma conta convidada pela ana, ainda com a senha provisória (conhecida)."""
    contas.criar_conta("dani", SENHA_PROVISORIA, mestre="ana", precisa_trocar_senha=True)
    return "dani"


# ---------- Convidar (módulo contas) ----------

def test_convidar_cria_conta_com_mestre(ana_admin):
    """DADO que "ana" pode convidar
    QUANDO ela convida "Dani"
    ENTÃO nasce a conta "dani" com ana como mestre e única em mestres,
        podendo convidar (o padrão) e com a senha provisória a trocar"""
    # execução
    usuario, provisoria = contas.convidar("ana", "Dani")

    # verificação
    conta = contas.ler_conta("dani")
    assert usuario == "dani"
    assert conta["mestre"] == "ana"
    assert conta["mestres"] == ["ana"]
    assert conta["podeConvidar"] is True
    assert conta["precisaTrocarSenha"] is True
    assert contas.autenticar("dani", provisoria) == "dani"


@pytest.mark.parametrize("convidante, convidado, erro", [
    pytest.param("bruno", "dani", SemPermissao, id="sem-permissao"),
    pytest.param("fantasma", "dani", UsuarioNaoEncontrado, id="convidante-inexistente"),
    pytest.param("ana", "bruno", UsuarioJaExiste, id="usuario-repetido"),
    pytest.param("ana", "../x", ErroConta, id="usuario-malicioso"),
])
def test_convidar_recusa(ana_admin, convidante, convidado, erro):
    """DADO que "ana" pode convidar e "bruno" existe, mas sem essa permissão
    QUANDO o convite vem de quem não pode, de quem não existe,
        ou pede um usuário repetido ou malicioso
    ENTÃO o convite é recusado com o erro correspondente"""
    # preparação
    contas.criar_conta("bruno", SENHA_BRUNO, pode_convidar=False)

    # execução e verificação
    with pytest.raises(erro):
        contas.convidar(convidante, convidado)


def test_senha_provisoria():
    """DADO o gerador de senhas provisórias
    QUANDO duas senhas são geradas
    ENTÃO cada uma tem 12 caracteres, sem símbolos que se confundem ao ler,
        e as duas são diferentes"""
    # execução
    senhas = [contas.gerar_senha_provisoria() for _ in range(2)]

    # verificação
    for senha in senhas:
        assert len(senha) == 12
        assert set(senha) <= set(contas.ALFABETO_SENHA)
    assert senhas[0] != senhas[1]
    assert not set("0OlI1") & set(contas.ALFABETO_SENHA)


def test_ler_conta_antiga_ganha_valores_padrao(pasta_privado):
    """DADO um arquivo de conta antigo, sem os campos mestre, mestres,
        podeConvidar e precisaTrocarSenha
    QUANDO a conta é lida
    ENTÃO esses campos aparecem com valores padrão"""
    # preparação
    (contas.PASTA_USUARIOS / "velho").mkdir(parents=True)
    (contas.PASTA_USUARIOS / "velho" / "velho.json").write_text(json.dumps({
        "usuario": "velho",
        "senhaHash": contas.gerar_hash("senha-antiga-1"),
        "criadoEm": "2026-01-01T00:00:00Z",
    }), encoding="utf-8")

    # execução
    conta = contas.ler_conta("velho")

    # verificação
    assert conta["mestre"] is None
    assert conta["mestres"] == []
    assert conta["podeConvidar"] is False
    assert conta["precisaTrocarSenha"] is False


# ---------- Trocar a senha (módulo contas) ----------

def test_trocar_senha_provisoria(dani_convidada):
    """DADO uma conta convidada, ainda com a senha provisória
    QUANDO ela troca a senha
    ENTÃO deixa de precisar trocá-la e só a senha nova passa a valer"""
    # execução
    contas.trocar_senha("dani", SENHA_PROVISORIA, "senha-nova-1")

    # verificação
    assert contas.ler_conta("dani")["precisaTrocarSenha"] is False
    assert contas.autenticar("dani", "senha-nova-1") == "dani"
    with pytest.raises(SenhaIncorreta):
        contas.autenticar("dani", SENHA_PROVISORIA)


@pytest.mark.parametrize("senha_atual, senha_nova, erro", [
    pytest.param("errada-errada", "senha-nova-1", SenhaIncorreta, id="senha-atual-errada"),
    pytest.param(SENHA_PROVISORIA, "123", ErroConta, id="senha-nova-curta"),
    pytest.param(SENHA_PROVISORIA, SENHA_PROVISORIA, ErroConta, id="senha-igual-a-atual"),
])
def test_trocar_senha_recusa(dani_convidada, senha_atual, senha_nova, erro):
    """DADO uma conta convidada, com a senha provisória
    QUANDO ela tenta trocar a senha informando a senha atual errada,
        uma senha nova curta ou uma senha nova igual à atual
    ENTÃO a troca é recusada e a senha provisória continua valendo"""
    # execução e verificação
    with pytest.raises(erro):
        contas.trocar_senha("dani", senha_atual, senha_nova)
    assert contas.autenticar("dani", SENHA_PROVISORIA) == "dani"
    assert contas.ler_conta("dani")["precisaTrocarSenha"] is True


# ---------- Convites e troca de senha (rotas da API) ----------

def test_api_convidar(logar, ana_admin):
    """DADO que "ana" pode convidar
    QUANDO ela envia um convite para "dani" pela API
    ENTÃO a resposta traz a senha provisória, sem permitir guardá-la em cache,
        e a conta nasce com ana como mestre"""
    # preparação
    ana = logar("ana", SENHA_ANA)

    # execução
    resposta = ana.post("/convites", json={"usuario": "dani"})

    # verificação
    corpo = resposta.json()
    assert resposta.status_code == 201
    assert corpo["usuario"] == "dani"
    assert corpo["mestre"] == "ana"
    assert resposta.headers["cache-control"] == "no-store"
    assert contas.autenticar("dani", corpo["senhaProvisoria"]) == "dani"


def test_api_convidar_sem_login(cliente):
    """DADO uma pessoa que não fez login
    QUANDO ela tenta convidar alguém
    ENTÃO o servidor responde 401"""
    # execução
    resposta = cliente.post("/convites", json={"usuario": "dani"})

    # verificação
    assert resposta.status_code == 401


def test_api_convidar_sem_permissao(logar, ana_admin):
    """DADO que "bruno" existe, mas não pode convidar
    QUANDO ele tenta convidar "dani" pela API
    ENTÃO o servidor responde 403 e a conta não é criada"""
    # preparação
    contas.criar_conta("bruno", SENHA_BRUNO, pode_convidar=False)
    bruno = logar("bruno", SENHA_BRUNO)

    # execução
    resposta = bruno.post("/convites", json={"usuario": "dani"})

    # verificação
    assert resposta.status_code == 403
    assert contas.ler_conta("dani") is None


@pytest.mark.parametrize("convidado, status", [
    pytest.param("ana", 409, id="usuario-repetido"),
    pytest.param("../x", 400, id="usuario-malicioso"),
])
def test_api_convidar_recusa(logar, ana_admin, convidado, status):
    """DADO que "ana" pode convidar
    QUANDO ela convida um usuário que já existe ou um nome malicioso
    ENTÃO o servidor responde 409 ou 400"""
    # preparação
    ana = logar("ana", SENHA_ANA)

    # execução
    resposta = ana.post("/convites", json={"usuario": convidado})

    # verificação
    assert resposta.status_code == status


def test_api_senha_provisoria_bloqueia_ate_trocar(logar, ana_admin, conhecimento_openscad):
    """DADO que "dani" foi convidada e ainda usa a senha provisória
    QUANDO ela tenta registrar um interesse
    ENTÃO é barrada (403) até trocar a senha, e depois consegue (201)"""
    # preparação
    ana = logar("ana", SENHA_ANA)
    provisoria = ana.post("/convites", json={"usuario": "dani"}).json()["senhaProvisoria"]
    dani = logar("dani", provisoria)
    eu = dani.get("/eu").json()
    assert eu["precisaTrocarSenha"] is True
    assert eu["mestre"] == "ana"
    assert eu["mestres"] == ["ana"]

    # execução e verificação
    barrada = dani.post("/eu/aprender", json={"conhecimento": "openscad"})
    assert barrada.status_code == 403

    troca = dani.post("/trocar-senha", json={
        "senha_atual": provisoria, "senha_nova": "senha-nova-1",
    })
    assert troca.status_code == 200

    liberada = dani.post("/eu/aprender", json={"conhecimento": "openscad"})
    assert liberada.status_code == 201


@pytest.mark.parametrize("senha_atual, senha_nova, status", [
    pytest.param("errada-errada", "senha-nova-1", 401, id="senha-atual-errada"),
    pytest.param(SENHA_PROVISORIA, "123", 400, id="senha-nova-curta"),
    pytest.param(SENHA_PROVISORIA, SENHA_PROVISORIA, 400, id="senha-igual-a-atual"),
])
def test_api_trocar_senha_recusa(logar, dani_convidada, senha_atual, senha_nova, status):
    """DADO uma pessoa logada com a senha provisória
    QUANDO ela troca a senha informando a atual errada, uma nova curta ou uma nova igual
    ENTÃO o servidor responde 401 ou 400"""
    # preparação
    dani = logar("dani", SENHA_PROVISORIA)

    # execução
    resposta = dani.post("/trocar-senha", json={
        "senha_atual": senha_atual, "senha_nova": senha_nova,
    })

    # verificação
    assert resposta.status_code == status


def test_api_trocar_senha_sem_login(cliente):
    """DADO uma pessoa que não fez login
    QUANDO ela tenta trocar a senha
    ENTÃO o servidor responde 401"""
    # execução
    resposta = cliente.post("/trocar-senha", json={
        "senha_atual": "qualquer-coisa", "senha_nova": "senha-nova-1",
    })

    # verificação
    assert resposta.status_code == 401
