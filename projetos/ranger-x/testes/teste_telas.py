"""Seção 4: todas as telas do jogo nos dois núcleos, sem lixo nas faixas laterais.

Percorre, no Wide e no normal: logos, créditos do começo, título (logotipo com PLUS e o crédito do mod), PRESS START,
menu, opções, demonstração, a abertura e o começo de cada fase do conjunto normal (13) e da fase extra, a pausa, a
passagem de uma fase para a outra (fim de fase de verdade, no build de teste), o final, os créditos e a volta ao título.
A cada 10 quadros confere:
- a largura que o núcleo informa: Wide 400 (H40) ou 336 (H32: os 256 do jogo no meio e 40 de cada lado); normal 320 ou
  256. Nunca 256 no Wide (H32 trocado no VBlank: a imagem sai 40 px à direita e cortada) nem 1024 (H40 no VBlank);
- fora da ação (modo do laço diferente do jogo, ou fase em transição), as faixas laterais do Wide (40 px de cada lado)
  de uma cor só, salvo as telas que mostram o próprio cenário nelas (lista CENARIO, conferida por imagem);
- no título e no menu do Wide, a parte do meio (x 40-295) igual à tela do núcleo normal no mesmo ponto: PLUS e crédito
  inteiros e centralizados.

    python teste_telas.py [ROM]   (cada roteiro e núcleo num subprocesso, em paralelo; imagens em saida/telas/)
"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import rx
import wide
from rx import confere

SAIDA = Path(__file__).resolve().parent / "saida" / "telas"
LARGURAS = {"wide": {400, 336}, "normal": {320, 256}}


def img(md):
    from PIL import Image
    d, w, h, p = md._video
    return Image.frombuffer("RGB", (min(w, p // 2), h), d, "raw", "BGR;16", p, 1)


def faixas(im):
    """Cores distintas nas faixas laterais (x < 40 e x >= largura - 40), linhas pares; None se não há faixa."""
    w, h = im.size
    if w not in (336, 400):
        return None
    px = im.load()
    return len({px[x, y] for x in list(range(40)) + list(range(w - 40, w)) for y in range(0, h, 2)})


class Coleta:
    def __init__(self, md, nome):
        self.md, self.nome = md, nome
        self.telas = {}          # tela -> {"n", "larguras", "sujas", "img"}

    def amostra(self, tela, fora_da_acao=True):
        md = self.md
        w = md._video[1]
        t = self.telas.setdefault(tela, {"n": 0, "larguras": [], "sujas": 0, "cores": 0})
        t["n"] += 1
        if w not in t["larguras"]:
            t["larguras"].append(w)
        if fora_da_acao and w in (336, 400):
            im = img(md)
            c = faixas(im)
            t["cores"] = max(t["cores"], c)
            if c > 1:
                t["sujas"] += 1
                if t["sujas"] == 1:
                    SAIDA.mkdir(parents=True, exist_ok=True)
                    im.save(SAIDA / f"{self.nome}_{tela}.png")

    def roda(self, n, tela, *botoes, fora=True, passo=10):
        for i in range(0, n, passo):
            self.md.run(passo, *botoes)
            self.amostra(tela, fora)


def tela_do_modo(md):
    m = rx.modo(md)
    if m == rx.M_JOGO:
        return "demo" if md.r16(rx.DEMO) else ("transicao" if md.r16(rx.TRANS) else "jogo")
    return {rx.M_LOGO: "logos", rx.M_TITULO: "titulo", rx.M_MENU: "menu", rx.M_FINAL: "final"}.get(m, f"m{m:x}")


def ciclo(rom, nuc):
    """Do boot, sem tocar no controle: logos, créditos do começo, título, PRESS START, demonstração e de volta."""
    md = rx.abrir(rom, wide=nuc == "wide")
    c = Coleta(md, nuc + "_ciclo")
    for _ in range(0, 9000, 10):
        md.run(10)
        t = tela_do_modo(md)
        c.amostra(t, t not in ("jogo", "demo"))
    return c.telas


def menu(rom, nuc):
    """Menu (com PLUS e crédito), opções e volta; imagem do menu para comparar os núcleos."""
    md = rx.abrir(rom, wide=nuc == "wide")
    c = Coleta(md, nuc + "_menu")
    rx.ate_menu(md)
    c.roda(60, "menu")
    im = img(md)
    SAIDA.mkdir(parents=True, exist_ok=True)
    im.save(SAIDA / f"{nuc}_menu_ref.png")
    md.press("DOWN", 4, 8)
    md.press("START", 4, 8)
    c.roda(240, "opcoes")
    for b in ("DOWN", "RIGHT", "DOWN", "RIGHT", "UP", "UP"):
        md.press(b, 4, 8)
        c.amostra("opcoes")
    for _ in range(12):                  # sai das opções (START / B no item EXIT): volta ao menu
        md.press("START", 4, 12)
        c.amostra(tela_do_modo(md) if rx.modo(md) != rx.M_MENU else "opcoes")
    out = c.telas
    out["_menu_img"] = str(SAIDA / f"{nuc}_menu_ref.png")
    out["_menu_txt"] = rx.menu_textos(md)
    return out


def fases(rom, nuc):
    """As 13 fases do conjunto normal em sequência, pelo fim de fase de verdade (build de teste): começo de cada uma,
    pausa, o escurecer, a carga e as aberturas (cenas). Fora da ação = laço da fase parado (a cena, a tela da carga);
    com o laço andando (o escurecer, o começo) as faixas mostram o mapa, conferido pelo teste_wide."""
    md = rx.abrir(rom, wide=nuc == "wide")
    c = Coleta(md, nuc + "_fases")
    rx.ate_jogo(md)
    ultimo = rx.fases(1)[-1][0]
    vistas = []
    f0 = md.frame
    while md.frame - f0 < 40000 and rx.modo(md) == rx.M_JOGO and md.r16(rx.FASE) <= ultimo:
        reg = md.r16(rx.FASE)
        if vistas and reg != vistas[-1]:
            md.w8(rx.TESTE_FIM, 0)          # fase nova: acaba só quando o teste mandar
        if md.r16(rx.TRANS) == 0 and md.r16(rx.FASE_ANT) == reg and reg not in vistas and rx.jogando(md, 4):
            vistas.append(reg)
            c.roda(120, f"fase{reg}", fora=False)
            try:
                rx.esperar_controle(md)
            except TimeoutError:
                pass
            rx.pausar(md)
            c.roda(60, f"pausa{reg}", fora=False)
            rx.despausar(md)
            md.w8(rx.TESTE_FIM, 1)
            md.w16(rx.FIM_T, 0xC0)
        v = md.r16(rx.VOLTAS)
        md.run(10)
        c.amostra(f"passagem{md.r16(rx.FASE)}", md.r16(rx.VOLTAS) == v)
    md.w8(rx.TESTE_FIM, 0)
    c.telas["_vistas"] = vistas
    return c.telas


def extra(rom, nuc):
    """Fase extra (registro 14): começo e pausa."""
    md = rx.abrir(rom, wide=nuc == "wide")
    c = Coleta(md, nuc + "_extra")
    rx.ate_jogo(md)
    rx.ir_fase(md, rx.FASE_EXTRA)
    c.roda(300, "fase14", fora=False)
    rx.esperar_controle(md)
    rx.pausar(md)
    c.roda(60, "pausa14", fora=False)
    return c.telas


def final(rom, nuc):
    """Final (registro 28): cenas, créditos, logos e o título de novo."""
    md = rx.abrir(rom, wide=nuc == "wide")
    c = Coleta(md, nuc + "_final")
    rx.ate_jogo(md)
    md.w16(rx.FASE, 28)
    md.w16(rx.TRANS, 0)
    viu_titulo = 0
    for _ in range(0, 12000, 10):
        md.run(10)
        t = tela_do_modo(md)
        c.amostra(t)
        if t == "titulo":
            viu_titulo += 1
            if viu_titulo > 60:
                break
    return c.telas


ROTEIROS = {"ciclo": ciclo, "menu": menu, "fases": fases, "extra": extra, "final": final}


def main():
    if len(sys.argv) > 2 and sys.argv[2] == "--um":
        rom, qual = sys.argv[1], sys.argv[3]
        nuc, r = qual.split(":")
        print(json.dumps(ROTEIROS[r](rom, nuc)))
        return
    rom = rx.rom_do_argumento()
    tarefas = [f"{n}:{r}" for r in ("fases", "final", "ciclo", "extra", "menu") for n in ("wide", "normal")]

    def roda(t):
        p = subprocess.run([sys.executable, __file__, rom, "--um", t], capture_output=True, text=True)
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
        v = res.get(f"{nuc}:fases", {}).get("_vistas", [])
        confere(v == [r for r, _ in rx.fases(1)], f"{nuc}: as 13 fases em sequência pelo fim de fase de verdade {v}")
    for t, telas in sorted(res.items()):
        nuc = t.split(":")[0]
        for tela, v in sorted(telas.items()):
            if tela.startswith("_"):
                continue
            ok_l = set(v["larguras"]) <= LARGURAS[nuc]
            ok_f = v["sujas"] == 0 or tela in CENARIO
            confere(ok_l and ok_f, f"{t} {tela}: {v['n']} amostras, larguras {sorted(v['larguras'])}, "
                    f"faixas com mais de uma cor em {v['sujas']} (máx. {v['cores']} cores)")

    # menu: o meio da tela H32 do Wide igual à tela do normal (PLUS e crédito inteiros e centralizados)
    if "wide:menu" in res and "normal:menu" in res:
        from PIL import Image, ImageChops
        a = Image.open(res["wide:menu"]["_menu_img"])
        b = Image.open(res["normal:menu"]["_menu_img"])
        ok = a.size == (336, 224) and b.size == (256, 224)
        dif = None
        if ok:
            meio = a.crop((40, 0, 296, 224))
            diff = ImageChops.difference(meio.convert("RGB"), b.convert("RGB")).convert("L")
            # só as linhas de texto fixo (logotipo, PLUS, crédito): a nave do menu anima
            dif = sum(1 for y in list(range(0, 80)) + list(range(176, 224)) for x in range(256)
                      if diff.getpixel((x, y)) > 0)
            borda = faixas(a)
        confere(ok and dif == 0 and borda == 1, f"menu do Wide (336 px) = menu do normal no meio, faixas pretas "
                f"(tamanhos {a.size} {b.size}, pixels diferentes no logotipo/PLUS/crédito: {dif})")
    rx.fim()


# Telas que mostram nas faixas laterais o próprio cenário, e não uma cor só (conferido por imagem, seção 4)
# - titulo: os créditos do começo (e da volta depois do final) sobre a paisagem; o plano tem 64 células e a paisagem
#   continua nas faixas, sem emenda;
# - menu: o logotipo entra com zoom, e as letras grandes do começo passam pelas faixas por ~20 quadros.
CENARIO = {"titulo", "menu"}

if __name__ == "__main__":
    main()
