"""v0.3: 60 quadros/s na tela por quadro intermediário (patch/interpola.asm). Cada caso num processo, 12 juntos.

Lê a cada quadro a rolagem da VDP (H-scroll das 224 linhas, VSRAM) e a SAT da VRAM (savestate). "Quadro do meio" =
o contador do mod ($FFF8CC) subiu nesse quadro; o anterior mostra a volta N-1 e o seguinte a volta N.
- ritmo_<núcleo>_<fase>: a 400% (o laço acaba antes da V-int do meio), andando: rolagem e sprites mudam a cada quadro
  (60/s; a v0.2, -D SEM_INTERP=1, muda 30/s), cada valor do meio fica entre o anterior e o seguinte (estritamente quando
  eles diferem 2 px ou mais), salto (> 64 px) nunca é interpolado, a SAT do meio é a da volta N com as peças a meio
  passo, e as peças pareadas por tile ficam entre as posições de N-1 e N.
- planos_<fase>: jogo ao acaso; os planos A e B na tela larga conferem com o mapa da RAM também nos quadros do meio
  (o streamer acompanha a rolagem interpolada).
- saltos: troca de fase pelo fim de fase de verdade, morte e continuar, teleporte do P2: nenhum quadro do meio com
  valor fora do anterior/seguinte, e o primeiro quadro de uma fase nova não é interpolado.
- pausa: na pausa nada se mexe (nem rolagem nem sprites) e não há quadro do meio; título e menu: nenhum.
- tempo: a RAM do jogo volta a volta é a da v0.2 (mesma ROM com -D SEM_INTERP=1), a 400%, com e sem o P2.
- custo: linhas gastas pelo preparo (build de teste) e a fração de voltas com quadro do meio a 100% e a 400%.

    python teste_interpola.py ROM [--casos a,b] [--caso NOME]
"""
import json
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import rx
import wide

R = []
MEIOS, PULOS, TARDE, SPR, SPRN = 0xFFF8CC, 0xFFF8CE, 0xFFF8D0, 0xFFF8D2, 0xFFF8D4
LIN, LINS, NLIN, MAGICO, DESL = 0xFFF8D6, 0xFFF8D8, 0xFFF8DC, 0xFFF8DE, 0xFFF8CA
FORA, FORAL = 0xFFF8E0, 0xFFF8E2
LIMH, LIMS = 64, 48
FASES = [r for r, _ in rx.fases(1)]


def ok(cond, msg):
    R.append((bool(cond), msg))
    return cond


def sx(v, bits=10):
    v &= (1 << bits) - 1
    return v - (1 << bits) if v >= 1 << (bits - 1) else v


class Foto:
    """Rolagem e SAT da VDP no fim do quadro, e o contador de quadros do meio."""

    def __init__(self, md):
        e = wide.Estado(md)
        self.meios = e.r16(MEIOS)
        self.vs = [e.vsram[0], e.vsram[1]]
        base = (e.regs[13] & 0x3F) << 10
        self.modo = e.regs[11] & 3
        n = 1 if self.modo == 0 else 224
        self.hs = [e.vw(base + y * 4 + q) for y in range(n) for q in (0, 2)]
        self.sat = wide.sprites_vram(e)
        self.voltas = e.r16(rx.VOLTAS)
        self.cam = (e.r16(rx.CAM_X), e.r16(rx.CAM_Y))
        self.fase = e.r16(rx.FASE_ANT)

    def valores(self):
        return [("vs", i, v) for i, v in enumerate(self.vs)] + [("hs", i, v) for i, v in enumerate(self.hs)]


def confere_meio(a, m, b, st):
    """a = quadro anterior (N-1), m = do meio, b = seguinte (N). Soma em st."""
    if len(a.hs) != len(m.hs) or len(m.hs) != len(b.hs):
        st["modo"] += 1
        return
    for (k, i, va), (_, _, vm), (_, _, vb) in zip(a.valores(), m.valores(), b.valores()):
        dab, dam = sx(vb - va), sx(vm - va)
        st["n"] += 1
        if abs(dab) > LIMH:
            if dam not in (0, dab):
                st["salto_interp"] += 1
            continue
        if not (min(0, dab) <= dam <= max(0, dab)):
            st["fora"] += 1
            if st["ex_fora"] is None:
                st["ex_fora"] = (k, i, va, vm, vb)
        elif abs(dab) >= 2 and dam in (0, dab):
            st["nao_interp"] += 1
    # SAT: a do meio é a de N com as peças a meio passo
    if len(m.sat) != len(b.sat) or any(p[2:] != q[2:] for p, q in zip(m.sat, b.sat)):
        st["sat_dif"] += 1
        return
    for p, q in zip(m.sat, b.sat):
        if abs(sx(p[0] - q[0], 9)) > LIMS // 2 + 2 or abs(sx(p[1] - q[1])) > LIMS // 2 + 2:
            st["sat_longe"] += 1
    # pareamento independente: peças de mesmo tile/tamanho, mesma quantidade nos três quadros, em ordem de posição
    grupos = {}
    for qual, f in enumerate((a, m, b)):
        for x, y, t, at in f.sat[1:]:
            grupos.setdefault((t, at), ([], [], []))[qual].append((x, y))
    for (t, at), (ga, gm, gb) in grupos.items():
        if not (len(ga) == len(gm) == len(gb) == 1):
            continue
        (xa, ya), (xm, ym), (xb, yb) = ga[0], gm[0], gb[0]
        if abs(xb - xa) > LIMS or abs(yb - ya) > LIMS:
            continue
        st["pares"] += 1
        bom = min(xa, xb) - 1 <= xm <= max(xa, xb) + 1 and min(ya, yb) - 1 <= ym <= max(ya, yb) + 1
        st["pares_ok"] += bom


def novo_st():
    return {"n": 0, "fora": 0, "salto_interp": 0, "nao_interp": 0, "sat_dif": 0, "sat_longe": 0, "pares": 0,
            "pares_ok": 0, "modo": 0, "meios": 0, "ex_fora": None}


def sequencia(md, quadros, botoes, st, fotos=None):
    """Roda quadro a quadro com botoes(i) e confere cada quadro do meio contra os vizinhos."""
    fs = [Foto(md)]
    for i in range(quadros):
        md.run(1, *botoes(i))
        fs.append(Foto(md))
        if len(fs) >= 3 and fs[-2].meios != fs[-3].meios:
            st["meios"] += 1
            if fs[-3].fase == fs[-1].fase:
                confere_meio(fs[-3], fs[-2], fs[-1], st)
        if len(fs) > 3:
            fs.pop(0)
        if fotos is not None:
            fotos.append((fs[-1].meios, tuple(fs[-1].vs), hash(tuple(fs[-1].hs)), tuple(p[:2] for p in fs[-1].sat[1:])))
    return st


def mudancas(fotos):
    """Quadros em que a rolagem mudou e em que alguma peça da SAT mudou de lugar."""
    rol = sum(1 for p, q in zip(fotos, fotos[1:]) if (p[1], p[2]) != (q[1], q[2]))
    spr = sum(1 for p, q in zip(fotos, fotos[1:]) if p[3] != q[3])
    return rol, spr


def checa_st(st, nome, minimo_meios=0):
    ok(st["meios"] >= minimo_meios, f"{nome}: {st['meios']} quadros do meio")
    ok(st["fora"] == 0, f"{nome}: rolagem do meio entre a anterior e a seguinte em {st['n']} valores "
       f"(fora: {st['fora']} {st['ex_fora'] or ''})")
    ok(st["salto_interp"] == 0, f"{nome}: salto > {LIMH} px nunca interpolado ({st['salto_interp']})")
    ok(st["sat_dif"] == 0 and st["sat_longe"] == 0,
       f"{nome}: SAT do meio = a da volta N a meio passo (tiles diferentes {st['sat_dif']}, longe {st['sat_longe']})")
    if st["pares"]:
        ok(st["pares_ok"] >= 0.95 * st["pares"],
           f"{nome}: peças pareadas por tile entre N-1 e N: {st['pares_ok']}/{st['pares']}")


# ---------------------------------------------------------------- casos

def entrar(rom, fase, wide_=True, oc=400, p2=False):
    md = rx.abrir(rom, wide=wide_, oc=oc)
    rx.ate_jogo(md)
    if fase != 15:
        rx.ir_fase(md, fase)
    rx.esperar_controle(md)
    if p2:
        rx.p2_entrar(md)
    md.run(60)
    return md


def caso_ritmo(rom, fase, wide_):
    md = entrar(rom, fase, wide_)
    sobe = fase in (21,)
    desce = fase in (26,)

    def bot(i):
        b = ["RIGHT"] if not (sobe or desce) else (["UP"] if sobe else [])
        if i % 3:
            b.append("B")
        if fase in (17, 19, 22, 23) and i % 40 < 12:
            b.append("UP")
        md.w16(rx.VIDA, 0x3E)
        if md.r16(rx.CONTINUA):
            b.append("START")
        return b

    st, fotos = novo_st(), []
    sequencia(md, 240, bot, st, fotos)
    nome = f"{'wide' if wide_ else 'normal'} fase {fase}"
    checa_st(st, nome, 100)
    rol, spr = mudancas(fotos)
    ok(st["nao_interp"] <= 0.02 * max(1, st["n"]), f"{nome}: valores parados no meio com vizinhos diferentes: "
       f"{st['nao_interp']}")
    R.append((True, f"INFO {nome}: rolagem mudou em {rol}/240 quadros, sprites em {spr}/240; "
              f"pares {st['pares_ok']}/{st['pares']}"))
    return rol, spr


def caso_ritmo_v02(rom, rom_sem):
    """Fase 15, movimento constante, na v0.2 (-D SEM_INTERP=1): a rolagem e os sprites mudam 30 vezes por segundo."""
    md = entrar(rom_sem, 15, True)
    f2 = []
    sequencia(md, 240, lambda i: ["RIGHT"] + (["B"] if i % 3 else []), novo_st(), f2)
    rol2, spr2 = mudancas(f2)
    ok(rol2 <= 125 and spr2 <= 125, f"v0.2: rolagem mudou em {rol2}/240 quadros, sprites em {spr2}/240 (~30/s)")


def caso_ritmo_v03(rom):
    rol, spr = caso_ritmo(rom, 15, True)
    ok(rol >= 220 and spr >= 220, f"v0.3: rolagem mudou em {rol}/240 quadros, sprites em {spr}/240 (~60/s)")


def caso_planos(rom, fase):
    md = entrar(rom, fase, True)
    rnd = random.Random(fase)
    tot = {"meio": [0, 0, 0], "n": [0, 0, 0]}
    meios = md.r16(MEIOS)
    pior = None
    for i in range(400):
        b = ["RIGHT"] if rnd.random() < .7 else (["LEFT"] if rnd.random() < .5 else [])
        if rnd.random() < .3:
            b.append("UP")
        if rnd.random() < .5:
            b.append("B")
        md.w16(rx.VIDA, 0x3E)
        if md.r16(rx.CONTINUA):
            b.append("START")
        md.run(1, *b)
        if i % 3:
            continue
        m2 = md.r16(MEIOS)
        e = wide.Estado(md)
        r = wide.confere_planos(e, tol=12)
        k = "meio" if m2 != meios else "n"
        tot[k][0] += r["centro"]
        tot[k][1] += r["faixa"]
        tot[k][2] += 1
        if (r["centro"] or r["faixa"]) and pior is None:
            pior = (k, i, r["pior"])
        meios = m2
    ok(tot["meio"][2] > 30, f"fase {fase}: {tot['meio'][2]} quadros do meio conferidos")
    ok(tot["meio"][0] + tot["meio"][1] == 0,
       f"fase {fase}: planos contra o mapa nos quadros do meio: {tot['meio'][0]} células erradas no centro, "
       f"{tot['meio'][1]} nas faixas (quadros da volta: {tot['n'][0]}/{tot['n'][1]}) {pior or ''}")


def caso_saltos(rom, wide_):
    """Troca de fase, morte e continuar, teleporte do P2."""
    md = entrar(rom, 15, wide_, p2=False)
    st = novo_st()
    nome = "wide" if wide_ else "normal"
    # P2 e teleporte
    ok(rx.p2_entrar(md), f"{nome}: P2 entrou")
    sequencia(md, 30, lambda i: ["RIGHT"], st)
    tele0 = md.r16(rx.P2_TELE)
    md.w16(rx.EX_Y, md.r16(0xFFC090) + 400)
    sequencia(md, 120, lambda i: ["RIGHT"], st)
    ok(md.r16(rx.P2_TELE) > tele0, f"{nome}: teleporte do P2 aconteceu ({md.r16(rx.P2_TELE) - tele0})")
    sequencia(md, 120, lambda i: ["RIGHT", "2:RIGHT", "2:B"], st)
    # morte (com o P2: destroço; a moto o revive ou continua no lugar)
    sequencia(md, 30, lambda i: ["RIGHT"], st)
    md.w8(rx.TESTE_DANO, 1)
    sequencia(md, 200, lambda i: ["RIGHT"] if i > 120 else [], st)
    ok(md.r16(rx.VIDA) > 0, f"{nome}: morreu e voltou ({rx.resumo(md)})")
    # fim de fase de verdade -> fase 16 e 17 (estreita, depois alta)
    for _ in range(2):
        f = md.r16(rx.FASE)
        md.w8(rx.TESTE_FIM, 1)
        md.w16(rx.FIM_T, 0xD8)
        fs = []
        guarda = []

        def bot(i):
            return ["START"] if i % 30 < 4 else []
        meios0 = md.r16(MEIOS)
        sequencia(md, 700, bot, st, guarda)
        md.w8(rx.TESTE_FIM, 0)
        ok(md.r16(rx.FASE) == f + 1, f"{nome}: passou da fase {f} para {md.r16(rx.FASE)} pelo fim de fase")
        sequencia(md, 120, lambda i: ["RIGHT"], st)
    checa_st(st, f"{nome} saltos", 100)


def caso_pausa(rom):
    md = rx.abrir(rom, oc=400)
    m0 = None
    for _ in range(600):
        md.run(1)
        if rx.no_titulo(md):
            break
    md.run(300)
    ok(md.r16(MEIOS) == 0, f"título e logos: nenhum quadro do meio ({md.r16(MEIOS)})")
    rx.ate_jogo(md)
    rx.esperar_controle(md)
    md.run(60, "RIGHT")
    rx.pausar(md)
    md.run(10)
    m0 = md.r16(MEIOS)
    f0 = Foto(md)
    mudou = 0
    for i in range(90):
        md.run(1)
        f = Foto(md)
        mudou += (f.vs, f.hs, f.sat) != (f0.vs, f0.hs, f0.sat)
    ok(mudou == 0 and md.r16(MEIOS) == m0, f"pausa: rolagem e sprites parados em 90 quadros ({mudou} mudanças, "
       f"{md.r16(MEIOS) - m0} quadros do meio)")
    rx.despausar(md)
    st = novo_st()
    sequencia(md, 120, lambda i: ["RIGHT"], st)
    checa_st(st, "depois da pausa", 40)


def trilha(rom, fases, p2):
    import hashlib
    md = rx.abrir(rom, oc=400)
    rx.ate_jogo(md)
    out = {}
    # $C81A: pedido de linha do streamer; a v0.3 o atende antes (e zera) e o $B7DC o zera no começo de toda volta
    ign = [(0x5000, 0x6000), (0xC81A, 0xC81C), (0xC08C, 0xC090), (0xC252, 0xC254), (0xC258, 0xC25A), (0xF100, 0xF480),
           (0xF8A0, 0xF900), (0xFC00, 0x10000)]
    for fase in fases:
        rx.ir_fase(md, fase)
        if p2:
            rx.p2_entrar(md, 60)
        rnd = random.Random(fase)
        v0 = md.r16(rx.VOLTAS)
        t = {}
        quadro = 0
        while True:
            v = (md.r16(rx.VOLTAS) - v0) & 0xFFFF
            if v >= 300:
                break
            b = [x for x, p in (("RIGHT", .7), ("B", .5), ("UP", .2)) if rnd.random() < p]
            if rnd.random() < .05:
                b.append(rnd.choice(["A", "C", "DOWN", "X", "Z"]))
            if p2:
                b += ["2:" + x for x in rnd.choice([["RIGHT"], ["RIGHT", "B"], ["LEFT"], ["C"], ["UP", "B"], ["A"]])]
            md.w16(rx.VIDA, 0x3E)
            md.run(1, *b)
            quadro += 1
            v2 = (md.r16(rx.VOLTAS) - v0) & 0xFFFF
            if v2 != v:
                ram = bytearray(md.ram())
                for a, z in ign:
                    ram[a:z] = bytes(z - a)
                t[v2] = [hashlib.md5(ram).hexdigest()[:12], quadro]
        out[fase] = t
    print(json.dumps(out))


def caso_tempo(rom, rom_sem, p2):
    res = {}
    for nome, r in (("com", rom), ("sem", rom_sem)):
        p = subprocess.run([sys.executable, __file__, r, "--trilha", "15,19,24,27", "1" if p2 else "0"],
                           capture_output=True, text=True)
        res[nome] = json.loads(p.stdout.strip().splitlines()[-1])
    for fase in res["com"]:
        a, b = res["com"][fase], res["sem"][fase]
        dif = [k for k in a if a[k] != b.get(k)]
        ok(len(a) >= 299 and not dif, f"fase {fase}{' com P2' if p2 else ''}: RAM do jogo e quadro de cada volta "
           f"iguais aos da v0.2 em {len(a)} voltas (diferem {dif[:3]})")


def caso_custo(rom, oc, wide_):
    linhas = []
    for fase in FASES:
        md = entrar(rom, fase, wide_, oc=oc)
        a = [md.r16(x) for x in (MEIOS, PULOS, TARDE)]
        md.w16(LIN, 0)
        md.w16(LINS, 0)
        md.w16(LINS + 2, 0)
        md.w16(NLIN, 0)
        md.w16(FORA, 0)
        md.w16(FORAL, 0)
        r = rx.jogar_e_medir(md, 600, semente=fase, p2=fase != 26)
        b = [md.r16(x) for x in (MEIOS, PULOS, TARDE)]
        n = md.r16(NLIN)
        media = md.r32(LINS) / n if n else 0
        meios, tarde = b[0] - a[0], b[2] - a[2]
        linhas.append((fase, meios, tarde, md.r16(LIN), round(media, 1), r["crash"]))
        ok(md.r16(FORA) == 0, f"{oc}% fase {fase}: quadro do meio escrito todo no VBlank ({md.r16(FORA)} depois, "
           f"até a linha {md.r16(FORAL)})")
        ok(not r["crash"], f"{oc}% fase {fase}: sem crash {r['crash'] or ''}")
        md.close()
    for fase, meios, tarde, mx, med, _ in linhas:
        R.append((True, f"INFO {oc}% {'wide' if wide_ else 'normal'} fase {fase}: quadros do meio {meios}, voltas "
                  f"tarde {tarde} ({100 * meios / max(1, meios + tarde):.0f}% com meio); preparo médio {med} "
                  f"linhas, máx. {mx}"))
    if oc >= 400:
        tot_m = sum(x[1] for x in linhas)
        tot_t = sum(x[2] for x in linhas)
        ok(tot_m >= 0.97 * (tot_m + tot_t), f"{oc}%: quadro do meio em {tot_m}/{tot_m + tot_t} voltas")


CASOS = {"pausa": caso_pausa}
for _f in FASES:
    CASOS[f"ritmo_wide_{_f}"] = (lambda f: lambda r: caso_ritmo(r, f, True))(_f)
    CASOS[f"ritmo_normal_{_f}"] = (lambda f: lambda r: caso_ritmo(r, f, False))(_f)
    CASOS[f"planos_{_f}"] = (lambda f: lambda r: caso_planos(r, f))(_f)
CASOS["saltos_wide"] = lambda r: caso_saltos(r, True)
CASOS["saltos_normal"] = lambda r: caso_saltos(r, False)
CASOS["custo_100"] = lambda r: caso_custo(r, 100, True)
CASOS["custo_200"] = lambda r: caso_custo(r, 200, True)
CASOS["custo_400"] = lambda r: caso_custo(r, 400, True)
CASOS["custo_500"] = lambda r: caso_custo(r, 500, True)
CASOS["ritmo_v03"] = caso_ritmo_v03
COM_SEM = {"ritmo_v02": caso_ritmo_v02, "tempo": lambda r, s: caso_tempo(r, s, False),
           "tempo_p2": lambda r, s: caso_tempo(r, s, True)}


def montar_sem():
    saida = rx.PROJ / "build" / "teste_seminterp.bin"
    cmd = [sys.executable, str(rx.RAIZ / "ferramentas" / "mdpatch.py"), str(rx.PROJ), "-o", str(saida),
           "-D", "TESTE=1", "-D", "SEM_INTERP=1"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stdout[-800:] + r.stderr[-800:])
    return str(saida)


def main():
    rom = rx.rom_do_argumento()
    args = sys.argv[2:]
    if args[:1] == ["--trilha"]:
        return trilha(rom, [int(x) for x in args[1].split(",")], args[2] == "1")
    if args[:1] == ["--caso"]:
        nome = args[1]
        try:
            if nome in COM_SEM:
                COM_SEM[nome](rom, args[2])
            else:
                CASOS[nome](rom)
        except Exception as e:
            import traceback
            R.append((False, f"exceção: {type(e).__name__}: {e} {traceback.format_exc()[-300:]}"))
        print(json.dumps(R))
        return
    if rx.ROMB and open(rom, "rb").read() == rx.ROMB:
        print("ROM original: nada a testar")
        rx.fim()
    casos = list(COM_SEM) + list(CASOS)
    if args[:1] == ["--casos"]:
        casos = args[1].split(",")
    # os longos primeiro
    ordem = ["tempo", "tempo_p2", "custo_100", "custo_200", "custo_400", "custo_500", "saltos_wide", "saltos_normal"]
    casos = [c for c in ordem if c in casos] + [c for c in casos if c not in ordem]
    sem = montar_sem() if any(c in COM_SEM for c in casos) else None

    def roda(nome):
        cmd = [sys.executable, __file__, rom, "--caso", nome] + ([sem] if nome in COM_SEM else [])
        p = subprocess.run(cmd, capture_output=True, text=True)
        try:
            return nome, json.loads(p.stdout.strip().splitlines()[-1])
        except Exception:
            return nome, [(False, "processo: " + (p.stderr.strip().splitlines() or ["?"])[-1])]

    with ThreadPoolExecutor(12) as ex:
        for nome, res in ex.map(roda, casos):
            print(f"-- {nome}")
            for c, msg in res:
                if msg.startswith("INFO"):
                    print("     " + msg[5:])
                else:
                    rx.confere(c, msg)
    if sem:
        for suf in (".bin", ".lst"):
            (rx.PROJ / "build" / ("teste_seminterp" + suf)).unlink(missing_ok=True)
    rx.fim()


if __name__ == "__main__":
    main()
