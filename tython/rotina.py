"""Tarefas periódicas do Tython. Aqui ficam só as chamadas: a regra de cada
tarefa mora no módulo do assunto dela.

Rodar à mão, na raiz do projeto: .venv/bin/python -m tython.rotina"""
import logging

from tython.disponibilidade import verificar_disponibilidade
from tython.repositorio import listar_usuarios

log = logging.getLogger(__name__)


def executar_rotinas():
    for usuario in listar_usuarios():
        try:
            verificar_disponibilidade(usuario)
        except Exception:
            # Um problema em uma conta não pode parar a verificação das outras.
            log.exception("falha na rotina do usuário %s", usuario)


if __name__ == "__main__":
    executar_rotinas()
