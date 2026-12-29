#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Prepara os arquivos de bilhetagem bruta (validações) dos ônibus metropolitanos para publicação.
Mesma organização do preparar_gps.py da CGE (transparencia-mg/seinfra-gps-onibus-metropolitano).

O que faz:
  1. Lê os arquivos gerados pelo gps_pda_app.py (botão "Gerar ZIPs diários (CGE)"):
     bilhetagem-bruta-onibus-metropolitano-AAAA-MM-DD.zip (um CSV dentro) ou o próprio .csv,
     em partes, sem carregar tudo na memória.
  2. Confere se as colunas são as da Tabela 23 do Plano de Dados Abertos.
  3. Confere linha a linha: data_hora_uso, data_viagem, sentido_viagem, valores e o id_cartao
     anonimizado (20 caracteres). Um único id_cartao fora do formato anonimizado PARA tudo
     (pode ser o número original do cartão, dado pessoal).
  4. Separa pela data da validação (data_hora_uso) e grava compactado em data/:
       segunda a quinta, um arquivo por dia:
        bilhetagem-bruta-onibus-metropolitano-AAAA-MM-DD.csv.gz
       sexta, sábado e domingo, um arquivo só:
        bilhetagem-bruta-onibus-metropolitano-AAAA-MM-DD-a-AAAA-MM-DD.csv.gz
       (se faltar um dos 3 dias no que foi recebido, os outros ficam separados e o script avisa)
  5. Mostra um resumo e PARA se houver problema.

Uso (raiz do repositório, venv ativado):
  python scripts/preparar_bilhetagem.py                                # o que estiver na pasta data/
  python scripts/preparar_bilhetagem.py "C:\\caminho\\arquivo.zip"     # um arquivo
  python scripts/preparar_bilhetagem.py "C:\\caminho\\pasta"           # todos os .zip/.csv da pasta
  python scripts/preparar_bilhetagem.py --substituir                   # refaz dias já preparados

O arquivo recebido que estiver na pasta data/ é APAGADO no final, só se tudo deu certo
(use --manter para não apagar). Arquivos de qualquer outra pasta nunca são apagados.
"""
import argparse
import csv
import gzip
import io
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path

from bilhetagem_comum import chave_grupo, fim_de_semana

COLUNAS = [
    "id_veiculo", "id_linha", "cod_linha", "tarifa_linha", "id_viagem", "sentido_viagem", "data_viagem",
    "hora_inicio_viagem", "hora_fim_viagem", "tipo_uso", "tipo_cartao", "id_cartao", "data_hora_uso",
    "valor_pago", "estado_viagem",
]
PREFIXO = "bilhetagem-bruta-onibus-metropolitano"
RAIZ = Path(__file__).resolve().parent.parent
LIMITE_PROBLEMAS = 0.01               # para se mais de 1% das linhas tiver problema
RE_DATA = re.compile(r"\d{4}-\d{2}-\d{2}$")
RE_DATAHORA = re.compile(r"(\d{4}-\d{2}-\d{2})T\d{2}:\d{2}:\d{2}$")
RE_HORA = re.compile(r"\d{2}:\d{2}:\d{2}$")
RE_CARTAO = re.compile(r"[0-9a-f]{20}$")
RE_NUMERO = re.compile(r"-?\d+(\.\d+)?$")
RE_INTEIRO = re.compile(r"-?\d+$")
IX = {c: i for i, c in enumerate(COLUNAS)}


def abrir_entradas(caminho):
    """Gera (nome, arquivo-texto) para cada CSV dentro do .zip ou o próprio .csv."""
    if caminho.suffix.lower() == ".zip":
        with zipfile.ZipFile(caminho) as z:
            nomes = [n for n in z.namelist() if n.lower().endswith(".csv") and not n.startswith("__MACOSX")]
            if not nomes:
                sys.exit(f"ERRO: {caminho.name} não tem nenhum .csv dentro.")
            for nome in nomes:
                with z.open(nome) as bruto:
                    yield f"{caminho.name} > {nome}", io.TextIOWrapper(bruto, encoding="utf-8-sig", newline="")
    else:
        with open(caminho, encoding="utf-8-sig", newline="") as f:
            yield caminho.name, f


def listar_entradas(alvo):
    p = Path(alvo)
    if not p.exists():
        sys.exit(f"ERRO: não encontrei {alvo}")
    if p.is_dir():
        arquivos = sorted(f for f in p.iterdir() if f.suffix.lower() in (".zip", ".csv"))
        if not arquivos:
            sys.exit(f"ERRO: nenhum .zip ou .csv em {p}")
        return arquivos
    return [p]


def problemas_da_linha(lin):
    """Lista de problemas (formato) de uma linha. O id_cartao é conferido à parte."""
    p = []
    if not RE_DATA.match(lin[IX["data_viagem"]]):
        p.append("data_viagem fora de AAAA-MM-DD")
    if lin[IX["sentido_viagem"]] not in ("0", "1"):
        p.append("sentido_viagem diferente de 0/1")
    for c in ("hora_inicio_viagem", "hora_fim_viagem"):
        if lin[IX[c]] and not RE_HORA.match(lin[IX[c]]):
            p.append(f"{c} fora de HH:MM:SS")
    for c in ("tarifa_linha", "valor_pago"):
        if lin[IX[c]] and not RE_NUMERO.match(lin[IX[c]]):
            p.append(f"{c} não numérico (separador decimal deve ser ponto)")
    for c in ("id_veiculo", "id_linha", "id_viagem"):
        if not RE_INTEIRO.match(lin[IX[c]]):
            p.append(f"{c} vazio ou não inteiro")
    return p


# ------------------------------------------------------------------ principal
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("entrada", nargs="?", default=str(RAIZ / "data"),
                    help="arquivo .zip/.csv recebido ou pasta com vários (padrão: pasta data/)")
    ap.add_argument("--manter", action="store_true", help="não apaga o arquivo recebido da pasta data/")
    ap.add_argument("--substituir", action="store_true", help="refaz dias que já têm arquivo preparado")
    ap.add_argument("--forcar", action="store_true",
                    help=f"grava mesmo com mais de {LIMITE_PROBLEMAS:.0%}% de linhas com problema de formato")
    args = ap.parse_args()

    pasta = RAIZ / "data"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / ".gitkeep").touch()
    saidas = {}          # dia -> (arquivo gzip aberto, writer, caminho final, caminho parcial)
    contagem = {}        # dia -> linhas
    origens = {}         # dia -> arquivos recebidos em que o dia aparece
    problemas = {}
    cartao_ruim, sem_data, total = 0, 0, 0
    exemplos_cartao = []

    def descartar_parciais():
        for gz, _, _, parcial in saidas.values():
            gz.close()
            Path(parcial).unlink(missing_ok=True)

    try:
        recebidos = listar_entradas(args.entrada)
        for caminho in recebidos:
            for nome, texto in abrir_entradas(caminho):
                print(f"Lendo {nome} ...", flush=True)
                leitor = csv.reader(texto, delimiter=";")
                cab = next(leitor, [])
                if cab != COLUNAS:
                    falta = [c for c in COLUNAS if c not in cab]
                    sobra = [c for c in cab if c not in COLUNAS]
                    descartar_parciais()
                    sys.exit(f"ERRO em {nome}: colunas diferentes do esperado (Tabela 23).\n"
                             f"  faltando: {falta or '-'}\n  a mais: {sobra or '-'}\n"
                             f"  (se só a ordem mudou, gere o arquivo de novo pelo gps_pda_app.py)")
                for lin in leitor:
                    total += 1
                    if len(lin) != len(COLUNAS):
                        problemas["linha com número de colunas errado"] = \
                            problemas.get("linha com número de colunas errado", 0) + 1
                        continue
                    cartao = lin[IX["id_cartao"]]
                    if cartao and not RE_CARTAO.match(cartao):
                        cartao_ruim += 1
                        if len(exemplos_cartao) < 3:
                            exemplos_cartao.append(f"{nome}, linha {total + 1}")
                        continue
                    m = RE_DATAHORA.match(lin[IX["data_hora_uso"]])
                    if not m:
                        sem_data += 1
                        continue
                    for p in problemas_da_linha(lin):
                        problemas[p] = problemas.get(p, 0) + 1
                    dia = m.group(1)
                    if dia not in saidas:
                        final = pasta / f"{PREFIXO}-{dia}.csv.gz"
                        fds = fim_de_semana(dia)
                        existente = pasta / f"{PREFIXO}-{chave_grupo(fds)}.csv.gz" if fds else final
                        if existente.exists() and not args.substituir:
                            descartar_parciais()
                            sys.exit(f"ERRO: {existente} já existe. Use --substituir para refazer esse dia.")
                        parcial = final.with_name(final.name + ".parcial")
                        gz = gzip.open(parcial, "wt", encoding="utf-8", newline="", compresslevel=6)
                        w = csv.writer(gz, delimiter=";", lineterminator="\n")
                        w.writerow(COLUNAS)
                        saidas[dia] = (gz, w, final, parcial)
                        contagem[dia] = 0
                    saidas[dia][1].writerow(lin)
                    contagem[dia] += 1
                    origens.setdefault(dia, set()).add(nome)
                print(f"   {total:,} linhas".replace(",", "."), flush=True)
    finally:
        for gz, _, _, _ in saidas.values():
            gz.close()

    # ---------- resumo ----------
    print("\n" + "=" * 60)
    print(f"Linhas lidas: {total:,}".replace(",", "."))
    for dia in sorted(contagem):
        print(f"  {dia}: {contagem[dia]:,} validações".replace(",", "."))
    print("\nProblemas encontrados:")
    print(f"  data_hora_uso vazia ou fora de AAAA-MM-DDTHH:MM:SS (linha descartada): {sem_data:,}".replace(",", "."))
    for k, v in sorted(problemas.items()):
        print(f"  {k}: {v:,}".replace(",", ".") + (f" ({v / total:.2%})" if total else ""))
    if not problemas and not sem_data:
        print("  nenhum")

    repetidos = {d: o for d, o in origens.items() if len(o) > 1}
    if repetidos:
        print("\nATENÇÃO: dias que vieram em mais de um arquivo (as linhas foram somadas; "
              "se os arquivos se repetem, há duplicação):")
        for d in sorted(repetidos):
            print(f"  {d}: {', '.join(sorted(repetidos[d]))}")

    if cartao_ruim:
        for _, _, _, parcial in saidas.values():
            Path(parcial).unlink(missing_ok=True)
        sys.exit(f"\nPAROU: {cartao_ruim:,} id_cartao fora do formato anonimizado (20 caracteres), "
                 f"ex.: {'; '.join(exemplos_cartao)}.\n"
                 "Pode ser o número original do cartão (dado pessoal). Nada foi gravado. "
                 "Gere o arquivo de novo pelo gps_pda_app.py.")
    pior = max([sem_data, *problemas.values()]) if total else 0
    if total == 0 or (pior / total > LIMITE_PROBLEMAS and not args.forcar):
        for _, _, _, parcial in saidas.values():
            Path(parcial).unlink(missing_ok=True)
        sys.exit(f"\nPAROU: mais de {LIMITE_PROBLEMAS:.0%} das linhas com problema (ou arquivo vazio). "
                 "Nada foi gravado. Confira o arquivo gerado "
                 "(ou rode de novo com --forcar se tiver certeza).")

    # ---------- sexta, sábado e domingo em um arquivo só ----------
    prontos, incompletos = {}, []       # arquivo final -> parciais que o formam
    for dia in sorted(saidas):
        _, _, final, parcial = saidas[dia]
        fds = fim_de_semana(dia)
        if fds and all(d in saidas for d in fds):
            final = final.with_name(f"{PREFIXO}-{chave_grupo(fds)}.csv.gz")
        elif fds:
            incompletos.append(dia)
        prontos.setdefault(final, []).append(parcial)
    ja_existem = [f.name for f in prontos if f.exists()]
    if ja_existem and not args.substituir:
        for _, _, _, parcial in saidas.values():
            Path(parcial).unlink(missing_ok=True)
        sys.exit(f"ERRO: já existe em data/: {', '.join(ja_existem)}. Use --substituir para refazer.")
    for final, parciais in prontos.items():
        if len(parciais) == 1:
            os.replace(parciais[0], final)
            continue
        print(f"\nJuntando sexta, sábado e domingo em {final.name} ...", flush=True)
        junto = final.with_name(final.name + ".parcial")
        with gzip.open(junto, "wb", compresslevel=6) as saida:
            for i, parcial in enumerate(parciais):
                with gzip.open(parcial, "rb") as entrada:
                    cabecalho = entrada.readline()
                    if i == 0:
                        saida.write(cabecalho)
                    shutil.copyfileobj(entrada, saida, 1024 * 1024)
        os.replace(junto, final)
        for parcial in parciais:
            parcial.unlink()
    if incompletos:
        print(f"\nATENÇÃO: fim de semana incompleto, estes dias ficaram separados: {', '.join(incompletos)}."
              "\n  Para sair em um arquivo só, coloque sexta, sábado e domingo juntos na pasta data/.")
    print("\nArquivos prontos:")
    for final in prontos:
        print(f"  {final.relative_to(RAIZ)}  ({final.stat().st_size / 1e6:.1f} MB)")
    if not args.manter:
        for caminho in recebidos:
            if caminho.resolve().parent == pasta.resolve():
                try:
                    caminho.unlink()
                    print(f"\nApagado o arquivo recebido: data/{caminho.name}")
                except OSError as e:
                    print(f"\nAVISO: não consegui apagar data/{caminho.name} ({e}). Apague manualmente.")
    print("\nPróximo passo: python scripts/publicar_bilhetagem.py   (simulação) e depois com --executar")


if __name__ == "__main__":
    main()