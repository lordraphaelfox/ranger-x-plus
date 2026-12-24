#!/usr/bin/env python3
"""mdpar - pareia as funções de dois jogos do mesmo motor (ex.: Desert e Urban Strike).

    mdpar.py PROJ_A PROJ_B [--saida pares.tsv] [--min 0.6]

Lê a lista de funções de cada projeto (mdghidra.py PROJ funcs, com o servidor de
pé é rápido), disassembla cada função pelo unidasm e normaliza as instruções
(mnemônico + forma dos operandos, sem números nem endereços). Para cada função de
A acha a mais parecida em B (difflib sobre a sequência de instruções) e grava
endereço A, endereço B, nota, tamanhos e nomes. Serve para levar o que se sabe de
um jogo para o outro: "a rotina $962E do Desert é a $8410 do Urban".

O resultado fica em cache (projetos/PROJ/funcs_norm.json) para não disassemblar
de novo.
"""
from __future__ import annotations

import argparse
import configparser
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(AQUI))
from mdis import disassemblar  # noqa: E402

NUM = re.compile(r"\$?-?(0x)?[0-9a-fA-F]+(?![0-9a-zA-Z])")


ABS = re.compile(r"\$([0-9a-fA-F]{4,8})(?:\.l)?(?![0-9a-zA-Z,])")


def enderecos(texto: str) -> list[int]:
    """Endereços absolutos citados numa instrução (RAM $FFxxxx ou ROM/destino de desvio)."""
    out = []
    for m in ABS.finditer(texto):
        v = int(m.group(1), 16)
        if v >= 0xFF0000 or (0x200 <= v < 0x400000 and not texto.lstrip().startswith(("moveq", "addq", "subq"))):
            out.append(v & 0xFFFFFF)
    return out


def normaliza(texto: str) -> str:
    texto = texto.lower()
    mn, _, ops = texto.partition(" ")
    ops = NUM.sub("#", ops.replace(" ", ""))
    return mn + " " + ops


def funcs(proj: str) -> list[tuple[int, int, str]]:
    r = subprocess.run([sys.executable, str(AQUI / "mdghidra.py"), proj, "funcs", ""],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = []
    for linha in r.stdout.splitlines():
        m = re.match(r"\$([0-9A-F]+)\s+(\d+)\s+(\S+)", linha)
        if m:
            a, t = int(m.group(1), 16), int(m.group(2))
            if a < 0x400000 and t >= 8:
                out.append((a, t, m.group(3)))
    return out


def carrega(proj: str) -> dict:
    cache = RAIZ / "projetos" / proj / "funcs_norm.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    ini = configparser.ConfigParser(inline_comment_prefixes=(";",))
    ini.read(RAIZ / "projetos" / proj / "projeto.ini", encoding="utf-8")
    rom = (RAIZ / ini["rom"]["base"]).read_bytes()
    res = {}
    for a, t, nome in funcs(proj):
        ins = disassemblar(rom, a, min(t, 0x4000) + 16)
        dentro = [x for x in ins if x[0] < a + t]
        seq = [normaliza(x[2]) for x in dentro]
        res[hex(a)] = {"nome": nome, "tam": t, "seq": seq,
                       "abs": [enderecos(x[2]) for x in dentro]}
    cache.write_text(json.dumps(res), encoding="utf-8")
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--saida")
    ap.add_argument("--min", type=float, default=0.6)
    args = ap.parse_args()
    A, B = carrega(args.a), carrega(args.b)
    bl = [(k, v, len(v["seq"])) for k, v in B.items()]
    linhas = []
    for ka, va in A.items():
        na = len(va["seq"])
        if na < 4:
            continue
        melhor = (0.0, None)
        for kb, vb, nb in bl:
            if nb < na * 0.5 or nb > na * 2:
                continue
            sm = difflib.SequenceMatcher(None, va["seq"], vb["seq"], autojunk=False)
            if sm.real_quick_ratio() <= melhor[0] or sm.quick_ratio() <= melhor[0]:
                continue
            r = sm.ratio()
            if r > melhor[0]:
                melhor = (r, kb)
        if melhor[1] and melhor[0] >= args.min:
            vb = B[melhor[1]]
            linhas.append(f"{int(ka,16):06X}\t{int(melhor[1],16):06X}\t{melhor[0]:.2f}\t{na}\t{len(vb['seq'])}\t{va['nome']}\t{vb['nome']}")
    texto = "A\tB\tnota\tinsA\tinsB\tnomeA\tnomeB\n" + "\n".join(linhas) + "\n"
    if args.saida:
        Path(args.saida).write_text(texto, encoding="utf-8")
        # mapa de endereços: nas funções pareadas, instruções iguais (normalizadas)
        # citam endereços correspondentes nos dois jogos
        from collections import Counter, defaultdict
        votos: dict[int, Counter] = defaultdict(Counter)
        for linha in linhas:
            ka, kb = hex(int(linha.split("\t")[0], 16)), hex(int(linha.split("\t")[1], 16))
            va, vb = A[ka], B[kb]
            votos[int(ka, 16)][int(kb, 16)] += 100
            sm = difflib.SequenceMatcher(None, va["seq"], vb["seq"], autojunk=False)
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                if tag != "equal":
                    continue
                for i, j in zip(range(i1, i2), range(j1, j2)):
                    ea, eb = va.get("abs", [[]] * len(va["seq"]))[i], vb.get("abs", [[]] * len(vb["seq"]))[j]
                    if len(ea) == len(eb):
                        for x, y in zip(ea, eb):
                            votos[x][y] += 1
        mapa = []
        for x in sorted(votos):
            (y, n), total = votos[x].most_common(1)[0], sum(votos[x].values())
            mapa.append(f"{x:06X}\t{y:06X}\t{n}\t{total}")
        Path(args.saida).with_name(Path(args.saida).stem + "_mapa.tsv").write_text(
            "A\tB\tvotos\ttotal\n" + "\n".join(mapa) + "\n", encoding="utf-8")
    print(texto if not args.saida else f"{len(linhas)} pares em {args.saida} (de {len(A)} funções)")


if __name__ == "__main__":
    main()
