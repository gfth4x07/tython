# Rode sempre a partir da raiz do projeto (onde está este arquivo).
# Usa as ferramentas do .venv/ direto, sem precisar ativar o ambiente.

VENV := .venv/bin

.PHONY: setup run dev test carga demo conta limpar

setup:  ## Cria o .venv/, instala o uv e as dependências do projeto
	python3.13 -m venv .venv
	$(VENV)/pip install uv==0.13.13
	$(VENV)/uv sync

run:  ## Inicia o servidor
	$(VENV)/uvicorn tython.main:app --host 0.0.0.0 --port 8000

dev:  ## Inicia o servidor recarregando a cada alteração no código
	$(VENV)/uvicorn tython.main:app --reload --host 0.0.0.0 --port 8000

test:  ## Roda os testes
	$(VENV)/pytest

# Teste de carga: abre o dashboard do Locust em http://localhost:8089, apontado
# para um servidor que JÁ está rodando com os dados demo (make demo + make run).
# usuarios/tempo vêm preenchidos no formulário do dashboard. Grava interesses,
# conhecimentos e contas (convites) nos dados do servidor: não use com dados de verdade.
usuarios ?= 50
tempo ?= 1m
host ?= http://localhost:8000
carga:  ## Dashboard de carga do Locust em :8089 (ex.: make carga usuarios=100 tempo=2m host=http://192.168.0.10:8000)
	$(VENV)/locust -f teste/carga/locustfile.py --host $(host) \
		-u $(usuarios) -r 10 -t $(tempo)

conta:  ## Cria uma conta (pede usuário e senha no terminal)
	@$(VENV)/python -m tython.contas

# Os dados demo (~150 contas numa árvore de convites, mais alguns conhecimentos) ficam em
# dados-demo.tar.gz, com as pastas publico/ e privado/ na raiz do arquivo.
demo:  ## Carrega os dados demo em dados/ (só se dados/ estiver vazia)
	@if find dados -mindepth 1 ! -name .gitkeep | grep -q .; then \
		echo "dados/ não está vazia. Esvazie a pasta antes de carregar os dados demo."; \
		exit 1; \
	fi
	tar -xzf dados-demo.tar.gz -C dados
	@echo "Dados demo carregados em dados/."

limpar:  ## Apaga TUDO em dados/ (público e privado), pedindo confirmação
	@echo "Isto vai APAGAR $$(find dados -type f ! -name .gitkeep | wc -l) arquivo(s) em dados/ (contas incluídas)."
	@printf 'Para confirmar, digite exatamente "APAGAR": '; read resposta; \
	if [ "$$resposta" != "APAGAR" ]; then echo "Cancelado. Nada foi apagado."; exit 1; fi
	find dados -mindepth 1 ! -name .gitkeep -delete
	@echo "Pronto."
