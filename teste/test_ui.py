import pytest

from tython import contas
from tython.repositorio import ler_registro, salvar_registro, usuarios_com_registro

DATA = "2026-01-01T00:00:00Z"


def _interesse(colecao, usuario, chave="openscad"):
    salvar_registro(colecao, chave, {"conhecimento": chave, "criadoEm": DATA}, usuario=usuario)


def test_pagina_conhecimento_e_publica(cliente, pasta_dados):
    """DADO um conhecimento com descrição e tags, e duas pessoas interessadas
    QUANDO alguém SEM LOGIN abre /ui/conhecimentos/openscad
    ENTÃO a página mostra nome, descrição, tags e as pessoas em suas colunas"""
    # preparação
    salvar_registro("conhecimentos", "openscad", {
        "nome": "OpenSCAD", "descricao": "Modelagem 3D usando código",
        "tags": ["3d", "programacao"], "criadoEm": DATA,
    })
    _interesse("aprender", "ana")
    _interesse("ensinar", "bruno")

    # execução
    resposta = cliente.get("/ui/conhecimentos/openscad")

    # verificação
    html = resposta.text
    assert resposta.status_code == 200
    assert resposta.headers["content-type"].startswith("text/html")
    assert "<h1>OpenSCAD</h1>" in html
    assert "Modelagem 3D usando código" in html
    assert "<li>3d</li>" in html and "<li>programacao</li>" in html
    antes_de_ensinar, depois = html.split('id="ensinar"')
    assert "ana" in antes_de_ensinar and "bruno" not in antes_de_ensinar
    assert "bruno" in depois and "ana" not in depois


def test_pagina_conhecimento_liga_pessoas(logar, cliente, conhecimento_openscad):
    """DADO que ana quer aprender e bruno pode ensinar OpenSCAD
    QUANDO a página do conhecimento é aberta
    ENTÃO todos, logados ou não, veem os nomes como links para a página de cada pessoa"""
    # preparação
    contas.criar_conta("carla", "senha-da-carla")
    _interesse("aprender", "ana")
    _interesse("ensinar", "bruno")
    logado = logar("carla", "senha-da-carla")

    # execução
    html_logado = logado.get("/ui/conhecimentos/openscad").text
    html_anonimo = cliente.get("/ui/conhecimentos/openscad").text

    # verificação
    for html in (html_logado, html_anonimo):
        assert '<a href="/ui/usuarios/ana">ana</a>' in html
        assert '<a href="/ui/usuarios/bruno">bruno</a>' in html


def test_pagina_sem_pessoas(cliente, conhecimento_openscad):
    """DADO um conhecimento que ninguém marcou
    QUANDO a página é aberta
    ENTÃO as duas colunas avisam que não há ninguém por enquanto"""
    # execução
    resposta = cliente.get("/ui/conhecimentos/openscad")

    # verificação
    assert resposta.status_code == 200
    assert resposta.text.count("Ninguém por enquanto.") == 2


def test_pagina_escapa_html(cliente, pasta_dados):
    """DADO um conhecimento cujo nome contém HTML
    QUANDO a página é aberta
    ENTÃO o HTML aparece como texto e não é executado"""
    # preparação
    salvar_registro("conhecimentos", "xss", {
        "nome": "<script>alert(1)</script>", "criadoEm": DATA,
    })

    # execução
    html = cliente.get("/ui/conhecimentos/xss").text

    # verificação
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_pagina_recusa(cliente):
    """DADO uma pasta de dados vazia
    QUANDO se abre um conhecimento que não existe ou com chave inválida
    ENTÃO o servidor responde 404 ou 400"""
    assert cliente.get("/ui/conhecimentos/nao-existe").status_code == 404
    assert cliente.get("/ui/conhecimentos/chave_invalida").status_code == 400


def test_lista_de_conhecimentos(cliente, pasta_dados):
    """DADO dois conhecimentos, um deles com pessoas interessadas
    QUANDO alguém SEM LOGIN abre /ui/conhecimentos
    ENTÃO ela lista os dois, com link para a página de cada um, a descrição e as contagens"""
    # preparação
    salvar_registro("conhecimentos", "openscad", {
        "nome": "OpenSCAD", "descricao": "Modelagem 3D usando código", "criadoEm": DATA,
    })
    salvar_registro("conhecimentos", "solda", {"nome": "Solda", "criadoEm": DATA})
    _interesse("aprender", "ana")
    _interesse("aprender", "bruno")
    _interesse("ensinar", "carla")

    # execução
    resposta = cliente.get("/ui/conhecimentos")

    # verificação
    html = resposta.text
    assert resposta.status_code == 200
    assert resposta.headers["content-type"].startswith("text/html")
    assert '<a href="/ui/conhecimentos/openscad">OpenSCAD</a>' in html
    assert '<a href="/ui/conhecimentos/solda">Solda</a>' in html
    assert "Modelagem 3D usando código" in html
    openscad, solda = html.split("/ui/conhecimentos/solda")
    assert "2 querem aprender" in openscad and "1 podem ensinar" in openscad
    assert "0 querem aprender" in solda and "0 podem ensinar" in solda


def test_raiz_nao_existe(cliente):
    """DADO que a lista de conhecimentos fica em /ui/conhecimentos
    QUANDO alguém abre o endereço "/"
    ENTÃO o servidor responde 404 com a página de erro em HTML"""
    # execução
    resposta = cliente.get("/")

    # verificação
    assert resposta.status_code == 404
    assert resposta.headers["content-type"].startswith("text/html")
    assert "Voltar para o início" in resposta.text


def test_lista_vazia(cliente):
    """DADO uma pasta de dados vazia
    QUANDO /ui/conhecimentos é aberta
    ENTÃO ela avisa que ainda não há conhecimentos"""
    # execução
    resposta = cliente.get("/ui/conhecimentos")

    # verificação
    assert resposta.status_code == 200
    assert "Nenhum conhecimento cadastrado ainda." in resposta.text


def test_lista_escapa_html(cliente, pasta_dados):
    """DADO um conhecimento cujo nome contém HTML
    QUANDO /ui/conhecimentos é aberta
    ENTÃO o HTML aparece como texto e não é executado"""
    # preparação
    salvar_registro("conhecimentos", "xss", {"nome": "<script>alert(1)</script>", "criadoEm": DATA})

    # execução
    html = cliente.get("/ui/conhecimentos").text

    # verificação
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_navbar_sem_login(cliente):
    """DADO alguém sem login
    QUANDO abre /ui/conhecimentos
    ENTÃO a navbar tem o link para o início e não mostra usuário logado"""
    # execução
    html = cliente.get("/ui/conhecimentos").text

    # verificação
    assert "<nav>" in html
    assert '<a href="/ui/">Tython</a>' in html
    assert '<a href="/ui/conhecimentos">Conhecimentos</a>' in html
    assert '<a href="/ui/login">Entrar</a>' in html
    assert "Logado como" not in html


def test_navbar_com_login(logar, conhecimento_openscad):
    """DADO que "ana" está logada
    QUANDO abre qualquer página da interface
    ENTÃO a navbar mostra o nome dela com um link para /ui/eu"""
    # preparação
    contas.criar_conta("ana", "senha-da-ana-1")
    cliente = logar("ana", "senha-da-ana-1")

    # execução e verificação
    for url in ("/ui/conhecimentos", "/ui/conhecimentos/openscad"):
        assert 'Logado como <a href="/ui/eu"><strong>ana</strong></a>' in cliente.get(url).text


# ---------- Login / logout ----------

def test_navbar_mostra_login_sem_sessao(cliente):
    """DADO alguém sem login
    QUANDO abre /ui/conhecimentos
    ENTÃO a navbar oferece o link de Entrar e não o botão de Sair"""
    html = cliente.get("/ui/conhecimentos").text
    assert '<a href="/ui/login">Entrar</a>' in html
    assert "Sair" not in html


def test_pagina_login(cliente):
    """DADO alguém sem login
    QUANDO abre /ui/login
    ENTÃO vê o formulário com usuário e senha"""
    resposta = cliente.get("/ui/login")
    assert resposta.status_code == 200
    assert 'name="usuario"' in resposta.text
    assert 'name="senha"' in resposta.text and 'type="password"' in resposta.text


def test_login_pelo_formulario(cliente):
    """DADO que a conta "ana" existe
    QUANDO ela envia o formulário com a senha certa
    ENTÃO vai para a lista de conhecimentos, logada, e a navbar troca Entrar por Sair"""
    # preparação
    contas.criar_conta("ana", "senha-da-ana-1")

    # execução
    resposta = cliente.post("/ui/login", data={"usuario": "ana", "senha": "senha-da-ana-1"},
                            follow_redirects=False)

    # verificação
    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/ui/conhecimentos"
    html = cliente.get("/ui/conhecimentos").text
    assert 'Logado como <a href="/ui/eu"><strong>ana</strong></a>' in html
    assert "Sair" in html and '<a href="/ui/login">Entrar</a>' not in html
    assert cliente.get("/eu").json()["usuario"] == "ana"


def test_login_pelo_formulario_senha_errada(cliente):
    """DADO que a conta "ana" existe
    QUANDO o formulário é enviado com a senha errada ou um usuário que não existe
    ENTÃO a página de login volta com a mesma mensagem de erro e ninguém fica logado"""
    # preparação
    contas.criar_conta("ana", "senha-da-ana-1")

    for dados in ({"usuario": "ana", "senha": "errada"}, {"usuario": "zeca", "senha": "x"}):
        # execução
        resposta = cliente.post("/ui/login", data=dados)

        # verificação
        assert resposta.status_code == 401
        assert "Usuário ou senha incorretos." in resposta.text
        assert f'value="{dados["usuario"]}"' in resposta.text
        assert cliente.get("/eu").status_code == 401


def test_pagina_login_ja_logado(logar):
    """DADO que "ana" está logada
    QUANDO abre /ui/login
    ENTÃO é mandada para a lista de conhecimentos"""
    # preparação
    contas.criar_conta("ana", "senha-da-ana-1")
    cliente = logar("ana", "senha-da-ana-1")

    # execução
    resposta = cliente.get("/ui/login", follow_redirects=False)

    # verificação
    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/ui/conhecimentos"


def test_logout_pela_navbar(logar):
    """DADO que "ana" está logada
    QUANDO usa o botão Sair
    ENTÃO a sessão acaba e a navbar volta a mostrar Entrar"""
    # preparação
    contas.criar_conta("ana", "senha-da-ana-1")
    cliente = logar("ana", "senha-da-ana-1")

    # execução
    resposta = cliente.post("/ui/logout", follow_redirects=False)

    # verificação
    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/ui/conhecimentos"
    assert '<a href="/ui/login">Entrar</a>' in cliente.get("/ui/conhecimentos").text
    assert cliente.get("/eu").status_code == 401


def test_botao_tema_em_todas_as_paginas(cliente, conhecimento_openscad):
    """DADO alguém sem login
    QUANDO abre qualquer página da interface
    ENTÃO a navbar tem o botão de alternar o modo claro/escuro, antes do Login"""
    for url in ("/ui/conhecimentos", "/ui/login", "/ui/conhecimentos/openscad"):
        html = cliente.get(url).text
        assert 'id="alternar-tema"' in html
        assert html.index('id="alternar-tema"') < html.index('href="/ui/login"')


# ---------- Árvore de convites ----------

def test_arvore_publica(cliente):
    """DADO que ana convidou bruno
    QUANDO alguém sem login abre /ui/convites
    ENTÃO vê a árvore, com o link no menu e sem nenhum nome destacado"""
    contas.criar_conta("ana", "senha-da-ana-1")
    contas.convidar("ana", "bruno")
    resposta = cliente.get("/ui/convites", follow_redirects=False)
    assert resposta.status_code == 200
    assert '<a href="/ui/convites">Convites</a>' in resposta.text
    assert '<a href="/ui/usuarios/ana"' in resposta.text
    assert '<a href="/ui/usuarios/bruno"' in resposta.text
    assert 'class="nome eu"' not in resposta.text


def test_arvore_mostra_quem_convidou_quem(logar):
    """DADO que ana convidou bruno, bruno convidou carla, e davi foi criado pelo terminal
    QUANDO ana abre /ui/convites
    ENTÃO carla aparece dentro do galho de bruno, que está dentro do de ana, e davi é outra raiz"""
    # preparação
    contas.criar_conta("ana", "senha-da-ana-1")
    contas.criar_conta("davi", "senha-do-davi-1")
    contas.criar_conta("bruno", "senha-do-bruno", mestre="ana")
    contas.criar_conta("carla", "senha-da-carla", mestre="bruno")
    cliente = logar("ana", "senha-da-ana-1")

    # execução
    resposta = cliente.get("/ui/convites")

    # verificação
    html = resposta.text
    assert resposta.status_code == 200
    assert "4 pessoas" in html
    raizes = contas.arvore_de_convites()
    assert [r["usuario"] for r in raizes] == ["ana", "davi"]
    assert raizes[0]["total"] == 2
    assert raizes[0]["filhos"][0]["filhos"][0]["usuario"] == "carla"
    galho_ana = html.split('data-usuario="ana"')[1].split('data-usuario="davi"')[0]
    assert 'data-usuario="bruno"' in galho_ana and 'data-usuario="carla"' in galho_ana
    assert '<a href="/ui/usuarios/carla"' in galho_ana        # folha
    assert '<a href="/ui/usuarios/ana"' in html               # galho


def test_arvore_aguenta_ciclo_e_arvore_funda(logar, pasta_privado):
    """DADO uma corrente de 300 convites e duas contas editadas à mão formando um ciclo
    QUANDO a página é aberta
    ENTÃO ela carrega sem erro e mostra todo mundo"""
    # preparação
    contas.criar_conta("u0", "senha-do-u0-1")
    for i in range(1, 300):
        contas.criar_conta(f"u{i}", "senha-qualquer", mestre=f"u{i - 1}")
    contas.criar_conta("x", "senha-do-x-1", mestre="y")
    contas.criar_conta("y", "senha-do-y-1", mestre="x")
    cliente = logar("u299", "senha-qualquer")

    # execução
    resposta = cliente.get("/ui/convites")

    # verificação
    assert resposta.status_code == 200
    assert "302 pessoas" in resposta.text
    assert resposta.text.count("<summary><a") == 299 + 1


# ---------- Página de usuário ----------

def test_pagina_pessoa_publica(cliente):
    """DADO alguém sem login
    QUANDO abre /ui/usuarios/ana
    ENTÃO vê o perfil de ana normalmente"""
    contas.criar_conta("ana", "senha-da-ana-1")
    resposta = cliente.get("/ui/usuarios/ana", follow_redirects=False)
    assert resposta.status_code == 200
    assert "ana" in resposta.text


def test_pagina_pessoa(logar, pasta_dados):
    """DADO que ana convidou bruno, bruno convidou carla e davi,
    e bruno sabe OpenSCAD e quer aprender Solda
    QUANDO ana abre /ui/usuarios/bruno
    ENTÃO vê o nome, o mestre, os padawans, os conhecimentos e os interesses dele"""
    # preparação
    contas.criar_conta("ana", "senha-da-ana-1")
    contas.criar_conta("bruno", "senha-do-bruno", mestre="ana")
    contas.criar_conta("carla", "senha-da-carla", mestre="bruno")
    contas.criar_conta("davi", "senha-do-davi-1", mestre="bruno")
    salvar_registro("conhecimentos", "openscad", {"nome": "OpenSCAD", "criadoEm": DATA})
    salvar_registro("conhecimentos", "solda", {"nome": "Solda", "criadoEm": DATA})
    _interesse("ensinar", "bruno", "openscad")
    _interesse("aprender", "bruno", "solda")
    cliente = logar("ana", "senha-da-ana-1")

    # execução
    resposta = cliente.get("/ui/usuarios/bruno")

    # verificação
    html = resposta.text
    assert resposta.status_code == 200
    assert "<h1>bruno</h1>" in html
    mestre = html.split('<h2>')[1]
    assert '<a href="/ui/usuarios/ana">ana</a>' in mestre
    padawans = html.split('<h2>')[2]
    assert '<a href="/ui/usuarios/carla">carla</a>' in padawans
    assert '<a href="/ui/usuarios/davi">davi</a>' in padawans
    aprender, ensinar = html.split('id="aprender"')[1].split('id="ensinar"')
    assert '<a href="/ui/conhecimentos/openscad">OpenSCAD</a>' in ensinar
    assert '<a href="/ui/conhecimentos/solda">Solda</a>' in aprender


def test_pagina_pessoa_vazia_e_inexistente(logar):
    """DADO que ana foi criada pelo terminal e não marcou nada
    QUANDO abre a própria página e a de alguém que não existe
    ENTÃO a dela avisa que está tudo vazio e a outra dá 404"""
    contas.criar_conta("ana", "senha-da-ana-1")
    cliente = logar("ana", "senha-da-ana-1")

    html = cliente.get("/ui/usuarios/ana").text
    assert "Nenhum, conta fundadora." in html
    assert "Ninguém por enquanto." in html
    assert html.count("Nada por enquanto.") == 2
    assert cliente.get("/ui/usuarios/zeca").status_code == 404
    assert cliente.get("/ui/usuarios/Inv_alido").status_code == 404


def test_pagina_404(cliente):
    """DADO uma pasta de dados vazia
    QUANDO se abre uma página da interface que não existe
    ENTÃO o servidor responde 404 com uma página HTML; a API segue em JSON"""
    for caminho in ("/ui/nao-existe", "/ui/pessoas", "/ui/conhecimentos/nao-existe"):
        resposta = cliente.get(caminho)
        assert resposta.status_code == 404
        assert resposta.headers["content-type"].startswith("text/html")
        assert "Voltar para o início" in resposta.text

    resposta = cliente.get("/conhecimentos/nao-existe")
    assert resposta.status_code == 404
    assert resposta.headers["content-type"].startswith("application/json")


# ---------- Marcar interesse pela página do conhecimento ----------

def test_botoes_de_interesse_para_quem_nao_esta_na_lista(logar, conhecimento_openscad):
    """DADO uma pessoa logada que não está em nenhuma lista do OpenSCAD, e o bruno já na de aprender
    QUANDO ela abre a página do conhecimento
    ENTÃO cada coluna tem seu botão, entre o título e a lista de pessoas"""
    # preparação
    contas.criar_conta("ana", "senha-da-ana-1")
    _interesse("aprender", "bruno")
    ana = logar("ana", "senha-da-ana-1")

    # execução
    html = ana.get("/ui/conhecimentos/openscad").text

    # verificação
    assert 'action="/ui/conhecimentos/openscad/aprender"' in html
    assert 'action="/ui/conhecimentos/openscad/ensinar"' in html
    antes_de_ensinar, depois = html.split('id="ensinar"')
    assert antes_de_ensinar.index("Quero aprender") < antes_de_ensinar.index("bruno")
    assert "Quero ensinar" in depois


def test_botao_vira_nao_quero_mais_para_quem_ja_esta_na_lista(logar, conhecimento_openscad):
    """DADO uma pessoa logada que já quer aprender OpenSCAD
    QUANDO ela abre a página do conhecimento
    ENTÃO o botão de aprender vira "Não quero mais aprender",
        e o de ensinar continua sendo "Quero ensinar" """
    # preparação
    contas.criar_conta("ana", "senha-da-ana-1")
    _interesse("aprender", "ana")
    ana = logar("ana", "senha-da-ana-1")

    # execução
    html = ana.get("/ui/conhecimentos/openscad").text

    # verificação
    assert "Quero aprender" not in html
    assert "/ui/conhecimentos/openscad/deixar-de-aprender" in html
    assert "Não quero mais aprender" in html
    assert "Quero ensinar" in html
    assert "Não quero mais ensinar" not in html


def test_visitante_nao_ve_botoes_de_interesse(cliente, conhecimento_openscad):
    """DADO uma pessoa que não fez login
    QUANDO ela abre a página do conhecimento
    ENTÃO não vê nenhum dos dois botões"""
    # execução
    html = cliente.get("/ui/conhecimentos/openscad").text

    # verificação
    assert "Quero aprender" not in html
    assert "Quero ensinar" not in html
    assert "Não quero mais" not in html


@pytest.mark.parametrize("colecao", ["aprender", "ensinar"])
def test_marcar_interesse_pela_interface(logar, conhecimento_openscad, colecao):
    """DADO uma pessoa logada que não está em nenhuma lista
    QUANDO ela clica no botão de aprender ou de ensinar
    ENTÃO volta à página do conhecimento e passa a aparecer na lista certa"""
    # preparação
    contas.criar_conta("ana", "senha-da-ana-1")
    ana = logar("ana", "senha-da-ana-1")

    # execução
    resposta = ana.post(f"/ui/conhecimentos/openscad/{colecao}", follow_redirects=False)

    # verificação
    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/ui/conhecimentos/openscad"
    assert ler_registro(colecao, "openscad", usuario="ana")["conhecimento"] == "openscad"
    assert usuarios_com_registro(colecao, "openscad") == ["ana"]
    outra = "ensinar" if colecao == "aprender" else "aprender"
    assert usuarios_com_registro(outra, "openscad") == []
    assert '<a href="/ui/usuarios/ana">ana</a>' in ana.get("/ui/conhecimentos/openscad").text


def test_marcar_interesse_repetido_nao_muda_nada(logar, conhecimento_openscad):
    """DADO uma pessoa que já quer aprender OpenSCAD desde 2026-01-01
    QUANDO o pedido de aprender chega de novo
    ENTÃO a resposta é um redirecionamento normal e o registro original é mantido"""
    # preparação
    contas.criar_conta("ana", "senha-da-ana-1")
    _interesse("aprender", "ana")
    ana = logar("ana", "senha-da-ana-1")

    # execução
    resposta = ana.post("/ui/conhecimentos/openscad/aprender", follow_redirects=False)

    # verificação
    assert resposta.status_code == 303
    assert ler_registro("aprender", "openscad", usuario="ana")["criadoEm"] == DATA


@pytest.mark.parametrize("colecao", ["aprender", "ensinar"])
def test_marcar_interesse_exige_login(cliente, conhecimento_openscad, colecao):
    """DADO uma pessoa que não fez login
    QUANDO ela envia o pedido de aprender ou de ensinar
    ENTÃO é mandada para o login (303) e nada é gravado"""
    # execução
    resposta = cliente.post(f"/ui/conhecimentos/openscad/{colecao}", follow_redirects=False)

    # verificação
    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/ui/login"
    assert usuarios_com_registro(colecao, "openscad") == []


def test_marcar_interesse_com_senha_provisoria(logar, conhecimento_openscad):
    """DADO uma conta convidada, ainda com a senha provisória
    QUANDO ela tenta marcar um interesse
    ENTÃO é mandada para a troca de senha (303) e nada é gravado"""
    # preparação
    contas.criar_conta("dani", "provisoria-1", precisa_trocar_senha=True)
    dani = logar("dani", "provisoria-1")

    # execução
    resposta = dani.post("/ui/conhecimentos/openscad/aprender", follow_redirects=False)

    # verificação
    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/ui/trocar-senha"
    assert usuarios_com_registro("aprender", "openscad") == []


def test_marcar_interesse_em_conhecimento_inexistente(logar):
    """DADO uma pessoa logada e nenhum conhecimento cadastrado
    QUANDO ela tenta marcar interesse em "nao-existe"
    ENTÃO o servidor responde 404"""
    # preparação
    contas.criar_conta("ana", "senha-da-ana-1")
    ana = logar("ana", "senha-da-ana-1")

    # execução e verificação
    assert ana.post("/ui/conhecimentos/nao-existe/aprender").status_code == 404


# ---------- Deixar de aprender / de ensinar ----------

@pytest.mark.parametrize("colecao", ["aprender", "ensinar"])
def test_deixar_de_marcar_interesse(logar, conhecimento_openscad, colecao):
    """DADO que ana e bruno estão na mesma lista do OpenSCAD, e ana também na outra
    QUANDO a ana clica em "Não quero mais"
    ENTÃO só ela sai dessa lista, o bruno e a outra lista dela ficam como estavam,
        e a página volta a oferecer o botão de entrar"""
    # preparação
    outra = "ensinar" if colecao == "aprender" else "aprender"
    contas.criar_conta("ana", "senha-da-ana-1")
    _interesse(colecao, "ana")
    _interesse(colecao, "bruno")
    _interesse(outra, "ana")
    ana = logar("ana", "senha-da-ana-1")

    # execução
    resposta = ana.post(f"/ui/conhecimentos/openscad/deixar-de-{colecao}",
                        follow_redirects=False)

    # verificação
    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/ui/conhecimentos/openscad"
    assert usuarios_com_registro(colecao, "openscad") == ["bruno"]
    assert usuarios_com_registro(outra, "openscad") == ["ana"]
    assert f"/ui/conhecimentos/openscad/{colecao}" in ana.get("/ui/conhecimentos/openscad").text


def test_deixar_de_marcar_quem_nao_esta_na_lista(logar, conhecimento_openscad):
    """DADO uma pessoa que não está em nenhuma lista
    QUANDO o pedido de deixar de aprender chega (uma página velha, por exemplo)
    ENTÃO a resposta é um redirecionamento normal, sem erro"""
    # preparação
    contas.criar_conta("ana", "senha-da-ana-1")
    ana = logar("ana", "senha-da-ana-1")

    # execução
    resposta = ana.post("/ui/conhecimentos/openscad/deixar-de-aprender",
                        follow_redirects=False)

    # verificação
    assert resposta.status_code == 303
    assert usuarios_com_registro("aprender", "openscad") == []


@pytest.mark.parametrize("colecao", ["aprender", "ensinar"])
def test_deixar_de_marcar_exige_login(cliente, conhecimento_openscad, colecao):
    """DADO a ana na lista e uma pessoa que não fez login
    QUANDO ela envia o pedido de deixar de aprender ou de ensinar
    ENTÃO é mandada para o login (303) e a ana continua na lista"""
    # preparação
    _interesse(colecao, "ana")

    # execução
    resposta = cliente.post(f"/ui/conhecimentos/openscad/deixar-de-{colecao}",
                            follow_redirects=False)

    # verificação
    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/ui/login"
    assert usuarios_com_registro(colecao, "openscad") == ["ana"]


def test_deixar_de_marcar_com_senha_provisoria(logar, conhecimento_openscad):
    """DADO uma conta convidada, ainda com a senha provisória, que já está na lista
    QUANDO ela tenta deixar de aprender
    ENTÃO é mandada para a troca de senha (303) e continua na lista"""
    # preparação
    contas.criar_conta("dani", "provisoria-1", precisa_trocar_senha=True)
    _interesse("aprender", "dani")
    dani = logar("dani", "provisoria-1")

    # execução
    resposta = dani.post("/ui/conhecimentos/openscad/deixar-de-aprender",
                         follow_redirects=False)

    # verificação
    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/ui/trocar-senha"
    assert usuarios_com_registro("aprender", "openscad") == ["dani"]


def test_deixar_de_marcar_em_conhecimento_inexistente(logar):
    """DADO uma pessoa logada e nenhum conhecimento cadastrado
    QUANDO ela tenta deixar de aprender "nao-existe"
    ENTÃO o servidor responde 404"""
    # preparação
    contas.criar_conta("ana", "senha-da-ana-1")
    ana = logar("ana", "senha-da-ana-1")

    # execução e verificação
    assert ana.post("/ui/conhecimentos/nao-existe/deixar-de-aprender").status_code == 404
