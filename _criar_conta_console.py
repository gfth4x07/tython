"""Gera os dados de exemplo do Tython em /exemplos/dados.

Rode a partir da raiz do projeto:

    python exemplo/gerar_exemplos.py

Apaga e recria exemplo/dados/ a cada execução. Nunca toca em dados/ (os dados reais).
As contas daqui têm senhas PÚBLICAS: servem só para demonstração.
"""
import shutil
import sys
from pathlib import Path
from unittest.mock import patch

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))  # deixa o Python enxergar o pacote tython

from tython import contas, repositorio  # noqa: E402

#PASTA_EXEMPLO = Path(__file__).resolve().parent / "dados"
def main():
    user  = input("Digite o usuário: ")
    senha = input("Digite a senha  : ")
    contas.criar_conta(user, senha,mestre=None, pode_convidar=True,
                    disponibilidade=[])

if __name__ == "__main__":
    main()