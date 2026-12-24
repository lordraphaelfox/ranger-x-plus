"""Ferramentas dos testes de widescreen do Ranger X Plus (seção 1).

    import wide
    est = wide.Estado(md)                  # uma foto do quadro: RAM, VRAM, VSRAM e registradores (um savestate só)
    r = wide.confere_planos(est)           # células dos planos A e B na tela larga contra o mapa da RAM
    im = wide.imagem(md)                   # a tela como PIL.Image (corta o lixo se o núcleo informar largura errada)

Medidas por números: a tela larga vai de x = -M a 320 + M na vista de 320 (M = 40 no Wide). Endereços: NOTAS.md.
"""
import mdtest
import rx

M_WIDE = 40
WS_WIDE, WS_M, WS_MAGICO = 0xFFF700, 0xFFF704, 0xFFF708
SPR_LO, SPR_HI = 0xFFF70A, 0xFFF70C
ROBO_E, ROBO_D, EX_D, EX_E = 0xFFF714, 0xFFF716, 0xFFF718, 0xFFF71A
COL_D, COL_E, LIN_N, MAPA_L, PRETO_ON, PRETO_COR, MAPA_E = 0xFFF720, 0xFFF722, 0xFFF724, 0xFFF726, 0xFFF728, 0xFFF72A, 0xFFF72C
PRETO_W = 0xC6FF
PRETO_VRAM = 0x6FF * 32

ROMB = rx.ROMB

s16 = rx.s16


def imagem(md):
    """Tela atual como PIL.Image. Se o núcleo informar largura maior que a do buffer (o defeito do Wide de 1024 px, que
    o mod corrige), devolve só os primeiros 400 px."""
    from PIL import Image
    d, w, h, p = md._video
    w2 = min(w, p // 2)
    im = Image.frombuffer("RGB", (w2, h), d, "raw", "BGR;16", p, 1)
    return im if w2 <= 400 else im.crop((0, 0, 400, h))


def largura(md):
    """Largura que o núcleo informou no último quadro (400 no Wide em H40, 320 no normal; H32: 336 no Wide, 256 no normal)."""
    return md._video[1]


class Estado:
    """Uma foto do quadro: RAM, VRAM, VSRAM e registradores da VDP do mesmo savestate."""

    def __init__(self, md):
        st = md.save_state()
        base = mdtest.VRAM_NO_STATE
        raw = st[base:base + 0x10000]
        v = bytearray(0x10000)
        v[0::2], v[1::2] = raw[1::2], raw[0::2]
        self.vram = bytes(v)
        vs = st[base + 0x10080:base + 0x10080 + 80]
        self.vsram = [vs[i] | vs[i + 1] << 8 for i in range(0, 80, 2)]
        self.regs = list(st[base + 0x10100:base + 0x10120])
        self.ram = md.ram()
        self.md = md

    def r8(self, a):
        a &= 0xFFFFFF
        if a < 0x400000:
            return ROMB[a] if a < len(ROMB) else 0
        return self.ram[a & 0xFFFF]

    def r16(self, a):
        return self.r8(a) << 8 | self.r8(a + 1)

    def r32(self, a):
        return self.r16(a) << 16 | self.r16(a + 2)

    def vw(self, a):
        return self.vram[a & 0xFFFF] << 8 | self.vram[(a + 1) & 0xFFFF]


def margem(est):
    return est.r16(WS_M) if est.r16(WS_MAGICO) == 0x5741 else 0


def desdobra(v, ref, mod=1024):
    """Valor de rolagem da VDP (mod 1024) desdobrado no inteiro mais perto de `ref`."""
    v %= mod
    k = round((ref - v) / mod)
    return v + k * mod


# Planos: (nametable, mapa, blocos, desloc. da linha, máscara da coluna, máscara do índice, câmera X, câmera Y, hs, vs)
PLANO_A = (0xC000, None, 0xFF0000, 0xFFC82E, 0xFFC832, 0xFFC834, 0xFFC094, 0xFFC090, 0, 0)
PLANO_B = (0xE000, 0xFFC836, 0xFFC83A, 0xFFC83E, 0xFFC842, 0xFFC844, 0xFFC80A, 0xFFC80C, 2, 1)


def palavra_mapa(est, plano, wx, wy):
    """Palavra da tabela de nomes que o mapa da RAM prevê no pixel (wx, wy) do mundo (como o streamer, $B9A8)."""
    _, mapa, blocos, sh, mc, mr = plano[:6]
    base_mapa = 0xFF0A04 if mapa is None else est.r32(mapa)
    base_blocos = blocos if mapa is None else est.r32(blocos)
    col, lin = wx >> 4, wy >> 4
    idx = (((lin << est.r16(sh)) & 0xFFFF) + (col & est.r16(mc))) & est.r16(mr)
    b = est.r8(base_mapa + idx)
    return est.r16(base_blocos + b * 8 + ((wy >> 3) & 1) * 4 + ((wx >> 3) & 1) * 2)


def hs_linha(est, y, qual):
    """Rolagem horizontal (valor cru) da linha y no plano qual (0 = A, 2 = B)."""
    base = (est.regs[13] & 0x3F) << 10
    modo = est.regs[11] & 3
    if modo == 0:
        a = base
    elif modo == 2:
        a = base + (y & ~7) * 4
    else:
        a = base + y * 4
    return est.vw(a + qual)


def confere_planos(est, linhas=224, m=None, so_a=False, soltas=False, tol=2):
    """Compara cada célula 8x8 visível da tela larga com a palavra que o mapa da RAM prevê, no plano A (sempre que o
    streamer do plano A está ligado, $FFE314) e no B (se o streamer dele está ligado, $FFDB0E, e a rolagem do B é igual
    em todas as linhas). Rolagem da VDP (H-scroll da VRAM, VSRAM) desdobrada perto da câmera da RAM. Fora do mapa:
    numa fase estreita (PRETO_ON) a célula tem de ser o bloco preto; nas outras conta em "fora".
    Linhas de 8 com rolagem diferente da câmera (faixas de céu ou efeito na rolagem por linha) ficam de fora ("soltas");
    tol: diferença aceita entre a rolagem e a câmera da RAM (no quadro intermediário da v0.3 a rolagem está a meio passo).
    Devolve dict: centro / faixa = células erradas na vista de 320 e nas faixas novas, fora, n, soltas, pior."""
    if m is None:
        m = margem(est)
    r = {"centro": 0, "faixa": 0, "fora": 0, "n": 0, "pior": None, "b": "não", "soltas": 0}
    mod = margem(est) > 0
    preto_on = mod and est.r8(PRETO_ON)
    mapa_e = est.r16(MAPA_E) * 16 if preto_on else 0
    mapa_l = est.r16(MAPA_L) * 16 if preto_on else (s16(est.r16(rx.CAM_MAX_X)) + 320 + (m if mod else 0))
    if est.r16(0xFFE314) == 0:
        return r
    planos = [PLANO_A]
    if not so_a and est.r16(0xFFDB0E):
        hs0 = [hs_linha(est, y, 2) for y in range(0, linhas, 8)]
        if len(set(hs0)) == 1:
            planos.append(PLANO_B)
            r["b"] = "sim"
    vs_por_coluna = bool(est.regs[11] & 4)
    for plano in planos:
        nt, camx_a, camy_a, hq, vq = plano[0], plano[6], plano[7], plano[8], plano[9]
        camx, camy = s16(est.r16(camx_a)), s16(est.r16(camy_a))
        vs = desdobra(est.vsram[vq], camy, 256)
        for cy in range(0, linhas, 8):
            hs = desdobra(hs_linha(est, cy, hq), -camx, 512)
            if abs(hs + camx) > tol:    # faixa de linhas com rolagem própria (céu, efeito): não é o mapa na câmera
                r["soltas"] += 1
                if not soltas:
                    continue
            for sx in range(-m, 320 + m, 8):
                if vs_por_coluna:
                    vs = desdobra(est.vsram[((sx + m) // 16) * 2 + vq] if 0 <= sx < 320 else est.vsram[vq], camy, 256)
                wy = cy + vs
                wx = sx - hs
                real = est.vw(nt + ((wy >> 3) & 31) * 128 + ((wx >> 3) & 63) * 2)
                r["n"] += 1
                if plano is PLANO_B and wx < 0:     # à esquerda do mapa do fundo: o streamer repete o mapa
                    r["fora"] += 1
                    continue
                if plano is PLANO_A and (wx < mapa_e or wx >= mapa_l):
                    if preto_on:
                        esperado = PRETO_W
                    else:
                        r["fora"] += 1
                        continue
                else:
                    esperado = palavra_mapa(est, plano, wx, wy)
                if real != esperado:
                    if 0 <= sx < 320:
                        r["centro"] += 1
                    else:
                        r["faixa"] += 1
                    if r["pior"] is None:
                        r["pior"] = ("AB"[plano is PLANO_B], sx, cy, wx, wy, hex(real), hex(esperado))
    return r


def sprites_vram(est):
    """Lista de sprites da VRAM (SAT em reg 5), seguindo os links: [(x, y, tam, attr)] em coordenadas de hardware."""
    sat = (est.regs[5] & 0x7F) << 9
    out, i, vistos = [], 0, set()
    while i not in vistos and len(out) < 80:
        vistos.add(i)
        a = sat + i * 8
        y, sl, at, x = est.vw(a), est.vw(a + 2), est.vw(a + 4), est.vw(a + 6)
        out.append((x & 0x1FF, y & 0x3FF, sl >> 8, at))
        i = sl & 0x7F
        if i == 0:
            break
    return out


def faixas_pretas(md, m=M_WIDE, limite=0):
    """Pixels não pretos nas faixas da tela larga (x < m e x >= 400 - m), em linhas pares. Devolve (esq, dir)."""
    im = imagem(md)
    if im.width < 400:
        return None
    px = im.load()
    e = sum(px[x, y] != (0, 0, 0) for x in range(m) for y in range(0, im.height, 2))
    d = sum(px[x, y] != (0, 0, 0) for x in range(400 - m, 400) for y in range(0, im.height, 2))
    return e, d
