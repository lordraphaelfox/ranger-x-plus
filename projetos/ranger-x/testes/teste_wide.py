"""Seção 1, vista larga: a mesma ROM nos dois núcleos.

Núcleo Wide (400 px), em cada uma das 13 fases do conjunto normal jogada ao acaso:
- a detecção deu M = 40 e o núcleo informa 400 px em todo o jogo (o defeito de 1024 px da troca H32 -> H40 corrigido);
- cada célula visível dos planos A e B, na vista de 320 E nas faixas de 40 px, é a que o mapa da RAM prevê (nada de
  cena repetida nem lixo nas margens); fora do mapa, numa fase estreita (16, 27, 26), o bloco preto do mod;
- fase estreita: câmera fixa no centro, tile preto em VRAM e a cor dele preta na CRAM, faixas da imagem pretas
  (só sprites por cima), robô preso dentro do mapa;
- fase larga: câmera para 40 px antes de cada borda do mapa, peças de sprite desenhadas nas faixas novas (objetos
  ativos ali), HUD do robô na margem esquerda; o Ex-Up (IA) anda pelas faixas.
Núcleo normal: M = 0, as variáveis voltam às constantes do original e os planos batem com o mapa na vista de 320.
Telas fora da ação (logos, aberturas das fases, final): faixas pretas (ou a tela inteira de uma cor só, nos flashes).

    python teste_wide.py [ROM]          (cada fase e núcleo num subprocesso, 12 em paralelo)
"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import rx
import wide
from rx import confere

ESTREITAS = {16, 26, 27}


def fase(rom, reg, nucleo):
    md = rx.abrir(rom, wide=nucleo == "wide")
    rx.ate_jogo(md)
    rx.ir_fase(md, reg)
    est = wide.Estado(md)
    r = {"m": wide.margem(est), "wide": est.r8(wide.WS_WIDE), "larguras": [], "centro": 0, "faixa": 0, "n": 0,
         "pior": None, "spr_faixa": 0, "hud": 0, "preto_on": est.r8(wide.PRETO_ON),
         "lim": [rx.s16(est.r16(a)) for a in (rx.CAM_MIN_X, rx.CAM_MAX_X)], "cam": set(), "tile": None,
         "cor": [], "img": [], "robo": []}
    reg_min = rx.campo(reg, 6) * 16
    reg_max = rx.campo(reg, 8) * 16 - 320
    r["reg"] = [reg_min, reg_max]
    import random
    rnd = random.Random(reg)
    for k in range(40):
        for _ in range(15):
            md.w16(rx.VIDA, 0x3E)
            if md.r16(rx.CONTINUA):
                md.run(4, "START")
            bt = ["RIGHT" if rnd.random() < .7 else "LEFT"] + (["UP"] if rnd.random() < .3 else []) + \
                 (["B"] if rnd.random() < .5 else [])
            md.run(1, *bt)
        est = wide.Estado(md)
        w = wide.largura(md)
        if w not in r["larguras"]:
            r["larguras"].append(w)
        c = wide.confere_planos(est)
        for kk in ("centro", "faixa", "n"):
            r[kk] += c[kk]
        if c["pior"] and not r["pior"]:
            r["pior"] = [k] + list(c["pior"])
        cam = rx.s16(est.r16(rx.CAM_X))
        r["cam"].add(cam)
        r["robo"].append(rx.s16(md.r16(0xFFC128)) - cam)
        m = r["m"]
        for x, y, tam, at in wide.sprites_vram(est):
            larg = ((tam >> 2) & 3) * 8 + 8
            if 128 <= y < 128 + 224 and (x + larg <= 128 or x >= 448) and 128 - m <= x + larg and x < 448 + m:
                r["spr_faixa"] += 1
            if x == 0x90 - m and y < 128 + 40:
                r["hud"] += 1
        if r["preto_on"]:
            i = est.r16(wide.PRETO_COR)
            r["tile"] = est.vram[wide.PRETO_VRAM:wide.PRETO_VRAM + 32].hex() == f"{i:x}" * 64 and i > 0
            r["cor"].append(md.cram()[2 * 16 + i] if r["tile"] else -1)
            if w >= 400:
                im = wide.imagem(md)
                px = im.load()
                faixa = 40
                tot = preto = 0
                for x in list(range(0, faixa - 1)) + list(range(400 - faixa + 1, 400)):
                    for y in range(0, 224, 2):
                        tot += 1
                        preto += px[x, y] == (0, 0, 0)
                r["img"].append(round(preto / max(tot, 1), 3))
    r["cam"] = sorted(r["cam"])
    return r


def aberturas(rom):
    """Aberturas das fases (cenas) e o final, no Wide: as faixas de uma cor só (preto, ou a cor de fundo que cobre a
    tela toda nos clarões e nas telas do final em H32, mostradas pelo Wide com 336 px)."""
    md = rx.abrir(rom)
    rx.ate_jogo(md)
    saida = {}
    for reg in (17, 19, 21, 23, 25, 28):
        md.w16(rx.FASE, reg)
        md.w16(rx.TRANS, 0)
        md.run(2)
        f0 = md.frame
        sujas, amostras, larguras = 0, 0, set()
        while md.frame - f0 < 2600:
            v = md.r16(rx.VOLTAS)
            md.run(15)
            if md.r16(rx.VOLTAS) != v and md.r16(rx.FASE_ANT) == reg:   # o laço da fase anda: acabou a abertura
                break
            if rx.modo(md) == rx.M_LOGO:
                break
            im = wide.imagem(md)
            larguras.add(im.width)
            m = (im.width - 320) // 2
            if m <= 0:
                continue
            px = im.load()
            cores = {px[x, y] for x in list(range(m)) + list(range(im.width - m, im.width)) for y in range(0, 224, 4)}
            amostras += 1
            if len(cores) > 1:              # faixas de uma cor só: preto, ou o fundo (reg 7) nos clarões do final
                sujas += 1
        saida[reg] = {"amostras": amostras, "sujas": sujas, "larguras": sorted(larguras)}
        if reg == 28:
            break
    return saida


def exup(rom, nucleo):
    """Ex-Up de moto na fase 1, mandado à direita (Z) e à esquerda (X): até onde a IA o deixa ir na tela. Com a seção 3
    o X/Z troca de arma: roda na ROM montada sem ela (main)."""
    md = rx.abrir(rom, wide=nucleo == "wide")
    rx.ate_jogo(md)
    rx.esperar_controle(md)
    xs = []
    for i in range(800):
        md.w16(rx.VIDA, 0x3E)
        md.w16(rx.VIDA_EX, 0x3E)
        md.run(1, *(["Z"] if i < 400 else ["X"] + (["RIGHT"] if i % 2 else [])))
        xs.append(rx.s16(md.r16(0xFFD6CA)) - rx.s16(md.r16(rx.CAM_X)))
    return {"max": max(xs[:400]), "min": min(xs[400:])}


def logos(rom):
    md = rx.abrir(rom)
    sujas = amostras = 0
    larguras = set()
    while rx.modo(md) == rx.M_LOGO and md.frame < 1500:
        md.run(10)
        larguras.add(wide.largura(md))
        if wide.largura(md) >= 400:
            amostras += 1
            sujas += sum(wide.faixas_pretas(md)) > 0
    return {"amostras": amostras, "sujas": sujas, "larguras": sorted(larguras)}


def main():
    if len(sys.argv) > 2 and sys.argv[2] == "--um":
        rom, qual = sys.argv[1], sys.argv[3]
        if qual == "aberturas":
            print(json.dumps(aberturas(rom)))
        elif qual.startswith("exup:"):
            print(json.dumps(exup(rom, qual[5:])))
        elif qual == "logos":
            print(json.dumps(logos(rom)))
        else:
            nuc, reg = qual.split(":")
            print(json.dumps(fase(rom, int(reg), nuc)))
        return
    rom = rx.rom_do_argumento()
    regs = [r for r, _ in rx.fases(1)]
    tarefas = ["aberturas", "logos", "exup:wide", "exup:normal"] + [f"wide:{r}" for r in regs] + [f"normal:{r}" for r in regs]

    rom_exup = rom
    if open(rom, "rb").read()[0x1B0:0x1B2] == b"RA":
        # seção 3: X/Z do P1 viraram troca de arma e não mandam mais o Ex-Up; os limites da IA (seção 1) se medem na
        # mesma ROM montada sem a seção 3
        rom_exup = str(rx.PROJ / "build" / "teste_semextras.bin")
        cmd = [sys.executable, str(rx.RAIZ / "ferramentas" / "mdpatch.py"), str(rx.PROJ), "-o", rom_exup,
               "-D", "TESTE=1", "-D", "SEM_EXTRAS=1"]
        subprocess.run(cmd, capture_output=True, text=True, check=True)

    def roda(t):
        r = rom_exup if t.startswith("exup:") else rom
        p = subprocess.run([sys.executable, __file__, r, "--um", t], capture_output=True, text=True)
        try:
            return t, json.loads(p.stdout.strip().splitlines()[-1])
        except Exception:
            return t, {"erro": (p.stderr.strip().splitlines() or ["?"])[-1]}

    with ThreadPoolExecutor(12) as ex:
        res = dict(ex.map(roda, tarefas))
    for t in tarefas:
        confere("erro" not in res[t], f"{t}: rodou {res[t].get('erro', '')}")
    res = {t: v for t, v in res.items() if "erro" not in v}

    for nuc in ("wide", "normal"):
        m = 40 if nuc == "wide" else 0
        fs = {int(t.split(":")[1]): v for t, v in res.items() if t.startswith(nuc + ":")}
        confere(all(v["m"] == m and v["wide"] == (nuc == "wide") for v in fs.values()),
                f"{nuc}: detecção do núcleo, M = {m} em todas as fases")
        confere(all(v["larguras"] == [400 if nuc == "wide" else 320] for v in fs.values()),
                f"{nuc}: largura da imagem {400 if nuc == 'wide' else 320} em todo o jogo "
                f"{ {r: v['larguras'] for r, v in fs.items() if v['larguras'] != [400 if nuc == 'wide' else 320]} }")
        ruins = {r: (v["centro"], v["faixa"], v["pior"]) for r, v in fs.items() if v["centro"] or v["faixa"]}
        confere(not ruins, f"{nuc}: planos A e B iguais ao mapa da RAM na tela inteira "
                f"({sum(v['n'] for v in fs.values())} células) {ruins}")
        hud = {r: v["hud"] for r, v in fs.items() if v["hud"] == 0}
        confere(not hud, f"{nuc}: HUD do robô em X de hardware ${0x90 - m:X} {hud or ''}")
        if nuc == "normal":
            continue
        largas = {r: v for r, v in fs.items() if r not in ESTREITAS}
        lim = {r: (v["lim"], v["reg"]) for r, v in largas.items()
               if v["lim"][0] != v["reg"][0] + 40 or v["lim"][1] != v["reg"][1] - 40}
        confere(not lim, f"wide: câmera para 40 px antes de cada borda nas fases largas {lim or ''}")
        spr = sum(v["spr_faixa"] for v in largas.values())
        confere(spr > 50, f"wide: peças de sprite desenhadas nas faixas novas ({spr} em "
                f"{sum(1 for v in largas.values() if v['spr_faixa'])} fases)")
        for r in sorted(ESTREITAS & set(fs)):
            v = fs[r]
            c = min(v["reg"])               # a câmera do original (o máximo vence o mínimo)
            confere(v["preto_on"] and v["cam"] == [c] and v["lim"] == [c, c],
                    f"wide, fase {r} estreita: câmera fixa onde o original a deixa ({v['cam']}, limites {v['lim']}, "
                    f"esperado {c})")
            pretas = sum(1 for x in v["cor"] if x == 0)
            confere(v["tile"] and pretas >= 0.8 * len(v["cor"]),
                    f"wide, fase {r}: tile do bloco preto com uma cor preta da paleta 2 ({pretas} de {len(v['cor'])} "
                    f"amostras; o resto são clarões na paleta toda)")
            boas = sum(1 for x in v["img"] if x >= 0.9)
            if r == 27:     # chefe final: o plano A é a camada do efeito, com rolagem por linha; o chefe (plano B)
                continue    # passa pela faixa direita. As faixas não ficam pretas, mas não há lixo (planos conferidos)
            confere(boas >= 0.8 * len(v["img"]), f"wide, fase {r}: faixas da imagem pretas ({boas} de {len(v['img'])} "
                    f"amostras com 90% ou mais de pixels pretos; frações {sorted(v['img'])[:4]}...)")
            confere(0 <= min(v["robo"]) and max(v["robo"]) <= 320,
                    f"wide, fase {r}: robô dentro da vista do original (x na tela {min(v['robo'])}..{max(v['robo'])})")

    ab = res.get("aberturas", {})
    for reg, v in ab.items():
        confere(v["amostras"] > 20 and v["sujas"] == 0 and max(v["larguras"]) <= 400,
                f"wide: {'final' if reg == '28' else 'abertura da fase ' + reg} com faixas de uma cor só "
                f"({v['amostras']} amostras, larguras {v['larguras']})")
    ew, en = res.get("exup:wide", {}), res.get("exup:normal", {})
    confere(ew and en and ew["max"] - en["max"] >= 30 and en["min"] - ew["min"] >= 30,
            f"Ex-Up (IA) usa as faixas: x na tela de {ew.get('min')} a {ew.get('max')} no Wide, "
            f"de {en.get('min')} a {en.get('max')} no normal")
    lg = res.get("logos", {})
    confere(lg and lg["sujas"] == 0 and lg["amostras"] > 10, f"wide: logos com faixas pretas {lg}")
    rx.fim()


if __name__ == "__main__":
    main()
