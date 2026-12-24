"""RAM livre para o mod: sentinela gravada no título e conferida depois do jogo inteiro: jogo novo de verdade (menu e
abertura), as 13 fases do conjunto normal e a escondida jogadas ao acaso (com acoplamento no Ex-Up), morte e continue,
game over sem START e com 0 vidas, pausa com o código, final e créditos, e o ciclo de demonstração do título.

    python teste_ram_livre.py [ROM]

Faixas (NOTAS.md, "RAM livre"): nenhuma instrução as referencia (mdghidra faixa: só DATA falso, de tabelas lidas
como ponteiro), e nenhuma foi escrita em 52 execuções do MAME (mdtrace --escrita, jogo inteiro). A pilha começa em
$FFFE00 e desceu no máximo a $FFFD30 (V-int aninhada); o motor das cenas usa $FFF600-$FFF64F. O boot quente zera
$FF0000-$FFFDFF; $FFFE00-$FFFFFF só é zerada no boot frio (sem a marca 'init' em $FFFFFC).
"""
import rx
from rx import confere

FAIXAS = [(0xFFF100, 0xFFF600), (0xFFF700, 0xFFFC00), (0xFFFE20, 0xFFFF00)]
# $FF4000-$FF5FFF: buffer das cenas (o código em RAM do título/menu escreve nele), livre só nas fases: sentinela
# gravada ao entrar em cada fase e conferida depois de jogá-la (a v0.3 põe os buffers do quadro do meio no meio dela)
FASE_BUF = (0xFF4AA0, 0xFF6000)
# em uso pelo mod: seção 1 (wide.asm, comum.asm: até $F82F), 2 (coop.asm: $F840-$F86F), 3 ($F880-$F89F) e v0.3
# (interpola.asm: $F8A0-$F8EF, $F100-$F47F e os buffers $FF5000-$FF5E3F)
USADAS = [(0xFFF700, 0xFFF8F0), (0xFFF100, 0xFFF480), (0xFF5000, 0xFF5E40)]


def tira(faixas, usadas):
    out = []
    for a, b in faixas:
        partes = [(a, b)]
        for u, v in usadas:
            partes = [p for x, y in partes for p in ((x, min(y, u)), (max(x, v), y)) if p[0] < p[1]]
        out += partes
    return out


def padrao(ini, fim):
    return bytes((0xA5 ^ (i * 7)) & 0xFF for i in range(fim - ini))


def gravar(md):
    for a, b in FAIXAS:
        md.write(a, padrao(a, b))


def mexidas(md):
    ruins = []
    for a, b in FAIXAS:
        d = md.read(a, b - a)
        p = padrao(a, b)
        dif = [a + i for i in range(b - a) if d[i] != p[i]]
        if dif:
            ruins.append(f"${dif[0]:06X}-${dif[-1]:06X} ({len(dif)} bytes)")
    return ruins


def buf_mexido(md, faixas):
    ruins = []
    for a, b in faixas:
        d, p = md.read(a, b - a), padrao(a, b)
        dif = [a + i for i in range(b - a) if d[i] != p[i]]
        if dif:
            ruins.append(f"${dif[0]:06X}-${dif[-1]:06X} ({len(dif)} bytes)")
    return ruins


def main():
    global FAIXAS
    md = rx.abrir()
    md.run_until(rx.no_titulo, 1500)
    if md.r16(0xFFF708) == 0x5741:      # ROM do mod: a parte já usada fica de fora
        FAIXAS = tira(FAIXAS, USADAS)
        print("mod: " + ", ".join(f"${u:06X}-${v - 1:06X}" for u, v in USADAS) + " em uso, fora da conferência")
    buf = tira([FASE_BUF], USADAS) if md.r16(0xFFF708) == 0x5741 else [FASE_BUF]
    gravar(md)
    rx.ate_jogo(md)
    ok = confere(not mexidas(md), f"sentinela intacta depois do menu e da abertura da fase 1 {mexidas(md)}")
    crashes = []
    for reg, _ in rx.fases(1) + [(14, 0)]:
        rx.ir_fase(md, reg)
        for a, b in buf:
            md.write(a, padrao(a, b))
        if rx.campo(reg, 23) == 1 and reg % 2:
            rx.acoplar(md)
        r = rx.jogar_e_medir(md, 600, semente=reg)
        if r["crash"]:
            crashes.append((reg, r["crash"]))
        if buf_mexido(md, buf):
            confere(False, f"buffer de cena mexido durante a fase {reg}: {buf_mexido(md, buf)}")
            ok = False
            break
        if mexidas(md):
            confere(False, f"sentinela mexida na fase {reg}: {mexidas(md)}")
            ok = False
            break
    ok = ok and confere(not crashes and not mexidas(md), f"sentinela intacta depois das 14 fases jogadas {crashes}")
    ok = ok and confere(True, "buffer de cena " + ", ".join(f"${a:06X}-${b - 1:06X}" for a, b in buf)
                        + " intacto durante cada uma das 14 fases")
    rx.ir_fase(md, 17)
    rx.esperar_controle(md)
    if rx.tem_extras(md):               # seção 3: sem vidas, a morte continua no lugar e não há game over
        for vidas in (3, 0):
            n = md.r16(rx.MORTES)
            md.w16(rx.VIDAS, vidas)
            md.w16(rx.MORTO, 1)
            md.run_until(lambda m: m.r16(rx.MORTES) == n + 1, 300)
            md.run(60)
        rx.ir_fase(md, 15)
    else:
        md.w16(rx.MORTO, 1)
        md.run_until(lambda m: m.r16(rx.CONTINUA) != 0, 200)
        md.run(6, "START")
        md.run(60)
        md.w16(rx.MORTO, 1)
        md.run_until(lambda m: m.r16(rx.GAMEOVER) != 0, 1500)
        md.run_until(rx.no_titulo, 3000)
        rx.ate_jogo(md)
        rx.esperar_controle(md)
        md.w16(rx.VIDAS, 0)
        md.w16(rx.MORTO, 1)
        md.run_until(rx.no_titulo, 3000)
        rx.ate_jogo(md)
    rx.esperar_controle(md)
    rx.pausar(md)
    rx.codigo_pausa(md)
    md.press("B", 4, 10)
    md.run_until(lambda m: m.r16(rx.FASE_ANT) == 16 and m.r16(rx.TRANS) == 0, 1500)
    confere(not mexidas(md), f"sentinela intacta depois de morte, continue, game overs (sem eles no mod) e código da pausa {mexidas(md)}")
    md.w16(rx.FASE, 28)
    md.w16(rx.TRANS, 0)
    md.run_until(lambda m: rx.modo(m) == rx.M_LOGO, 12000)
    md.run_until(rx.no_titulo, 1500)
    md.run(9000)                                  # título parado: demonstrações
    confere(not mexidas(md), f"sentinela intacta depois do final, créditos e demonstrações (modo {rx.modo(md):#x}) "
            f"{mexidas(md)}")
    rx.fim()


if __name__ == "__main__":
    main()
