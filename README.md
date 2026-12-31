
# Tython

Rede social local para pequenas comunidades (escolas, clubes, hackerspaces). Nela, as pessoas cadastram **conhecimentos** e marcam se querem **aprender** ou **ensinar** cada um deles, para que quem tem interesses em comum se encontre.

> Projeto em desenvolvimento inicial. Os dados ficam em arquivos JSON legíveis, organizados em pastas. (futuramente serão validados por *lexicons*, inspirados no sistema de repositórios do AT Protocol.)

## Sumário

1. [Iniciando o Tython a partir do `git clone`](#1-iniciando-o-tython-a-partir-do-git-clone)
2. [Estrutura do projeto](#2-estrutura-do-projeto)

---

## 1. Iniciando o Tython a partir do `git clone`

### Requisitos

- Linux (desenvolvido no Raspberry Pi OS; os comandos valem também para Ubuntu e outras distribuições baseadas em Debian)
- Python 3.13 (qualquer 3.13.x), que já vem no Debian 13 e no Raspberry Pi OS baseado nele
- `git`, `make` e `python3-venv`

Confira a versão do Python:

```bash
python3.13 --version
```

Instale o que faltar:

```bash
sudo apt update
sudo apt install git make python3.13 python3-venv
```

### Passo a passo

**1. Clone o repositório e entre na pasta:**

```bash
git clone https://github.com/gfth4x07/tython.git
cd tython
```

A partir daqui, todos os comandos são do `make` e devem ser rodados **na raiz do projeto** (a pasta onde está o `Makefile`). Eles usam o `.venv/` direto, sem precisar ativá-lo.

**2. Prepare o ambiente:**

```bash
make setup
```

Isso faz três coisas:
- cria o ambiente virtual em `.venv/`, uma "caixa" isolada de bibliotecas só para este projeto, para não bagunçar o Python do sistema;
- instala nele o [uv](https://docs.astral.sh/uv/), o gerenciador de dependências do projeto, na versão certa;
- roda `uv sync`, que instala as dependências (a lista fica no `pyproject.toml`, e as versões exatas no `uv.lock`).

Pode ser rodado de novo sem problema, por exemplo depois de um `git pull`.

**3. (Opcional) Rode os testes para conferir que tudo funciona:**

```bash
make test
```

Deve terminar com `passed` e nenhum `failed`. Os testes usam uma pasta temporária e não mexem nos dados do projeto.

**4.1 (Opcional) Carregue os dados demo** (~150 contas numa árvore de convites, mais alguns conhecimentos). Só funciona com `dados/` vazia:

```bash
make demo
```

Senhas das contas demo: `ana` → `demo-ana-123`, `bruno` → `demo-bruno-123`, `carla` → `demo-carla-123`; todas as outras (ex.: `prof-silvio`, `joao`) → `demo-123456`.

**4.2 Criar uma conta pela linha de comando**

Utilize o _criar_conta_console.py para criar uma conta e a partir dela convidar outras.
Por exemplo:
```bash
$ python _criar_conta_console.py
Digite o usuário: true-ashla
Digite a senha  : asokatano
```
Depois do passo 6 você poderá usar essa conta para convidar outras pessoas pela página http://localhost:8000/ui/eu

**5. Inicie o servidor:**

```bash
make run
```

Durante o desenvolvimento, use `make dev` para o servidor reiniciar sozinho a cada alteração de código.

**6. Acesse no navegador:**

- Na própria máquina: <http://localhost:8000>
- Documentação interativa gerada automaticamente (permite testar as rotas): <http://localhost:8000/docs>

**7. Para parar o servidor**, pressione `Ctrl+C` no terminal.

### Acessando de outro computador da rede

O `make run` e o `make dev` já iniciam o servidor com `--host 0.0.0.0`, que aceita conexões de outros computadores. Descubra o IP da máquina onde ele roda:

```bash
hostname -I
```

E acesse `http://IP-DA-MAQUINA:8000` no navegador de outro computador na mesma rede. Se não abrir e houver firewall ativo, libere a porta:

```bash
sudo ufw allow 8000/tcp
```

> O Tython ainda **não tem login**. Use apenas em rede confiável (como a sua rede local) e não exponha o servidor na internet.

### Atualizando

Dentro da pasta do projeto:

```bash
git pull
make setup
```

E reinicie o servidor. O `make setup` instala dependências novas, se houver.

### Comandos do Makefile

| Comando | O que faz |
|---|---|
| `make setup` | Cria o `.venv/`, instala o uv e as dependências. Pode ser rodado de novo sem problema. |
| `make run` | Inicia o servidor na porta 8000. |
| `make dev` | Igual ao `make run`, mas reinicia a cada alteração de código. |
| `make test` | Roda os testes automatizados. |
| `make carga` | Abre o dashboard do Locust (http://localhost:8089) para teste de carga contra um servidor já rodando com os dados demo (grava interesses, conhecimentos e contas nos dados dele). Ajuste com `usuarios=100 tempo=2m host=http://192.168.0.10:8000`. |
| `make demo` | Carrega os dados demo (`dados-demo.tar.gz`) em `dados/`. Recusa se `dados/` não estiver vazia. |
| `make conta` | Cria uma conta, pedindo usuário e senha no terminal. |
| `make limpar` | Apaga **tudo** em `dados/`, contas incluídas. Pede que se digite `APAGAR` para confirmar. |

### Problemas comuns

| Sintoma | Causa provável | Solução |
|---|---|---|
| `python3.13 -m venv` falha | Falta o módulo de ambientes virtuais | `sudo apt install python3-venv` |
| `make: *** No rule to make target` | Comando rodado fora da raiz do projeto | `cd` para a pasta do `Makefile` e rode de novo |
| `.venv/bin/uvicorn: No such file or directory` | Ambiente virtual não criado ou dependências não instaladas | `make setup` |
| A página não abre de outro computador | Firewall ou IP errado | Libere a porta e confira o IP com `hostname -I` |
| `Address already in use` | A porta 8000 já está ocupada | Pare o outro processo ou troque a porta no `Makefile` |

---

## 2. Estrutura do projeto

```
tython/
├── tython/                  # código de produção (pacote Python)
│   ├── main.py              # servidor web e rotas
│   ├── config.py            # caminhos das pastas de dados
│   ├── repositorio.py       # leitura/escrita de registros e validação
│   ├── contas.py            # contas, senhas, sessões e convites
│   ├── ui.py                # rotas para User Interface (UI)
│   ├── templates/           # templates para a UI (HTML)
│   │   ├── base.html
│   │   └── conhecimento.html
│   └── lexicons/            # validador dos dados
│       ├── conhecimento.json
│       └── interesse.json
├── teste/
│   ├── conftest.py
│   └── test_*.py            # arquivos de teste automatizados
├── dados/                   # dados do programa (ignorada pelo git)
│   ├── publico/             # conhecimentos e interesses
│   └── privado/             # contas e sessões
├── dados-demo.tar.gz        # dados demo, carregados com `make demo`
├── Makefile                 # comandos do projeto (make run, make test...)
├── pyproject.toml
└── uv.lock
```

Pastas criadas localmente e ignoradas pelo git: `.venv/` (ambiente virtual), `__pycache__/` (cache do Python) e o conteúdo de `dados/` (só o `dados/.gitkeep` é versionado, para a pasta existir).

### Arquivos de código

| Arquivo | Função |
|---|---|
| `tython/main.py` | Define o servidor web (FastAPI) e as rotas que o navegador acessa. Não guarda regras de validação: delega isso ao `tython/repositorio.py`. |
| `tython/repositorio.py` | Salva, lê e lista registros nas pastas de `dados/`, valida cada um contra o lexicon correspondente e protege contra nomes de arquivo perigosos. É onde a lista de coleções (`COLECOES`) é definida. |
| `tython/contas.py` | Contas, senhas (como *hash*), sessões e convites, gravados em `dados/privado/`. Rodado com `python -m tython.contas` (é o que o `make conta` faz), cria uma conta pelo terminal. |
| `teste/` | Testes automatizados, rodados com `make test`. Usam uma pasta temporária, então não apagam nem alteram dados. |

### `tython/lexicons/`

Cada arquivo descreve **como é** um tipo de registro: quais campos existem, quais são obrigatórios, tipos e limites. O formato é inspirado nos lexicons do AT Protocol:

```json
{
  "lexicon": 1,
  "id": "tython.interesse",
  "defs": {
    "main": {
      "type": "record",
      "record": {
        "type": "object",
        "required": ["conhecimento", "criadoEm"],
        "properties": {
          "conhecimento": { "type": "string", "maxLength": 64 },
          "criadoEm": { "type": "string", "format": "datetime" }
        }
      }
    }
  }
}
```

Tipos de campo que o validador entende hoje: `object`, `string` (com `maxLength`, `enum` e `format: datetime`), `array` (com `maxLength` e `items`), `integer` e `boolean`.

### `dados/`

É a pasta do Tython onde os dados de registro são armazenados  tudo o que as pessoas cadastram vira um arquivo JSON legível, num caminho previsível. Ela é separada em público (dados que devem ser publicados) e privado (dados sensíveis, como login, senha etc.). 
Atualmente todas as informações das contas estão em privado pode haver alteração futura.

O Tython utiliza de cookie para não precisar ficar logando toda vez. (E o único cookie por enquanto)
```
tython/
├── ...
└── dados/                           # dados do programa (ignorada pelo git)
    ├── privado/                     # contas e sessões
    │   ├── contas/              
    │   │   └── <usuario.json>       # infos das contas
    │   ├── usuarios/<usuario>/notificacao/<milissegundos>.json
    │   └── seções/                  # informação dos cookies de login
    │    ├── b146cae8fa1.json    
    │    └── ...    
    └── publico/                     # conhecimentos e interesses
        ├── conhecimentos/              
        │   └── <conhecimento.json>  # infos das contas
        └── usuarios/ 
            └── <usuario>/            
                ├── aprender/        # interesses para aprender
                └── ensinar/         # interesses para ensinar
                 
```


| Coleção | Onde fica | Lexicon | O que guarda |
|---|---|---|---|
| `conhecimentos` | `dados/publico/conhecimentos/<chave>.json` | `conhecimento` | Um conhecimento, compartilhado por toda a comunidade (ex.: OpenSCAD). |
| `aprender` | `dados/publico/usuarios/<usuario>/aprender/<chave>.json` | `interesse` | Uma pessoa quer aprender um conhecimento. |
| `ensinar` | `dados/publico/usuarios/<usuario>/ensinar/<chave>.json` | `interesse` | Uma pessoa pode ensinar um conhecimento. |

Como ler um caminho: em `dados/publico/usuarios/ana/ensinar/openscad.json`, a coleção é `ensinar`, o usuário é `ana` e a chave (que é também o nome do conhecimento) é `openscad`.

Exemplo de registro (`dados/publico/usuarios/ana/ensinar/openscad.json`):

```json
{
  "$type": "tython.interesse",
  "conhecimento": "openscad",
  "criadoEm": "2026-12-06T10:05:00Z"
}
```

O `$type` é preenchido automaticamente com o `id` do lexicon, para cada arquivo dizer a que tipo pertence mesmo fora do sistema.

**Regras gerais:**

- Nomes de pastas de usuário e chaves de registro aceitam apenas letras, números e hífen, com até 64 caracteres, começando por letra ou número. Isso impede que alguém escreva fora de `dados/` (ataque de *path traversal*).
- Uma pessoa pode ter o mesmo conhecimento em `aprender` e em `ensinar`: os dois registros são independentes, e cada pasta guarda exatamente o que a pessoa declarou.
- Datas seguem o formato `AAAA-MM-DDTHH:MM:SS`, em UTC.
- Cada arquivo é gravado primeiro num `.tmp` e depois renomeado, para que uma queda de energia nunca deixe um JSON cortado pela metade.
- O conteúdo de `dados/` não vai para o git. Para ter dados de exemplo, use `make demo`.

### `dados/privado/`

Guarda as contas (`contas/`, com a senha sempre como *hash*, nunca em texto puro) e as sessões de login (`sessoes/`). Está no `.gitignore` e **nunca deve ser publicada**.
