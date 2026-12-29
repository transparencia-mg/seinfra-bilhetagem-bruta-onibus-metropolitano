Validações registradas nos validadores embarcados dos ônibus do transporte coletivo metropolitano da Região Metropolitana de Belo Horizonte (RMBH), com identificação do veículo, da linha, da viagem, do tipo de cartão e do valor debitado.

Os dados são extraídos do Sistema de Bilhetagem Eletrônica (SBE) e consolidados pela Diretoria de Gestão Estratégica de Informações de Transporte Metropolitano e Intermunicipal (DIT/SEINFRA). Cada registro é uma validação (transação de embarque). Entram só as linhas metropolitanas sob gestão da SEINFRA.

## Quais dias são publicados

Todo mês são publicados **sexta, sábado e domingo** de uma semana sem feriado, os mesmos dias do conjunto [GPS dos ônibus metropolitanos da RMBH](https://dados.mg.gov.br/dataset/gps-onibus-metropolitano):

- a semana da **3ª sexta-feira do mês**;
- se essa semana (de segunda a domingo) tiver feriado ou não tiver dados completos em alguma das duas bases, a **semana anterior**;
- se a anterior também não servir, a semana válida **mais próxima** da 3ª, dentro do mês.

São considerados os feriados de Belo Horizonte, incluindo Carnaval e Corpus Christi.

## Como os arquivos estão organizados

- **Sexta, sábado e domingo:** um arquivo só, com a data da sexta e a do domingo no nome: `bilhetagem-bruta-onibus-metropolitano-AAAA-MM-DD-a-AAAA-MM-DD.csv.gz`.
- Pode haver dias em arquivos separados (`bilhetagem-bruta-onibus-metropolitano-AAAA-MM-DD.csv.gz`), quando os três dias não foram publicados juntos.
- Cada validação está no dia em que aconteceu (coluna `data_hora_uso`). Uma viagem que passa da meia-noite aparece nos dois dias, cada um com as suas validações.
- Os arquivos são **CSV compactados (.gz)**, com separador `;` e codificação UTF-8. Para abrir, basta descompactar (7-Zip, WinRAR ou o próprio Windows 11). Python, R, QGIS e DuckDB leem o `.gz` diretamente, sem descompactar.
- O recurso **lista-de-arquivos.txt** traz o link de todos os arquivos, um por linha.

## Dicionário de dados

- `id_veiculo` (integer): identificador interno do veículo no SBE.
- `id_linha` (integer): identificador interno da linha no SBE.
- `cod_linha` (string): código da linha. Ex.: 3721.
- `tarifa_linha` (number): valor da tarifa vigente da linha, em reais.
- `id_viagem` (integer): identificador da viagem no SBE.
- `sentido_viagem` (integer): 0 = ida; 1 = volta.
- `data_viagem` (date, AAAA-MM-DD): data de realização da viagem.
- `hora_inicio_viagem` (time, hh:mm:ss): horário de início da viagem.
- `hora_fim_viagem` (time, hh:mm:ss): horário de término da viagem.
- `tipo_uso` (string): tipo de transação registrada no validador. Ex.: DEBITO UTILIZACAO; INTEGRACAO; GRATUIDADE; PAGTO. DINHEIRO.
- `tipo_cartao` (string): categoria do cartão/embarque. Ex.: NORMAL - VT EMPRESA; NORMAL - CARTÃO SÊNIOR.
- `id_cartao` (string): código anonimizado do cartão (20 caracteres).
- `data_hora_uso` (datetime, AAAA-MM-DDThh:mm:ss): data e hora da validação.
- `valor_pago` (number): valor debitado na validação, em reais.
- `estado_viagem` (string): estado da viagem. Ex.: COMERCIAL/SUSPENSO.

## Proteção de dados pessoais (LGPD)

- O identificador do usuário e a localização da validação não são publicados.
- O número do cartão é substituído por um código não reversível. O mesmo cartão tem o mesmo código dentro de cada publicação mensal, e o código muda de uma publicação para outra.

## Como baixar vários dias de uma vez

Baixe o recurso `lista-de-arquivos.txt`, apague as linhas dos arquivos que não quiser e use um dos comandos abaixo, na mesma pasta.

**Windows (PowerShell):**

```powershell
Get-Content lista-de-arquivos.txt | ForEach-Object { Invoke-WebRequest $_ -OutFile (Split-Path $_ -Leaf) }
```

**Python (sem baixar, consultando direto do portal com DuckDB):**

```python
import duckdb
urls = open("lista-de-arquivos.txt").read().split()
duckdb.sql(f"""
    SELECT cod_linha, substr(data_hora_uso, 1, 10) AS dia, count(*) AS validacoes
    FROM read_csv({urls}, delim=';', header=true, all_varchar=true)
    GROUP BY ALL ORDER BY ALL
""").show()
```

## Observações

- Valores em reais com **ponto** como separador decimal.
- As validações de um mesmo dia podem vir de viagens iniciadas no dia anterior.
- **Janeiro a abril de 2026:** nesse período o SBE ainda não enviava algumas informações, que passaram a ser recebidas depois de ajustes no sistema:
  - `estado_viagem` está **em branco** em todas as viagens;
  - `tipo_cartao` traz só o tipo da transação (**NORMAL** ou **INTEGRATION**), sem a categoria do cartão (ex.: VT EMPRESA, CARTÃO SÊNIOR), recebida nos meses posteriores.
