#!/usr/bin/env python3
"""mdtool - utilidades para mod de ROMs de Mega Drive / Genesis.

Comandos:
  info ROM                 header, checksum e hashes (aceita .zip, .smd, .bin)
  importar ROM [--dest D]  copia (de .zip/.smd) para roms/ como .bin e mostra info
  fixsum ROM [-o SAIDA]    recalcula o checksum do header
  smd2bin ROM SAIDA        desintercala formato SMD
  diff A B                 lista as faixas de bytes diferentes
  find ROM PADRAO          busca hex ("4E 75") ou texto ("t:START")
  relsearch ROM TEXTO      busca relativa (texto com tabela desconhecida)
  tiles ROM INICIO [N]     exporta tiles 4bpp para PNG
  bps ORIGINAL MOD SAIDA   cria patch BPS (via Flips)
  aplicar ORIGINAL PATCH SAIDA   aplica patch BPS/IPS (via Flips)

Endereços aceitam decimal, 0x1234 ou $1234.
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
import zipfile
import zlib
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ROM_EXTS = {".bin", ".gen", ".md", ".smd", ".32x"}


# --------------------------------------------------------------------- leitura

def num(s: str) -> int:
    s = s.strip()
    if s.startswith("$"):
        return int(s[1:], 16)
    return int(s, 0)


def eh_smd(data: bytes) -> bool:
    """Formato SMD (Super Magic Drive): header de 512 bytes + blocos de 16 KiB
    intercalados. Detecta pelo header e pela ausência de 'SEGA' em $100."""
    if len(data) < 512 + 16384 or (len(data) - 512) % 16384:
        return False
    if data[0x100:0x104] == b"SEGA" or data[0x100:0x105] == b" SEGA":
        return False
    if data[8] == 0xAA and data[9] == 0xBB:
        return True
    return b"SEGA" in smd_para_bin(data[:512 + 16384])[0x100:0x110]


def smd_para_bin(data: bytes) -> bytes:
    corpo = data[512:]
    out = bytearray()
    for i in range(0, len(corpo), 16384):
        bloco = corpo[i:i + 16384]
        metade = len(bloco) // 2
        pares, impares = bloco[:metade], bloco[metade:]
        b = bytearray(len(bloco))
        b[0::2] = impares
        b[1::2] = pares
        out += b
    return bytes(out)


def ler_rom(caminho: str | Path) -> tuple[bytes, str]:
    """Lê .bin/.gen/.md/.smd ou o primeiro arquivo de ROM dentro de um .zip.
    Devolve (bytes em formato BIN, nome do arquivo de origem)."""
    p = Path(caminho)
    if p.suffix.lower() == ".zip":
        with zipfile.ZipFile(p) as z:
            nomes = [n for n in z.namelist() if Path(n).suffix.lower() in ROM_EXTS]
            if not nomes:
                sys.exit(f"Nenhuma ROM dentro de {p.name}: {z.namelist()}")
            nome = nomes[0]
            data = z.read(nome)
    else:
        nome = p.name
        data = p.read_bytes()
    if eh_smd(data):
        data = smd_para_bin(data)
    return data, nome


# --------------------------------------------------------------------- header

CAMPOS = [
    ("Sistema", 0x100, 16), ("Copyright", 0x110, 16),
    ("Nome (JP)", 0x120, 48), ("Nome (int.)", 0x150, 48),
    ("Serial", 0x180, 14), ("I/O", 0x190, 16), ("Modem", 0x1BC, 12),
    ("Região", 0x1F0, 3),
]


def be16(d: bytes, o: int) -> int:
    return int.from_bytes(d[o:o + 2], "big")


def be32(d: bytes, o: int) -> int:
    return int.from_bytes(d[o:o + 4], "big")


def checksum(data: bytes) -> int:
    """Soma de palavras de 16 bits big-endian de $200 até o fim (mod 65536)."""
    corpo = data[0x200:]
    if len(corpo) % 2:
        corpo += b"\0"
    s = 0
    for i in range(0, len(corpo), 2):
        s += (corpo[i] << 8) | corpo[i + 1]
    return s & 0xFFFF


def texto(d: bytes) -> str:
    # cp932 cobre os nomes japoneses em katakana de meia largura do header
    return d.decode("cp932", errors="replace").rstrip("\0 ").strip()


def info(data: bytes, nome: str) -> None:
    print(f"Arquivo      {nome}")
    print(f"Tamanho      {len(data):,} bytes ({len(data) / 1048576:.2f} MiB)")
    for rotulo, off, n in CAMPOS:
        print(f"{rotulo:<12} {texto(data[off:off + n])}")
    print(f"ROM          ${be32(data, 0x1A0):06X}-${be32(data, 0x1A4):06X}")
    print(f"RAM          ${be32(data, 0x1A8):06X}-${be32(data, 0x1AC):06X}")
    sram = data[0x1B0:0x1BC]
    if sram[:2] == b"RA":
        print(f"SRAM         ${be32(sram, 4):06X}-${be32(sram, 8):06X} (tipo {sram[2]:02X}{sram[3]:02X})")
    else:
        print("SRAM         não declarada")
    print(f"SSP inicial  ${be32(data, 0):08X}")
    print(f"Entry point  ${be32(data, 4):08X}")
    print(f"VBlank (IRQ6) ${be32(data, 0x78):08X}   HBlank (IRQ4) ${be32(data, 0x70):08X}")
    lido, calc = be16(data, 0x18E), checksum(data)
    status = "OK" if lido == calc else "DIFERENTE (use fixsum)"
    print(f"Checksum     header ${lido:04X}  calculado ${calc:04X}  -> {status}")
    print(f"CRC32        {zlib.crc32(data) & 0xFFFFFFFF:08X}")
    print(f"SHA-1        {hashlib.sha1(data).hexdigest()}")
    print(f"MD5          {hashlib.md5(data).hexdigest()}")


# --------------------------------------------------------------------- comandos

def cmd_info(a):
    data, nome = ler_rom(a.rom)
    info(data, nome)


def cmd_importar(a):
    data, nome = ler_rom(a.rom)
    dest = Path(a.dest) if a.dest else RAIZ / "roms"
    dest.mkdir(parents=True, exist_ok=True)
    alvo = dest / (Path(a.rom).stem + ".bin")
    if alvo.exists() and alvo.read_bytes() != data:
        sys.exit(f"{alvo} já existe com conteúdo diferente; não sobrescrevo.")
    alvo.write_bytes(data)
    print(f"Copiado para {alvo}\n")
    info(data, nome)


def cmd_fixsum(a):
    data, _ = ler_rom(a.rom)
    novo = checksum(data)
    velho = be16(data, 0x18E)
    out = bytearray(data)
    out[0x18E:0x190] = novo.to_bytes(2, "big")
    saida = Path(a.o) if a.o else Path(a.rom)
    if saida.suffix.lower() == ".zip":
        sys.exit("Não escrevo em .zip; use -o arquivo.bin")
    saida.write_bytes(out)
    print(f"Checksum ${velho:04X} -> ${novo:04X} em {saida}")


def cmd_smd2bin(a):
    data, _ = ler_rom(a.rom)  # ler_rom já desintercala
    Path(a.saida).write_bytes(data)
    print(f"{a.saida}: {len(data):,} bytes")


def cmd_diff(a):
    x, _ = ler_rom(a.a)
    y, _ = ler_rom(a.b)
    if len(x) != len(y):
        print(f"Tamanhos diferentes: {len(x):,} x {len(y):,}")
    n = min(len(x), len(y))
    faixas, ini = [], None
    for i in range(n):
        if x[i] != y[i]:
            if ini is None:
                ini = i
        elif ini is not None:
            faixas.append((ini, i))
            ini = None
    if ini is not None:
        faixas.append((ini, n))
    total = sum(f - i for i, f in faixas)
    print(f"{len(faixas)} faixa(s), {total:,} byte(s) diferentes")
    for i, f in faixas[: a.max]:
        ax = x[i:min(f, i + 16)].hex(" ").upper()
        bx = y[i:min(f, i + 16)].hex(" ").upper()
        print(f"${i:06X}-${f - 1:06X} ({f - i:>5})  {ax}\n{'':>24}{bx}")
    if len(faixas) > a.max:
        print(f"... mais {len(faixas) - a.max} faixa(s) (use --max)")


def cmd_find(a):
    data, _ = ler_rom(a.rom)
    if a.padrao.startswith("t:"):
        agulha = a.padrao[2:].encode("latin-1")
    else:
        agulha = bytes.fromhex(a.padrao.replace(" ", ""))
    pos, achados = data.find(agulha), 0
    while pos != -1 and achados < a.max:
        ctx = data[pos:pos + max(16, len(agulha))]
        print(f"${pos:06X}  {ctx.hex(' ').upper()}")
        achados += 1
        pos = data.find(agulha, pos + 1)
    print(f"{achados} ocorrência(s)" + (" (limite)" if achados == a.max else ""))


def cmd_relsearch(a):
    """Busca relativa: acha sequências cujas diferenças entre bytes batem com as
    diferenças entre as letras do texto. Revela a tabela de caracteres."""
    data, _ = ler_rom(a.rom)
    t = a.texto
    if len(t) < 3:
        sys.exit("Use pelo menos 3 caracteres (ideal 5+, só letras de mesma caixa).")
    passo = 2 if a.word else 1
    deltas = [ord(c) - ord(t[0]) for c in t]
    n = len(t)
    achados = 0
    limite = len(data) - n * passo
    for i in range(0, limite):
        b0 = data[i]
        ok = True
        for k in range(1, n):
            if (data[i + k * passo] - b0) & 0xFF != deltas[k] & 0xFF:
                ok = False
                break
        if ok:
            base = (b0 - ord(t[0])) & 0xFF
            letra_a = (ord("A") + base) & 0xFF if t[0].isupper() else (ord("a") + base) & 0xFF
            print(f"${i:06X}  {data[i:i + n * passo].hex(' ').upper()}   "
                  f"'{t[0]}'=${b0:02X}  -> 'A'/'a' seria ${letra_a:02X}")
            achados += 1
            if achados >= a.max:
                break
    print(f"{achados} ocorrência(s)")


def cor_md(w: int) -> tuple[int, int, int]:
    """Cor da CRAM (0000 BBB0 GGG0 RRR0) -> RGB 8 bits."""
    r, g, b = (w >> 1) & 7, (w >> 5) & 7, (w >> 9) & 7
    return (r * 36, g * 36, b * 36)


def cmd_tiles(a):
    try:
        from PIL import Image
    except ImportError:
        sys.exit("Precisa do Pillow: python -m pip install pillow")
    data, nome = ler_rom(a.rom)
    ini = num(a.inicio)
    n = num(a.n) if a.n else min(512, (len(data) - ini) // 32)
    if a.paleta:
        po = num(a.paleta)
        pal = [cor_md(be16(data, po + 2 * i)) for i in range(16)]
    else:
        pal = [(i * 17,) * 3 for i in range(16)]
    cols = a.colunas
    linhas = (n + cols - 1) // cols
    img = Image.new("P", (cols * 8, linhas * 8))
    img.putpalette([c for rgb in pal for c in rgb])
    px = img.load()
    for t in range(n):
        base = ini + t * 32
        tx, ty = (t % cols) * 8, (t // cols) * 8
        for y in range(8):
            for x in range(4):
                b = data[base + y * 4 + x] if base + y * 4 + x < len(data) else 0
                px[tx + x * 2, ty + y] = b >> 4
                px[tx + x * 2 + 1, ty + y] = b & 15
    if a.escala > 1:
        img = img.resize((img.width * a.escala, img.height * a.escala), Image.NEAREST)
    saida = a.o or f"tiles_{Path(a.rom).stem}_{ini:06X}.png"
    img.save(saida)
    print(f"{n} tiles de ${ini:06X} a ${ini + n * 32 - 1:06X} -> {saida}")


def achar_flips() -> str:
    for c in [RAIZ / "ferramentas/bin/flips/flips.exe", RAIZ / "ferramentas/bin/flips/flips"]:
        if c.exists():
            return str(c)
    w = shutil.which("flips")
    if w:
        return w
    sys.exit("Flips não encontrado. Rode ferramentas\\setup.ps1.")


def cmd_bps(a):
    r = subprocess.run([achar_flips(), "--create", "--bps-delta", a.original, a.mod, a.saida])
    sys.exit(r.returncode)


def cmd_aplicar(a):
    r = subprocess.run([achar_flips(), "--apply", a.patch, a.original, a.saida])
    sys.exit(r.returncode)


# --------------------------------------------------------------------- main

def main(argv=None):
    p = argparse.ArgumentParser(prog="mdtool", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)

    x = s.add_parser("info"); x.add_argument("rom"); x.set_defaults(f=cmd_info)
    x = s.add_parser("importar"); x.add_argument("rom"); x.add_argument("--dest"); x.set_defaults(f=cmd_importar)
    x = s.add_parser("fixsum"); x.add_argument("rom"); x.add_argument("-o"); x.set_defaults(f=cmd_fixsum)
    x = s.add_parser("smd2bin"); x.add_argument("rom"); x.add_argument("saida"); x.set_defaults(f=cmd_smd2bin)
    x = s.add_parser("diff"); x.add_argument("a"); x.add_argument("b")
    x.add_argument("--max", type=int, default=50); x.set_defaults(f=cmd_diff)
    x = s.add_parser("find"); x.add_argument("rom"); x.add_argument("padrao")
    x.add_argument("--max", type=int, default=50); x.set_defaults(f=cmd_find)
    x = s.add_parser("relsearch"); x.add_argument("rom"); x.add_argument("texto")
    x.add_argument("--word", action="store_true", help="caracteres de 16 bits")
    x.add_argument("--max", type=int, default=50); x.set_defaults(f=cmd_relsearch)
    x = s.add_parser("tiles"); x.add_argument("rom"); x.add_argument("inicio"); x.add_argument("n", nargs="?")
    x.add_argument("--paleta", help="endereço de 16 cores CRAM na ROM")
    x.add_argument("--colunas", type=int, default=16)
    x.add_argument("--escala", type=int, default=2)
    x.add_argument("-o"); x.set_defaults(f=cmd_tiles)
    x = s.add_parser("bps"); x.add_argument("original"); x.add_argument("mod"); x.add_argument("saida")
    x.set_defaults(f=cmd_bps)
    x = s.add_parser("aplicar"); x.add_argument("original"); x.add_argument("patch"); x.add_argument("saida")
    x.set_defaults(f=cmd_aplicar)

    a = p.parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    main()
