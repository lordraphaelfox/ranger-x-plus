"""Seção 3: gera patch/titulo_dados.inc, os tiles do "PLUS" da tela de título.

    python projetos\\ranger-x\\patch\\gerar_titulo.py

- As letras são as da fonte do próprio jogo (a do "PRESS START BUTTON", tile = ASCII - $20 no plano A), lidas da VRAM
  da ROM original no título: na ROM a fonte é comprimida; ler da VRAM é o jeito curto e reprodutível.
- Cada letra do "PLUS" é o glifo de 6x7 em dobro (12x14) com contorno de 2 px (16x18), pintado com as cores do próprio
  logotipo "RANGER-X" (paleta 0 do título): a linha y da letra pega a cor da linha correspondente da letra "R" do
  logotipo (sprite de tile $200 + o de $270, 56 linhas): o contorno da coluna 1 dela (faixa dourada) e o miolo das
  colunas 3/4 (o pontilhado azul-lilás). Assim o degradê e o contorno ficam os do logotipo.
- Dois sprites 4x3 (32x24); tiles na ordem do sprite (coluna a coluna). O crédito "MOD BY STEVEMAUCARATER - 2026" não
  precisa de tile: é escrito no plano A com a fonte do jogo (extras.asm).
"""
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "testes"))
import rx  # noqa: E402

SAIDA = AQUI / "titulo_dados.inc"
TEXTO = "PLUS"
LARG, ALT = 64, 24          # dois sprites 4x3
LETRA_W, LETRA_H = 16, 18   # glifo 6x7 em dobro + contorno de 2 px
Y0 = 3                      # linha da letra dentro do sprite


def vram_titulo():
    md = rx.abrir(str(rx.ROM_ORIGINAL), wide=False)
    md.run_until(lambda m: rx.modo(m) == rx.M_TITULO, 3000)
    md.run(200)
    for _ in range(40):
        md.press("START", 4, 10)
        if rx.modo(md) == rx.M_MENU:
            break
    md.run(60)
    return md.vram()


def px(v, t, x, y):
    b = v[t * 32 + y * 4 + x // 2]
    return b >> 4 if x % 2 == 0 else b & 15


def logo_r(v):
    """56 linhas x 32 colunas da letra R do logotipo (sprite 4x4 em $200 e 4x3 em $270)."""
    linhas = []
    for base, h in ((0x200, 4), (0x270, 3)):
        for y in range(h * 8):
            linhas.append([px(v, base + (x // 8) * h + y // 8, x % 8, y % 8) for x in range(32)])
    return linhas


def glifo(v, c):
    t = ord(c) - 0x20
    return [[px(v, t, x, y) != 0 for x in range(1, 7)] for y in range(1, 8)]


def main():
    v = vram_titulo()
    r = logo_r(v)
    img = [[0] * LARG for _ in range(ALT)]
    for i, c in enumerate(TEXTO):
        g = glifo(v, c)
        corpo = [[g[y // 2][x // 2] for x in range(12)] for y in range(14)]
        x0 = i * LETRA_W
        for y in range(LETRA_H):
            ry = min(55, round(y * 55 / (LETRA_H - 1)))
            cor_cont, cor_miolo = r[ry][1], (r[ry][3], r[ry][4])
            for x in range(LETRA_W):
                cy, cx = y - 2, x - 2
                dentro = 0 <= cy < 14 and 0 <= cx < 12 and corpo[cy][cx]
                perto = any(0 <= cy + dy < 14 and 0 <= cx + dx < 12 and corpo[cy + dy][cx + dx]
                            for dy in range(-2, 3) for dx in range(-2, 3))
                if dentro:
                    img[Y0 + y][x0 + x] = cor_miolo[(x + y) & 1]
                elif perto:
                    img[Y0 + y][x0 + x] = cor_cont
    linhas = ["; Gerado por gerar_titulo.py: tiles do PLUS (dois sprites 4x3, coluna a coluna), cores da paleta 0 do título.",
              "PlusTiles:"]
    for s in range(2):
        for tx in range(4):
            for ty in range(3):
                for y in range(8):
                    row = img[ty * 8 + y][s * 32 + tx * 8:s * 32 + tx * 8 + 8]
                    val = 0
                    for p in row:
                        val = (val << 4) | p
                    linhas.append(f"        dc.l    ${val:08X}")
    linhas.append("PlusTilesFim:")
    SAIDA.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    for row in img:
        print("".join("%x" % p if p else "." for p in row))
    print("->", SAIDA)


if __name__ == "__main__":
    main()
