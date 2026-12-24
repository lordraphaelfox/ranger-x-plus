"""Biblioteca dos testes do Ranger X Plus.

    import rx
    md = rx.abrir()                 # ROM do argumento 1 (ou a original); núcleo Wide; MD_OC=400 muda a CPU
    rx.ate_jogo(md)                 # do boot até a fase 1 jogando (título, menu e abertura pulados com START)
    rx.ir_fase(md, 5)               # com o jogo rodando: carrega o registro de fase 5 do conjunto da dificuldade
    rx.ir_fase(md, 5, 0)            # idem, no conjunto da dificuldade 0

Sem savestate: a troca de fase escreve o registro em $FFCC74, e o laço de fases do próprio jogo ($3184) carrega
(é o mesmo caminho do fim de fase, sem a espera de $E0 voltas). Endereços: NOTAS.md.
"""
import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PROJ = AQUI.parent
RAIZ = PROJ.parents[1]
sys.path.insert(0, str(RAIZ / "ferramentas"))
from mdtest import MD  # noqa: E402

ROM_ORIGINAL = RAIZ / "roms" / "Ranger X (USA).bin"
ROM_MOD = PROJ / "build" / "ranger-x-plus.bin"
WIDE = RAIZ / "ferramentas" / "bin" / "libretro" / "wide" / "genesis_plus_gx_wide_libretro.dll"
NORMAL = RAIZ / "ferramentas" / "bin" / "libretro" / "genesis_plus_gx_libretro.dll"
ROMB = open(ROM_ORIGINAL, "rb").read() if ROM_ORIGINAL.is_file() else b""

# --- RAM (NOTAS.md) ---
MODO = 0xFFBE04         # b: estado do laço do boot ($3E8): 0 logos, $0C/$12 título e menu, $18 jogo, $1E final
VINTS = 0xFFC258        # w: V-ints desde a última volta (a espera $A1F6 pede 2 e zera)
VINT_PEDIDO = 0xFFC254  # b: trabalho pedido à V-int (tabela $FDC)
VOLTAS = 0xFFC14E       # w: +1 por volta do laço da fase ($AFB0) = contador do laço (30/s sem lentidão)
PAD = 0xFFC11C          # b: controle 1 preso (S A C B R L D U); $C11D = X Y Z M nos bits 2 1 0 / 3
PAD_NOVO = 0xFFC256     # w: apertado agora
ESQUEMA = 0xFFFE06      # w: esquema de botões 0-5 (OPTIONS)
DIFIC = 0xFFFE08        # w: dificuldade 0-3 (OPTIONS; padrão 1) -> $FFF080 escolhe o conjunto de fases
DEMO = 0xFFFE0A         # w: 1 demonstração, 2 gravador de demonstração (sobra de desenvolvimento)
VIDAS = 0xFFFE02        # w: 3 ao começar
CONJ = 0xFFF080         # w: conjunto de fases em uso (= dificuldade; 1 na demonstração)
FASE = 0xFFCC74         # w: registro de fase em uso (tabela $22C0, $40 bytes)
FASE_ANT = 0xFFCC76     # w: registro carregado (o laço recarrega quando FASE muda e TRANS = 0)
TRANS = 0xFFF036        # w: transição de fase em andamento (contagem)
FIM_T = 0xFFF00C        # w: voltas com a fase limpa ($E0 = fim de fase)
ALVOS = 0xFFE652        # w: alvos vivos contados nesta volta (fase acaba com 0)
GAMEOVER = 0xFFF020     # w: 0 jogando; 1..$E0 game over (em $E0 volta ao modo 0)
CONTINUA = 0xFFF01E     # w: contagem "aperte START" depois da morte ($140 voltas)
MORTO = 0xFFD728        # w: 1.. robô destruído (em $10 começa a contagem)
INVULN = 0xFFF034       # w: invulnerável (pisca) por N voltas: $40 ao começar a fase e ao continuar
VIDA = 0xFFD722         # w: vida do robô 0-$3E
VIDA_EX = 0xFFF016      # w: vida do Ex-Up 0-$3E
ENERGIA = 0xFFD6FC      # w: energia das armas ($F80 cheia)
ARMA = 0xFFD6FA         # w: arma especial 0-7
ARMAS = 0xFFDAFA        # 7 bytes: arma especial disponível
VIRT = 0xFFD72A         # w: controle virtual (depois do esquema): $01 cima, $02 baixo, $04 esq, $08 dir,
                        #    $10 tiro, $20 olha à dir., $40 olha à esq.; byte baixo: $01 Ex-Up à dir., $02 especial,
                        #    $04 Ex-Up à esq.
OLHA = 0xFFD4B8         # w: 1 olha à direita
X, Y = 0xFFC128, 0xFFC12C   # l: robô 16.16 (pixel na palavra alta)
CAM_X, CAM_Y = 0xFFC094, 0xFFC090  # w: câmera (pixel)
CAM_MIN_X, CAM_MIN_Y, CAM_MAX_X, CAM_MAX_Y = 0xFFC84A, 0xFFC84C, 0xFFC84E, 0xFFC850
EX_X, EX_Y = 0xFFD6CA, 0xFFD6CE     # l: Ex-Up 16.16
EX_ON = 0xFFD6C6        # w: 1 = fase com o Ex-Up de moto (modo 1 do registro)
EX_ACOPLA = 0xFFD6C8    # w: 0 solto, 1 robô montado, 2/3 acoplando/acoplado
VEIC_ON = 0xFFE318      # w: 1 = fase com o veículo (modo 2 do registro)
VEIC = 0xFFE52A         # w: estado do acoplamento no veículo (2 = montado)

# --- co-op (seção 2, patch/coop.asm) ---
P2_PAD = 0xFFF840       # b: porta 2 presa (S A C B R L D U), lida na V-int
P2_ON = 0xFFF843        # b: P2 no controle do Ex-Up
P2_OCIO = 0xFFF844      # w: quadros sem tocar no controle 2 (1800 = sai)
P2_BARRA = 0xFFF846     # w: barra de pairar (0-45)
P2_MIRA = 0xFFF848      # w: ângulo do atirador (0 cima, $40 direita...)
P2_CAIDO = 0xFFF84C     # b: Ex-Up destroço
R_CAIDO = 0xFFF84D      # b: robô destroço segurado
REVIVE = 0xFFF84E       # w: voltas perto do destroço (45 revive)
P2_INV = 0xFFF850       # w: invulnerável do Ex-Up
PRESO = 0xFFF854        # w: contagem do teleporte
P2_PULA = 0xFFF863      # b: pulos atendidos (conta)
P2_TELE = 0xFFF864      # w: teleportes (conta)
P2_REVS = 0xFFF866      # w: revividas (byte alto robô, baixo Ex-Up)
P2_CKPT = 0xFFF868      # w: os dois caídos -> continua no lugar (conta)
P2_TIROS = 0xFFF86A     # w: tiros do atirador e da plataforma (conta)
TESTE_DANO = 0xFFF86C   # b: só no build de teste: 1 mata o robô, 2 mata o Ex-Up, 3 dano acoplado mortal
EX_LADO = 0xFFD6DA      # w: 1 = Ex-Up virado para a direita
EX_VX, EX_VY = 0xFFD6D2, 0xFFD6D6   # l: velocidade do Ex-Up 16.16
VOA_X, VOA_Y = 0xFFE31A, 0xFFE31E   # w: plataforma voadora
TIROS = 0xFFCCA4        # 32 projéteis de $40 bytes (+0 tipo, +2 x, +6 y, +$A vx.l, +$E vy.l, +$12 ângulo)


# --- extras (seção 3, patch/extras.asm) ---
EX_MAG = 0xFFF880       # w: $5333 = seção 3 presente (gravado no título e ao começar o jogo)
SV_CARREGA = 0xFFF882   # b: CONTINUE escolhido
SV_EXTRA = 0xFFF883     # b: jogando a fase extra
SV_GRAVOU = 0xFFF884    # w: gravações na SRAM
SV_CARREGOU = 0xFFF886  # w: CONTINUEs carregados
MORTE_T = 0xFFF888      # w: voltas parado depois da explosão
MORTES = 0xFFF88A       # w: continuações sem vida (1P)
XZ_PEND = 0xFFF88D      # b: trocas de arma pedidas
TROCAS = 0xFFF88E       # w: trocas por X/Z
MENU_N = 0xFFF890       # w: itens do menu novo (0 = menu do original)
MENU_SEL = 0xFFF892     # w: item com o cursor
EXTRA_FIM = 0xFFF89A    # w: fases extras terminadas
TESTE_FIM = 0xFFF89C    # b: só no build de teste: o fim de fase vê 0 alvos
VIRANDO = 0xFFD4BC      # w: contador de virada
VY = 0xFFC134           # l: velocidade vertical do robô (16.16)
COMB = 0xFFCC8C         # w: combustível do jato (0-$C0)
ANIM_ARMA = 0xFFDAF8    # w: animação da troca de arma
PONTOS_AC = 0xFFEA6C    # l: pontos (acumulador)
FASE_EXTRA = 14
# SRAM (palavras em $200000; md.sram() devolve os bytes na ordem da CPU)
SR_REG, SR_ZER = 0x10, 0x40


def tem_extras(md):
    return md.r16(EX_MAG) == 0x5333


def linha_texto(md, linha, vram=None):
    """Texto do plano A ($C000, 64 células por linha) na fonte do título (tile = ASCII - $20)."""
    v = vram or md.vram()
    s = ""
    for c in range(32):
        w = int.from_bytes(v[0xC000 + (linha * 64 + c) * 2:0xC000 + (linha * 64 + c) * 2 + 2], "big") & 0x7FF
        s += chr(w + 0x20) if 0 < w < 0x60 else " "
    return s


def menu_textos(md):
    v = md.vram()
    return [linha_texto(md, r, v).strip(" >") for r in range(15, 22)]


def ate_menu(md, max_frames=4000):
    """Do boot até a lista do menu (depois do START no PRESS START). Devolve as linhas 15-21 do plano A."""
    f0 = md.frame
    while md.frame - f0 < max_frames and modo(md) != M_MENU:
        md.run(1, *(["START"] if md.frame % 30 < 4 else []))
    md.run(30)
    while md.frame - f0 < max_frames:
        t = menu_textos(md)
        if any(x.endswith(("START", "CONTINUE", "NEW GAME")) for x in t):
            md.run(10)
            return menu_textos(md)
        md.press("START", 4, 20)
    raise TimeoutError(f"menu não abriu (modo {modo(md):#x})")


def escolher(md, n, max_frames=3000):
    """No menu aberto: desce n itens e confirma com START; espera a fase andar."""
    for _ in range(n):
        md.press("DOWN", 4, 8)
    md.press("START", 4, 8)
    f0 = md.frame
    while md.frame - f0 < max_frames:
        if modo(md) == M_JOGO and md.r16(TRANS) == 0 and jogando(md, 4):
            return md.frame - f0
        md.run(1, *(["START"] if md.frame % 30 < 4 else []))   # pula a abertura
    raise TimeoutError(f"não chegou ao jogo (modo {modo(md):#x})")


def fim_de_fase(md, max_frames=900):
    """Só no build de teste: acaba a fase pelo caminho do jogo (0 alvos, $FFF00C até $E0) e espera a próxima andar."""
    f = md.r16(FASE)
    md.w8(TESTE_FIM, 1)
    md.w16(FIM_T, 0xD8)
    f0 = md.frame
    while md.frame - f0 < max_frames and md.r16(FASE) == f and modo(md) == M_JOGO:
        md.run(1)
    md.w8(TESTE_FIM, 0)
    return md.r16(FASE) != f


def sram_pad(dados):
    return bytes(dados) + b"\xff" * (0x10000 - len(dados))


def p2_entrar(md, max_frames=120):
    """START no controle 2 até o P2 entrar (fase com Ex-Up)."""
    f0 = md.frame
    while md.frame - f0 < max_frames:
        if md.r8(P2_ON):
            return True
        md.press("2:START", 4, 6)
    return bool(md.r8(P2_ON))


# modos do laço do boot ($FFBE04, tabela $3F8)
M_LOGO, M_TITULO, M_MENU, M_JOGO, M_FINAL = 0x00, 0x0C, 0x12, 0x18, 0x1E

TABELA_FASES = 0x22C0
CONJUNTOS = [0, 15, 29, 43]       # $22B8: primeiro registro de cada dificuldade


def s16(v):
    return v - 0x10000 if v & 0x8000 else v


def campo(reg, i):
    """Palavra i (com sinal) do registro de fase reg."""
    a = TABELA_FASES + reg * 0x40 + 2 * i
    return s16(int.from_bytes(ROMB[a:a + 2], "big"))


def fases(conj=1):
    """Registros jogáveis do conjunto: [(registro, mapa)], sem o final (mapa $100) e sem o -1."""
    r, out = CONJUNTOS[conj], []
    while campo(r, 0) not in (-1, 0x100):
        out.append((r, campo(r, 0)))
        r += 1
    return out


def rom_do_argumento():
    if len(sys.argv) > 1 and sys.argv[1] and Path(sys.argv[1]).is_file():
        return sys.argv[1]
    return str(ROM_ORIGINAL)


def abrir(rom=None, wide=None, oc=None, pad=6):
    """wide=None: núcleo da variável RX_NUCLEO (wide, o padrão, ou normal)."""
    if wide is None:
        wide = os.environ.get("RX_NUCLEO", "wide") != "normal"
    opcoes = {}
    if oc:
        opcoes = {"genesis_plus_gx_overclock": str(oc), "genesis_plus_gx_wide_overclock": str(oc)}
    return MD(rom or rom_do_argumento(), nucleo=WIDE if wide else NORMAL, opcoes=opcoes, pad=pad)


def modo(md):
    return md.r8(MODO)


def no_titulo(md):
    return modo(md) in (M_TITULO, M_MENU)


def jogando(md, n=8):
    """Laço da fase andando: o contador de voltas sobe em n quadros."""
    v = md.r16(VOLTAS)
    md.run(n)
    return modo(md) == M_JOGO and md.r16(VOLTAS) != v


def ate_jogo(md, max_frames=4000):
    """Do boot (ou do título) até a fase jogando: START a cada 30 quadros (título, menu, abertura)."""
    f0 = md.frame
    while md.frame - f0 < max_frames:
        if modo(md) == M_JOGO and md.r16(TRANS) == 0 and jogando(md, 4):
            return md.frame - f0
        md.run(1, *(["START"] if md.frame % 30 < 4 else []))
    raise TimeoutError(f"não chegou ao jogo (modo {modo(md):#x})")


def ir_fase(md, reg, conj=None, max_frames=3000):
    """Carrega o registro de fase reg (índice absoluto da tabela, ou relativo ao conjunto se conj for dado)."""
    if conj is not None:
        reg = CONJUNTOS[conj] + reg
    md.w16(FASE, reg)
    md.w16(TRANS, 0)
    f0 = md.frame
    md.run(2)
    while md.frame - f0 < max_frames:
        if md.r16(FASE_ANT) == reg and md.r16(TRANS) == 0 and modo(md) == M_JOGO and jogando(md, 4):
            return md.frame - f0
        md.run(1, *(["START"] if md.frame % 30 < 4 else []))   # START pula a abertura do episódio
    raise TimeoutError(f"não carregou a fase {reg} (modo {modo(md):#x}, fase {md.r16(FASE)})")


def esperar_controle(md, max_frames=600):
    """Até acabar a invulnerabilidade do começo da fase ($F034 = 0): antes disso a pausa não pega."""
    md.run_until(lambda m: m.r16(INVULN) == 0, max_frames)


def pausar(md, max_frames=300):
    """START até o laço parar (pausa); devolve os quadros gastos."""
    f0 = md.frame
    while md.frame - f0 < max_frames:
        md.run(5, "START")
        md.run(6)
        v = md.r16(VOLTAS)
        md.run(10)
        if md.r16(VOLTAS) == v:
            return md.frame - f0
        if md.frame - f0 > 20:          # não pegou: talvez tenha pausado e saído; espera e tenta de novo
            md.run(9)
    raise TimeoutError("não pausou")


def despausar(md, max_frames=300):
    f0 = md.frame
    while md.frame - f0 < max_frames:
        md.run(5, "START")
        md.run(6)
        v = md.r16(VOLTAS)
        md.run(10)
        if md.r16(VOLTAS) != v:
            return md.frame - f0
    raise TimeoutError("não saiu da pausa")


def codigo_pausa(md):
    """Na pausa: cima baixo cima baixo cima baixo C B A direita esquerda (tabela $5DBC). Depois, na pausa,
    B pula a fase e A liga o passo a passo."""
    for b in "UP DOWN UP DOWN UP DOWN C B A RIGHT LEFT".split():
        md.press(b, 4, 6)


def montar(md):
    """Põe o robô logo acima do Ex-Up (moto, modo 1): ele cai e monta ($D6C8 = 1)."""
    md.w16(X, md.r16(EX_X))
    md.w16(Y, md.r16(EX_Y) - 30)
    md.run(30)
    return md.r16(EX_ACOPLA)


def acoplar(md):
    """Monta e aperta baixo: robô e Ex-Up viram um veículo só ($D6C8 = 3)."""
    montar(md)
    md.run(6, "DOWN")
    md.run(40)
    return md.r16(EX_ACOPLA)


def jogar_e_medir(md, quadros=1200, semente=1, invencivel=True, p2=False):
    """Joga ao acaso (direita na maior parte, tiro, jato, viradas) e mede o laço da fase.
    p2: o P2 entra (START no controle 2) e joga ao acaso também (anda, atira, pula, paira, vira, mira).
    Devolve dict: amostras (voltas a cada 60 quadros, só com o jogo andando: sem morte nem carga no meio),
    pior (maior intervalo entre voltas, em quadros; 2 = 30 Hz), crash (texto ou None).
    Crash = saiu do modo $18, ou laço parado 10 s (as exceções do 68000 caem no laço eterno $200)."""
    import random
    rnd = random.Random(semente)
    amostras, crash, pior = [], None, 0
    parado = gap = 0
    f = 0
    if p2:
        p2_entrar(md, 60)
    while f < quadros:
        q = md.r16(VOLTAS)
        dirs = ["RIGHT"] if rnd.random() < .7 else (["LEFT"] if rnd.random() < .5 else [])
        if rnd.random() < .1:
            dirs.append("DOWN")
        limpo = True
        for i in range(6):
            if invencivel:
                md.w16(VIDA, 0x3E)
                md.w16(VIDA_EX, 0x3E)
            if md.r16(CONTINUA):                  # caiu num buraco: continua
                md.run(4, "START")
                limpo = False
            b = list(dirs)
            if rnd.random() < .6:
                b.append("B")
            if rnd.random() < .3:
                b.append("UP")
            if rnd.random() < .1:
                b.append(rnd.choice(["A", "C", "Y"]))
            if p2:
                b += ["2:" + x for x in rnd.choice([["RIGHT"], ["RIGHT", "B"], ["LEFT"], ["RIGHT", "C"], ["C"],
                                                    ["UP", "RIGHT", "B"], ["DOWN"], ["A"], ["B"], ["UP"]])]
            for k in range(10):
                v = md.r16(VOLTAS)
                md.run(1, *b)
                if md.r16(VOLTAS) == v:
                    gap += 1
                else:
                    if limpo:
                        pior = max(pior, gap + 1)
                    gap = 0
            if modo(md) != M_JOGO:
                crash = f"modo {modo(md):#x} no quadro {md.frame}"
                break
            limpo = limpo and md.r16(TRANS) == 0 and md.r16(MORTO) == 0
        f += 60
        if crash:
            break
        dq = (md.r16(VOLTAS) - q) & 0xFFFF
        parado = parado + 1 if dq == 0 else 0
        if parado >= 10:
            crash = f"laço parado 10 s (quadro {md.frame}) — exceção no laço $200?"
            break
        if limpo:
            amostras.append(dq)
    return {"amostras": amostras, "crash": crash, "pior": pior}


def resumo_lentidao(amostras, limite=25):
    """Voltas por segundo (30 = sem lentidão); 'lentos' = amostras abaixo do limite (25 = 50/60 do critério)."""
    if not amostras:
        return {"media": 0, "min": 0, "lentos": 0, "seq": 0, "n": 0}
    seq = mx = 0
    for v in amostras:
        seq = seq + 1 if v < limite else 0
        mx = max(mx, seq)
    return {"media": sum(amostras) / len(amostras), "min": min(amostras), "lentos": sum(v < limite for v in amostras),
            "seq": mx, "n": len(amostras)}


def robo(md):
    return md.r16(X), md.r16(Y)


def resumo(md):
    return (f"modo {modo(md):#x} fase {md.r16(FASE)} robô {robo(md)} cam ({s16(md.r16(CAM_X))},{s16(md.r16(CAM_Y))}) "
            f"vida {md.r16(VIDA)} ex {md.r16(VIDA_EX)} vidas {md.r16(VIDAS)} morto {md.r16(MORTO)} "
            f"go {md.r16(GAMEOVER)} voltas {md.r16(VOLTAS)}")


def confere(ok, msg):
    print(("OK   " if ok else "FALHA ") + msg, flush=True)
    if not ok:
        confere.falhas += 1
    return ok


confere.falhas = 0


def fim():
    print("PASSOU" if confere.falhas == 0 else f"FALHOU ({confere.falhas})")
    sys.exit(1 if confere.falhas else 0)


if __name__ == "__main__":
    md = abrir()
    print("chegou em", ate_jogo(md), "quadros:", resumo(md))
