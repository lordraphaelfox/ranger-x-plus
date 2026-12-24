"""Seção 2: co-op, o P2 pilota o Ex-Up (patch/coop.asm). Cada caso roda num processo (um MD por processo), 12 juntos.

Precisa do build de teste (-D TESTE=1, o que o --testar monta): o dano e a morte usam as rotinas do próprio jogo
(DanoRobo $A3B6, DanoAcoplado $A48E) chamadas pelo gatilho TESTE_DANO ($FFF86C), que só existe nesse build.
A comparação "sem P2 = original" monta a mesma ROM com -D SEM_COOP=1 e compara a RAM volta a volta.

    python teste_coop.py ROM [--casos entra,ocio,...] [--caso NOME]
"""
import json
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import rx
from rx import s16

R = []


def ok(cond, msg):
    R.append((bool(cond), msg))
    return cond


def tiros_p2(md, tipo):
    """Projéteis vivos do tipo dado ($FFCCA4, 32 x $40)."""
    return sum(1 for i in range(32) if md.r16(rx.TIROS + i * 64) == tipo)


def inicio(rom, fase=15, wide=True):
    md = rx.abrir(rom, wide=wide)
    rx.ate_jogo(md)
    if fase != 15:
        rx.ir_fase(md, fase)
    rx.esperar_controle(md)
    return md


# ---------------------------------------------------------------- casos

def caso_entra(rom):
    """START no controle 2 entra e sai; sem fase com Ex-Up (26) não entra; o jogo não pausa."""
    md = inicio(rom)
    ok(md.r8(rx.P2_ON) == 0, "começa sem P2")
    v = md.r16(rx.VOLTAS)
    md.press("2:START", 4, 10)
    ok(md.r8(rx.P2_ON), "START no controle 2: P2 entra")
    ok(md.r16(rx.VOLTAS) != v, "o START do controle 2 não pausa o jogo")
    x = md.r16(rx.EX_X)
    md.run(60, "2:RIGHT")
    ok(md.r16(rx.EX_X) > x + 100, f"direcional anda com a moto (x {x} -> {md.r16(rx.EX_X)})")
    rob = rx.robo(md)
    ok(rob == (128, 168) or abs(rob[0] - 128) < 4, f"o robô fica parado sem o controle 1 ({rob})")
    md.run(60, "2:LEFT")
    lado = md.r16(rx.EX_LADO)
    md.press("2:A", 4, 6)
    ok(md.r16(rx.EX_LADO) != lado, "A vira a moto")
    md.press("2:START", 4, 10)
    ok(md.r8(rx.P2_ON) == 0, "START de novo: volta para a IA")
    rx.ir_fase(md, 26)
    md.run(100)
    md.press("2:START", 4, 10)
    ok(md.r8(rx.P2_ON) == 0, "fase 26 (sem Ex-Up): o P2 não entra")
    return md


def caso_ocio(rom):
    """30 s sem tocar no controle 2: volta para a IA. Pausado não conta."""
    md = inicio(rom)
    rx.p2_entrar(md)
    md.run(1700)
    ok(md.r8(rx.P2_ON), f"1700 quadros parado: ainda no controle (ócio {md.r16(rx.P2_OCIO)})")
    md.run(1, "2:B")
    md.run(1700)
    ok(md.r8(rx.P2_ON), "tocar no controle zera a contagem")
    md.run(160)
    ok(md.r8(rx.P2_ON) == 0, f"30 s (1800 quadros) sem tocar: P2 sai (ócio {md.r16(rx.P2_OCIO)})")


def caso_tiro(rom):
    """B atira a arma do Ex-Up, sem gastar a energia do robô."""
    md = inicio(rom)
    rx.p2_entrar(md)
    e = md.r16(rx.ENERGIA)
    vistos = 0
    for i in range(40):
        md.run(2, "2:B")
        vistos = max(vistos, tiros_p2(md, 1))
    ok(vistos >= 2, f"B atira (até {vistos} tiros do Ex-Up no ar)")
    ok(md.r16(rx.ENERGIA) == e, f"energia do robô intacta ({e:#x} -> {md.r16(rx.ENERGIA):#x})")


def caso_paira(rom):
    """C pula; segurar C paira gastando a barra; no chão a barra enche."""
    md = inicio(rom)
    rx.p2_entrar(md)
    md.run(30)
    y0 = md.r16(rx.EX_Y)
    md.press("2:C", 2, 0)
    ymin = y0
    for i in range(12):
        md.run(2)
        ymin = min(ymin, md.r16(rx.EX_Y))
    pulo = y0 - ymin
    ok(md.r8(rx.P2_PULA) >= 1 and pulo > 16, f"C pula ({pulo} px)")
    md.run(150)
    b0 = md.r16(rx.P2_BARRA)
    ymin = y0
    for i in range(30):
        md.run(2, "2:C")
        ymin = min(ymin, md.r16(rx.EX_Y))
    paira = y0 - ymin
    ok(paira > pulo + 20, f"segurar C sobe mais que o pulo ({paira} px x {pulo})")
    b1 = md.r16(rx.P2_BARRA)
    ok(b1 < b0, f"pairar gasta a barra ({b0} -> {b1})")
    for i in range(60):
        md.run(2, "2:C")
    ok(md.r16(rx.P2_BARRA) == 0, "barra vazia")
    md.run(90)
    y_vazia = md.r16(rx.EX_Y)
    ok(abs(y_vazia - y0) < 12, f"sem barra a moto desce ao chão (y {y_vazia}, chão {y0})")
    md.run(120)
    ok(md.r16(rx.P2_BARRA) > b1, f"no chão a barra enche ({md.r16(rx.P2_BARRA)})")


def caso_teleporte(rom):
    """Os dois esticados em paredes opostas da vista: a moto volta para o robô."""
    md = inicio(rom)
    rx.p2_entrar(md)
    md.run(400, "2:LEFT")
    ok(md.r16(rx.P2_TELE) == 0, "encostar sozinho na parede (o robô no meio da vista) não teleporta")
    tele = None
    for i in range(400):
        md.run(2, "RIGHT", "2:LEFT")
        if md.r16(rx.P2_TELE):
            tele = i
            break
    ok(tele is not None, f"robô na borda direita e moto presa na esquerda: teleporte (volta {tele})")
    ok(abs(md.r16(rx.EX_X) - md.r16(rx.X)) < 40, f"a moto aparece no robô (moto {md.r16(rx.EX_X)}, robô {md.r16(rx.X)})")
    md.w16(rx.EX_Y, md.r16(0xFFC090) + 400)
    md.run(60)
    ok(md.r16(rx.P2_TELE) == 2, f"fora da vista por baixo: teleporte em ~1 s ({md.r16(rx.P2_TELE)})")


def caso_camera(rom):
    """Câmera no meio dos dois; a borda da vista é parede para os dois."""
    md = inicio(rom)
    rx.p2_entrar(md)
    m = md.r16(0xFFF704)
    for i in range(120):
        md.run(2, "2:RIGHT")
    ex, rob = md.r16(rx.EX_X), md.r16(rx.X)
    cx = s16(md.r16(rx.CAM_X))
    ok(ex - rob > 150, f"a moto se afasta para a direita (moto {ex}, robô {rob})")
    meio = (ex + rob) // 2 - 160
    ok(abs(cx - meio) <= 40, f"câmera no meio dos dois (câm. {cx}, meio-160 {meio})")
    ok(rob - cx >= -m - 4, f"o robô continua na vista (tela x {rob - cx}, margem {m})")
    ok(ex - cx <= 320 + m, f"a moto não passa da borda direita (tela x {ex - cx}, margem {m})")
    for i in range(200):
        md.run(2, "LEFT", "2:RIGHT")
    rob = md.r16(rx.X)
    cx = s16(md.r16(rx.CAM_X))
    ok(rob - cx >= -m - 4 and md.r16(rx.EX_X) - cx <= 320 + m + 8,
       f"os dois puxando para lados opostos: ninguém sai da vista (robô {rob - cx}, moto {md.r16(rx.EX_X) - cx})")


def caso_atirador(rom):
    """Acoplados: P1 dirige, o direcional do P2 mira em 8 direções, tiro automático, sem gastar energia."""
    md = inicio(rom)
    rx.p2_entrar(md)
    ok(rx.acoplar(md) == 3, "acoplado com o P2 no controle")
    e = md.r16(rx.ENERGIA)
    t0 = md.r16(rx.P2_TIROS)
    dirs = {("UP",): 0x00, ("UP", "RIGHT"): 0x20, ("RIGHT",): 0x40, ("DOWN", "RIGHT"): 0x60,
            ("DOWN",): 0x80, ("DOWN", "LEFT"): 0xA0, ("LEFT",): 0xC0, ("UP", "LEFT"): 0xE0}
    certas = []
    for d, ang in dirs.items():
        md.run(12, *["2:" + x for x in d])
        if md.r16(rx.P2_MIRA) == ang:
            certas.append(ang)
    ok(len(certas) == 8, f"8 direções de mira ({[hex(a) for a in certas]})")
    md.run(12, "2:LEFT")
    md.run(12, "2:B", "2:RIGHT")
    ok(md.r16(rx.P2_MIRA) == 0xC0, "B segura a mira travada")
    md.run(60)
    n = (md.r16(rx.P2_TIROS) - t0) & 0xFFFF
    ok(n >= 15, f"tiro automático do atirador ({n} tiros em ~200 quadros)")
    ok(md.r16(rx.ENERGIA) == e, "energia do robô intacta")
    x0 = md.r16(rx.X)
    md.run(60, "RIGHT")
    ok(md.r16(rx.X) > x0 + 40, f"o P1 dirige o veículo ({x0} -> {md.r16(rx.X)})")


def caso_plataforma(rom):
    """Plataforma voadora (19-23): o P2 a move nos 2 eixos sem levar o robô e atira com B."""
    md = inicio(rom, 19)
    ok(rx.p2_entrar(md), "P2 entra na fase da plataforma")
    x0, y0 = md.r16(rx.VOA_X), md.r16(rx.VOA_Y)
    md.run(40, "2:UP", "2:RIGHT")
    x1, y1 = md.r16(rx.VOA_X), md.r16(rx.VOA_Y)
    ok(x1 > x0 + 20 and y1 < y0 - 20, f"direcional move a plataforma nos 2 eixos ({x0},{y0} -> {x1},{y1})")
    md.run(40, "2:DOWN", "2:LEFT")
    ok(md.r16(rx.VOA_Y) > y1 and md.r16(rx.VOA_X) < x1, "e de volta")
    t0 = md.r16(rx.P2_TIROS)
    e = md.r16(rx.ENERGIA)
    md.run(60, "2:B")
    ok(md.r16(rx.P2_TIROS) != t0, f"B atira da plataforma ({(md.r16(rx.P2_TIROS) - t0) & 0xFFFF})")
    ok(md.r16(rx.ENERGIA) == e, "energia do robô intacta")
    md.press("2:START", 4, 10)
    md.run(120)
    ok(abs(md.r16(rx.VOA_X) - md.r16(rx.X)) < 24, "sem P2 a plataforma volta a seguir o robô")


def caso_morte(rom):
    """Robô cai: destroço parado piscando; a moto perto 1,5 s revive. Moto cai: o robô perto revive.
    Os dois caídos: continua no lugar, sem perder vida."""
    md = inicio(rom)
    rx.p2_entrar(md)
    md.run(40, "2:RIGHT")
    vidas = md.r16(rx.VIDAS)
    md.w8(rx.TESTE_DANO, 1)
    md.run(80)
    pos = rx.robo(md)
    ok(md.r8(rx.R_CAIDO) and md.r16(rx.VIDA) == 0, "robô morto com o P2 vivo: vira destroço")
    ok(md.r16(rx.CONTINUA) == 0 and md.r16(rx.MORTO) == 15, f"sem a contagem de continuar (morto {md.r16(rx.MORTO)})")
    md.run(60, "RIGHT")
    ok(rx.robo(md) == pos, "o destroço fica parado")
    for i in range(80):
        dx = md.r16(rx.X) - md.r16(rx.EX_X)
        md.run(2, "2:RIGHT" if dx > 4 else ("2:LEFT" if dx < -4 else "2:B"))
        if not md.r8(rx.R_CAIDO):
            break
    ok(not md.r8(rx.R_CAIDO) and md.r16(rx.VIDA) == 0x3E, f"a moto perto revive o robô (vida {md.r16(rx.VIDA)})")
    ok(md.r16(rx.P2_REVS) >> 8 == 1 and md.r16(rx.VIDAS) == vidas, "reviveu sem gastar vida")
    md.run(100)
    md.w8(rx.TESTE_DANO, 2)
    md.run(10)
    ok(md.r8(rx.P2_CAIDO) and md.r16(rx.VIDA_EX) == 0, "moto do P2 destruída: destroço")
    x = md.r16(rx.EX_X)
    md.run(40, "2:RIGHT")
    ok(md.r16(rx.EX_X) == x, "a moto caída não anda")
    for i in range(80):
        dx = md.r16(rx.EX_X) - md.r16(rx.X)
        md.run(2, "RIGHT" if dx > 4 else ("LEFT" if dx < -4 else "C"))
        if not md.r8(rx.P2_CAIDO):
            break
    ok(not md.r8(rx.P2_CAIDO) and md.r16(rx.VIDA_EX) == 0x3E, "o robô perto revive a moto")
    md.run(100)
    c0 = md.r16(rx.P2_CKPT)
    md.w8(rx.TESTE_DANO, 2)
    md.run(6)
    md.w8(rx.TESTE_DANO, 1)
    md.run(80)
    ok(md.r16(rx.P2_CKPT) == c0 + 1, "os dois caídos: volta ao ponto (continua no lugar)")
    ok(md.r16(rx.VIDAS) == vidas and md.r16(rx.VIDA) == 0x3E and md.r16(rx.VIDA_EX) == 0x3E
       and md.r16(rx.GAMEOVER) == 0, f"sem perder vida, os dois inteiros ({rx.resumo(md)})")
    rx.acoplar(md)
    c0 = md.r16(rx.P2_CKPT)
    md.w8(rx.TESTE_DANO, 3)
    md.run(80)
    ok(md.r16(rx.P2_CKPT) == c0 + 1 and md.r16(rx.VIDAS) == vidas, "veículo acoplado destruído: volta ao ponto, sem vida")
    md.run(100)
    ok(rx.jogando(md), "o jogo segue")


def caso_morte_solo(rom):
    """Sem P2 a morte é a do 1P: no original (ou -D SEM_EXTRAS), contagem de continuar e uma vida a menos; com a
    seção 3, continua sozinho no lugar sem gastar vida."""
    md = inicio(rom)
    vidas = md.r16(rx.VIDAS)
    md.w8(rx.TESTE_DANO, 1)
    if rx.tem_extras(md):
        n = md.r16(rx.MORTES)
        md.run(80)
        ok(not md.r8(rx.R_CAIDO) and md.r16(rx.CONTINUA) == 0, "sem P2: sem destroço e sem contagem de continuar")
        md.run_until(lambda m: m.r16(rx.MORTES) == n + 1, 200)
        md.run(30)
        ok(md.r16(rx.VIDAS) == vidas and md.r16(rx.P2_CKPT) == 0 and md.r16(rx.VIDA) == 0x3E,
           f"continua no lugar sem gastar vida ({rx.resumo(md)})")
        return
    md.run(80)
    ok(not md.r8(rx.R_CAIDO) and md.r16(rx.CONTINUA) > 0, f"sem P2: contagem de continuar ({md.r16(rx.CONTINUA)})")
    md.run(30, "START")
    md.run(100)
    ok(md.r16(rx.VIDAS) == vidas - 1 and md.r16(rx.P2_CKPT) == 0, f"e gasta uma vida ({vidas} -> {md.r16(rx.VIDAS)})")


def caso_hud(rom):
    """Tiles do HUD do P2 na VRAM (tile $6E0) e sprites dele na tabela."""
    md = inicio(rom)
    rx.p2_entrar(md)
    md.run(20)
    vram = md.vram()
    vazio = all(b == 0 for b in vram[0x6E0 * 32:0x6E0 * 32 + 32])
    ok(not vazio, "tiles do P2 carregados em $DC00")
    md.press("2:START", 4, 10)


def caso_igual(rom, rom_sem):
    """Sem P2, o jogo é o mesmo da ROM sem a seção 2: RAM volta a volta (fora a RAM do mod, a pilha e os contadores
    de V-int), trajetória do Ex-Up e câmera. A 400% para as fotos caírem sempre entre duas voltas."""
    res = {}
    for nome, r in (("com", rom), ("sem", rom_sem)):
        p = subprocess.run([sys.executable, __file__, r, "--trilha", "15,19,24"], capture_output=True, text=True)
        res[nome] = json.loads(p.stdout.strip().splitlines()[-1])
    for fase in res["com"]:
        a, b = res["com"][fase], res["sem"][fase]
        dif = [k for k in a if a[k] != b.get(k)]
        ok(len(a) > 200 and not dif, f"fase {fase}: sem P2 = sem a seção 2 em {len(a)} voltas (diferem {dif[:3]})")


def trilha(rom, fases):
    import hashlib
    md = rx.abrir(rom, oc=400)
    rx.ate_jogo(md)
    out = {}
    ign = [(0xC08C, 0xC090), (0xC252, 0xC254), (0xC258, 0xC25A), (0xF800, 0xF900), (0xFC00, 0x10000)]
    for fase in fases:
        rx.ir_fase(md, fase)
        rnd = random.Random(fase)
        v0 = md.r16(rx.VOLTAS)
        t = {}
        while True:
            v = (md.r16(rx.VOLTAS) - v0) & 0xFFFF
            if v >= 300:
                break
            b = [x for x, p in (("RIGHT", .7), ("B", .5), ("UP", .2)) if rnd.random() < p]
            if rnd.random() < .05:
                b.append(rnd.choice(["A", "C", "DOWN", "X", "Z"]))
            md.w16(rx.VIDA, 0x3E)
            md.run(1, *b)
            v2 = (md.r16(rx.VOLTAS) - v0) & 0xFFFF
            if v2 != v:
                ram = bytearray(md.ram())
                for a, z in ign:
                    ram[a:z] = bytes(z - a)
                t[v2] = [hashlib.md5(ram).hexdigest()[:12], md.r16(rx.EX_X), md.r16(rx.EX_Y), md.r16(rx.CAM_X)]
        out[fase] = t
    print(json.dumps(out))


def caso_tres_botoes(rom):
    """Controle de 3 botões nas duas portas: o P2 entra, anda e atira."""
    md = rx.abrir(rom, pad=3)
    rx.ate_jogo(md)
    rx.esperar_controle(md)
    ok(rx.p2_entrar(md), "P2 entra com controle de 3 botões")
    x = md.r16(rx.EX_X)
    md.run(40, "2:RIGHT", "2:B")
    ok(md.r16(rx.EX_X) > x + 50, "anda")


def caso_fases(rom, wide):
    """Todas as fases com o P2 jogando ao acaso, sem crash (a velocidade fica no teste_velocidade)."""
    md = rx.abrir(rom, wide=wide)
    rx.ate_jogo(md)
    for reg, _ in rx.fases(1):
        rx.ir_fase(md, reg)
        md.run(100)
        r = rx.jogar_e_medir(md, 900, semente=reg + 100, p2=True)
        ok(not r["crash"], f"{'wide' if wide else 'normal'} fase {reg} com P2: sem crash {r['crash'] or ''}")


CASOS = {
    "entra": caso_entra, "ocio": caso_ocio, "tiro": caso_tiro, "paira": caso_paira, "teleporte": caso_teleporte,
    "camera": caso_camera, "atirador": caso_atirador, "plataforma": caso_plataforma, "morte": caso_morte,
    "morte_solo": caso_morte_solo, "hud": caso_hud, "tres_botoes": caso_tres_botoes,
    "fases_wide": lambda r: caso_fases(r, True), "fases_normal": lambda r: caso_fases(r, False),
}


def montar_sem():
    saida = rx.PROJ / "build" / "teste_semcoop.bin"
    cmd = [sys.executable, str(rx.RAIZ / "ferramentas" / "mdpatch.py"), str(rx.PROJ), "-o", str(saida),
           "-D", "TESTE=1", "-D", "SEM_COOP=1"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stdout[-800:] + r.stderr[-800:])
    return str(saida)


def main():
    rom = rx.rom_do_argumento()
    args = sys.argv[2:]
    if args[:1] == ["--trilha"]:
        return trilha(rom, [int(x) for x in args[1].split(",")])
    if args[:1] == ["--caso"]:
        nome = args[1]
        try:
            if nome == "igual":
                caso_igual(rom, args[2])
            else:
                CASOS[nome](rom)
        except Exception as e:
            R.append((False, f"exceção: {type(e).__name__}: {e}"))
        print(json.dumps(R))
        return
    if rx.ROMB and open(rom, "rb").read() == rx.ROMB:
        print("ROM original: não há co-op para testar")
        rx.fim()
    casos = list(CASOS)
    if args[:1] == ["--casos"]:
        casos = args[1].split(",")
    else:
        casos = ["fases_wide", "fases_normal", "igual"] + [c for c in casos if not c.startswith("fases")]
    sem = montar_sem() if "igual" in casos else None

    def roda(nome):
        cmd = [sys.executable, __file__, rom, "--caso", nome] + ([sem] if nome == "igual" else [])
        p = subprocess.run(cmd, capture_output=True, text=True)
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
