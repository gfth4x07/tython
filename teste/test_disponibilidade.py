import json

import pytest

from tython import contas
from tython.contas import ErroConta

SENHA = "senha-da-ana-1"
URL = "/ui/eu/editar-disponibilidade"


@pytest.fixture
def ana(logar):
    contas.criar_conta("ana", SENHA)
    return logar("ana", SENHA)


def test_agrupa_intervalos_seguidos():
    """DADO dois intervalos que se encostam
    QUANDO são normalizados
    ENTÃO viram um só"""
    entrada = [[261000, 262800], [259200, 261000]]
    assert contas.normalizar_disponibilidade(entrada) == [[259200, 262800]]


def test_quebra_na_virada_do_dia():
    """DADO um intervalo que atravessa a meia-noite de domingo
    QUANDO é normalizado
    ENTÃO vira dois blocos"""
    assert contas.normalizar_disponibilidade([[343800, 347400]]) == [
        [343800, 345600], [345600, 347400]]


@pytest.mark.parametrize("valor", [
    pytest.param("texto", id="nao-e-lista"),
    pytest.param([[261000, 259200]], id="invertido"),
    pytest.param([[0, 1800]], id="fora-da-semana"),
    pytest.param([[259201, 261000]], id="quebrado"),
    pytest.param([[259200]], id="par-incompleto"),
])
def test_recusa_invalida(valor):
    """DADO um valor inválido
    QUANDO é normalizado
    ENTÃO é recusado"""
    with pytest.raises(ErroConta):
        contas.normalizar_disponibilidade(valor)


def test_salvar_pela_pagina(ana):
    """DADO que ana está logada
    QUANDO salva a disponibilidade
    ENTÃO ela é gravada agrupada na conta e aparece em /ui/eu, mas não no perfil público"""
    # execução
    dados = json.dumps([[259200, 261000], [261000, 262800]])
    resposta = ana.post(URL, data={"disponibilidade": dados}, follow_redirects=False)

    # verificação
    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/ui/eu"
    assert contas.ler_conta("ana")["disponibilidade"] == [[259200, 262800]]
    assert "[[259200, 262800]]" in ana.get("/ui/eu").text
    assert "259200, 262800" not in ana.get("/ui/usuarios/ana").text
    assert "Editar disponibilidade" in ana.get("/ui/eu").text


def test_pagina_recusa_sem_alterar(ana):
    """DADO uma disponibilidade já salva
    QUANDO chega um envio inválido
    ENTÃO responde 400 e nada muda"""
    contas.salvar_disponibilidade("ana", [[259200, 261000]])
    assert ana.post(URL, data={"disponibilidade": "xx"}).status_code == 400
    assert contas.ler_conta("ana")["disponibilidade"] == [[259200, 261000]]


def test_exige_login(cliente):
    """DADO alguém sem login
    QUANDO abre a página de edição
    ENTÃO é mandado para o login"""
    resposta = cliente.get(URL, follow_redirects=False)
    assert resposta.headers["location"] == "/ui/login"


def _separados(n):
    """n intervalos de 30 min que não se encostam."""
    return [[259200 + i * 3600, 261000 + i * 3600] for i in range(n)]


def test_limite_de_intervalos(ana):
    """DADO o limite de 30 intervalos
    QUANDO chegam 30 e depois 31
    ENTÃO 30 são gravados e 31 são recusados com a explicação"""
    ok = ana.post(URL, data={"disponibilidade": json.dumps(_separados(30))},
                  follow_redirects=False)
    assert ok.status_code == 303

    demais = ana.post(URL, data={"disponibilidade": json.dumps(_separados(31))})
    assert demais.status_code == 400
    assert "excedeu a quantidade máxima de intervalos, que é 30" in demais.text
    assert len(contas.ler_conta("ana")["disponibilidade"]) == 30


def test_salvar_registra_a_data(ana):
    """DADO uma conta que nunca salvou a disponibilidade
    QUANDO ela salva, e depois tenta um envio inválido
    ENTÃO a data é gravada no primeiro e não muda no segundo"""
    assert contas.ler_conta("ana")["disponibilidadeAtualizadaEm"] is None

    ana.post(URL, data={"disponibilidade": "[]"})
    data = contas.ler_conta("ana")["disponibilidadeAtualizadaEm"]
    assert data is not None

    ana.post(URL, data={"disponibilidade": "xx"})
    assert contas.ler_conta("ana")["disponibilidadeAtualizadaEm"] == data
