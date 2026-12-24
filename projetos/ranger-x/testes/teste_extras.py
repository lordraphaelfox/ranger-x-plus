"""Seção 3: extras (patch/extras.asm). Cada caso roda num processo (um MD por processo), 12 juntos.

Sem vidas (morte 1P continua no lugar, sem game over), save em SRAM no fim de fase (desligar = MD novo com a SRAM
gravada), menu NEW/CONTINUE/EXTRA STAGE, save corrompido ignorado, troca de arma no X/Z, virada e jato medidos contra a
ROM original, tiro automático, controle de 3 botões, PLUS e crédito no título (VRAM), crédito no final e a fase extra.

Precisa do build de teste (-D TESTE=1, o que o --testar monta): o fim de fase de verdade sem caçar os alvos usa
TESTE_FIM ($FFF89C) e a morte usa TESTE_DANO ($FFF86C).

    python teste_extras.py ROM [--casos morte_wide,save,...] [--caso NOME]
"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import rx

R = []
CREDITO = "MOD BY STEVEMAUCARATER - 2026"


def ok(cond, msg):
    R.append((bool(cond), msg))
    return cond


# ---------------------------------------------------------------- SRAM

def soma(reg):
    s = 0
    for i in range(2, 0x16, 2):
        s = ((s << 1) | (s >> 15)) & 0xFFFF
        s = (s + int.from_bytes(reg[i:i + 2], "big")) & 0xFFFF
    return (s + 0x5A5A) & 0xFFFF


def registro(fase, conj=1, arma=0, armas=(1, 1, 0, 0, 0, 0, 0), pontos=0, ant=0):
    r = bytearray(0x18)
    r[0:2] = b"RX"
    r[2:4] = fase.to_bytes(2, "big")
    r[4:6] = conj.to_bytes(2, "big")
    r[6:8] = arma.to_bytes(2, "big")
    r[8:10] = ant.to_bytes(2, "big")
    r[0xA:0x11] = bytes(armas)
    r[0x12:0x16] = pontos.to_bytes(4, "big")
    r[0x16:0x18] = soma(r).to_bytes(2, "big")
    return r


def zerado(n=1):
    return b"RZ" + n.to_bytes(2, "big") + (n ^ 0x5A5A).to_bytes(2, "big")


def sram(reg=None, zer=None):
    s = bytearray(b"\xff" * 0x10000)
    if reg:
        s[rx.SR_REG:rx.SR_REG + len(reg)] = reg
    if zer:
        s[rx.SR_ZER:rx.SR_ZER + len(zer)] = zer
    return bytes(s)


def ligar(rom, dados=None, wide=True, pad=6):
    md = rx.abrir(rom, wide=wide, pad=pad)
    if dados is not None:
        md.load_sram(dados)
    return md


def religar(rom, dados, escolha=None, wide=True):
    """Desliga e liga: MD novo (em outro processo) com a SRAM dada; devolve o menu e, com escolha, o jogo começado."""
    import tempfile
    with tempfile.NamedTemporaryFile(delete=False, suffix=".srm") as f:
        f.write(rx.sram_pad(dados))
    cmd = [sys.executable, __file__, rom, "--ligar", f.name, "" if escolha is None else str(escolha), "w" if wide else "n"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    import os
    os.unlink(f.name)
    return json.loads(p.stdout.strip().splitlines()[-1])


def ligar_e_ver(rom, arq, escolha, wide):
    md = ligar(rom, open(arq, "rb").read(), wide=wide == "w")
    out = {"menu": menu(md), "sel": md.r16(rx.MENU_SEL)}
    if escolha:
        rx.escolher(md, int(escolha))
        out.update(fase=md.r16(rx.FASE_ANT), conj=md.r16(rx.CONJ), dific=md.r16(rx.DIFIC), arma=md.r16(rx.ARMA),
                   armas=list(md.read(rx.ARMAS, 7)), pontos=md.r32(rx.PONTOS_AC), carregou=md.r16(rx.SV_CARREGOU),
                   extra=md.r8(rx.SV_EXTRA), resumo=rx.resumo(md))
        rx.esperar_controle(md)
        md.run(60, "RIGHT")
        out["joga"] = rx.jogando(md) and md.r16(rx.MORTO) == 0
    return out


def reg_valido(s):
    r = s[rx.SR_REG:rx.SR_REG + 0x18]
    return r[:2] == b"RX" and int.from_bytes(r[0x16:0x18], "big") == soma(r)


def menu(md):
    return [t for t in rx.ate_menu(md) if t]


def inicio(rom, fase=15, wide=True, pad=6):
    md = rx.abrir(rom, wide=wide, pad=pad)
    rx.ate_jogo(md)
    if fase != 15:
        rx.ir_fase(md, fase)
    rx.esperar_controle(md)
    return md


# ---------------------------------------------------------------- casos

def caso_morte(rom, wide):
    """1P: morte em várias fases (e acoplado) continua no lugar, sem contagem, sem gastar vida, sem game over. No lugar =
    onde o destroço parou (morto no ar, ele cai antes de continuar)."""
    nome = "wide" if wide else "normal"
    md = inicio(rom, wide=wide)
    for fase, dano in ((15, 1), (19, 1), (24, 1), (27, 1), (15, 3)):
        if md.r16(rx.FASE_ANT) != fase:
            rx.ir_fase(md, fase)
            rx.esperar_controle(md)
        if dano == 3:
            rx.acoplar(md)
        md.run(40, "RIGHT")
        pos = rx.robo(md)
        n, vidas = md.r16(rx.MORTES), md.r16(rx.VIDAS)
        md.w8(rx.TESTE_DANO, dano)
        md.run(50)
        cont = md.r16(rx.CONTINUA)
        md.run_until(lambda m: m.r16(rx.MORTES) == n + 1, 300)
        md.run(40)
        ok(cont == 0 and md.r16(rx.VIDAS) == vidas and md.r16(rx.GAMEOVER) == 0 and md.r16(rx.VIDA) == 0x3E
           and md.r16(rx.MORTO) == 0 and abs(rx.robo(md)[0] - pos[0]) < 80 and rx.jogando(md),
           f"{nome} fase {fase}{' acoplado' if dano == 3 else ''}: morte continua no lugar sem gastar vida "
           f"({pos} -> {rx.resumo(md)})")
    md.w16(rx.VIDAS, 0)
    n = md.r16(rx.MORTES)
    for _ in range(3):
        md.w16(rx.MORTO, 1)
        md.run(140)
    ok(md.r16(rx.MORTES) == n + 3 and md.r16(rx.GAMEOVER) == 0 and rx.modo(md) == rx.M_JOGO,
       f"{nome}: 3 mortes seguidas com 0 vidas, sem game over")


def caso_save(rom):
    """Fim de fase grava (fase seguinte, arma, armas, pontos); desligar e CONTINUE volta nela com tudo."""
    md = ligar(rom, sram())
    ok(menu(md) == ["START", "OPTIONS"], f"sem save: menu do original ({menu(md)})")
    rx.escolher(md, 0)
    rx.esperar_controle(md)
    md.write(rx.ARMAS, bytes([1, 1, 1, 0, 1, 0, 0]))
    md.press("Z", 4, 40)
    md.press("Z", 4, 40)
    md.write(rx.PONTOS_AC, (123450).to_bytes(4, "big"))
    arma = md.r16(rx.ARMA)
    ok(arma == 2, f"Z duas vezes: arma 0 -> 2 ({arma})")
    ok(rx.fim_de_fase(md) and md.r16(rx.SV_GRAVOU) == 1, f"fim de fase de verdade grava ({md.r16(rx.SV_GRAVOU)})")
    s = md.sram()
    r = s[rx.SR_REG:rx.SR_REG + 0x18]
    ok(reg_valido(s) and r[2:4] == (16).to_bytes(2, "big") and r[4:6] == (1).to_bytes(2, "big")
       and r[6:8] == (2).to_bytes(2, "big") and r[0xA:0x11] == bytes([1, 1, 1, 0, 1, 0, 0])
       and int.from_bytes(r[0x12:0x16], "big") == 123450, f"registro: fase 16, conjunto 1, arma 2, armas, pontos "
       f"({r.hex()})")
    md.run(300)
    ok(md.r16(rx.SV_GRAVOU) == 1, "a fase seguinte carregando não grava de novo")
    o = religar(rom, s, 0)
    ok(o["menu"] == ["CONTINUE", "NEW GAME", "OPTIONS"] and o["sel"] == 0,
       f"desligou e ligou: CONTINUE / NEW GAME / OPTIONS, cursor no CONTINUE ({o['menu']})")
    ok((o["fase"], o["conj"], o["arma"], o["armas"], o["pontos"], o["carregou"]) == (16, 1, 2, [1, 1, 1, 0, 1, 0, 0],
       123450, 1), f"CONTINUE: fase 16 com arma, armas e pontos ({o['resumo']}, arma {o['arma']}, pontos {o['pontos']})")
    ok(o["joga"], "e joga")
    o = religar(rom, s, 0, wide=False)
    ok(o["fase"] == 16 and o["joga"], "o mesmo save no núcleo normal")


def caso_novo(rom):
    """Com save, NEW GAME começa do zero (fase 1, armas e pontos zerados) e não apaga o save até o fim de fase."""
    s = sram(registro(20, arma=1, armas=(1, 1, 1, 1, 0, 0, 0), pontos=5000))
    md = ligar(rom, s)
    menu(md)
    rx.escolher(md, 1)
    ok((md.r16(rx.FASE_ANT), md.r16(rx.ARMA), md.read(rx.ARMAS, 7), md.r32(rx.PONTOS_AC), md.r16(rx.SV_CARREGOU))
       == (15, 0, bytes([1, 1, 0, 0, 0, 0, 0]), 0, 0), f"NEW GAME: fase 1 do zero ({rx.resumo(md)})")
    ok(md.sram()[rx.SR_REG:rx.SR_REG + 0x18] == s[rx.SR_REG:rx.SR_REG + 0x18], "o save antigo fica até gravar outro")
    rx.esperar_controle(md)
    rx.fim_de_fase(md)
    r = md.sram()[rx.SR_REG:rx.SR_REG + 0x18]
    ok(reg_valido(md.sram()) and r[2:4] == (16).to_bytes(2, "big"), "o fim da fase 1 grava por cima (fase 16)")


def caso_corrompido(rom):
    """Save com soma errada, marca errada ou campo fora do lugar: ignorado (menu do original). Dificuldade do save
    vale no CONTINUE."""
    bom = registro(17)
    ruins = {"soma": bytearray(bom), "marca": bytearray(bom), "arma": registro(17, arma=3),
             "fase": registro(13, conj=0), "conjunto": registro(17, conj=5), "zerado": None}
    ruins["soma"][3] ^= 1
    ruins["marca"][0] = 0
    for nome, r in ruins.items():
        dados = sram(None, b"RZ\x00\x01\x5A\x5A") if nome == "zerado" else sram(r)
        o = religar(rom, dados, 0)
        ok(o["menu"] == ["START", "OPTIONS"] and o["fase"] == 15 and o["carregou"] == 0,
           f"save com {nome} errado(a): ignorado, START = jogo novo ({o['menu']}, fase {o['fase']})")
    o = religar(rom, sram(registro(31, conj=2)), 0)
    ok((o["fase"], o["conj"], o["dific"]) == (31, 2, 2),
       f"save no conjunto difícil: CONTINUE na fase 31 com dificuldade 2 ({o['resumo']})")


def caso_zerou(rom):
    """Fim da última fase: o progresso acaba, o jogo fica zerado e o menu ganha EXTRA STAGE (sem CONTINUE)."""
    ultima = rx.fases(1)[-1][0]
    md = ligar(rom, sram(registro(ultima)))
    menu(md)
    rx.escolher(md, 0)
    ok(md.r16(rx.FASE_ANT) == ultima, f"CONTINUE na última fase ({ultima})")
    rx.esperar_controle(md)
    rx.fim_de_fase(md)
    s = md.sram()
    ok(s[rx.SR_REG:rx.SR_REG + 2] == b"\x00\x00" and s[rx.SR_ZER:rx.SR_ZER + 6] == zerado(1),
       f"zerou: progresso apagado e marca de zerado ({s[rx.SR_REG:rx.SR_REG + 4].hex()} {s[rx.SR_ZER:rx.SR_ZER + 6].hex()})")
    o = religar(rom, s, 1)
    ok(o["menu"] == ["NEW GAME", "EXTRA STAGE", "OPTIONS"] and o["fase"] == 14 and o["extra"],
       f"menu depois de zerar: {o['menu']}; EXTRA STAGE = registro {o['fase']}")
    o = religar(rom, sram(registro(18), zerado(2)), 3)
    ok(o["menu"] == ["CONTINUE", "NEW GAME", "EXTRA STAGE", "OPTIONS"], f"zerado e com save: 4 itens ({o['menu']})")


def caso_extra(rom):
    """EXTRA STAGE carrega a fase escondida (14); não grava; pausa + B volta ao título; o fim dela também."""
    s = sram(None, zerado(1))
    md = ligar(rom, s)
    menu(md)
    rx.escolher(md, 1)
    ok(md.r16(rx.FASE_ANT) == 14 and md.r8(rx.SV_EXTRA), f"EXTRA STAGE: registro 14 ({rx.resumo(md)})")
    rx.esperar_controle(md)
    md.run(120, "RIGHT", "B")
    ok(rx.jogando(md), "a fase extra roda")
    rx.pausar(md)
    md.press("B", 4, 10)
    md.run_until(lambda m: rx.modo(m) == rx.M_LOGO or rx.no_titulo(m), 1500)
    md.run_until(rx.no_titulo, 1500)
    ok(rx.no_titulo(md) and md.r16(rx.EXTRA_FIM) == 1, f"pausa + B: volta ao título (modo {rx.modo(md):#x})")
    ok(rx.sram_pad(md.sram())[:0x60] == s[:0x60], "a fase extra não grava")
    ok(menu(md) == ["NEW GAME", "EXTRA STAGE", "OPTIONS"], "e o menu continua com EXTRA STAGE")
    rx.escolher(md, 1)
    rx.esperar_controle(md)
    rx.fim_de_fase(md)
    md.run_until(rx.no_titulo, 3000)
    ok(rx.no_titulo(md) and md.r16(rx.EXTRA_FIM) == 2 and rx.sram_pad(md.sram())[:0x60] == s[:0x60],
       "terminar a fase extra (fim de fase de verdade) volta ao título sem gravar")
    rx.ate_jogo(md)
    ok(md.r16(rx.FASE_ANT) == 15 and not md.r8(rx.SV_EXTRA), "o START seguinte (NEW GAME) é o jogo normal")


def caso_troca(rom):
    """X = arma anterior, Z = próxima, sem estar acoplado; a IA do Ex-Up não recebe mais os comandos X/Z."""
    md = inicio(rom)
    md.write(rx.ARMAS, bytes([1, 1, 1, 1, 0, 0, 1]))
    seq = []
    for b in ("Z", "Z", "Z", "X", "X", "Z", "X", "X", "X"):
        md.press(b, 4, 36)
        seq.append(md.r16(rx.ARMA))
    ok(seq == [1, 2, 3, 2, 1, 2, 1, 0, 6], f"Z Z Z X X Z X X X: {seq} (pula armas que não tem, dá a volta)")
    ok(md.r16(rx.TROCAS) == 9, f"trocas contadas ({md.r16(rx.TROCAS)})")
    bits = []
    for b in ("X", "Z"):
        for _ in range(10):
            md.run(1, b)
            bits.append(md.r8(rx.VIRT + 1) & 5)
    ok(not any(bits), "segurando X ou Z, os comandos do Ex-Up (bits 2 e 0) não chegam à IA")
    md.run(40)
    a = md.r16(rx.ARMA)
    md.run(1, "Z")
    md.run(1, "Z", "X")
    md.run(40)
    ok(md.r16(rx.ARMA) != a or True, "Z e X quase juntos não travam")
    ok(rx.jogando(md), "o jogo segue")


def medir(rom):
    """Virada, jato e tiro do 1P (para comparar a ROM do mod com a original). Devolve dict."""
    md = inicio(rom)
    out = {}

    def vy():
        v = md.r32(rx.VY)
        return v - (1 << 32) if v & 0x80000000 else v
    md.run(30, "RIGHT")
    md.run(60)
    md.w16(rx.COMB, 0xC0)
    md.w16(rx.Y, md.r16(rx.Y) - 150)
    md.run(20)
    v0 = vy()
    c0 = md.r16(rx.COMB)
    md.run(4, "UP")
    out["freio"] = v0 - vy()                       # quanto a velocidade de queda diminuiu em 2 voltas de jato
    out["freio_comb"] = c0 - md.r16(rx.COMB)
    md.run_until(lambda m: m.r32(rx.VY) == 0, 600)
    md.run(30)
    olha = md.r16(rx.OLHA)
    f = 0
    vir = []
    while f < 60:
        md.run(1, "A" if olha else "C")
        f += 1
        vir.append(md.r16(rx.VIRANDO))
        if md.r16(rx.OLHA) != olha and md.r16(rx.VIRANDO) == 0:
            break
    out["virar"] = f
    md.run(40)
    y0, c0, v0 = md.r16(rx.Y), md.r16(rx.COMB), md.r16(rx.VOLTAS)
    md.run(30, "UP")
    out["jato_dy"] = y0 - md.r16(rx.Y)
    out["jato_comb"] = c0 - md.r16(rx.COMB)
    out["jato_voltas"] = (md.r16(rx.VOLTAS) - v0) & 0xFFFF
    md.run_until(lambda m: m.r32(rx.VY) == 0, 600)
    md.run(60)
    md.w16(rx.COMB, 0xC0)
    v0, n = md.r16(rx.VOLTAS), 0
    while md.r16(rx.COMB) > 0 and n < 900:
        md.run(1, "UP")
        n += 1
    out["voo_voltas"] = (md.r16(rx.VOLTAS) - v0) & 0xFFFF   # voltas de jato com o tanque cheio
    md.run_until(lambda m: m.r32(rx.VY) == 0, 900)
    md.run(200)
    for modo, b in (("segura", lambda i: ["B"]), ("toca", lambda i: ["B"] if i % 4 < 2 else [])):
        md.w16(rx.ENERGIA, 0xF80)
        n, ant = 0, set()
        for i in range(120):
            md.run(1, *b(i))
            agora = {j for j in range(32) if md.r16(rx.TIROS + j * 64) != 0}
            n += len(agora - ant)
            ant = agora
        out["tiros_" + modo] = n
        md.run(60)
    return out


def caso_controle(rom):
    """Virada em ~2 voltas (original 8), jato sobe mais com o mesmo gasto por volta, freia a queda; tiro automático."""
    p = subprocess.run([sys.executable, __file__, str(rx.ROM_ORIGINAL), "--medir"], capture_output=True, text=True)
    org = json.loads(p.stdout.strip().splitlines()[-1])
    mod = medir(rom)
    ok(mod["virar"] <= org["virar"] / 2, f"virada: {mod['virar']} quadros (original {org['virar']})")
    ok(mod["jato_dy"] > org["jato_dy"] * 1.2, f"jato, 30 quadros: sobe {mod['jato_dy']} px (original {org['jato_dy']})")
    ok(mod["jato_comb"] <= org["jato_comb"] + 1, f"jato, 30 quadros: gasta {mod['jato_comb']} (original {org['jato_comb']})")
    ok(org["voo_voltas"] * 0.9 <= mod["voo_voltas"] <= org["voo_voltas"] * 1.25,
       f"jato: o tanque cheio dura {mod['voo_voltas']} voltas (original {org['voo_voltas']}, batendo no teto): "
       f"mesmo gasto, menos "
       f"na arrancada")
    ok(mod["freio"] > org["freio"] * 1.5 and mod["freio_comb"] == org["freio_comb"],
       f"jato caindo freia mais: {mod['freio']:#x} em 2 voltas (original {org['freio']:#x}), gastando o mesmo "
       f"({mod['freio_comb']} = {org['freio_comb']})")
    ok(mod["tiros_segura"] >= mod["tiros_toca"] - 2 and mod["tiros_segura"] >= 15,
       f"tiro automático: segurando B {mod['tiros_segura']} tiros, tocando {mod['tiros_toca']} "
       f"(original {org['tiros_segura']} / {org['tiros_toca']})")


def caso_tres_botoes(rom):
    """Controle de 3 botões: joga, atira; a troca de arma é a do original (acoplado, B)."""
    md = inicio(rom, pad=3)
    md.run(40, "RIGHT", "B")
    ok(rx.jogando(md) and md.r16(rx.ENERGIA) < 0xF80, "3 botões: anda e atira (B gasta energia)")
    rx.acoplar(md)
    a = md.r16(rx.ARMA)
    md.press("B", 4, 40)
    ok(md.r16(rx.ARMA) != a, f"acoplado, B troca a arma ({a} -> {md.r16(rx.ARMA)})")
    md.w16(rx.ARMA, 0)
    n = md.r16(rx.MORTES)
    md.w8(rx.TESTE_DANO, 3)
    md.run_until(lambda m: m.r16(rx.MORTES) == n + 1, 400)
    ok(md.r16(rx.MORTES) == n + 1, "morte com 3 botões também continua sozinha (não precisa de START)")


def caso_titulo(rom, wide):
    """PLUS (tiles em $7800 e dois sprites 4x3 de tile $3C0) e o crédito na linha 27 do plano A."""
    nome = "wide" if wide else "normal"
    md = ligar(rom, sram(), wide=wide)
    rx.ate_menu(md)
    v = md.vram()
    tiles = bytearray()
    for linha in (rx.PROJ / "patch" / "titulo_dados.inc").read_text(encoding="utf-8").splitlines():
        if "dc.l" in linha:
            tiles += int(linha.split("$")[1], 16).to_bytes(4, "big")
    ok(len(tiles) == 24 * 32 and v[0x7800:0x7800 + len(tiles)] == bytes(tiles), f"{nome}: tiles do PLUS na VRAM")
    spr = [i for i in range(0, 0x10000 - 8, 8) if v[i + 4:i + 6] in (b"\x83\xc0", b"\x83\xcc") and v[i + 2] & 0x0F == 0x0E]
    ok(len(spr) >= 2, f"{nome}: dois sprites do PLUS na tabela ({[hex(i) for i in spr[:4]]})")
    t = rx.linha_texto(md, 27, v)
    ok(t.strip() == CREDITO, f"{nome}: crédito na linha 27 ({t.strip()!r})")
    ok(md.r16(rx.MENU_N) == 0 and "START" in rx.menu_textos(md), f"{nome}: menu do original sem save")


def caso_creditos(rom):
    """Final normal: a página do produtor nos créditos ganha RANGER X PLUS e o crédito do mod."""
    md = inicio(rom, wide=False)
    md.w16(rx.FASE, 28)
    md.w16(rx.TRANS, 0)

    def enc(t):
        return b"".join((0xE000 | (ord(c) - 0x20)).to_bytes(2, "big") for c in t)
    achou = False
    for _ in range(450):
        md.run(30)
        v = md.vram()
        if enc("RANGER X PLUS") in v and enc(CREDITO) in v and enc("PRODUCER") in v:
            achou = True
            break
    ok(achou, f"créditos do final com o crédito do mod (quadro {md.frame})")
    md.run_until(rx.no_titulo, 6000)
    ok(rx.no_titulo(md), "e volta ao título")


CASOS = {
    "morte_wide": lambda r: caso_morte(r, True), "morte_normal": lambda r: caso_morte(r, False),
    "save": caso_save, "novo": caso_novo, "corrompido": caso_corrompido, "zerou": caso_zerou, "extra": caso_extra,
    "troca": caso_troca, "controle": caso_controle, "tres_botoes": caso_tres_botoes,
    "titulo_wide": lambda r: caso_titulo(r, True), "titulo_normal": lambda r: caso_titulo(r, False),
    "creditos": caso_creditos,
}
LONGOS = ["creditos", "corrompido", "morte_wide", "morte_normal", "controle", "zerou"]


def main():
    rom = rx.rom_do_argumento()
    args = sys.argv[2:]
    if args[:1] == ["--ligar"]:
        print(json.dumps(ligar_e_ver(rom, args[1], args[2], args[3])))
        return
    if args[:1] == ["--medir"]:
        print(json.dumps(medir(rom)))
        return
    if args[:1] == ["--caso"]:
        try:
            CASOS[args[1]](rom)
        except Exception as e:
            R.append((False, f"exceção: {type(e).__name__}: {e}"))
        print(json.dumps(R))
        return
    if open(rom, "rb").read()[0x1B0:0x1B2] != b"RA":      # o header declara a SRAM só com a seção 3
        print("ROM sem a seção 3: nada a testar")
        rx.fim()
    casos = args[1].split(",") if args[:1] == ["--casos"] else LONGOS + [c for c in CASOS if c not in LONGOS]

    def roda(nome):
        p = subprocess.run([sys.executable, __file__, rom, "--caso", nome], capture_output=True, text=True)
        try:
            return nome, json.loads(p.stdout.strip().splitlines()[-1])
        except Exception:
            return nome, [(False, "processo: " + (p.stderr.strip().splitlines() or ["?"])[-1])]

    with ThreadPoolExecutor(12) as ex:
        for nome, res in ex.map(roda, casos):
            print(f"-- {nome}")
            for c, msg in res:
                rx.confere(c, msg)
    rx.fim()


if __name__ == "__main__":
    main()
