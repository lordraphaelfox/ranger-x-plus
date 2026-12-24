"""Base: boot (soma da ROM conferida em $32C), título e menu, jogo novo de verdade (fase 1 com abertura), as 13 fases do
conjunto normal e a escondida (conjunto 0, registro 14), robô andando em cada uma, Ex-Up: montar, acoplar, trocar de
arma acoplado e desacoplar; Ex-Up destruído; morte com "aperte START" (continua no lugar, perde 1 vida), game over sem
START e com 0 vidas (volta aos logos e ao título), pausa, código da pausa (B pula a fase) e o final.

    python teste_base.py [ROM]          MD_OC=400 muda a CPU Speed (os dois núcleos)
"""
import rx
from rx import confere


def boot_e_jogo_novo(md):
    md.run_until(lambda m: rx.no_titulo(m), 1500)
    confere(rx.no_titulo(md), f"boot passa pela soma da ROM e chega ao título (quadro {md.frame})")
    f = rx.ate_jogo(md)
    confere((md.r16(0xFFFE04), md.r16(rx.ESQUEMA), md.r16(rx.DIFIC)) == (1, 0, 1),
            "opções iniciadas no menu: esquema de botões 0 e dificuldade 1 (normal)")
    confere(md.r16(rx.FASE) == 15 and md.r16(rx.CONJ) == 1 and md.r16(rx.DEMO) == 0,
            f"START no título, START GAME e abertura pulada: fase 1 (registro 15, conjunto 1) em {f} quadros")
    confere((md.r16(rx.VIDAS), md.r16(rx.VIDA), md.r16(rx.VIDA_EX), md.r16(rx.ENERGIA), md.r16(rx.ARMA)) ==
            (3, 0x3E, 0x3E, 0xF80, 0) and md.read(rx.ARMAS, 7) == bytes([1, 1, 0, 0, 0, 0, 0]),
            "começa com 3 vidas, vida e Ex-Up em $3E, energia $F80 e duas armas especiais (0 e 1)")
    rx.esperar_controle(md)
    x = rx.robo(md)[0]
    md.run(60, "RIGHT")
    confere(rx.robo(md)[0] > x + 60, f"robô anda para a direita ({x} -> {rx.robo(md)[0]})")
    v = md.r16(rx.VOLTAS)
    md.run(60)
    confere(13 <= (md.r16(rx.VOLTAS) - v) & 0xFFFF <= 31, f"laço da fase a ~30 voltas/s ({(md.r16(rx.VOLTAS) - v) & 0xFFFF} em 60 quadros)")


def fases(md):
    ruins = []
    lista = rx.fases(1) + [(14, 0)]
    for reg, mapa in lista:
        try:
            rx.ir_fase(md, reg)
        except TimeoutError as e:
            ruins.append(f"{reg}: {e}")
            continue
        x0, y0 = rx.robo(md)
        md.run(60, "RIGHT")
        md.run(20, "UP")
        x1, y1 = rx.robo(md)
        if md.r16(rx.FASE_ANT) != reg or (abs(x1 - x0) < 16 and abs(y1 - y0) < 16) or md.r16(rx.MORTO):
            ruins.append(f"{reg}: {rx.resumo(md)} ({x0},{y0})->({x1},{y1})")
    confere(not ruins, f"os {len(lista)} registros (13 do conjunto normal + o escondido 14) carregam e o robô se move {ruins}")


def ex_up(md):
    rx.ir_fase(md, 15)
    rx.esperar_controle(md)
    rx.montar(md)
    montou = md.r16(rx.EX_ACOPLA)
    md.run(6, "DOWN")
    md.run(40)
    confere((montou, md.r16(rx.EX_ACOPLA), md.r16(0xFFE530)) == (1, 3, 1),
            f"robô monta no Ex-Up (estado {montou}) e acopla com baixo (estado {md.r16(rx.EX_ACOPLA)})")
    md.w16(rx.ENERGIA, 0x100)
    md.run(30)
    confere(md.r16(rx.ENERGIA) > 0x100, f"acoplado, a energia recarrega ({md.r16(rx.ENERGIA):#x})")
    a = md.r16(rx.ARMA)
    md.press("Y", 4, 30)
    b = md.r16(rx.ARMA)
    md.press("B", 4, 30)
    confere(b != a and md.r16(rx.ARMA) == a, f"acoplado, Y e B trocam a arma especial ({a} -> {b} -> {md.r16(rx.ARMA)})")
    x = md.r16(rx.EX_X)
    md.run(60, "RIGHT")
    confere(md.r16(rx.EX_X) > x + 60 and abs(rx.robo(md)[0] - md.r16(rx.EX_X)) < 8,
            f"acoplado, o veículo anda com o robô ({x} -> {md.r16(rx.EX_X)})")
    md.press("UP", 6, 40)
    confere(md.r16(rx.EX_ACOPLA) in (0, 1) and md.r16(0xFFE530) == 0,
            f"cima desacopla (estado {md.r16(rx.EX_ACOPLA)})")
    md.w16(rx.VIDA_EX, 0)
    md.run(60, "RIGHT")
    confere(md.r16(rx.MORTO) == 0 and md.r16(0xFFD6E2) >= 0x14, "Ex-Up destruído: o robô segue (só o Ex-Up explode)")


def morte(md):
    rx.ir_fase(md, 17)
    rx.esperar_controle(md)
    md.run(60, "RIGHT")
    pos = rx.robo(md)
    if rx.tem_extras(md):               # seção 3: sem contagem e sem gastar vida, continua sozinho no lugar
        n = md.r16(rx.MORTES)
        md.w16(rx.MORTO, 1)
        md.run(50)
        confere(md.r16(rx.CONTINUA) == 0 and md.r16(rx.MORTO) == 15, f"mod, morte: explode e espera, sem a contagem "
                f"'aperte START' (morto {md.r16(rx.MORTO)}, contagem {md.r16(rx.CONTINUA)})")
        md.run_until(lambda m: m.r16(rx.MORTES) == n + 1, 200)
        md.run(20)
        confere((md.r16(rx.VIDAS), md.r16(rx.VIDA), md.r16(rx.VIDA_EX), md.r16(rx.MORTO)) == (3, 0x3E, 0x3E, 0)
                and rx.robo(md) == pos and md.r16(rx.FASE_ANT) == 17,
                f"mod: continua no mesmo lugar, sem perder vida, vida cheia ({rx.resumo(md)})")
        return
    md.w16(rx.MORTO, 1)
    md.run_until(lambda m: m.r16(rx.CONTINUA) != 0, 200)
    c = md.r16(rx.CONTINUA)
    md.run(20)
    confere(c >= 0x13C and md.r16(rx.CONTINUA) < c, f"morte: contagem 'aperte START' começa em $140 e desce ({c:#x})")
    md.run(6, "START")
    md.run(20)
    confere((md.r16(rx.VIDAS), md.r16(rx.VIDA), md.r16(rx.VIDA_EX), md.r16(rx.MORTO)) == (2, 0x3E, 0x3E, 0)
            and rx.robo(md) == pos and md.r16(rx.FASE_ANT) == 17,
            f"START: continua no mesmo lugar, com 1 vida a menos e vida cheia ({rx.resumo(md)})")


def game_over(md, zero_vidas):
    rx.ir_fase(md, 15)
    rx.esperar_controle(md)
    if zero_vidas:
        md.w16(rx.VIDAS, 0)
    if rx.tem_extras(md):               # seção 3: não há game over, nem com 0 vidas
        n = md.r16(rx.MORTES)
        md.w16(rx.MORTO, 1)
        md.run(500)
        confere(md.r16(rx.GAMEOVER) == 0 and md.r16(rx.MORTES) == n + 1 and rx.jogando(md),
                f"mod, {'0 vidas' if zero_vidas else 'sem START'}: sem game over, o jogo segue ({rx.resumo(md)})")
        return
    md.w16(rx.MORTO, 1)
    md.run_until(lambda m: m.r16(rx.GAMEOVER) != 0, 1500 if not zero_vidas else 200)
    f0 = md.frame
    md.run_until(lambda m: rx.modo(m) == rx.M_LOGO, 1000)
    md.run_until(rx.no_titulo, 1500)
    txt = "com 0 vidas: game over logo depois da explosão" if zero_vidas else "sem START: a contagem acaba em game over"
    confere(rx.no_titulo(md), f"{txt}, e o jogo volta aos logos e ao título ({md.frame - f0} quadros)")
    rx.ate_jogo(md)
    confere(md.r16(rx.VIDAS) == 3 and md.r16(rx.FASE) == 15, "jogo novo depois do game over: fase 1 com 3 vidas")


def pausa_e_final(md):
    rx.ir_fase(md, 15)
    rx.esperar_controle(md)
    rx.pausar(md)
    v = md.r16(rx.VOLTAS)
    md.run(60, "RIGHT")
    confere(md.r16(rx.VOLTAS) == v, "pausa: o laço para")
    rx.codigo_pausa(md)
    confere(md.r16(0xFFF094) == 11, "código da pausa aceito (cima baixo cima baixo cima baixo C B A direita esquerda)")
    md.press("B", 4, 10)
    md.run_until(lambda m: m.r16(rx.FASE_ANT) == 16 and m.r16(rx.TRANS) == 0, 1500)
    confere(md.r16(rx.FASE_ANT) == 16, "código + B: pula para a fase seguinte (registro 16)")
    md.w16(rx.FASE, 28)                 # registro 28: mapa $100 = final
    md.w16(rx.TRANS, 0)
    md.run_until(lambda m: rx.modo(m) == rx.M_LOGO, 12000)
    md.run_until(rx.no_titulo, 1500)
    confere(rx.no_titulo(md), "final (registro 28): cena final e créditos, depois logos e título")


def main():
    md = rx.abrir()
    boot_e_jogo_novo(md)
    fases(md)
    ex_up(md)
    morte(md)
    game_over(md, False)
    game_over(md, True)
    pausa_e_final(md)
    rx.fim()


if __name__ == "__main__":
    main()
