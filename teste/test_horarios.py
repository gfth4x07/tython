"""Busca de horários em comum: tython/disponibilidade.py e a página do conhecimento.

Os testes marcados com xfail descrevem problemas conhecidos. Ao corrigir um deles,
o pytest passa a acusar XPASS (falha): é só apagar a marca.
"""
import random

import pytest

from tython import contas
from tython.disponibilidade import (
    DispsVazia, UserDispVazia, format_interval, format_poli_disp,
    in_count_disp_and_poli_disp, union_count_2_disp, union_count_disps,
)
from tython.repositorio import salvar_registro

SENHA = "senha-de-teste-1"
URL = "/ui/conhecimentos/openscad"
SEG = 345600          # segunda, 5/jan/1970, 00:00 UTC
HORA = 3600
MANHA = [[SEG + 9 * HORA, SEG + 11 * HORA]]      # seg, 09:00-11:00
TARDE = [[SEG + 14 * HORA, SEG + 16 * HORA]]     # seg, 14:00-16:00
VAZIO = "Não foi possível encontrar horário"


# ---------- Contagem (funções puras) ----------

A = [[1, 2], [3, 7]]
B = [[0, 1], [1, 2], [3, 4], [6, 9]]
C = [[1, 4], [5, 8], [11, 13]]
AB = [[1, [0, 1]], [2, [1, 2]], [2, [3, 4]], [1, [4, 6]], [2, [6, 7]], [1, [7, 9]]]
ABC = [[1, [0, 1]], [3, [1, 2]], [1, [2, 3]], [3, [3, 4]], [1, [4, 5]],
       [2, [5, 6]], [3, [6, 7]], [2, [7, 8]], [1, [8, 9]], [1, [11, 13]]]


@pytest.mark.parametrize("a, b, esperado", [
    pytest.param([], [], [], id="duas-vazias"),
    pytest.param(A, [], [[1, [1, 2]], [1, [3, 7]]], id="segunda-vazia"),
    pytest.param([], A, [[1, [1, 2]], [1, [3, 7]]], id="primeira-vazia"),
    pytest.param(A, B, AB, id="sobrepostas"),
])
def test_conta_duas(a, b, esperado):
    """DADO duas disponibilidades
    QUANDO são contadas
    ENTÃO cada trecho diz quantas pessoas estão livres nele"""
    assert union_count_2_disp(a, b) == esperado


def test_conta_tres():
    """DADO três disponibilidades
    QUANDO são contadas
    ENTÃO a partição traz a contagem certa em cada trecho"""
    assert union_count_disps(A, B, C) == ABC


def test_conta_todas_vazias():
    """DADO só disponibilidades vazias
    QUANDO são contadas
    ENTÃO levanta DispsVazia"""
    with pytest.raises(DispsVazia):
        union_count_disps([], [], [])


def _sortear(sorteio):
    """Disponibilidade aleatória: ordenada, sem intervalos sobrepostos."""
    pontos = sorted(sorteio.sample(range(40), 2 * sorteio.randint(0, 6)))
    return [pontos[i:i + 2] for i in range(0, len(pontos), 2)]


def _por_unidade(poli):
    return {t: n for n, (i, f) in poli for t in range(i, f)}


def _contar(disps):
    """A resposta certa, do jeito lento e óbvio: unidade de tempo por unidade."""
    contagem = {}
    for disp in disps:
        for i, f in disp:
            for t in range(i, f):
                contagem[t] = contagem.get(t, 0) + 1
    return contagem


@pytest.mark.parametrize("semente", range(300))
def test_confere_com_contagem_lenta(semente):
    """DADO disponibilidades sorteadas
    QUANDO são contadas e depois cortadas pela de uma pessoa
    ENTÃO o resultado é igual ao de contar unidade por unidade"""
    sorteio = random.Random(semente)
    disps = [_sortear(sorteio) for _ in range(sorteio.randint(3, 6))]
    minha = _sortear(sorteio) or [[0, 40]]
    certo = _contar(disps)
    if not certo:
        return

    poli = union_count_disps(*disps)
    cortada = in_count_disp_and_poli_disp(minha, poli)

    assert _por_unidade(poli) == certo
    minhas = _contar([minha])
    assert _por_unidade(cortada) == {t: n for t, n in certo.items() if t in minhas}


@pytest.mark.parametrize("disp, poli, erro", [
    pytest.param([], [[1, [1, 2]]], UserDispVazia, id="sem-a-minha"),
    pytest.param([[1, 2]], [], DispsVazia, id="sem-a-dos-outros"),
])
def test_corte_com_entrada_vazia(disp, poli, erro):
    """DADO uma das entradas vazia
    QUANDO se corta pela disponibilidade da pessoa
    ENTÃO levanta o erro correspondente"""
    with pytest.raises(erro):
        in_count_disp_and_poli_disp(disp, poli)


@pytest.mark.parametrize("inicio, fim, texto", [
    pytest.param(561780, 583440, "Qua: 12:03 até 18:04", id="mesmo-dia"),
    pytest.param(561780, 630240, "Qua: 12:03 até Qui: 07:04", id="outro-dia"),
    pytest.param(259200, 261000, "Dom: 00:00 até 00:30", id="domingo"),
])
def test_formata_intervalo(inicio, fim, texto):
    """DADO um intervalo em epoch
    QUANDO é formatado
    ENTÃO mostra o dia da semana e os horários"""
    assert format_interval(inicio, fim) == texto


def test_formata_lista():
    """DADO uma contagem com um trecho, e outra vazia
    QUANDO são formatadas
    ENTÃO sai uma linha por trecho, ou o aviso de que não há horário"""
    linha = format_poli_disp([[3, [561780, 583440]]])
    assert linha.startswith("3 ") and "Qua: 12:03 até 18:04" in linha
    assert format_poli_disp([]) == VAZIO


# ---------- A busca na página do conhecimento ----------

@pytest.fixture
def turma(logar, conhecimento_openscad):
    """turma(ana=MANHA, bruno=[]) cria as pessoas, marca o interesse de cada uma
    e devolve um cliente logado como a primeira."""
    def _turma(**pessoas):
        for nome, disp in pessoas.items():
            contas.criar_conta(nome, SENHA)
            contas.salvar_disponibilidade(nome, disp)
            salvar_registro("aprender", "openscad", {
                "conhecimento": "openscad", "criadoEm": "2026-01-01T00:00:00Z",
            }, usuario=nome)
        return logar(next(iter(pessoas)), SENHA)
    return _turma


def test_busca_mostra_horarios(turma):
    """DADO três pessoas com horários
    QUANDO uma delas busca
    ENTÃO vê primeiro o horário com mais gente"""
    cliente = turma(ana=MANHA, bruno=MANHA, carla=MANHA + TARDE)

    html = cliente.get(URL, params={"buscar": 1}).text

    assert html.index("Seg: 09:00 até 11:00") < html.index("Seg: 14:00 até 16:00")
    assert '<details id="horarios" open>' in html


def test_busca_dentro_da_minha_disponibilidade(turma):
    """DADO que ana só está livre de manhã
    QUANDO busca dentro da própria disponibilidade
    ENTÃO a tarde não aparece"""
    cliente = turma(ana=MANHA, bruno=TARDE, carla=MANHA + TARDE)

    html = cliente.get(URL, params={"buscar": 1, "user_disp": 1}).text

    assert "Seg: 09:00 até 11:00" in html
    assert "Seg: 14:00" not in html


def test_busca_mostra_no_maximo_cinco(turma):
    """DADO sete horários diferentes
    QUANDO se busca
    ENTÃO só cinco são listados"""
    sete = [[SEG + h * HORA, SEG + h * HORA + 1800] for h in range(7)]
    cliente = turma(ana=sete, bruno=sete, carla=sete)

    html = cliente.get(URL, params={"buscar": 1}).text

    assert html.count("até") == 5


def test_busca_com_menos_de_tres_pessoas(turma):
    """DADO só duas pessoas interessadas
    QUANDO se busca
    ENTÃO nenhum horário é revelado"""
    cliente = turma(ana=MANHA, bruno=MANHA)

    resposta = cliente.get(URL, params={"buscar": 1})

    assert resposta.status_code == 200
    assert "09:00" not in resposta.text


def test_busca_sem_login_e_ignorada(turma, cliente):
    """DADO três pessoas com horários
    QUANDO alguém sem login força a busca pelo endereço
    ENTÃO nada é mostrado"""
    turma(ana=MANHA, bruno=MANHA, carla=MANHA)

    html = cliente.get(URL, params={"buscar": 1}).text

    assert "09:00" not in html and 'id="horarios"' not in html


def test_busca_quando_ninguem_tem_disponibilidade(turma):
    """DADO três pessoas sem disponibilidade
    QUANDO se busca
    ENTÃO a página avisa, sem erro"""
    cliente = turma(ana=[], bruno=[], carla=[])

    resposta = cliente.get(URL, params={"buscar": 1})

    assert resposta.status_code == 200
    assert "Ninguém cadastrou disponibilidade" in resposta.text


def test_busca_dentro_da_minha_sem_ter_disponibilidade(turma):
    """DADO que ana não cadastrou horários
    QUANDO busca dentro da própria disponibilidade
    ENTÃO a página explica e traz o link para cadastrar"""
    cliente = turma(ana=[], bruno=MANHA, carla=MANHA)

    resposta = cliente.get(URL, params={"buscar": 1, "user_disp": 1})

    assert resposta.status_code == 200
    assert "A sua disponibilidade não está cadastrada" in resposta.text
    assert '<a href="/ui/eu">aqui</a>' in resposta.text


def test_horarios_nao_vem_do_endereco(turma):
    cliente = turma(ana=MANHA)
    html = cliente.get(URL, params={"horarios": "texto-inventado"}).text
    assert "texto-inventado" not in html


def test_endereco_nao_injeta_script(turma):
    cliente = turma(ana=MANHA)
    ataque = "<script>alert(1)</script>"
    html = cliente.get(URL, params={"horarios": ataque}).text
    assert ataque not in html

# ---------- Problemas conhecidos ----------


@pytest.mark.xfail(strict=True, reason="o mínimo de 3 conta interessados, não quem tem horários")
def test_busca_nao_revela_horario_de_uma_pessoa_so(turma):
    cliente = turma(ana=[], bruno=MANHA, carla=[])
    html = cliente.get(URL, params={"buscar": 1}).text
    assert "09:00" not in html


