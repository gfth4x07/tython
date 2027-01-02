"""Tarefas periódicas do Tython. Aqui ficam só as chamadas: a regra de cada
tarefa mora no módulo do assunto dela.

Rodar à mão, na raiz do projeto: .venv/bin/python -m tython.rotina"""
import asyncio
import logging

from tython.disponibilidade import verificar_disponibilidade
from tython.repositorio import listar_usuarios

log = logging.getLogger(__name__)

INTERVALO_SEGUNDOS = 24 * 60 * 60


def executar_rotinas():
    for usuario in listar_usuarios():
        try:
            verificar_disponibilidade(usuario)
        except Exception:
            # Um problema em uma conta não pode parar a verificação das outras.
            log.exception("falha na rotina do usuário %s", usuario)


async def executar_periodicamente():
    """Roda as rotinas agora e depois a cada INTERVALO_SEGUNDOS, até ser cancelada."""
    while True:
        try:
            # Em outra thread, para o servidor continuar atendendo enquanto isso.
            await asyncio.to_thread(executar_rotinas)
        except Exception:
            log.exception("falha ao executar as rotinas")
        await asyncio.sleep(INTERVALO_SEGUNDOS)


if __name__ == "__main__":
    executar_rotinas()
