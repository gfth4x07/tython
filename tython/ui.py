import json
import subprocess
from pathlib import Path

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from tython import contas
from tython.notificacoes import (
    listar_notificacoes,
    marcar_notificacao,
    apagar_notificacao,
    ErroValidacao,
)
from tython.contas import ErroConta, ErroLogin, UsuarioJaExiste
from tython.repositorio import (
    ErroValidacao, RegistroNaoEncontrado,
    apagar_registro, ler_registro, listar_registros, salvar_registro, usuarios_com_registro,
)
from tython.util import agora, gerar_chave
from tython.disponibilidade import (
    DispsVazia, UserDispVazia,
    union_count_disps, in_count_disp_and_poli_disp, format_poli_disp,
) 


templates = Jinja2Templates(directory=Path(__file__).resolve().parent / "templates")


def _commit_atual():
    """Hash curto (8 caracteres) do commit em execução, ou None fora de um repositório git."""
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short=8", "HEAD"],
            cwd=Path(__file__).resolve().parent,
            capture_output=True, text=True, check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


templates.env.globals["commit"] = _commit_atual()

router = APIRouter()


# ---------- Ajudantes ----------

def usuario_ou_none(request: Request):
    """Quem está logado, ou None. Não barra ninguém: serve às páginas públicas."""
    return contas.usuario_da_sessao(request.cookies.get(contas.COOKIE_SESSAO))


def exigir_login(request: Request):
    """Manda para o login quem não está logado."""
    usuario = usuario_ou_none(request)
    if usuario is None:
        raise HTTPException(status_code=303, headers={"Location": "/ui/login"})
    return usuario


def usuario_que_edita(usuario: str = Depends(exigir_login)):
    """Como exigir_login, mas também manda trocar a senha provisória antes de editar."""
    if contas.ler_conta(usuario)["precisaTrocarSenha"]:
        raise HTTPException(status_code=303, headers={"Location": "/ui/trocar-senha"})
    return usuario

def usuario_que_convida(usuario: str = Depends(usuario_que_edita)):
    """Como usuario_que_edita, mas só deixa passar quem tem permissão de convidar."""
    if not contas.ler_conta(usuario)["podeConvidar"]:
        raise HTTPException(status_code=403, detail="Você não tem permissão para convidar")
    return usuario


def montar_perfil(nome):
    """Dados PÚBLICOS de uma pessoa: nome, mestre, padawans e seus interesses.
    Nada mais da conta (hash de senha, permissões, datas) sai daqui."""
    conta = contas.ler_conta(nome)
    if conta is None:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")

    nome = conta["usuario"]
    conhecimentos = listar_registros("conhecimentos")

    def interesses(colecao):
        return [
            {"chave": chave, "nome": conhecimentos.get(chave, {}).get("nome", chave)}
            for chave in listar_registros(colecao, nome)
        ]

    return {
        "nome": nome,
        "mestre": conta["mestre"],
        "padawans": contas.padawans(nome),
        "aprender": interesses("aprender"),
        "ensinar": interesses("ensinar"),
    }

def destino_apos_login(usuario):
    if contas.ler_conta(usuario)["precisaTrocarSenha"]:
        return "/ui/trocar-senha"
    return "/ui/conhecimentos"


def pagina(request, nome_do_modelo, contexto=None, status=200):
    """Renderiza um modelo, sempre incluindo quem está logado (para o cabeçalho)."""
    contexto = {"usuario": usuario_ou_none(request), **(contexto or {})}
    return templates.TemplateResponse(request, nome_do_modelo, contexto, status_code=status)


def obter_conhecimento(chave):
    try:
        return ler_registro("conhecimentos", chave)
    except RegistroNaoEncontrado:
        raise HTTPException(status_code=404, detail="Conhecimento não encontrado")
    except ErroValidacao as e:
        raise HTTPException(status_code=400, detail=str(e))


def conhecimento_existe(chave):
    try:
        ler_registro("conhecimentos", chave)
    except RegistroNaoEncontrado:
        return False
    return True


def ler_formulario(nome, descricao, tags):
    """Limpa o que veio do formulário. As tags chegam como 'a, b, c'."""
    lista = [t.strip() for t in tags.split(",") if t.strip()]
    return nome.strip(), descricao.strip(), lista


def contexto_formulario(titulo, acao, voltar, nome="", descricao="", tags="", erro=None):
    return {
        "titulo": titulo, "acao": acao, "voltar": voltar,
        "nome": nome, "descricao": descricao, "tags": tags, "erro": erro,
    }


# ---------- Páginas públicas ----------

@router.get("/ui/", response_class=HTMLResponse)
def pagina_inicial(request: Request):
    """Pública: qualquer um, mesmo sem login, vê a página inicial."""
    return pagina(request, "inicial.html", {})



@router.get("/ui/conhecimentos", response_class=HTMLResponse)
def pagina_lista(request: Request):
    """Página PÚBLICA: todos os conhecimentos, com quantos querem aprender / podem ensinar."""
    conhecimentos = {
        chave: {
            **registro,
            "aprender": len(usuarios_com_registro("aprender", chave)),
            "ensinar": len(usuarios_com_registro("ensinar", chave)),
        }
        for chave, registro in listar_registros("conhecimentos").items()
    }
    return pagina(request, "conhecimentos.html", {"conhecimentos": conhecimentos})


@router.get("/ui/conhecimentos/{chave}", response_class=HTMLResponse)
def pagina_conhecimento(request: Request, chave: str, buscar: bool = False,
    user_disp: bool = False, incluir: str = "", procurar_em: str  = "aprender"):
    contexto = {
        "chave": chave,
        "conhecimento": obter_conhecimento(chave),
        "aprender": usuarios_com_registro("aprender", chave),
        "ensinar": usuarios_com_registro("ensinar", chave),
        "buscar": False,
        "user_disp": user_disp,
        "incluir" : incluir,
        "procurar_em" : procurar_em,
        "horarios" : "",
        "user_sem_disp" : False
        }
    usuario = usuario_ou_none(request)
    if buscar and usuario:  # sem login, a busca é ignorada
        contexto["buscar"] = True
        if procurar_em == "ambos":
            buscar_contas = list(set(contexto["aprender"] + contexto["ensinar"])) #Eliminar duplicados
            contexto["horarios"] += "Pesquisado em querem aprender e podem ensinar\n"
        if procurar_em == "aprender":
            buscar_contas = contexto["aprender"]
            contexto["horarios"] += "Pesquisado em querem aprender\n"
        if procurar_em == "ensinar":
            buscar_contas = contexto["ensinar"] #Eliminar duplicados
            contexto["horarios"] += "Pesquisado em podem ensinar\n"
        buscar_disp = [contas.ler_conta(conta).get("disponibilidade",[]) for conta in buscar_contas]

        try:
            # É bom ter no minimo 3 pessoas por questão de privacidade
            # E com 1 ou 0 a função union_count_disps dá erro
            disp1 = buscar_disp.pop()
            disp2 = buscar_disp.pop()
            disp3 = buscar_disp.pop()
            horarios = union_count_disps(disp1, disp2, disp3, *buscar_disp)
            if user_disp:
                disp_user = contas.ler_conta(usuario).get("disponibilidade",[])
                horarios = in_count_disp_and_poli_disp(disp_user, horarios)
            horarios.sort()
            if horarios == [] and user_disp:
                contexto["horarios"] += "Não foi possível encontrar disponibilidade. Considere aumentar sua disponibilidade."
            else:
                contexto["horarios"] += format_poli_disp(horarios[-5:][::-1])
        except IndexError:
            contexto["horarios"] = "É preciso terem no mínimo 3 pessoas na pesquisa"
        except DispsVazia:
            contexto["horarios"] = "Ninguém cadastrou disponibilidade"
        except UserDispVazia:
            contexto["user_sem_disp"] = True
            contexto["horarios"] = ""


        union_count_disps, in_count_disp_and_poli_disp


    return pagina(request, "conhecimento.html", contexto)


# ---------- Marcar e desmarcar interesse (exige login) ----------

def registrar_interesse(colecao, chave, usuario):
    """Marca que `usuario` quer aprender (ou pode ensinar) o conhecimento `chave`.
    Se a pessoa já estiver na lista, não faz nada: o botão só aparece para quem ainda não está."""
    obter_conhecimento(chave)  # 404 se o conhecimento não existe
    try:
        ler_registro(colecao, chave, usuario)
    except RegistroNaoEncontrado:
        salvar_registro(colecao, chave, {"conhecimento": chave, "criadoEm": agora()},
                        usuario=usuario)


def remover_interesse(colecao, chave, usuario):
    """Tira `usuario` da lista. Se ele já não estiver nela, não faz nada."""
    obter_conhecimento(chave)  # 404 se o conhecimento não existe
    try:
        apagar_registro(colecao, chave, usuario=usuario)
    except RegistroNaoEncontrado:
        pass


@router.post("/ui/conhecimentos/{chave}/aprender")
def quero_aprender(chave: str, usuario: str = Depends(usuario_que_edita)):
    registrar_interesse("aprender", chave, usuario)
    return RedirectResponse(f"/ui/conhecimentos/{chave}", status_code=303)


@router.post("/ui/conhecimentos/{chave}/ensinar")
def quero_ensinar(chave: str, usuario: str = Depends(usuario_que_edita)):
    registrar_interesse("ensinar", chave, usuario)
    return RedirectResponse(f"/ui/conhecimentos/{chave}", status_code=303)


@router.post("/ui/conhecimentos/{chave}/deixar-de-aprender")
def deixar_de_aprender(chave: str, usuario: str = Depends(usuario_que_edita)):
    remover_interesse("aprender", chave, usuario)
    return RedirectResponse(f"/ui/conhecimentos/{chave}", status_code=303)


@router.post("/ui/conhecimentos/{chave}/deixar-de-ensinar")
def deixar_de_ensinar(chave: str, usuario: str = Depends(usuario_que_edita)):
    remover_interesse("ensinar", chave, usuario)
    return RedirectResponse(f"/ui/conhecimentos/{chave}", status_code=303)


def _achatar(raizes, abertos):
    """Transforma a árvore numa lista plana de passos para o template:
    ("abre", nó, aberto?), ("folha", nó) e ("fecha",). Assim o template
    não precisa de recursão, por mais funda que a árvore seja."""
    passos, pilha = [], [("no", r) for r in reversed(raizes)]
    while pilha:
        tipo, no = pilha.pop()
        if tipo == "fecha":
            passos.append(("fecha",))
        elif no["filhos"]:
            passos.append(("abre", no, no["usuario"] in abertos))
            pilha.append(("fecha", None))
            pilha.extend(("no", f) for f in reversed(no["filhos"]))
        else:
            passos.append(("folha", no))
    return passos


@router.get("/ui/convites", response_class=HTMLResponse)
def pagina_arvore(request: Request):
    """Árvore de convites (quem convidou quem). Pública."""
    usuario = usuario_ou_none(request)
    raizes = contas.arvore_de_convites()
    # Abre as raízes e o caminho até a pessoa logada (se houver); o resto começa fechado,
    # para a página continuar leve com centenas de pessoas.
    abertos = {r["usuario"] for r in raizes}
    conta = contas.ler_conta(usuario) if usuario else None
    vistos = set()
    while conta and conta["mestre"] and conta["mestre"] not in vistos:
        vistos.add(conta["mestre"])
        abertos.add(conta["mestre"])
        conta = contas.ler_conta(conta["mestre"])

    return pagina(request, "convites.html", {
        "passos": _achatar(raizes, abertos),
        "total": sum(1 + r["total"] for r in raizes),
    })


# ---------- Login e logout ----------

@router.get("/ui/login", response_class=HTMLResponse)
def pagina_login(request: Request):
    quem = usuario_ou_none(request)
    if quem:
        return RedirectResponse(destino_apos_login(quem), status_code=303)
    return pagina(request, "login.html")


@router.post("/ui/login")
def fazer_login(request: Request, usuario: str = Form(...), senha: str = Form(...)):
    try:
        quem = contas.autenticar(usuario, senha)
    except ErroLogin:
        # Mensagem única: não revela se o usuário existe.
        return pagina(request, "login.html",
                      {"erro": "Usuário ou senha incorretos.", "usuario_digitado": usuario},
                      status=401)

    resposta = RedirectResponse(destino_apos_login(quem), status_code=303)
    contas.gravar_cookie_sessao(resposta, quem)
    return resposta


@router.post("/ui/logout")
def fazer_logout(request: Request):
    resposta = RedirectResponse("/ui/conhecimentos", status_code=303)
    contas.apagar_cookie_sessao(request, resposta)
    return resposta

# ---------- Trocar a senha (exige login) ----------

def pagina_trocar_senha(request, usuario, erro=None, status=200):
    return pagina(request, "trocar_senha.html", {
        "erro": erro,
        "provisoria": contas.ler_conta(usuario)["precisaTrocarSenha"],
    }, status=status)


@router.get("/ui/trocar-senha", response_class=HTMLResponse)
def formulario_trocar_senha(request: Request, usuario: str = Depends(exigir_login)):
    return pagina_trocar_senha(request, usuario)


@router.post("/ui/trocar-senha")
def fazer_troca_de_senha(request: Request, usuario: str = Depends(exigir_login),
                         senha_atual: str = Form(...), senha_nova: str = Form(...),
                         senha_nova2: str = Form(...)):
    if senha_nova != senha_nova2:
        return pagina_trocar_senha(request, usuario, "As senhas novas não conferem", 400)
    try:
        contas.trocar_senha(usuario, senha_atual, senha_nova)
    except ErroLogin:
        return pagina_trocar_senha(request, usuario, "A senha atual está incorreta", 401)
    except ErroConta as e:
        return pagina_trocar_senha(request, usuario, str(e), 400)
    return RedirectResponse("/ui/conhecimentos", status_code=303)

# ---------- Criar conhecimento (exige login) ----------

@router.get("/ui/novo-conhecimento", response_class=HTMLResponse,
            dependencies=[Depends(usuario_que_edita)])
def formulario_novo(request: Request):
    return pagina(request, "formulario_conhecimento.html", contexto_formulario(
        titulo="Novo conhecimento",
        acao="/ui/novo-conhecimento",
        voltar="/ui/conhecimentos",
    ))


@router.post("/ui/novo-conhecimento", dependencies=[Depends(usuario_que_edita)])
def criar_conhecimento(request: Request, nome: str = Form(""),
                       descricao: str = Form(""), tags: str = Form("")):
    nome, descricao, lista = ler_formulario(nome, descricao, tags)

    def refazer(erro, status):
        return pagina(request, "formulario_conhecimento.html", contexto_formulario(
            titulo="Novo conhecimento", acao="/ui/novo-conhecimento",
            voltar="/ui/conhecimentos",
            nome=nome, descricao=descricao, tags=tags, erro=erro,
        ), status=status)

    chave = gerar_chave(nome)
    if not chave:
        return refazer("O nome precisa ter letras ou números", 400)
    if conhecimento_existe(chave):
        return refazer("Já existe um conhecimento com esse nome", 409)

    registro = {"nome": nome, "tags": lista, "criadoEm": agora()}
    if descricao:
        registro["descricao"] = descricao
    try:
        salvar_registro("conhecimentos", chave, registro)
    except ErroValidacao as e:
        return refazer(str(e), 422)

    return RedirectResponse(f"/ui/conhecimentos/{chave}", status_code=303)


# ---------- Editar conhecimento (exige login) ----------

@router.get("/ui/conhecimentos/{chave}/editar", response_class=HTMLResponse,
            dependencies=[Depends(usuario_que_edita)])
def formulario_editar(request: Request, chave: str):
    atual = obter_conhecimento(chave)
    return pagina(request, "formulario_conhecimento.html", contexto_formulario(
        titulo="Editar conhecimento",
        acao=f"/ui/conhecimentos/{chave}/editar",
        voltar=f"/ui/conhecimentos/{chave}",
        nome=atual["nome"],
        descricao=atual.get("descricao", ""),
        tags=", ".join(atual.get("tags", [])),
    ))


@router.post("/ui/conhecimentos/{chave}/editar", dependencies=[Depends(usuario_que_edita)])
def salvar_edicao(request: Request, chave: str, nome: str = Form(""),
                  descricao: str = Form(""), tags: str = Form("")):
    atual = obter_conhecimento(chave)
    nome, descricao, lista = ler_formulario(nome, descricao, tags)

    def refazer(erro, status):
        return pagina(request, "formulario_conhecimento.html", contexto_formulario(
            titulo="Editar conhecimento",
            acao=f"/ui/conhecimentos/{chave}/editar",
            voltar=f"/ui/conhecimentos/{chave}",
            nome=nome, descricao=descricao, tags=tags, erro=erro,
        ), status=status)

    if not gerar_chave(nome):
        return refazer("O nome precisa ter letras ou números", 400)

    # A chave (o endereço da página) não muda; o criadoEm original é mantido.
    registro = {"nome": nome, "tags": lista, "criadoEm": atual["criadoEm"]}
    if descricao:
        registro["descricao"] = descricao
    try:
        salvar_registro("conhecimentos", chave, registro)
    except ErroValidacao as e:
        return refazer(str(e), 422)

    return RedirectResponse(f"/ui/conhecimentos/{chave}", status_code=303)

# ---------- Páginas de usuário ----------

@router.get("/ui/usuarios/{nome}", response_class=HTMLResponse)
def pagina_usuario(request: Request, nome: str):
    """Pública: qualquer um, mesmo sem login, vê o perfil de uma pessoa."""
    return pagina(request, "usuario.html", {"perfil": montar_perfil(nome)})


@router.get("/ui/eu", response_class=HTMLResponse)
def pagina_eu(request: Request, usuario: str = Depends(exigir_login)):
    """Só para quem está logado: o próprio perfil mais os botões de ação."""
    conta = contas.ler_conta(usuario)
    return pagina(request, "eu.html", {
        "perfil": montar_perfil(usuario),
        "pode_convidar": conta["podeConvidar"] and not conta["precisaTrocarSenha"],
        "disponibilidade": conta["disponibilidade"],
    })


# ---------- Notificações (exige login) ----------

@router.get("/ui/notificacoes", response_class=HTMLResponse)
def pagina_notificacoes(request: Request, usuario: str = Depends(exigir_login)):
    """Cada pessoa vê só as próprias: o nome vem da sessão, nunca do endereço."""
    return pagina(request, "notificacoes.html",
                  {"notificacoes": listar_notificacoes(usuario)})

@router.post("/ui/notificacoes/{chave}/marcar-lida")
def endpoint_marcar_lida(chave: str, usuario: str = Depends(exigir_login)):
    try:
        marcar_notificacao(usuario, chave)
    except (ErroValidacao, FileNotFoundError):
        raise HTTPException(status_code=404, detail="Notificação não encontrada")
    return RedirectResponse("/ui/notificacoes", status_code=303)

@router.post("/ui/notificacoes/{chave}/apagar")
def endpoint_apagar(chave: str, usuario: str = Depends(exigir_login)):
    try:
        apagar_notificacao(usuario, chave)
    except (ErroValidacao, FileNotFoundError):
        raise HTTPException(status_code=404, detail="Notificação não encontrada")
    return RedirectResponse("/ui/notificacoes", status_code=303)

# ---------- Disponibilidade (exige login) ----------

@router.get("/ui/eu/editar-disponibilidade", response_class=HTMLResponse)
def formulario_disponibilidade(request: Request, usuario: str = Depends(usuario_que_edita)):
    return pagina(request, "editar_disponibilidade.html", {
        "disponibilidade": contas.ler_conta(usuario)["disponibilidade"],
    })


@router.post("/ui/eu/editar-disponibilidade")
def salvar_disponibilidade(request: Request, usuario: str = Depends(usuario_que_edita),
                           disponibilidade: str = Form(...)):
    try:
        contas.salvar_disponibilidade(usuario, json.loads(disponibilidade))
    except (json.JSONDecodeError, ErroConta) as e:
        return pagina(request, "editar_disponibilidade.html", {
            "disponibilidade": contas.ler_conta(usuario)["disponibilidade"],
            "erro": f"Nada foi alterado: {e}" if isinstance(e, ErroConta)
                    else "Nada foi alterado: disponibilidade inválida",
        }, status=400)
    return RedirectResponse("/ui/eu", status_code=303)


# ---------- Convidar (exige permissão de convidar) ----------

@router.get("/ui/convidar", response_class=HTMLResponse,
            dependencies=[Depends(usuario_que_convida)])
def formulario_convidar(request: Request):
    return pagina(request, "convidar.html")


@router.post("/ui/convidar")
def fazer_convite(request: Request, mestre: str = Depends(usuario_que_convida),
                  novo_usuario: str = Form("")):
    try:
        convidado, senha = contas.convidar(mestre, novo_usuario)
    except UsuarioJaExiste as e:
        return pagina(request, "convidar.html",
                      {"erro": str(e), "novo_digitado": novo_usuario}, status=409)
    except ErroConta as e:
        return pagina(request, "convidar.html",
                      {"erro": str(e), "novo_digitado": novo_usuario}, status=400)

    # A senha só existe agora: nada de redirecionar, e nada de guardar em cache.
    resposta = pagina(request, "convite_criado.html", {"convidado": convidado, "senha": senha})
    resposta.headers["Cache-Control"] = "no-store"
    return resposta
