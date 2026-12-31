"""Teste de carga (performance) com Locust.

Simula pessoas navegando e marcando interesses ao mesmo tempo. Espera um
servidor JÁ rodando com os dados demo carregados (make demo + make run):

    make carga                      # dashboard em http://localhost:8089
    make carga usuarios=100 tempo=2m host=http://192.168.0.10:8000

Atenção: as tarefas de escrita gravam interesses, criam/editam conhecimentos
e criam contas (convites) nos dados do servidor. Não rode contra dados/ de
verdade. Só são editados os conhecimentos criados pelo próprio teste.
"""
import random
import tarfile
import uuid
from pathlib import Path

from locust import HttpUser, between, task

ARQUIVO_DEMO = Path(__file__).resolve().parents[2] / "dados-demo.tar.gz"

# Senhas das contas demo (ver README).
SENHAS_ESPECIAIS = {"ana": "demo-ana-123", "bruno": "demo-bruno-123", "carla": "demo-carla-123"}
SENHA_PADRAO = "demo-123456"


def contas_demo():
    with tarfile.open(ARQUIVO_DEMO) as tar:
        return sorted(
            Path(nome).stem for nome in tar.getnames()
            if nome.startswith("usuarios/") and nome.count("/") == 2
            and Path(nome).name == f"{Path(nome).parent.name}.json"
        )


CONTAS = contas_demo()


class Pessoa(HttpUser):
    # Pausa entre uma ação e outra, como uma pessoa de verdade.
    wait_time = between(1, 3)

    def on_start(self):
        self.usuario = random.choice(CONTAS)
        senha = SENHAS_ESPECIAIS.get(self.usuario, SENHA_PADRAO)
        self.client.post("/login", json={"usuario": self.usuario, "senha": senha})
        # GET /conhecimentos devolve {chave: registro}.
        self.chaves = list(self.client.get("/conhecimentos").json())
        self.pode_convidar = self.client.get("/eu").json()["podeConvidar"]
        # Conhecimentos criados por esta pessoa: os únicos que ela edita.
        self.criados = {}   # chave -> nome

    def _chave(self):
        return random.choice(self.chaves)

    # ---------- Leitura (o mais comum) ----------

    @task(5)
    def pagina_inicial(self):
        self.client.get("/ui/conhecimentos")

    @task(4)
    def pagina_conhecimento(self):
        self.client.get(f"/ui/conhecimentos/{self._chave()}", name="/ui/conhecimentos/[chave]")

    @task(3)
    def pagina_pessoa(self):
        self.client.get(f"/ui/usuarios/{random.choice(CONTAS)}", name="/ui/usuarios/[usuario]")

    @task(2)
    def arvore_de_convites(self):
        self.client.get("/ui/convites")

    @task(3)
    def pessoas_do_conhecimento(self):
        self.client.get(f"/conhecimentos/{self._chave()}/pessoas",
                        name="/conhecimentos/[chave]/pessoas")

    @task(2)
    def listar_conhecimentos(self):
        self.client.get("/conhecimentos")

    @task(1)
    def eu(self):
        self.client.get("/eu")

    @task(1)
    def pagina_eu(self):
        self.client.get("/ui/eu")

    @task(2)
    def obter_conhecimento(self):
        self.client.get(f"/conhecimentos/{self._chave()}", name="/conhecimentos/[chave]")

    @task(1)
    def interesses_da_pessoa(self):
        colecao = random.choice(["aprender", "ensinar"])
        self.client.get(f"/usuarios/{random.choice(CONTAS)}/{colecao}",
                        name=f"/usuarios/[usuario]/{colecao}")

    # ---------- Escrita ----------

    @task(1)
    def quero_aprender(self):
        self._registrar_interesse("aprender")

    @task(1)
    def posso_ensinar(self):
        self._registrar_interesse("ensinar")

    def _registrar_interesse(self, colecao):
        with self.client.post(f"/eu/{colecao}", json={"conhecimento": self._chave()},
                              catch_response=True) as resposta:
            # 409 = interesse já registrado: esperado quando a mesma pessoa repete.
            if resposta.status_code in (201, 409):
                resposta.success()

    # ---------- Criar / editar conhecimentos ----------

    def _nome_unico(self):
        return f"Carga {uuid.uuid4().hex[:12]}"

    def _guardar_criado(self, chave, nome):
        self.criados[chave] = nome
        self.chaves.append(chave)

    @task(1)
    def criar_conhecimento_api(self):
        nome = self._nome_unico()
        resposta = self.client.post("/conhecimentos", json={
            "nome": nome, "descricao": "Criado pelo teste de carga",
            "tags": ["carga"],
        })
        if resposta.status_code == 201:
            self._guardar_criado(resposta.json()["chave"], nome)

    @task(1)
    def criar_conhecimento_ui(self):
        nome = self._nome_unico()
        self.client.get("/ui/novo-conhecimento")
        resposta = self.client.post("/ui/novo-conhecimento", data={
            "nome": nome, "descricao": "Criado pelo teste de carga",
            "tags": "carga, ui",
        }, allow_redirects=False)
        if resposta.status_code == 303:
            # Location: /ui/conhecimentos/<chave>
            self._guardar_criado(resposta.headers["Location"].rsplit("/", 1)[-1], nome)

    @task(1)
    def editar_conhecimento_ui(self):
        if not self.criados:
            return
        chave, nome = random.choice(list(self.criados.items()))
        self.client.get(f"/ui/conhecimentos/{chave}/editar",
                        name="/ui/conhecimentos/[chave]/editar")
        self.client.post(f"/ui/conhecimentos/{chave}/editar", data={
            "nome": nome, "descricao": f"Editado em {uuid.uuid4().hex[:8]}",
            "tags": "carga, editado",
        }, allow_redirects=False, name="/ui/conhecimentos/[chave]/editar")

    # ---------- Convidar pessoas (cria contas: peso baixo) ----------

    @task(1)
    def convidar_api(self):
        if self.pode_convidar:
            self.client.post("/convites", json={"usuario": f"carga-{uuid.uuid4().hex[:12]}"})

    @task(1)
    def convidar_ui(self):
        if self.pode_convidar:
            self.client.get("/ui/convidar")
            self.client.post("/ui/convidar", data={"novo_usuario": f"carga-{uuid.uuid4().hex[:12]}"})
