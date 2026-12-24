#!/usr/bin/env python3
"""mdis - disassembly 68000 rápida de um trecho da ROM (unidasm do MAME).

    mdis.py ROM ENDERECO [BYTES]      padrão: 64 bytes
    mdis.py ROM $3348 32

Serve para ver onde caem as instruções antes de pôr um hook, sem abrir o
Ghidra. Começar no meio de uma instrução dá lixo: comece num endereço que você
sabe ser início de instrução (PC do mdtrace, função do Ghidra).
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
UNIDASM = AQUI / "bin" / "mame" / "unidasm.exe"
LINHA = re.compile(r"^([0-9a-f]+): ((?:[0-9a-f]{4} )+)\s*(.*)$")


def disassemblar(rom: bytes, inicio: int, n: int = 64) -> list[tuple[int, bytes, str]]:
    """Lista (endereço, bytes, texto) das instruções em rom[inicio:inicio+n]."""
    trecho = rom[inicio:inicio + n]
    if len(trecho) % 2:
        trecho = trecho[:-1]
    with tempfile.TemporaryDirectory(prefix="mdis_") as t:
        arq = Path(t) / "trecho.bin"
        arq.write_bytes(trecho)
        r = subprocess.run([str(UNIDASM), str(arq), "-arch", "m68000", "-basepc", hex(inicio)],
                           capture_output=True, text=True)
    out = []
    for linha in r.stdout.splitlines():
        m = LINHA.match(linha.strip())
        if m:
            addr = int(m.group(1), 16)
            out.append((addr, bytes.fromhex(m.group(2).replace(" ", "")), m.group(3).strip()))
    # a última instrução pode ter sido cortada pelo fim do trecho
    if out and out[-1][0] + len(out[-1][1]) > inicio + len(trecho) - 2:
        out.pop()
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) < 2:
        sys.exit(__doc__)
    from mdtool import ler_rom, num
    rom, _ = ler_rom(argv[0])
    ini = num(argv[1])
    n = num(argv[2]) if len(argv) > 2 else 64
    for addr, b, texto in disassemblar(rom, ini, n + 16):
        if addr >= ini + n:
            break
        print(f"${addr:06X}  {b.hex(' ', 2).upper():<22} {texto}")


if __name__ == "__main__":
    sys.path.insert(0, str(AQUI))
    main()
