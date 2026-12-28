# Como atualizar a bilhetagem bruta dos ônibus metropolitanos no dados.mg

Mesma organização do repositório do GPS (transparencia-mg/seinfra-gps-onibus-metropolitano), adaptada para o computador da SEINFRA: **PowerShell** no lugar do Git Bash e **GitHub Desktop** no lugar dos comandos `git`. Na primeira vez, faça antes a [configuração inicial](#configuração-inicial-só-na-primeira-vez).

## Atualização (todo mês)

**0. Conferir o Px** (o proxy local precisa estar ligado para o envio)

```powershell
Test-NetConnection 127.0.0.1 -Port 3128
```

Deve aparecer `TcpTestSucceeded : True`.

**1. Atualizar o projeto**

No GitHub Desktop, escolha este repositório e clique em **Fetch origin** (e em **Pull origin**, se aparecer).

**2. Gerar os arquivos no gps_pda_app.py**

Modo **3 dias** → **Dias pela regra do PDA...** → **Gerar ZIPs diários (CGE)**, com os arquivos da bilhetagem. Saem 3 arquivos `bilhetagem-bruta-onibus-metropolitano-AAAA-MM-DD.zip`, gerados juntos na mesma execução.

**3. Copiar os 3 `.zip` para a pasta `data` deste repositório**

- Copie, não mova: o script apaga essa cópia no final.
- Os 3 dias precisam estar juntos na pasta para saírem em um arquivo só.

**4. Abrir o PowerShell na pasta do repositório e ativar o ambiente**

No Explorer, abra a pasta do repositório, clique na barra de endereço, digite `powershell` e aperte Enter. Depois:

```powershell
.\venv\Scripts\Activate.ps1
```

**5. Preparar**

```powershell
python scripts\preparar_bilhetagem.py
```

Confira no resumo os 3 dias e a linha `Arquivos prontos`, com o arquivo `...-AAAA-MM-DD-a-AAAA-MM-DD.csv.gz`.

**6. Publicar no dados.mg**

```powershell
python scripts\publicar_bilhetagem.py
python scripts\publicar_bilhetagem.py --executar
```

O primeiro comando só confere. O segundo publica e deve terminar com `Falhas: nenhuma`.

**7. Conferir no portal**

https://dados.mg.gov.br/dataset/bilhetagem-bruta-onibus-metropolitano

**8. Atualizar o GitHub (só metadados)**

No GitHub Desktop, a aba **Changes** deve mostrar só `datapackage.json` (e, às vezes, `data/.gitkeep`). **Nenhum `.csv`, `.gz` ou `.zip` pode aparecer**: se aparecer, desmarque antes do commit. Escreva no Summary `Atualiza publicação da bilhetagem AAAA-MM`, clique em **Commit to main** e em **Push origin**.

**9. Apagar os arquivos `.csv.gz` da pasta `data`**

## Corrigir um mês já publicado

Gere de novo os 3 dias, copie para a pasta `data` e siga os passos acima, trocando o comando do passo 5 por:

```powershell
python scripts\preparar_bilhetagem.py --substituir
```

**Não apague arquivos direto no portal.** Para corrigir, publique de novo: o link continua o mesmo.

## Se der erro

| Situação | O que fazer |
|---|---|
| `id_cartao fora do formato anonimizado` | Nada foi gravado. Gere os arquivos de novo pelo gps_pda_app.py. Nunca publique número de cartão. |
| `Falhas:` mostra algum dia, ou a internet caiu | Confira o Px e repita `python scripts\publicar_bilhetagem.py --executar`. Os já publicados são pulados. |
| `já existe. Use --substituir` | O dia já foi preparado. Para refazer, use `--substituir`. |
| `o dpckan não abriu` | Com o venv ativado: `pip install -r requirements.txt` |
| `estão repetidos no portal` | `python scripts\publicar_bilhetagem.py --remover-repetidos` para ver a lista; com `--executar` no final, os avulsos são excluídos. |
| Erro de autorização (403) | Confira a chave no `.env` e se o seu usuário é Editor ou Administrador da SEINFRA no dados.mg. |
| `Activate.ps1 não pode ser carregado` | Rode uma vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` e tente de novo. |

## Configuração inicial (só na primeira vez)

**1. Clonar o repositório pelo GitHub Desktop**

**File** → **Clone repository** → aba **GitHub.com** → `transparencia-mg/seinfra-bilhetagem-bruta-onibus-metropolitano` → pasta `D:\GitHub` → **Clone**.

**2. Criar o ambiente Python** (PowerShell aberto na pasta do repositório, com o Px ligado)

```powershell
python --version
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.exemplo .env
notepad .env
```

**3. Colar a sua chave no `.env`**

No dados.mg, clique no seu nome > **API Tokens** > **Create API Token**. Copie a chave, cole na linha `CKAN_KEY=` do arquivo que abriu e salve. A chave é pessoal: não compartilhe. O `.env` nunca vai para o GitHub.
