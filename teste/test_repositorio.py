from datetime import datetime, timezone

import pytest

from tython.repositorio import (
    ErroValidacao, RegistroNaoEncontrado,
    apagar_registro, ler_registro, listar_registros, salvar_registro,
)

DATA_PADRAO = "2026-01-01T00:00:00Z"


def agora():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def test_salvar_conhecimento(pasta_dados):
    """DADO uma pasta de dados vazia
    QUANDO um conhecimento válido é salvo
    ENTÃO ele aparece na listagem de conhecimentos"""
    # execução
    salvar_registro("conhecimentos", "openscad", {
        "nome": "OpenSCAD",
        "descricao": "Modelagem 3D usando código",
        "tags": ["3d", "impressao"],
        "criadoEm": DATA_PADRAO,
    })

    # verificação
    assert "openscad" in listar_registros("conhecimentos")


def test_aprender_mantem_criadoEm(pasta_dados):
    """DADO um interesse em aprender com a data padrão
    QUANDO ele é salvo e lido de volta
    ENTÃO criadoEm continua igual à data padrão"""
    # execução
    salvar_registro("aprender", "openscad", {
        "conhecimento": "openscad", "criadoEm": DATA_PADRAO,
    }, usuario="ana")
    registro = ler_registro("aprender", "openscad", usuario="ana")

    # verificação
    assert registro["criadoEm"] == DATA_PADRAO


def test_ensinar_com_data_atual(pasta_dados):
    """DADO um interesse em ensinar com a data atual
    QUANDO ele é salvo e lido de volta
    ENTÃO criadoEm continua igual à data atual"""
    # preparação
    data_atual = agora()
    assert data_atual != DATA_PADRAO

    # execução
    salvar_registro("ensinar", "openscad", {
        "conhecimento": "openscad", "criadoEm": data_atual,
    }, usuario="ana")
    registro = ler_registro("ensinar", "openscad", usuario="ana")

    # verificação
    assert registro["criadoEm"] == data_atual


def test_mesma_chave_em_aprender_e_ensinar(pasta_dados):
    """DADO uma pessoa que quer aprender e ensinar o mesmo conhecimento
    QUANDO os dois interesses são salvos
    ENTÃO a chave aparece nas duas coleções"""
    # preparação
    interesse = {"conhecimento": "openscad", "criadoEm": DATA_PADRAO}

    # execução
    salvar_registro("aprender", "openscad", interesse, usuario="ana")
    salvar_registro("ensinar", "openscad", interesse, usuario="ana")

    # verificação
    assert "openscad" in listar_registros("aprender", usuario="ana")
    assert "openscad" in listar_registros("ensinar", usuario="ana")


@pytest.mark.parametrize("colecao, chave, registro, usuario", [
    pytest.param("conhecimentos", "teste", {"nome": "Sem data"}, None,
                 id="falta-criadoEm"),
    pytest.param("conhecimentos", "../../etc/passwd", {"nome": "x", "criadoEm": DATA_PADRAO}, None,
                 id="chave-maliciosa"),
    pytest.param("interesses", "openscad", {"conhecimento": "openscad", "criadoEm": DATA_PADRAO}, "ana",
                 id="colecao-inexistente"),
])
def test_salvar_recusa(pasta_dados, colecao, chave, registro, usuario):
    """DADO um registro inválido, uma chave maliciosa ou uma coleção que não existe
    QUANDO salvar_registro é chamada
    ENTÃO ela levanta ErroValidacao"""
    # execução e verificação
    with pytest.raises(ErroValidacao):
        salvar_registro(colecao, chave, registro, usuario=usuario)


def test_ler_registro_inexistente(pasta_dados):
    """DADO uma pasta de dados vazia
    QUANDO se tenta ler um conhecimento que não existe
    ENTÃO ler_registro levanta RegistroNaoEncontrado"""
    # execução e verificação
    with pytest.raises(RegistroNaoEncontrado):
        ler_registro("conhecimentos", "nao-existe")


def test_apagar_registro(pasta_dados):
    """DADO uma pessoa que quer aprender e ensinar OpenSCAD
    QUANDO o interesse em aprender é apagado
    ENTÃO ele some da listagem, e o de ensinar continua"""
    # preparação
    interesse = {"conhecimento": "openscad", "criadoEm": DATA_PADRAO}
    salvar_registro("aprender", "openscad", interesse, usuario="ana")
    salvar_registro("ensinar", "openscad", interesse, usuario="ana")

    # execução
    apagar_registro("aprender", "openscad", usuario="ana")

    # verificação
    assert "openscad" not in listar_registros("aprender", usuario="ana")
    assert "openscad" in listar_registros("ensinar", usuario="ana")


def test_apagar_registro_recusa_inexistente(pasta_dados):
    """DADO uma pasta de dados vazia
    QUANDO se tenta apagar um registro que não existe
    ENTÃO apagar_registro levanta RegistroNaoEncontrado"""
    # execução e verificação
    with pytest.raises(RegistroNaoEncontrado):
        apagar_registro("conhecimentos", "nao-existe")


def test_apagar_registro_recusa_chave_maliciosa(pasta_dados):
    """DADO uma chave que tenta sair da pasta de dados
    QUANDO apagar_registro é chamada
    ENTÃO ela levanta ErroValidacao"""
    # execução e verificação
    with pytest.raises(ErroValidacao):
        apagar_registro("conhecimentos", "../../etc/passwd")
