#!/usr/bin/env python3
"""mdpatch - monta um patch em assembly (asl) e aplica sobre a ROM original.

    mdpatch.py PROJETO            usa projetos/<jogo>/projeto.ini
    mdpatch.py PATCH.asm --rom ROM [-o SAIDA] [--livre ADDR] [--bps ARQ]

O que faz:
  1. monta o .asm com o asl, já com ferramentas/asm/md.inc (hook, remendo, novo)
     e as constantes ROM_FIM e LIVRE;
  2. copia a ROM base e escreve por cima só os bytes que o patch gerou;
     o que passar do fim da ROM expande a ROM (preenchida com $FF) e atualiza
     o fim da ROM no header ($1A4);
  3. corrige o checksum, grava a saída e, se pedido, o BPS;
  4. relata cada faixa alterada: espaço livre, expansão ou código original
     sobrescrito; neste caso mostra a disassembly do que foi coberto e avisa se
     a faixa termina no meio de uma instrução.

projeto.ini (em projetos/<jogo>/):
    [rom]
    base = roms/Jogo (USA).bin
    [patch]
    fonte = patch/main.asm
    saida = build/mod.bin
    ; livre = 0x7F000     (opcional: usar espaço livre interno em vez de expandir)
    ; fim_header = manter (não mexe no "fim da ROM" do header ao expandir;
    ;                      há jogos que travam se esse campo muda)
    ; bps = ../../patches/jogo.bps   (só no build canônico: sem -o nem -D)
    ; gerar = patch/gera_x.py   (opcional: script rodado antes de montar, com a ROM base como argumento; gera
    ;                            dados tirados da ROM que não vão para o git, como gráficos recoloridos)
    ; bps_base = roms/Jogo original.bin   (opcional: o BPS sai contra esta ROM, e não contra a base; para mod
    ;                                      feito sobre outro patch que o BPS deve levar junto)
    [testes]              (opcional: os testes do --testar rodam num build à parte)
    defs = TESTE=1        constantes do build de teste (código de apoio que a entrega não leva)
    saida = build/teste.bin
    [mapeador]            (opcional: ROM > 4 MiB com o mapeador SSF2, bancos de 512 KiB)
    bancos = 400000:080000  cada DESTINO:ORIGEM[:TAM] (hex; TAM padrão 80000) faz o banco em DESTINO ser
                          uma cópia da janela ORIGEM já remendada, menos os bytes que o patch escreveu no
                          banco (o código novo, montado com "phase" para o endereço da janela). Assim o banco
                          pode ser trocado na janela a qualquer hora: o que não foi sobreposto continua igual.
    [protecao]            (opcional: jogo que confere uma soma de 32 bits no boot)
    soma16 = INI:FIM      (opcional: o boot confere a soma de 16 bits só de INI até FIM-1 contra o checksum
                           do header, como o Alien Soldier; o header leva essa soma)
    soma32 = INICIO FIM PULA ALVO COMPENSA
      soma dos longs de INICIO a FIM (exclusivo), pulando o long em PULA, tem
      de dar ALVO; o long em COMPENSA (livre, dentro da faixa) é ajustado
"""
from __future__ import annotations

import argparse
import configparser
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
ASL = AQUI / "bin" / "asl"
INC = AQUI / "asm"
sys.path.insert(0, str(AQUI))
from mdtool import checksum, ler_rom, num  # noqa: E402
from mdis import disassemblar  # noqa: E402


def montar(fonte: Path, rom_fim: int, livre: int, tmp: Path, defs: dict[str, int]) -> tuple[dict[int, int], Path]:
    """Monta com o asl e devolve {endereço: byte} + caminho do listing."""
    wrapper = tmp / "patch_wrapper.asm"
    linhas = [f"ROM_FIM equ ${rom_fim:X}", f"LIVRE equ ${livre:X}"]
    linhas += [f"{k} equ ${v:X}" for k, v in defs.items()]
    # o asl não abre include com caminho absoluto "C:/..."; usa -i e nomes relativos
    linhas += ['        include "md.inc"', f'        include "{fonte.name}"']
    wrapper.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    p, lst, srec = tmp / "patch.p", tmp / "patch.lst", tmp / "patch.s28"
    cmd = [str(ASL / "asw.exe"), "-q", "-U", "-L", "-OLIST", str(lst), "-i",
           f"{fonte.resolve().parent};{INC}", str(wrapper), "-o", str(p)]
    r = subprocess.run(cmd, cwd=fonte.resolve().parent, capture_output=True, text=True,
                       encoding="cp1252", errors="replace")
    if r.returncode != 0 or not p.exists():
        sys.exit(f"erro de montagem:\n{r.stdout}{r.stderr}")
    if r.stdout.strip() or r.stderr.strip():
        print((r.stdout + r.stderr).strip())
    r = subprocess.run([str(ASL / "p2hex.exe"), str(p), str(srec), "-F", "Moto", "-r", "$-$"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"erro no p2hex:\n{r.stdout}{r.stderr}")
    return ler_srec(srec), lst


def ler_srec(arq: Path) -> dict[int, int]:
    mem: dict[int, int] = {}
    for linha in arq.read_text().split():
        tipo = linha[:2]
        largura = {"S1": 2, "S2": 3, "S3": 4}.get(tipo)
        if not largura:
            continue
        n = int(linha[2:4], 16)
        addr = int(linha[4:4 + 2 * largura], 16)
        dados = bytes.fromhex(linha[4 + 2 * largura:2 + 2 * (n + 1) - 2])
        for i, b in enumerate(dados):
            mem[addr + i] = b
    return mem


def faixas(mem: dict[int, int]) -> list[tuple[int, bytes]]:
    out, ini, buf = [], None, bytearray()
    for a in sorted(mem):
        if ini is not None and a == ini + len(buf):
            buf.append(mem[a])
        else:
            if ini is not None:
                out.append((ini, bytes(buf)))
            ini, buf = a, bytearray([mem[a]])
    if ini is not None:
        out.append((ini, bytes(buf)))
    return out


def relatar(original: bytes, ini: int, novo: bytes) -> None:
    fim = ini + len(novo)
    if ini >= len(original):
        print(f"  ${ini:06X}-${fim - 1:06X} {len(novo):6d} bytes  expansão")
        return
    velho = original[ini:min(fim, len(original))]
    if all(b == 0xFF for b in velho) or all(b == 0x00 for b in velho):
        tipo = "espaço livre" + (" + expansão" if fim > len(original) else "")
        print(f"  ${ini:06X}-${fim - 1:06X} {len(novo):6d} bytes  {tipo}")
        return
    print(f"  ${ini:06X}-${fim - 1:06X} {len(novo):6d} bytes  SOBRESCREVE o original:")
    instr = disassemblar(original, ini, len(novo) + 16)
    inicios = set()
    for addr, _bytes, texto in instr:
        inicios.add(addr)
        if addr < fim:
            print(f"      ${addr:06X}  {texto}")
    if fim not in inicios and fim < len(original):
        print(f"      ATENÇÃO: a faixa termina em ${fim:06X}, no meio de uma instrução"
              " (a próxima instrução inteira começa depois). Confira o hook.")


def aplicar(original: bytes, mem: dict[int, int], fim_header: bool = True,
            bancos: list[tuple[int, int, int]] = ()) -> bytes:
    fim = max([max(mem) + 1, len(original)] + [d + n for d, _o, n in bancos])
    rom = bytearray(original)
    if fim > len(original):
        fim = (fim + 0xFFFF) & ~0xFFFF          # alinha em 64 KiB
        rom.extend(b"\xFF" * (fim - len(original)))
        if fim_header:
            rom[0x1A4:0x1A8] = (fim - 1).to_bytes(4, "big")
    for a, b in mem.items():
        rom[a] = b
    # bancos do mapeador: cópia da janela de origem (já remendada) onde o patch não escreveu
    for dest, orig, n in bancos:
        for i in range(n):
            if dest + i not in mem:
                rom[dest + i] = rom[orig + i]
    # a soma do header cobre $200 até o "fim da ROM" declarado ($1A4)
    fim_decl = int.from_bytes(rom[0x1A4:0x1A8], "big") + 1
    soma = checksum(bytes(rom[:min(fim_decl, len(rom))]))
    rom[0x18E:0x190] = soma.to_bytes(2, "big")
    return bytes(rom)


def compensar_soma32(rom: bytearray, spec: str) -> str:
    ini, fim, pula, alvo, comp = (int(x, 0) for x in spec.split())
    soma = 0
    for a in range(ini, fim, 4):
        if a != pula:
            soma += int.from_bytes(rom[a:a + 4], "big")
    falta = (alvo - soma) & 0xFFFFFFFF
    novo = (int.from_bytes(rom[comp:comp + 4], "big") + falta) & 0xFFFFFFFF
    rom[comp:comp + 4] = novo.to_bytes(4, "big")
    return f"soma32 compensada em ${comp:06X} = ${novo:08X}"


def main(argv=None):
    p = argparse.ArgumentParser(prog="mdpatch", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("alvo", help="pasta do projeto (com projeto.ini) ou arquivo .asm")
    p.add_argument("--rom", help="ROM base (obrigatória se alvo for .asm)")
    p.add_argument("-o", "--saida")
    p.add_argument("--livre", help="endereço do espaço livre (padrão: fim da ROM, expandindo)")
    p.add_argument("--bps", help="grava também o patch BPS")
    p.add_argument("--testar", action="store_true",
                   help="depois de montar, roda cada testes/teste_*.py do projeto com a ROM nova")
    p.add_argument("--manter-fim-header", action="store_true",
                   help="ao expandir, não atualiza o fim da ROM no header ($1A4)")
    p.add_argument("-D", action="append", default=[], metavar="NOME=VALOR",
                   help="constante extra para o asm")
    a = p.parse_args(argv)

    alvo = Path(a.alvo)
    cfg = configparser.ConfigParser(inline_comment_prefixes=(";", "#"))
    if alvo.is_dir():
        ini = alvo / "projeto.ini"
        if not ini.exists():
            sys.exit(f"{ini} não existe")
        cfg.read(ini, encoding="utf-8")
        base = Path(a.rom or RAIZ / cfg["rom"]["base"])
        fonte = alvo / cfg.get("patch", "fonte", fallback="patch/main.asm")
        saida = Path(a.saida) if a.saida else alvo / cfg.get("patch", "saida", fallback="build/mod.bin")
        livre = a.livre or cfg.get("patch", "livre", fallback=None)
        manter_fim = cfg.get("patch", "fim_header", fallback="").strip().lower() == "manter"
        bancos = []
        for item in cfg.get("mapeador", "bancos", fallback="").replace(",", " ").split():
            partes = [int(x, 16) for x in item.split(":")]
            bancos.append((partes[0], partes[1], partes[2] if len(partes) > 2 else 0x80000))
        # o bps do projeto.ini só sai do build canônico (sem -o nem -D): builds de comparação e de teste não o tocam
        bps = a.bps or (str(alvo / cfg["patch"]["bps"])
                        if cfg.has_option("patch", "bps") and not a.saida and not a.D else None)
        bps_base = RAIZ / cfg["patch"]["bps_base"] if cfg.has_option("patch", "bps_base") else None
    else:
        if not a.rom:
            sys.exit("informe --rom quando o alvo é um .asm")
        base, fonte = Path(a.rom), alvo
        saida = Path(a.saida or fonte.with_suffix(".bin"))
        livre, bps = a.livre, a.bps
        bps_base = None
        manter_fim = False
        bancos = []

    if alvo.is_dir() and cfg.has_option("patch", "gerar"):
        for g in cfg.get("patch", "gerar").split():
            r = subprocess.run([sys.executable, str(alvo / g), str(base)], capture_output=True, text=True)
            if r.returncode:
                sys.exit(f"gerar {g} falhou:\n{r.stdout}{r.stderr}")
    original, _ = ler_rom(base)
    defs = {k: num(v) for k, _, v in (d.partition("=") for d in a.D)}
    livre_addr = num(livre) if livre else len(original)
    with tempfile.TemporaryDirectory(prefix="mdpatch_") as t:
        mem, lst = montar(fonte, len(original), livre_addr, Path(t), defs)
        saida.parent.mkdir(parents=True, exist_ok=True)
        lst_dest = saida.with_suffix(".lst")
        lst_dest.write_bytes(lst.read_bytes())
    if not mem:
        sys.exit("o patch não gerou nenhum byte")

    print(f"ROM base: {base.name} ({len(original)} bytes)")
    print("Faixas alteradas:")
    for ini, dados in faixas(mem):
        relatar(original, ini, dados)
    for dest, orig, n in bancos:
        usados = sum(1 for x in range(dest, dest + n) if x in mem)
        print(f"  banco ${dest:06X}-${dest + n - 1:06X}: cópia de ${orig:06X}-${orig + n - 1:06X}, "
              f"{usados} bytes do patch por cima")
    rom = aplicar(original, mem, fim_header=not (manter_fim or a.manter_fim_header), bancos=bancos)
    if alvo.is_dir() and cfg.has_option("protecao", "soma32"):
        r = bytearray(rom)
        print("   " + compensar_soma32(r, cfg["protecao"]["soma32"]))
        r[0x18E:0x190] = checksum(bytes(r[:int.from_bytes(r[0x1A4:0x1A8], "big") + 1])).to_bytes(2, "big")
        rom = bytes(r)
    if alvo.is_dir() and cfg.has_option("protecao", "soma16"):
        # o boot soma só uma faixa e compara com o checksum do header (Alien Soldier: $200-$60001 em $350):
        # o header leva a soma dessa faixa, não a da ROM inteira
        ini, fim = (num(x) for x in cfg["protecao"]["soma16"].split(":"))
        r = bytearray(rom)
        soma = sum(int.from_bytes(r[i:i + 2], "big") for i in range(ini, fim, 2)) & 0xFFFF
        r[0x18E:0x190] = soma.to_bytes(2, "big")
        rom = bytes(r)
        print(f"   [protecao] soma16 ${ini:06X}-${fim - 1:06X} -> checksum do header ${soma:04X}")
    saida.write_bytes(rom)
    extra = f", expandida para {len(rom)} bytes" if len(rom) > len(original) else ""
    print(f"-> {saida} (checksum ${int.from_bytes(rom[0x18E:0x190], 'big'):04X}{extra})")
    print(f"   listing: {lst_dest}")
    if bps:
        from mdtool import achar_flips
        Path(bps).parent.mkdir(parents=True, exist_ok=True)
        tmp_base = saida.with_name("_base_tmp.bin")
        tmp_base.write_bytes(ler_rom(bps_base)[0] if bps_base else original)
        try:
            r = subprocess.run([achar_flips(), "--create", "--bps", str(tmp_base), str(saida), str(bps)],
                               capture_output=True, text=True)
        finally:
            tmp_base.unlink(missing_ok=True)
        print(f"   bps: {bps}" + (f" (contra {bps_base.name})" if bps_base else "") if r.returncode == 0 else f"erro no flips: {r.stdout}{r.stderr}")
    if a.testar:
        if alvo.is_dir() and cfg.has_option("testes", "defs"):
            # [testes] defs = TESTE=1 ; saida = build/teste.bin -> os testes rodam numa ROM montada com essas
            # constantes (código de apoio aos testes que a ROM de entrega não leva)
            saida = alvo / cfg.get("testes", "saida", fallback="build/teste.bin")
            extra = [x for d in cfg["testes"]["defs"].split() for x in ("-D", d)]
            for d in a.D:
                extra += ["-D", d]
            print(f"build de teste ({cfg['testes']['defs']}):")
            r = subprocess.run([sys.executable, str(Path(__file__).resolve()), str(alvo), "-o", str(saida)] + extra,
                               capture_output=True, text=True)
            if r.returncode:
                sys.exit(f"o build de teste falhou:\n{r.stdout[-1500:]}{r.stderr[-1500:]}")
            print(f"-> {saida}")
        testes = sorted((alvo if alvo.is_dir() else fonte.parent).glob("testes/teste_*.py"))
        if not testes:
            print("nenhum testes/teste_*.py encontrado")
        falhas = 0
        for t in testes:
            r = subprocess.run([sys.executable, str(t), str(saida)], capture_output=True, text=True)
            ok = r.returncode == 0
            falhas += not ok
            print(f"   teste {t.name}: {'ok' if ok else 'FALHOU'} {(r.stdout + r.stderr).strip()[-400:]}")
        if falhas:
            sys.exit(1)


if __name__ == "__main__":
    main()
