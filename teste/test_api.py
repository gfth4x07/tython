import pytest

from tython import contas

SENHA_ANA = "senha-da-ana-1"
SENHA_BRUNO = "senha-do-bruno-1"


# ---------- Login ----------

def test_login(cliente):
    """DADO que a conta "ana" existe
    QUANDO ela faz login com a senha certa
    ENTÃO o servidor responde com o usuário e a rota /eu passa a reconhecê-la"""
    # preparação
    contas.criar_conta("ana", SENHA_ANA)

    # execução
    resposta = cliente.post("/login", json={"usuario": "ana", "senha": SENHA_ANA})

    # verificação
    assert resposta.status_code == 200
    assert resposta.json()["usuario"] == "ana"
    assert cliente.get("/eu").json()["usuario"] == "ana"


@pytest.mark.parametrize("usuario, senha, mensagem", [
    pytest.param("ana", "errada-errada", "Senha incorreta", id="senha-errada"),
    pytest.param("fantasma", SENHA_ANA, "Usuário não encontrado", id="usuario-inexistente"),
])
def test_login_recusa(cliente, usuario, senha, mensagem):
    """DADO que só a conta "ana" existe
    QUANDO alguém tenta logar com a senha errada ou com um usuário que não existe
    ENTÃO o servidor responde 401 explicando o motivo"""
    # preparação
    contas.criar_conta("ana", SENHA_ANA)

    # execução
    resposta = cliente.post("/login", json={"usuario": usuario, "senha": senha})

    # verificação
    assert resposta.status_code == 401
    assert resposta.json()["detail"] == mensagem


def test_login_com_corpo_incompleto(cliente):
    """DADO um pedido de login sem a senha
    QUANDO ele chega ao servidor
    ENTÃO o servidor responde 422 sem tentar autenticar"""
    # execução
    resposta = cliente.post("/login", json={"usuario": "ana"})

    # verificação
    assert resposta.status_code == 422


def test_eu_sem_login(cliente):
    """DADO uma pessoa que não fez login
    QUANDO ela consulta a rota /eu
    ENTÃO o servidor responde 401"""
    # execução
    resposta = cliente.get("/eu")

    # verificação
    assert resposta.status_code == 401


def test_logout(logar):
    """DADO uma pessoa logada
    QUANDO ela faz logout
    ENTÃO a rota /eu deixa de reconhecê-la"""
    # preparação
    contas.criar_conta("ana", SENHA_ANA)
    ana = logar("ana", SENHA_ANA)
    assert ana.get("/eu").status_code == 200

    # execução
    resposta = ana.post("/logout")

    # verificação
    assert resposta.status_code == 200
    assert ana.get("/eu").status_code == 401


@pytest.mark.parametrize("rota, corpo", [
    pytest.param("/conhecimentos", {"nome": "OpenSCAD"}, id="criar-conhecimento"),
    pytest.param("/eu/aprender", {"conhecimento": "openscad"}, id="aprender"),
    pytest.param("/eu/ensinar", {"conhecimento": "openscad"}, id="ensinar"),
])
def test_rotas_exigem_login(cliente, rota, corpo):
    """DADO uma pessoa que não fez login
    QUANDO ela tenta cadastrar um conhecimento ou registrar um interesse
    ENTÃO o servidor responde 401"""
    # execução
    resposta = cliente.post(rota, json=corpo)

    # verificação
    assert resposta.status_code == 401


# ---------- Conhecimentos ----------

def test_criar_conhecimento(logar):
    """DADO uma pessoa logada
    QUANDO ela cadastra o conhecimento "Eletrônica Básica"
    ENTÃO a chave é gerada a partir do nome e o conhecimento passa a existir"""
    # preparação
    contas.criar_conta("ana", SENHA_ANA)
    ana = logar("ana", SENHA_ANA)

    # execução
    resposta = ana.post("/conhecimentos", json={
        "nome": "Eletrônica Básica",
        "descricao": "Primeiros passos com circuitos",
        "tags": ["eletronica"],
    })

    # verificação
    assert resposta.status_code == 201
    assert resposta.json()["chave"] == "eletronica-basica"
    assert ana.get("/conhecimentos/eletronica-basica").json()["nome"] == "Eletrônica Básica"
    assert "eletronica-basica" in ana.get("/conhecimentos").json()


@pytest.mark.parametrize("nome, status", [
    pytest.param("!!!", 400, id="nome-sem-letras"),
    pytest.param("OpenSCAD", 409, id="nome-repetido"),
    pytest.param("x" * 121, 422, id="nome-longo-demais"),
])
def test_criar_conhecimento_recusa(logar, conhecimento_openscad, nome, status):
    """DADO uma pessoa logada e o conhecimento "openscad" já cadastrado
    QUANDO ela tenta cadastrar um nome sem letras, um nome repetido ou um nome longo demais
    ENTÃO o servidor recusa com o código correspondente"""
    # preparação
    contas.criar_conta("ana", SENHA_ANA)
    ana = logar("ana", SENHA_ANA)

    # execução
    resposta = ana.post("/conhecimentos", json={"nome": nome})

    # verificação
    assert resposta.status_code == status


@pytest.mark.parametrize("chave, status", [
    pytest.param("nao-existe", 404, id="inexistente"),
    pytest.param("chave_invalida", 400, id="chave-invalida"),
])
def test_obter_conhecimento_recusa(cliente, chave, status):
    """DADO uma pasta de dados vazia
    QUANDO se pede um conhecimento que não existe ou com uma chave inválida
    ENTÃO o servidor responde 404 ou 400"""
    # execução
    resposta = cliente.get(f"/conhecimentos/{chave}")

    # verificação
    assert resposta.status_code == status


# ---------- Interesses ----------

@pytest.mark.parametrize("colecao, rota", [
    pytest.param("aprender", "/eu/aprender", id="aprender"),
    pytest.param("ensinar", "/eu/ensinar", id="ensinar"),
])
def test_registrar_interesse(logar, conhecimento_openscad, colecao, rota):
    """DADO uma pessoa logada e um conhecimento cadastrado
    QUANDO ela registra o interesse em aprender ou em ensinar
    ENTÃO o interesse aparece na lista dela, no usuário que fez login"""
    # preparação
    contas.criar_conta("ana", SENHA_ANA)
    ana = logar("ana", SENHA_ANA)

    # execução
    resposta = ana.post(rota, json={"conhecimento": "openscad"})

    # verificação
    assert resposta.status_code == 201
    assert "openscad" in ana.get(f"/usuarios/ana/{colecao}").json()


def test_interesse_repetido(logar, conhecimento_openscad):
    """DADO uma pessoa que já quer aprender "openscad"
    QUANDO ela registra o mesmo interesse de novo
    ENTÃO o servidor responde 409"""
    # preparação
    contas.criar_conta("ana", SENHA_ANA)
    ana = logar("ana", SENHA_ANA)
    assert ana.post("/eu/aprender", json={"conhecimento": "openscad"}).status_code == 201

    # execução
    resposta = ana.post("/eu/aprender", json={"conhecimento": "openscad"})

    # verificação
    assert resposta.status_code == 409


def test_interesse_em_conhecimento_inexistente(logar):
    """DADO uma pessoa logada e nenhum conhecimento cadastrado
    QUANDO ela registra interesse em "nao-existe"
    ENTÃO o servidor responde 404"""
    # preparação
    contas.criar_conta("ana", SENHA_ANA)
    ana = logar("ana", SENHA_ANA)

    # execução
    resposta = ana.post("/eu/aprender", json={"conhecimento": "nao-existe"})

    # verificação
    assert resposta.status_code == 404


def test_listar_interesses_de_usuario_invalido(cliente):
    """DADO um nome de usuário fora do padrão
    QUANDO se consulta os interesses dele
    ENTÃO o servidor responde 400"""
    # execução
    resposta = cliente.get("/usuarios/usuario_invalido/aprender")

    # verificação
    assert resposta.status_code == 400


# ---------- A consulta central ----------

def test_pessoas_do_conhecimento(logar, conhecimento_openscad):
    """DADO que a ana quer aprender OpenSCAD e o bruno pode ensiná-lo
    QUANDO se consulta as pessoas desse conhecimento
    ENTÃO a ana aparece em aprender e o bruno em ensinar"""
    # preparação
    contas.criar_conta("ana", SENHA_ANA)
    contas.criar_conta("bruno", SENHA_BRUNO)
    ana = logar("ana", SENHA_ANA)
    bruno = logar("bruno", SENHA_BRUNO)
    assert ana.post("/eu/aprender", json={"conhecimento": "openscad"}).status_code == 201
    assert bruno.post("/eu/ensinar", json={"conhecimento": "openscad"}).status_code == 201

    # execução
    resposta = ana.get("/conhecimentos/openscad/pessoas")

    # verificação
    assert resposta.status_code == 200
    assert resposta.json() == {"aprender": ["ana"], "ensinar": ["bruno"]}


def test_pessoas_de_conhecimento_inexistente(cliente):
    """DADO uma pasta de dados vazia
    QUANDO se consulta as pessoas de um conhecimento que não existe
    ENTÃO o servidor responde 404"""
    # execução
    resposta = cliente.get("/conhecimentos/nao-existe/pessoas")

    # verificação
    assert resposta.status_code == 404
