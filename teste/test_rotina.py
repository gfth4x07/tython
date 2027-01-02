import time
from datetime import timedelta

from fastapi.testclient import TestClient

from tython import contas, notificacoes, rotina
from tython.main import app

HORARIOS = [[259200, 261000]]


def _conta(**campos):
    contas.criar_conta("ana", "senha-da-ana-1")
    conta = contas.ler_conta("ana")
    conta.update(campos)
    contas._gravar_json(contas._caminho_conta("ana"), conta)


def _ha(dias):
    return (contas.agora() - timedelta(days=dias)).strftime(contas.FORMATO_DATA)


def _avisos():
    return notificacoes.listar_notificacoes("ana")


def test_sem_horarios_avisa_uma_vez():
    _conta()
    rotina.executar_rotinas()
    rotina.executar_rotinas()
    assert [n["tipo"] for n in _avisos()] == ["lembrete_disponibilidade"]


def test_repete_depois_de_15_dias():
    _conta(lembreteDisponibilidadeEm=_ha(16))
    rotina.executar_rotinas()
    assert len(_avisos()) == 1


def test_horarios_antigos_avisam():
    _conta(disponibilidade=HORARIOS, disponibilidadeAtualizadaEm=_ha(183))
    rotina.executar_rotinas()
    assert "6 meses" in _avisos()[0]["conteudo"]


def test_horarios_recentes_nao_avisam():
    _conta(disponibilidade=HORARIOS, disponibilidadeAtualizadaEm=_ha(10))
    rotina.executar_rotinas()
    assert _avisos() == []


def test_conta_antiga_comeca_a_contar_agora():
    _conta(disponibilidade=HORARIOS)
    rotina.executar_rotinas()
    assert _avisos() == []
    assert contas.ler_conta("ana")["disponibilidadeAtualizadaEm"] is not None


def test_senha_provisoria_e_ignorada():
    _conta(precisaTrocarSenha=True)
    rotina.executar_rotinas()
    assert _avisos() == []


def test_servidor_executa_a_rotina_ao_iniciar():
    _conta()
    with TestClient(app):
        limite = time.monotonic() + 5
        while not _avisos() and time.monotonic() < limite:
            time.sleep(0.01)
    assert len(_avisos()) == 1
