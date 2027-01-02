import hashlib
import hmac
import json
import os
import secrets
from datetime import datetime, timedelta, timezone

from tython.repositorio import NOME_SEGURO
from tython.config import PASTA_DADOS

PASTA_USUARIOS = PASTA_DADOS / "usuarios"
PASTA_SESSOES = PASTA_DADOS / "sessoes"

# Disponibilidade: lista de [inicio, fim] em epoch, dentro da primeira semana
# completa de 1970 (domingo 4/1 00:00 até domingo 11/1 00:00).
DIA = 24 * 60 * 60
SEMANA_INICIO = 3 * DIA                  # 259200
SEMANA_FIM = SEMANA_INICIO + 7 * DIA     # 864000
PASSO = 15 * 60                          # menor intervalo aceito
# PASSO apenas para validação, pode ser alterado sem problema.

MAX_INTERVALOS = 30                      # pares por conta, já agrupados

SENHA_MIN = 8
SENHA_MAX = 128
SESSAO_DURACAO = timedelta(days=60)
COOKIE_SESSAO = "tython_sessao"
FORMATO_DATA = "%Y-%m-%dT%H:%M:%SZ"

# Custo do scrypt: quanto maior, mais lento calcular (e mais difícil de quebrar
# por tentativa e erro). Os valores ficam gravados junto do hash.
SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1


class ErroConta(Exception):
    pass


class ErroLogin(Exception):
    pass


class UsuarioNaoEncontrado(ErroLogin):
    pass


class SenhaIncorreta(ErroLogin):
    pass

class UsuarioJaExiste(ErroConta):
    pass


class SemPermissao(Exception):
    pass


def agora():
    return datetime.now(timezone.utc)


# ---------- Arquivos ----------

def _formatar_json(dados):
    """JSON indentado, com a disponibilidade inteira em uma única linha."""
    if "disponibilidade" not in dados:
        return json.dumps(dados, ensure_ascii=False, indent=2)
    marcador = "__disponibilidade__"
    texto = json.dumps({**dados, "disponibilidade": marcador}, ensure_ascii=False, indent=2)
    compacta = json.dumps(dados["disponibilidade"], separators=(",", ":"))
    return texto.replace(f'"{marcador}"', compacta)

def _gravar_json(caminho, dados):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_suffix(".tmp")
    # O arquivo já nasce com permissão 600: só o dono lê e escreve.
    fd = os.open(temporario, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(_formatar_json(dados))
    os.replace(temporario, caminho)


def _ler_json(caminho):
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def _apagar(caminho):
    try:
        caminho.unlink()
    except FileNotFoundError:
        pass


def _caminho_conta(usuario):
    """dados/usuarios/<usuario>/<usuario>.json"""
    return PASTA_USUARIOS / usuario / f"{usuario}.json"


def _nomes_com_conta():
    """Usuários que têm arquivo de conta, em ordem."""
    return sorted(
        c.stem for c in PASTA_USUARIOS.glob("*/*.json") if c.stem == c.parent.name
    )


# ---------- Validação ----------

def _normalizar_usuario(usuario):
    if not isinstance(usuario, str):
        raise ErroConta("usuário inválido")
    usuario = usuario.strip().lower()
    if not NOME_SEGURO.match(usuario):
        raise ErroConta(
            "usuário inválido: use só letras minúsculas, números e hífen (até 64 caracteres)"
        )
    return usuario


def _validar_senha(senha):
    if not isinstance(senha, str) or not (SENHA_MIN <= len(senha) <= SENHA_MAX):
        raise ErroConta(
            f"a senha deve ter entre {SENHA_MIN} e {SENHA_MAX} caracteres"
        )


# ---------- Senhas ----------

ALFABETO_SENHA = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def gerar_senha_provisoria(tamanho=12):
    return "".join(secrets.choice(ALFABETO_SENHA) for _ in range(tamanho))

def gerar_hash(senha):
    sal = os.urandom(16)
    h = hashlib.scrypt(
        senha.encode("utf-8"), salt=sal,
        n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, dklen=32,
    )
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${sal.hex()}${h.hex()}"


def conferir_hash(senha, guardado):
    try:
        algoritmo, n, r, p, sal_hex, hash_hex = guardado.split("$")
        n, r, p = int(n), int(r), int(p)
        sal = bytes.fromhex(sal_hex)
        esperado = bytes.fromhex(hash_hex)
    except ValueError:
        return False
    if algoritmo != "scrypt":
        return False
    calculado = hashlib.scrypt(
        senha.encode("utf-8"), salt=sal, n=n, r=r, p=p, dklen=len(esperado),
    )
    return hmac.compare_digest(calculado, esperado)


# ---------- Contas ----------

def criar_conta(usuario, senha, mestre=None, pode_convidar=True,
                precisa_trocar_senha=False,disponibilidade=[]):
    usuario = _normalizar_usuario(usuario)
    _validar_senha(senha)
    caminho = _caminho_conta(usuario)
    if caminho.exists():
        raise UsuarioJaExiste("já existe uma conta com esse usuário")
    _gravar_json(caminho, {
        "usuario": usuario,
        "senhaHash": gerar_hash(senha),
        "criadoEm": agora().strftime(FORMATO_DATA),
        "mestre": mestre,                       # quem convidou (None se criada pelo terminal)
        "mestres": [mestre] if mestre else [],  # quem pode resetar a senha
        "podeConvidar": pode_convidar,
        "precisaTrocarSenha": precisa_trocar_senha,
        "disponibilidade": disponibilidade,
        "disponibilidadeAtualizadaEm": None,    # último "Salvar" da própria pessoa
        "lembreteDisponibilidadeEm": None,      # último lembrete enviado
    })
    return usuario

def adicionar_mestre(usuario, mestre):
    """Acrescenta `mestre` à lista de quem pode resetar a senha de `usuario`.
    Não faz nada se ele já estiver na lista."""
    conta = ler_conta(usuario)
    if conta is None:
        raise UsuarioNaoEncontrado("Usuário não encontrado")
    mestre = _normalizar_usuario(mestre)
    if mestre not in conta["mestres"]:
        conta["mestres"].append(mestre)
        _gravar_json(_caminho_conta(conta['usuario']), conta)


def ler_conta(usuario):
    """Devolve a conta (dicionário) ou None se não existir.
    Campos que contas antigas não têm recebem um valor padrão."""
    try:
        usuario = _normalizar_usuario(usuario)
        conta = _ler_json(_caminho_conta(usuario))
    except (ErroConta, FileNotFoundError):
        return None
    conta.setdefault("mestre", None)
    conta.setdefault("mestres", [])
    conta.setdefault("podeConvidar", False)
    conta.setdefault("precisaTrocarSenha", False)
    conta.setdefault("disponibilidade", [])
    conta.setdefault("disponibilidadeAtualizadaEm", None)
    conta.setdefault("lembreteDisponibilidadeEm", None)
    return conta

def padawans(usuario):
    """Quem foi convidado por `usuario` (contas cujo mestre é ele), em ordem."""
    return sorted(
        conta["usuario"]
        for conta in (ler_conta(nome) for nome in _nomes_com_conta())
        if conta is not None and conta["mestre"] == usuario
    )


def arvore_de_convites():
    """Monta a árvore de quem convidou quem, a partir de todas as contas.

    Devolve uma lista de raízes; cada nó é
    {"usuario", "criadoEm", "filhos": [...], "total": descendentes}.
    Raízes são contas sem mestre (criadas pelo terminal) ou cujo mestre sumiu."""
    nos = {}
    for nome in _nomes_com_conta():
        conta = ler_conta(nome)
        if conta is not None:
            nos[conta["usuario"]] = {
                "usuario": conta["usuario"], "criadoEm": conta.get("criadoEm", ""),
                "mestre": conta["mestre"], "filhos": [], "total": 0,
            }

    raizes = []
    for no in nos.values():
        pai = nos.get(no["mestre"])
        (pai["filhos"] if pai and pai is not no else raizes).append(no)

    # Percorre sem recursão (pilha explícita): a árvore pode ser funda.
    visitados, ordem = set(), []

    def percorrer(raiz):
        pilha = [raiz]
        while pilha:
            no = pilha.pop()
            visitados.add(no["usuario"])
            ordem.append(no)
            pilha.extend(no["filhos"])

    for raiz in raizes:
        percorrer(raiz)
    # Só acontece se alguém editar os arquivos à mão e criar um ciclo
    # (a convida b, b convida a): corta o ciclo e a conta vira raiz.
    for no in nos.values():
        if no["usuario"] not in visitados:
            nos[no["mestre"]]["filhos"].remove(no)
            raizes.append(no)
            percorrer(no)

    for no in reversed(ordem):
        no["total"] = sum(1 + f["total"] for f in no["filhos"])
    return raizes


def autenticar(usuario, senha):
    """Devolve o usuário se a senha estiver certa; senão levanta
    UsuarioNaoEncontrado ou SenhaIncorreta."""
    conta = ler_conta(usuario)
    if conta is None:
        raise UsuarioNaoEncontrado("Usuário não encontrado")
    if not conferir_hash(senha if isinstance(senha, str) else "", conta["senhaHash"]):
        raise SenhaIncorreta("Senha incorreta")
    return conta["usuario"]

def convidar(mestre, novo_usuario):
    """O `mestre` convida `novo_usuario`.
    Devolve (usuário, senha provisória). A senha só existe neste momento."""
    conta_mestre = ler_conta(mestre)
    if conta_mestre is None:
        raise UsuarioNaoEncontrado("Usuário não encontrado")
    if not conta_mestre["podeConvidar"]:
        raise SemPermissao("Você não tem permissão para convidar")

    senha = gerar_senha_provisoria()
    usuario = criar_conta(
        novo_usuario, senha,
        mestre=conta_mestre["usuario"], precisa_trocar_senha=True,
    )
    return usuario, senha


def trocar_senha(usuario, senha_atual, senha_nova):
    usuario = autenticar(usuario, senha_atual)   # confere a senha atual
    _validar_senha(senha_nova)
    conta = ler_conta(usuario)
    if conferir_hash(senha_nova, conta["senhaHash"]):
        raise ErroConta("a nova senha deve ser diferente da atual")
    conta["senhaHash"] = gerar_hash(senha_nova)
    conta["precisaTrocarSenha"] = False
    _gravar_json(_caminho_conta(usuario), conta)

# ---------- Disponibilidade ----------

def normalizar_disponibilidade(intervalos):
    """Valida e agrupa os intervalos: ordena, junta os que se encostam ou se
    sobrepõem e quebra na virada do dia."""
    if not isinstance(intervalos, list) or len(intervalos) > 7 * DIA // PASSO:
        raise ErroConta("disponibilidade inválida")
    for par in intervalos:
        if not (isinstance(par, list) and len(par) == 2
                and all(type(v) is int and v % PASSO == 0 for v in par)
                and SEMANA_INICIO <= par[0] < par[1] <= SEMANA_FIM):
            raise ErroConta("disponibilidade inválida")

    juntos = []
    for inicio, fim in sorted(intervalos):
        if juntos and inicio <= juntos[-1][1]:
            juntos[-1][1] = max(juntos[-1][1], fim)
        else:
            juntos.append([inicio, fim])

    por_dia = []
    for inicio, fim in juntos:
        while inicio < fim:
            virada = (inicio // DIA + 1) * DIA
            por_dia.append([inicio, min(fim, virada)])
            inicio = virada
    if len(por_dia) > MAX_INTERVALOS:
        raise ErroConta(f"excedeu a quantidade máxima de intervalos, que é {MAX_INTERVALOS}")
    return por_dia


def salvar_disponibilidade(usuario, intervalos):
    conta = ler_conta(usuario)
    if conta is None:
        raise UsuarioNaoEncontrado("Usuário não encontrado")
    conta["disponibilidade"] = normalizar_disponibilidade(intervalos)
    # Atualiza mesmo sem mudança: salvar confirma que os horários continuam valendo.
    conta["disponibilidadeAtualizadaEm"] = agora().strftime(FORMATO_DATA)
    _gravar_json(_caminho_conta(conta['usuario']), conta)

def registrar_data(usuario, campo):
    """Grava a hora atual em um campo de data da conta, sem mexer nos outros."""
    conta = ler_conta(usuario)
    if conta is None:
        raise UsuarioNaoEncontrado("Usuário não encontrado")
    conta[campo] = agora().strftime(FORMATO_DATA)
    _gravar_json(_caminho_conta(conta["usuario"]), conta)

# ---------- Sessões ----------

def _hash_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def criar_sessao(usuario):
    token = secrets.token_urlsafe(32)
    expira = agora() + SESSAO_DURACAO
    _gravar_json(PASTA_SESSOES / f"{_hash_token(token)}.json", {
        "usuario": usuario,
        "expiraEm": expira.strftime(FORMATO_DATA),
    })
    return token


def gravar_cookie_sessao(response, usuario):
    """Cria a sessão de `usuario` e grava o cookie dela na resposta HTTP."""
    response.set_cookie(
        key=COOKIE_SESSAO,
        value=criar_sessao(usuario),
        max_age=int(SESSAO_DURACAO.total_seconds()),
        httponly=True,    # o JavaScript da página não consegue ler este cookie
        samesite="lax",   # não é enviado em pedidos disparados por outros sites
    )


def apagar_cookie_sessao(request, response):
    """Encerra a sessão do cookie do pedido e apaga o cookie na resposta."""
    encerrar_sessao(request.cookies.get(COOKIE_SESSAO))
    response.delete_cookie(COOKIE_SESSAO)


def usuario_da_sessao(token):
    """Devolve o usuário dono da sessão, ou None se não existir/expirou."""
    if not isinstance(token, str) or not token:
        return None
    caminho = PASTA_SESSOES / f"{_hash_token(token)}.json"
    try:
        sessao = _ler_json(caminho)
        usuario = sessao["usuario"]
        expira = datetime.strptime(sessao["expiraEm"], FORMATO_DATA)
        expira = expira.replace(tzinfo=timezone.utc)
    except (FileNotFoundError, ValueError, KeyError):
        return None

    conta_existe = _caminho_conta(usuario).exists()
    if expira < agora() or not conta_existe:
        _apagar(caminho)
        return None
    return usuario


def encerrar_sessao(token):
    if isinstance(token, str) and token:
        _apagar(PASTA_SESSOES / f"{_hash_token(token)}.json")
