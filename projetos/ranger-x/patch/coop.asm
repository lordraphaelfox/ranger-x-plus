; ---------------------------------------------------------------------------------------------------------------------
; Seção 2: co-op. O P2 (controle 2, basta um de 3 botões) pilota o Ex-Up. Incluído pelo main.asm (sem ele:
; -D SEM_COOP=1). Endereços e como foram achados: NOTAS.md, "Co-op".
;
; Sem P2 (P2_ON = 0, nenhum caído) cada gancho segue o caminho do original com os mesmos registradores: o Ex-Up
; e o resto do jogo ficam idênticos (teste_coop.py compara a RAM com a ROM montada sem esta seção).
;
; Botões do P2: START entra/sai (não pausa); direcional anda; B atira (arma do Ex-Up, sem gastar energia); C pula e,
; segurado no ar, paira (barra própria, recarrega no chão); A vira. Plataforma voadora (fases 19-23): direcional nos
; dois eixos, B atira para o lado em que andou por último. Robô montado ou acoplado: o P2 vira atirador (direcional
; mira em 8 direções, B segurado trava a mira, tiro automático).
;
; Como entra no jogo:
; - V-int ($FB2): lê a porta 2 (3 botões) a cada quadro; junta os apertos novos para o laço (30 voltas/s).
; - Laço da fase ($3B24, onde o jogo chama ExUpMoto e ExUpVoo): entra/sai, ocioso de 30 s, troca as entradas da IA
;   pelas do P2 durante a chamada (v_controle, $CC9A/$CC9C), pulo e pairar, parede e teleporte, atirador, reviver,
;   HUD.
; - Câmera ($55B8, chamada do robô): ponto médio dos dois, presa para os dois caberem na vista (a borda vira parede:
;   o robô já é preso na vista pelo jogo, o Ex-Up pela IA em $731E).
; - Morte: acerto no Ex-Up ($B4E2 + DanoRobo/DanoAcoplado), robô caído preso em v_morto = $F ($B19C), Ex-Up preservado
;   quando o robô cai sozinho ($A418), os dois caídos = continua no lugar sem gastar vida.
; ---------------------------------------------------------------------------------------------------------------------

        ifdef   SEM_WIDE
CO_MARGEM       macro   reg             ; sem a seção 1 não há margem
        moveq   #0,reg
        endm
CO_EXE          macro   reg
        moveq   #8,reg
        endm
CO_EXD          macro   reg
        move.w  #$120,reg
        endm
        else
CO_MARGEM       macro   reg
        move.w  (WS_M).w,reg
        endm
CO_EXE          macro   reg
        move.w  (EX_E).w,reg
        endm
CO_EXD          macro   reg
        move.w  (EX_D).w,reg
        endm
        endif

; RAM do mod: $FFF840-$FFF87F (livre, seção 0; a seção 1 usa até $FFF82F).
P2_PAD          equ     $FFFFF840       ; b: porta 2 presa (S A C B R L D U), lida na V-int
P2_NOVO         equ     $FFFFF841       ; b: apertos novos juntados pela V-int (o laço consome)
P2_ANT          equ     $FFFFF842       ; b: leitura anterior (V-int)
P2_ON           equ     $FFFFF843       ; b: P2 no controle do Ex-Up
P2_OCIO         equ     $FFFFF844       ; w: quadros sem tocar no controle 2 (1800 = 30 s: sai)
P2_BARRA        equ     $FFFFF846       ; w: barra de pairar (0..BARRA_MAX)
P2_MIRA         equ     $FFFFF848       ; w: ângulo da mira do atirador (0 cima, $40 direita, $80 baixo, $C0 esquerda)
P2_TIRO         equ     $FFFFF84A       ; w: voltas até o próximo tiro (atirador e plataforma)
P2_CAIDO        equ     $FFFFF84C       ; b: Ex-Up destroço (vida 0 com o robô de pé)
R_CAIDO         equ     $FFFFF84D       ; b: robô destroço, preso em v_morto = $F até o P2 reviver
REVIVE          equ     $FFFFF84E       ; w: voltas com o parceiro perto do destroço (REV_MAX revive)
P2_INV          equ     $FFFFF850       ; w: voltas de invulnerável do Ex-Up (depois de acerto ou de reviver)
HIT_P2          equ     $FFFFF852       ; b: o último teste de acerto ($B4E2) pegou o Ex-Up, não o robô
P2_VOO          equ     $FFFFF853       ; b: P2 pilota a plataforma nesta volta (ganchos de ExUpVoo)
PRESO           equ     $FFFFF854       ; w: voltas com o Ex-Up fora da vista ou na parede (teleporte)
P2_LADO         equ     $FFFFF856       ; w: plataforma: 1 = andou por último para a direita
NOVO_L          equ     $FFFFF858       ; b: apertos novos desta volta
P2_SUBST        equ     $FFFFF859       ; b: entradas da IA trocadas nesta chamada (restaurar depois)
P2_FASE         equ     $FFFFF85A       ; w: registro de fase visto por último (zera o estado ao trocar)
SALVA_CTL       equ     $FFFFF85C       ; w: v_controle do robô durante a chamada
SALVA_9A        equ     $FFFFF85E       ; w: $CC9A
SALVA_9C        equ     $FFFFF860       ; w: $CC9C
CAM_COOP        equ     $FFFFF862       ; b: a câmera segue o ponto médio (decidido na volta anterior)
P2_PULA         equ     $FFFFF863       ; b: só teste: pedidos de pulo atendidos (conta)
P2_TELE         equ     $FFFFF864       ; w: só teste: teleportes feitos (conta)
P2_REVS         equ     $FFFFF866       ; w: só teste: revividas (conta, robô no byte alto, Ex-Up no baixo)
P2_CKPT         equ     $FFFFF868       ; w: só teste: os dois caídos -> continua no lugar (conta)
P2_TIROS        equ     $FFFFF86A       ; w: só teste: tiros do atirador e da plataforma (conta)
TESTE_DANO      equ     $FFFFF86C       ; b: só no build de teste (TESTE): 1 mata o robô, 2 mata o Ex-Up do P2, 3 dano
                                        ;    acoplado mortal, pelas rotinas do jogo (DanoRobo/DanoAcoplado)

BARRA_MAX       equ     45              ; 1,5 s de pairar
REV_MAX         equ     45              ; 1,5 s perto do destroço
OCIO_MAX        equ     1800            ; 30 s (quadros)
TIRO_VOLTAS     equ     5               ; 6 tiros/s

V_CONTROLE      equ     $FFFFD72A
V_ACOPLA        equ     $FFFFD6C8
V_EXON          equ     $FFFFD6C6
V_EXX           equ     $FFFFD6CA
V_EXY           equ     $FFFFD6CE
V_EXVX          equ     $FFFFD6D2
V_EXVY          equ     $FFFFD6D6
V_EXLADO        equ     $FFFFD6DA       ; 1 = Ex-Up de frente para a direita
V_EXCHAO        equ     $FFFFD70C       ; 2 = Ex-Up no chão (o jogo grava a cada pouso e desconta 1 por volta)
V_VIDAEX        equ     $FFFFF016
V_VOAON         equ     $FFFFE318
V_VOAX          equ     $FFFFE31A
V_VOAY          equ     $FFFFE31E
V_VOAACOPLA     equ     $FFFFE52A
V_ROBOX         equ     $FFFFC128
V_ROBOY         equ     $FFFFC12C
V_CAMX          equ     $FFFFC094
V_CAMY          equ     $FFFFC090
V_CAM80X        equ     $FFFFC120       ; câmera - $80 (X de hardware = mundo - isto)
V_CAM80Y        equ     $FFFFC122
V_MORTO         equ     $FFFFD728
V_VIDA          equ     $FFFFD722
V_CONTINUA      equ     $FFFFF01E
V_INVULN        equ     $FFFFF034
V_VOLTAS        equ     $FFFFC14E
V_DEMO          equ     $FFFFFE0A
V_FASEC         equ     $FFFFCC76
V_MODO          equ     $FFFFBE04

; ---------------------------------------------------------------------------------------------------------------------
; V-int ($FB2: addq.w #1,$C258 / subq.w #1,$C252): lê a porta 2. A V-int já salvou todos os registradores.
; Leitura de 3 botões (TH alto: C B R L D U; TH baixo: START A); um ciclo de TH por quadro não chega à fase extra
; do controle de 6 botões. Porta vazia que lê "tudo apertado" (MAME) ou cima+baixo / esquerda+direita = nada.
        hook    $000FB2, LePorta2, 8
        novo
LePorta2:
        addq.w  #1,($FFFFC258).w        ; refaz
        subq.w  #1,($FFFFC252).w
        lea     ($A10005).l,a1
        move.b  #$40,6(a1)              ; TH da porta 2 como saída
        move.b  #$40,(a1)
        nop
        nop
        move.b  (a1),d1                 ; ? 1 C B R L D U
        move.b  #0,(a1)
        nop
        nop
        move.b  (a1),d0                 ; ? 0 S A 0 0 D U
        move.b  #$40,(a1)
        andi.b  #$3F,d1
        lsl.b   #2,d0
        andi.b  #$C0,d0
        or.b    d1,d0
        not.b   d0                      ; S A C B R L D U, 1 = apertado
        move.b  d0,d1
        andi.b  #3,d1
        cmpi.b  #3,d1
        beq.s   .ausente
        move.b  d0,d1
        andi.b  #$C,d1
        cmpi.b  #$C,d1
        bne.s   .ok
.ausente:
        moveq   #0,d0
.ok:    move.b  (P2_ANT).w,d1
        move.b  d0,(P2_ANT).w
        move.b  d0,(P2_PAD).w
        not.b   d1
        and.b   d0,d1
        or.b    d1,(P2_NOVO).w
        cmpi.b  #$18,(V_MODO).w         ; fora do jogo: P2 sai e o estado zera
        beq.s   .f
        bsr.w   P2Zera
        clr.b   (P2_ON).w
.f:     rts

; Zera o estado de uma fase (troca de fase, saída do jogo).
P2Zera:
        clr.b   (P2_CAIDO).w
        clr.b   (R_CAIDO).w
        clr.w   (REVIVE).w
        clr.w   (PRESO).w
        clr.w   (P2_INV).w
        clr.b   (HIT_P2).w
        clr.b   (CAM_COOP).w
        clr.b   (P2_VOO).w
        move.w  #BARRA_MAX,(P2_BARRA).w
        rts
        fimnovo

; ---------------------------------------------------------------------------------------------------------------------
; Laço da fase ($3B24: bsr ExUpMoto / bsr ExUpVoo).
        hook    $003B24, CoopVolta, 8
        novo
CoopVolta:
        movem.l d0-d7/a0-a6,-(sp)
        bsr.w   CoopAntes
        movem.l (sp)+,d0-d7/a0-a6
        tst.b   (P2_SUBST).w
        bmi.s   .semmoto                ; destroço piscando: não desenha nesta volta
        jsr     (ExUpMoto).l
.semmoto:
        movem.l d0-d7/a0-a6,-(sp)
        bsr.w   CoopMeio
        movem.l (sp)+,d0-d7/a0-a6
        jsr     (ExUpVoo).l
        movem.l d0-d7/a0-a6,-(sp)
        bsr.w   CoopDepois
        movem.l (sp)+,d0-d7/a0-a6
        rts

; Antes do Ex-Up: entrada e saída, ocioso, troca das entradas da IA.
CoopAntes:
        clr.b   (P2_SUBST).w
        clr.b   (HIT_P2).w
        ifdef   TESTE
        move.b  (TESTE_DANO).w,d0
        beq.s   .semteste
        clr.b   (TESTE_DANO).w
        clr.w   (V_INVULN).w
        clr.w   ($FFFFD726).w           ; espera entre danos do robô
        cmpi.b  #3,d0
        beq.s   .t3
        cmpi.b  #2,d0
        bne.s   .t1
        st      (HIT_P2).w
        clr.w   (P2_INV).w
.t1:    moveq   #$7F,d0
        jsr     ($00A3B6).l
        bra.s   .semteste
.t3:    moveq   #$7F,d0
        moveq   #0,d1
        moveq   #0,d2
        clr.w   ($FFFFF01C).w
        jsr     ($00A48E).l
.semteste:
        clr.b   (HIT_P2).w
        endif
        move.w  sr,-(sp)
        move.w  #$2700,sr
        move.b  (P2_NOVO).w,d7          ; d7 = apertos novos desta volta
        clr.b   (P2_NOVO).w
        move.w  (sp)+,sr
        move.w  (V_FASEC).w,d0          ; fase nova: estado da fase zerado
        cmp.w   (P2_FASE).w,d0
        beq.s   .mesma
        move.w  d0,(P2_FASE).w
        bsr.w   P2Zera
.mesma:
        tst.w   (V_DEMO).w
        beq.s   .jogo
        clr.b   (P2_ON).w               ; demonstração: sem P2
        moveq   #0,d7
.jogo:  move.b  d7,(NOVO_L).w
        bsr.w   TemVeiculo
        sne     d6                      ; d6 = fase com Ex-Up (moto ou plataforma)
        btst    #7,d7                   ; START no controle 2
        beq.s   .ocioso
        tst.b   (P2_ON).w
        beq.s   .entra
        clr.b   (P2_ON).w               ; sai: volta à IA
        clr.b   (R_CAIDO).w
        bra.s   .ocioso
.entra: tst.b   d6
        beq.s   .ocioso                 ; fase 26: sem Ex-Up, o P2 fica fora
        st      (P2_ON).w
        clr.w   (P2_OCIO).w
        clr.w   (PRESO).w
        move.w  #BARRA_MAX,(P2_BARRA).w
        move.w  #$40,(P2_MIRA).w
        tst.w   (V_EXLADO).w
        bne.s   .ocioso
        move.w  #$C0,(P2_MIRA).w
.ocioso:
        tst.b   (P2_ON).w
        beq.s   .ocok
        move.b  (P2_PAD).w,d0           ; preso agora ou apertado desde a volta anterior (toque de 1 quadro)
        or.b    (NOVO_L).w,d0
        beq.s   .parado
        clr.w   (P2_OCIO).w
        bra.s   .ocok
.parado:
        addq.w  #2,(P2_OCIO).w          ; 2 quadros por volta
        cmpi.w  #OCIO_MAX,(P2_OCIO).w
        bcs.s   .ocok
        clr.b   (P2_ON).w               ; 30 s sem tocar: volta à IA
        clr.b   (R_CAIDO).w
.ocok:
        tst.b   (P2_CAIDO).w            ; alguém devolveu a vida do Ex-Up (continua): não está mais caído
        beq.s   .inv
        tst.w   (V_VIDAEX).w
        ble.s   .inv
        clr.b   (P2_CAIDO).w
.inv:   tst.w   (P2_INV).w
        beq.s   .cam
        subq.w  #1,(P2_INV).w
.cam:   bsr.w   P2Solo                  ; câmera da próxima chamada do robô
        sne     d0
        or.b    (R_CAIDO).w,d0
        move.b  d0,(CAM_COOP).w
        tst.w   (V_EXON).w
        beq.w   VooAntes
; Moto.
        tst.b   (P2_CAIDO).w
        beq.s   .vivo
        bsr.w   SalvaIA                 ; destroço: sem entrada, sem tiro, pisca
        clr.w   (V_CONTROLE).w
        clr.w   ($FFFFCC9A).w
        clr.w   ($FFFFCC9C).w
        btst    #2,(V_VOLTAS+1).w
        beq.s   .f
        move.b  #$FF,(P2_SUBST).w       ; negativo: não chama ExUpMoto nesta volta (pisca)
.f:     rts
.vivo:  tst.b   (P2_ON).w
        beq.s   .f
        tst.w   (V_ACOPLA).w
        beq.s   MotoP2
        bsr.w   SalvaIA                 ; montado/acoplado: o P2 é o atirador; o robô virar não dispara o Ex-Up
        clr.w   ($FFFFCC9A).w
        clr.w   ($FFFFCC9C).w
        rts

; P2 pilota a moto: troca as entradas que a IA lê.
MotoP2:
        bsr.w   SalvaIA
        moveq   #0,d0
        move.b  (P2_PAD).w,d1
        btst    #2,d1                   ; esquerda -> comando "Ex-Up à esquerda" (o X do esquema 0)
        beq.s   .d
        moveq   #4,d0
.d:     btst    #3,d1
        beq.s   .c
        moveq   #1,d0                   ; direita -> "Ex-Up à direita" (Z)
.c:     move.w  d0,(V_CONTROLE).w       ; byte alto (direcional do robô) zerado: a IA não segue o robô
        moveq   #0,d0
        btst    #4,d1                   ; B: o tiro solto do Ex-Up ($71AE) dispara com $CC9A <> 0
        beq.s   .t
        moveq   #1,d0
.t:     move.w  d0,($FFFFCC9A).w
        clr.w   ($FFFFCC9C).w
        move.b  (NOVO_L).w,d2
        btst    #6,d2                   ; A: vira
        beq.s   .pulo
        eori.w  #1,(V_EXLADO).w
.pulo:  tst.w   (V_EXCHAO).w
        beq.s   .ar
        addq.w  #3,(P2_BARRA).w         ; no chão: barra recarrega
        cmpi.w  #BARRA_MAX,(P2_BARRA).w
        bls.s   .bok
        move.w  #BARRA_MAX,(P2_BARRA).w
.bok:   btst    #5,d2                   ; C novo no chão: pula (como o pulo da IA na parede, -6)
        beq.s   .fim
        move.l  #$FFFA0000,(V_EXVY).w
        addq.b  #1,(P2_PULA).w
        bra.s   .fim
.ar:    btst    #5,d1                   ; C preso no ar: paira enquanto houver barra
        beq.s   .fim
        tst.w   (P2_BARRA).w
        beq.s   .fim
        subq.w  #1,(P2_BARRA).w
        cmpi.l  #-$28000,(V_EXVY).w
        ble.s   .fim
        subi.l  #$7000,(V_EXVY).w       ; a gravidade soma $4000: sobe devagar até -2,5
.fim:   rts

SalvaIA:
        move.w  (V_CONTROLE).w,(SALVA_CTL).w
        move.w  ($FFFFCC9A).w,(SALVA_9A).w
        move.w  ($FFFFCC9C).w,(SALVA_9C).w
        move.b  #1,(P2_SUBST).w
        rts

; Plataforma voadora: o P2 a move nos dois eixos quando o robô não está montado nela.
VooAntes:
        clr.b   (P2_VOO).w
        tst.w   (V_VOAON).w
        beq.w   .f
        tst.b   (P2_ON).w
        beq.w   .f
        tst.w   (V_VOAACOPLA).w
        bne.w   .f
        st      (P2_VOO).w
        move.b  (P2_PAD).w,d1
        moveq   #3,d2                   ; 3 px por volta (90 px/s)
        btst    #2,d1
        beq.s   .dir
        sub.w   d2,(V_VOAX).w
        clr.w   (P2_LADO).w
.dir:   btst    #3,d1
        beq.s   .cima
        add.w   d2,(V_VOAX).w
        move.w  #1,(P2_LADO).w
.cima:  btst    #0,d1
        beq.s   .baixo
        sub.w   d2,(V_VOAY).w
.baixo: btst    #1,d1
        beq.s   .prende
        add.w   d2,(V_VOAY).w
.prende:
        CO_MARGEM d3                    ; dentro da vista: [câmera - M + 24, câmera + 320 + M - 24]
        move.w  (V_CAMX).w,d0
        sub.w   d3,d0
        addi.w  #24,d0
        cmp.w   (V_VOAX).w,d0
        ble.s   .xd
        move.w  d0,(V_VOAX).w
.xd:    move.w  (V_CAMX).w,d0
        add.w   d3,d0
        addi.w  #320-24,d0
        cmp.w   (V_VOAX).w,d0
        bge.s   .yc
        move.w  d0,(V_VOAX).w
.yc:    move.w  (V_CAMY).w,d0
        addi.w  #40,d0
        cmp.w   (V_VOAY).w,d0
        ble.s   .yb
        move.w  d0,(V_VOAY).w
.yb:    move.w  (V_CAMY).w,d0
        addi.w  #224-16,d0
        cmp.w   (V_VOAY).w,d0
        bge.s   .f
        move.w  d0,(V_VOAY).w
.f:     rts

; d0 <> 0 (e Z = 0) se a fase tem Ex-Up (moto ou plataforma).
TemVeiculo:
        move.w  (V_EXON).w,d0
        or.w    (V_VOAON).w,d0
        rts

; Z = 0 se o P2 pilota o veículo sozinho nesta volta (moto solta ou plataforma sem o robô montado), ou é destroço
; com o P2 no jogo (a câmera tem de guardá-lo na vista).
P2Solo:
        tst.b   (P2_ON).w
        beq.s   .nao
        tst.w   (V_EXON).w
        beq.s   .voo
        tst.b   (P2_CAIDO).w
        bne.s   .sim
        tst.w   (V_ACOPLA).w
        beq.s   .sim
        bra.s   .nao
.voo:   tst.w   (V_VOAON).w
        beq.s   .nao
        tst.w   (V_VOAACOPLA).w
        beq.s   .sim
.nao:   moveq   #0,d0
        rts
.sim:   moveq   #1,d0
        rts

; Depois do ExUpMoto: devolve as entradas do robô; parede e teleporte da moto do P2.
CoopMeio:
        tst.b   (P2_SUBST).w
        beq.s   .f
        move.w  (SALVA_CTL).w,(V_CONTROLE).w
        move.w  (SALVA_9A).w,($FFFFCC9A).w
        move.w  (SALVA_9C).w,($FFFFCC9C).w
        tst.b   (P2_ON).w
        beq.s   .f
        tst.b   (P2_CAIDO).w
        bne.s   .f
        tst.w   (V_ACOPLA).w
        bne.s   .f
        bra.w   Preso
.f:     rts

; Moto do P2 presa: fora da vista na vertical (1 s), ou os dois esticados em paredes opostas da vista (2 s: um não
; consegue seguir o outro) -> teleporte até o robô. Encostar sozinho na parede, esperando o parceiro, não conta.
Preso:
        move.w  (V_EXY).w,d0
        sub.w   (V_CAMY).w,d0
        cmpi.w  #-32,d0
        blt.s   .fora
        cmpi.w  #224+48,d0
        bgt.s   .fora
        CO_MARGEM d3
        move.w  (V_ROBOX).w,d1          ; d1 = robô na tela (vista de 320)
        sub.w   (V_CAMX).w,d1
        move.w  (V_EXX).w,d0
        sub.w   (V_CAMX).w,d0
        CO_EXE  d2                      ; limites da IA em $7354/$732A (EX_E = 8 - M, EX_D = $120 + M)
        addq.w  #4,d2
        cmp.w   d2,d0
        bgt.s   .direita
        move.w  #320-24,d2              ; Ex-Up na parede esquerda e robô na direita
        add.w   d3,d2
        cmp.w   d2,d1
        bge.s   .parede
        bra.s   .solto
.direita:
        CO_EXD  d2
        subq.w  #4,d2
        cmp.w   d2,d0
        blt.s   .solto
        moveq   #24,d2                  ; Ex-Up na parede direita e robô na esquerda
        sub.w   d3,d2
        cmp.w   d2,d1
        ble.s   .parede
.solto: clr.w   (PRESO).w
        rts
.fora:  addq.w  #6,(PRESO).w
        bra.s   .conta
.parede:
        addq.w  #3,(PRESO).w
.conta: cmpi.w  #180,(PRESO).w
        bcs.s   .f
        clr.w   (PRESO).w
        move.w  (V_ROBOX).w,(V_EXX).w   ; até o robô, parado (a moto cai no chão dele)
        clr.w   (V_EXX+2).w
        move.w  (V_ROBOY).w,(V_EXY).w
        clr.w   (V_EXY+2).w
        clr.l   (V_EXVX).w
        clr.l   (V_EXVY).w
        addq.w  #1,(P2_TELE).w
.f:     rts

; Depois dos dois: atirador, tiro da plataforma, reviver, HUD.
CoopDepois:
        clr.b   (P2_VOO).w
        tst.b   (P2_ON).w
        beq.w   Reviver
        tst.w   (V_EXON).w
        beq.s   .voo
        tst.b   (P2_CAIDO).w
        bne.w   Reviver
        tst.w   (V_ACOPLA).w
        beq.w   Reviver                 ; moto solta: o tiro é o da IA ($71AE) com B
        bsr.w   Mira
        bra.w   Reviver
.voo:   tst.w   (V_VOAON).w
        beq.w   Reviver
        tst.w   (V_VOAACOPLA).w
        beq.s   .pilota
        bsr.w   Mira
        bra.w   Reviver
.pilota:
        tst.w   (P2_TIRO).w             ; plataforma pilotada: B atira para o lado em que andou
        beq.s   .pode
        subq.w  #1,(P2_TIRO).w
        bra.w   Reviver
.pode:  btst    #4,(P2_PAD).w
        beq.w   Reviver
        move.w  #$C0,d0
        tst.w   (P2_LADO).w
        beq.s   .l
        move.w  #$40,d0
.l:     bsr.w   TiroVoo
        bra.w   Reviver

; Atirador (robô montado ou acoplado): direcional mira em 8 direções, B preso trava a mira, tiro automático.
Mira:
        move.b  (P2_PAD).w,d1
        btst    #4,d1
        bne.s   .tiro                   ; B trava
        andi.w  #$0F,d1
        beq.s   .tiro
        lea     TabMira(pc),a0
        move.b  (a0,d1.w),d0
        cmpi.b  #$FF,d0
        beq.s   .tiro
        andi.w  #$FF,d0
        move.w  d0,(P2_MIRA).w
.tiro:  tst.w   (P2_TIRO).w
        beq.s   .pode
        subq.w  #1,(P2_TIRO).w
        rts
.pode:  move.w  (P2_MIRA).w,d0
        tst.w   (V_EXON).w
        beq.w   TiroVoo
; Tiro da moto (como o do acoplado em $71CA, com o ângulo do P2).
        move.w  #TIRO_VOLTAS,(P2_TIRO).w
        bsr.w   VelAngulo               ; d1/d2 = velocidade x/y em 16.16
        move.w  #1,($FFFFC85C).w
        move.w  (V_EXX).w,($FFFFC85E).w
        move.w  (V_EXY).w,d3
        subq.w  #8,d3
        move.w  d3,($FFFFC862).w
        move.l  d1,($FFFFC866).w
        move.l  d2,($FFFFC86A).w
        move.w  d0,($FFFFC86E).w
        move.w  #1,($FFFFC89A).w
        clr.w   ($FFFFC870).w
        clr.w   ($FFFFC88E).w
        move.w  #1,($FFFFC882).w
        jsr     ($0082F6).l
        moveq   #$41,d0
        move.w  #$FF,d1
        jsr     ($00075A).l
        addq.w  #1,(P2_TIROS).w
        rts

; Tiro da plataforma (como o automático dela em $7C26) no ângulo d0.
TiroVoo:
        move.w  #TIRO_VOLTAS,(P2_TIRO).w
        bsr.w   VelAngulo
        move.w  #5,($FFFFC85C).w
        move.w  (V_VOAX).w,($FFFFC85E).w
        move.w  (V_VOAY).w,($FFFFC862).w
        move.l  d1,($FFFFC866).w
        move.l  d2,($FFFFC86A).w
        move.w  d0,($FFFFC86E).w
        move.w  #4,($FFFFC89A).w
        clr.w   ($FFFFC870).w
        jsr     ($0082F6).l
        moveq   #$53,d0
        move.w  #$80,d1
        jsr     ($00075A).l
        addq.w  #1,(P2_TIROS).w
        rts

; d0 = ângulo (0-$FF) -> d1/d2 = x/y da tabela $DC52 (módulo 64) / 4, em 16.16 (16 px por volta).
VelAngulo:
        move.w  d0,d3
        add.w   d3,d3
        add.w   d3,d3
        lea     ($00DC52).l,a0
        move.w  (a0,d3.w),d1
        move.w  2(a0,d3.w),d2
        ext.l   d1
        ext.l   d2
        swap    d1
        swap    d2
        asr.l   #2,d1
        asr.l   #2,d2
        rts

; Direcional (bits R L D U) -> ângulo; -1 = combinação sem direção.
TabMira:
        dc.b    $FF, $00, $80, $FF, $C0, $E0, $A0, $FF, $40, $20, $60, $FF, $FF, $FF, $FF, $FF

; Reviver: o parceiro perto do destroço por REV_MAX voltas.
Reviver:
        tst.b   (R_CAIDO).w
        beq.s   .ex
        tst.b   (P2_ON).w
        beq.s   .zera
        bsr.w   PosP2                   ; d0/d1 = Ex-Up (moto ou plataforma)
        bsr.w   Perto
        beq.s   .zera
        addq.w  #1,(REVIVE).w
        cmpi.w  #REV_MAX,(REVIVE).w
        bcs.w   Hud
        bsr.w   LevantaRobo
        addi.w  #$100,(P2_REVS).w
        bra.w   Hud
.ex:    tst.b   (P2_CAIDO).w
        beq.s   .zera
        tst.w   (V_MORTO).w
        bne.s   .zera
        move.w  (V_EXX).w,d0
        move.w  (V_EXY).w,d1
        bsr.w   Perto
        beq.s   .zera
        addq.w  #1,(REVIVE).w
        cmpi.w  #REV_MAX,(REVIVE).w
        bcs.w   Hud
        clr.w   (REVIVE).w
        clr.b   (P2_CAIDO).w
        move.w  #$3E,(V_VIDAEX).w
        move.w  #60,(P2_INV).w
        addq.b  #1,(P2_REVS+1).w
        bra.w   Hud
.zera:  clr.w   (REVIVE).w
        bra.w   Hud

; d0/d1 = posição do veículo do P2.
PosP2:
        tst.w   (V_EXON).w
        beq.s   .voo
        move.w  (V_EXX).w,d0
        move.w  (V_EXY).w,d1
        rts
.voo:   move.w  (V_VOAX).w,d0
        move.w  (V_VOAY).w,d1
        rts

; Z = 0 se (d0, d1) está a menos de 48 px do robô em X e 64 em Y.
Perto:
        sub.w   (V_ROBOX).w,d0
        bpl.s   .x
        neg.w   d0
.x:     cmpi.w  #48,d0
        bge.s   .nao
        sub.w   (V_ROBOY).w,d1
        bpl.s   .y
        neg.w   d1
.y:     cmpi.w  #64,d1
        bge.s   .nao
        moveq   #1,d0
        rts
.nao:   moveq   #0,d0
        rts

; Robô revivido no lugar: o que o continue ($B0EE) faz, sem gastar vida e sem mexer no Ex-Up.
LevantaRobo:
        clr.w   (REVIVE).w
        clr.b   (R_CAIDO).w
        move.w  #$40,(V_INVULN).w
        clr.w   (V_MORTO).w
        clr.w   (V_CONTINUA).w
        move.w  #$3E,(V_VIDA).w
LevantaComum:
        move.w  #$FFFF,($FFFFCC7A).w
        move.w  #$FFFF,($FFFFCC7E).w
        move.w  #$FFFF,($FFFFCC82).w
        move.w  #$FFFF,($FFFFCC86).w
        clr.l   ($FFFFC130).w
        clr.l   ($FFFFC134).w
        clr.l   ($FFFFC138).w
        clr.l   ($FFFFC13C).w
        rts

; ---------------------------------------------------------------------------------------------------------------------
; HUD do P2 (sprites; tiles do mod em VRAM $DC00, tiles $6E0-$6F4, nunca usados pelo jogo: NOTAS.md). Canto de cima à
; direita: no Wide na faixa direita (a seção 1 a deixou livre), no normal dentro da vista, 16 px de largura.
; "P2", barra de vida do Ex-Up (moto) e barra de pairar; mira do atirador; barrinha de reviver junto do destroço.
P2T_BASE        equ     $6E0
P2T_VIDA        equ     P2T_BASE+2
P2T_PAIRA       equ     P2T_BASE+11
P2T_MIRA        equ     P2T_BASE+20
P2T_ATTR        equ     $C000           ; prioridade, paleta 2 (a do HUD do jogo)

Hud:
        bsr.w   TemVeiculo
        beq.w   .f
        tst.b   (P2_ON).w
        bne.s   .mostra
        tst.b   (P2_CAIDO).w
        beq.w   .f
.mostra:
        bsr.w   TilesP2
        CO_MARGEM d7
        addi.w  #$1A8,d7                ; X de hardware: 296 na vista de 320 (+ M no Wide: faixa direita)
        move.w  #$90,d6                 ; Y: 16 px do topo
        tst.b   (P2_ON).w
        beq.s   .semrot                 ; caído sem P2: só as barras
        tst.b   (P2_CAIDO).w
        beq.s   .rot
        btst    #2,(V_VOLTAS+1).w
        beq.s   .semrot
.rot:   move.w  d7,d0
        move.w  d6,d1
        movea.w #P2T_ATTR|P2T_BASE,a0
        movea.w #$0400,a1               ; 2x1
        bsr.w   SprDireto
.semrot:
        tst.w   (V_EXON).w
        beq.s   .mira
        move.w  (V_VIDAEX).w,d5         ; vida 0-$3E -> 0-31 px
        bgt.s   .v
        moveq   #0,d5
.v:     lsr.w   #1,d5
        move.w  #P2T_ATTR|P2T_VIDA,d4
        move.w  d7,d0
        bsr.w   Barra
        move.w  (P2_BARRA).w,d5         ; pairar 0-BARRA_MAX -> 0-32 px
        mulu.w  #32,d5
        divu.w  #BARRA_MAX,d5
        move.w  #P2T_ATTR|P2T_PAIRA,d4
        move.w  d7,d0
        addq.w  #8,d0
        bsr.w   Barra
.mira:  bsr.w   P2Solo
        bne.s   .rev
        tst.b   (P2_ON).w
        beq.s   .rev
        bsr.w   PosP2                   ; atirador: mira a 32 px do veículo
        move.w  (P2_MIRA).w,d3
        add.w   d3,d3
        add.w   d3,d3
        lea     ($00DC52).l,a0
        move.w  (a0,d3.w),d4
        asr.w   #1,d4
        add.w   d4,d0
        move.w  2(a0,d3.w),d4
        asr.w   #1,d4
        add.w   d4,d1
        subi.w  #12,d1
        sub.w   (V_CAM80X).w,d0
        sub.w   (V_CAM80Y).w,d1
        subq.w  #4,d0
        subq.w  #4,d1
        movea.w #P2T_ATTR|P2T_MIRA,a0
        movea.w #0,a1
        move.w  #$100,d2
        jsr     ($00BB0C).l
.rev:   tst.w   (REVIVE).w              ; barrinha de reviver, à direita do destroço
        beq.s   .f
        tst.b   (R_CAIDO).w
        beq.s   .rex
        move.w  (V_ROBOX).w,d0
        move.w  (V_ROBOY).w,d1
        bra.s   .rpos
.rex:   move.w  (V_EXX).w,d0
        move.w  (V_EXY).w,d1
.rpos:  sub.w   (V_CAM80X).w,d0
        sub.w   (V_CAM80Y).w,d1
        addi.w  #20,d0
        subi.w  #40,d1
        cmpi.w  #$60,d0                 ; fora da tela: não desenha (SprDireto não recorta)
        blt.s   .f
        cmpi.w  #$1D0,d0
        bgt.s   .f
        cmpi.w  #$60,d1
        blt.s   .f
        cmpi.w  #$150,d1
        bgt.s   .f
        move.w  d1,d6
        move.w  (REVIVE).w,d5
        mulu.w  #32,d5
        divu.w  #REV_MAX,d5
        move.w  #P2T_ATTR|P2T_VIDA,d4
        subi.w  #12,d6                  ; Barra começa em d6 + 12
        bsr.w   Barra
.f:     rts

; Barra vertical de 4 tiles em (d0, d6 + 12): d5 = 0-32 px cheios de baixo para cima, d4 = attr do tile vazio.
Barra:
        move.w  d6,d1
        addi.w  #12,d1
        moveq   #3,d3                   ; segmento 3 (de cima) .. 0 (de baixo): cheio = d5 - 8 * segmento
.s:     move.w  d3,d2
        lsl.w   #3,d2
        neg.w   d2
        add.w   d5,d2
        bpl.s   .p
        moveq   #0,d2
.p:     cmpi.w  #8,d2
        bls.s   .q
        moveq   #8,d2
.q:     add.w   d4,d2
        movea.w d2,a0
        movea.w #0,a1
        movem.l d0-d1/d3,-(sp)
        bsr.w   SprDireto
        movem.l (sp)+,d0-d1/d3
        addq.w  #8,d1
        dbra    d3,.s
        rts

; Um sprite na lista do jogo sem o recorte em X de $BB0C (o HUD fica na faixa direita mesmo nas fases estreitas, que
; voltam o recorte ao de 320): d0 X, d1 Y de hardware, a0 attr, a1 tamanho << 8.
SprDireto:
        move.w  #$100,d2
        movem.l d3/a2,-(sp)
        jmp     ($00BB28).l

; Tiles do HUD na VRAM: confere a primeira palavra do tile "P" e, se a fase os apagou, manda os 21 de novo.
TilesP2:
        move.w  sr,-(sp)
        move.w  #$2700,sr
        lea     ($C00004).l,a0
        lea     ($C00000).l,a1
        move.l  #$00000000|(((P2T_BASE*32)&$3FFF)<<16)|((P2T_BASE*32)>>14),(a0)
        move.w  (a1),d0
        lea     P2Tiles(pc),a2
        cmp.w   (a2),d0
        beq.s   .ok
        move.w  #$8F02,(a0)             ; autoincremento 2 (o do jogo no laço)
        move.l  #$40000000|(((P2T_BASE*32)&$3FFF)<<16)|((P2T_BASE*32)>>14),(a0)
        move.w  #P2T_N*8-1,d0
.l:     move.l  (a2)+,(a1)
        dbra    d0,.l
.ok:    move.w  (sp)+,sr
        rts

        include "coop_tiles.inc"
        fimnovo

; ---------------------------------------------------------------------------------------------------------------------
; Câmera ($55B8: jsr SegueCamera / jsr LimitaCamera, alvo do robô em d0/d1). Em co-op: ponto médio dos dois, preso
; para os dois caberem na vista larga com folga (se não couberem, o meio do intervalo: o robô é preso pelo jogo e o
; Ex-Up pela IA, então ninguém sai da vista: a borda vira parede).
        hook    $0055B8, CamCoop, 10
        novo
CamCoop:
        tst.b   (CAM_COOP).w
        beq.s   .orig
        movem.l d2-d7,-(sp)
        bsr.w   PosP2
        move.w  d0,d4                   ; d4/d5 = P2, d6/d7 = robô
        move.w  d1,d5
        move.w  (V_ROBOX).w,d6
        move.w  (V_ROBOY).w,d7
        CO_MARGEM d3
; X: alvo = meio - 160; câmera em [max - 288 - M, min + M - 32].
        move.w  d4,d0
        add.w   d6,d0
        asr.w   #1,d0
        subi.w  #160,d0
        move.w  d4,d1                   ; d1 = min, d2 = max
        move.w  d6,d2
        cmp.w   d1,d2
        bge.s   .xo
        exg     d1,d2
.xo:    add.w   d3,d1
        subi.w  #32,d1                  ; hi
        sub.w   d3,d2
        subi.w  #288,d2                 ; lo
        bsr.s   Prende
        move.w  d0,-(sp)
; Y: alvo = meio - $80; câmera em [max - 224 + 16, min - 48].
        move.w  d5,d0
        add.w   d7,d0
        asr.w   #1,d0
        subi.w  #$80,d0
        move.w  d5,d1
        move.w  d7,d2
        cmp.w   d1,d2
        bge.s   .yo
        exg     d1,d2
.yo:    subi.w  #48,d1
        subi.w  #224-16,d2
        bsr.s   Prende
        move.w  d0,d1
        move.w  (sp)+,d0
        movem.l (sp)+,d2-d7
.orig:  jsr     ($003C34).l             ; refaz
        jmp     ($003B82).l

; d0 preso em [d2 (lo), d1 (hi)]; se lo > hi, o meio dos dois.
Prende:
        cmp.w   d1,d2
        ble.s   .ok
        add.w   d2,d1
        asr.w   #1,d1
        move.w  d1,d0
        rts
.ok:    cmp.w   d2,d0
        bge.s   .a
        move.w  d2,d0
.a:     cmp.w   d1,d0
        ble.s   .b
        move.w  d1,d0
.b:     rts
        fimnovo

; ---------------------------------------------------------------------------------------------------------------------
; Acerto no Ex-Up do P2. $B4E2 (inimigo e tiro contra o robô: caixa d0/d1 de d2 x d3 contra a do robô, 32x32 em
; $D4A6/$D4AA) também testa a moto do P2 (solta, viva, fora da invulnerabilidade) e marca HIT_P2; o dano que o chamador
; pede em seguida (DanoRobo/DanoAcoplado) vai para a vida do Ex-Up. O caminho do robô é o do original, instrução a
; instrução (os chamadores podem usar d1 depois).
        hookjmp $00B4E2, AcertoP2, 8
        novo
AcertoP2:
        clr.b   (HIT_P2).w
        move.l  d4,-(sp)
        movem.w d0-d1,-(sp)
        tst.w   (V_MORTO).w
        bne.s   .p2
        move.w  ($FFFFD4A6).w,d4
        addi.w  #$20,d4
        cmp.w   d0,d4
        ble.s   .p2
        add.w   d2,d0
        cmp.w   ($FFFFD4A6).w,d0
        ble.s   .p2
        move.w  ($FFFFD4AA).w,d4
        addi.w  #$20,d4
        cmp.w   d1,d4
        ble.s   .p2
        add.w   d3,d1
        cmp.w   ($FFFFD4AA).w,d1
        ble.s   .p2
        addq.l  #4,sp
        moveq   #1,d0
        move.l  (sp)+,d4
        rts
.p2:    move.w  d1,-(sp)                ; d1 que o original devolveria sem acerto
        tst.b   (P2_ON).w
        beq.s   .nao
        tst.b   (P2_CAIDO).w
        bne.s   .nao
        tst.w   (P2_INV).w
        bne.s   .nao
        tst.w   (V_EXON).w
        beq.s   .nao
        tst.w   (V_ACOPLA).w
        bne.s   .nao
        movem.w 2(sp),d0-d1             ; caixa da moto: (x - 16, y - 16), 32 x 16
        move.w  (V_EXX).w,d4
        subi.w  #16,d4
        addi.w  #32,d4
        cmp.w   d0,d4
        ble.s   .nao
        add.w   d2,d0
        move.w  (V_EXX).w,d4
        subi.w  #16,d4
        cmp.w   d4,d0
        ble.s   .nao
        move.w  (V_EXY).w,d4
        cmp.w   d1,d4
        ble.s   .nao
        add.w   d3,d1
        move.w  (V_EXY).w,d4
        subi.w  #16,d4
        cmp.w   d4,d1
        ble.s   .nao
        st      (HIT_P2).w
        addq.l  #6,sp
        moveq   #1,d0
        move.l  (sp)+,d4
        rts
.nao:   move.w  (sp)+,d1                ; como o original: d1 pode ter ganho d3 (caminho de $B51A)
        addq.l  #4,sp
        moveq   #0,d0
        move.l  (sp)+,d4
        rts
        fimnovo


; DanoRobo ($A3B6) e DanoAcoplado ($A48E): com HIT_P2, o dano vai para o Ex-Up do P2.
        hookjmp $00A3B6, DanoRoboP2, 6
        hookjmp $00A48E, DanoAcopP2, 6
        novo
DanoRoboP2:
        tst.b   (HIT_P2).w
        bne.s   DanoP2
        tst.w   (V_INVULN).w            ; refaz
        jmp     ($00A3BC).l
DanoAcopP2:
        tst.b   (HIT_P2).w
        bne.s   DanoP2
        tst.w   (V_INVULN).w
        jmp     ($00A494).l
DanoP2:
        clr.b   (HIT_P2).w
        tst.w   (P2_INV).w
        bne.s   .nada
        jsr     ($00A386).l             ; d0 = dano (marca o clarão, como o do robô)
        move.w  #20,(P2_INV).w
        move.w  #8,($FFFFF01C).w        ; tremida do Ex-Up atingido ($7A26)
        sub.w   d0,(V_VIDAEX).w
        bgt.s   .ai
        clr.w   (V_VIDAEX).w
        st      (P2_CAIDO).w
        clr.w   (REVIVE).w
        moveq   #$57,d0
        moveq   #1,d1
        jsr     ($00075A).l
        moveq   #0,d0
        rts
.ai:    moveq   #$45,d0
        move.w  #$80,d1
        jsr     ($00075A).l
        moveq   #0,d0
        rts
.nada:  moveq   #1,d0
        rts
        fimnovo

; Robô morto sozinho com o P2 de pé ($A418: o jogo zera a vida do Ex-Up junto): o Ex-Up continua e o robô vira destroço.
        hook    $00A418, ZeraExRobo, 8
        novo
ZeraExRobo:
        tst.b   (P2_ON).w
        beq.s   .zera
        tst.b   (P2_CAIDO).w
        bne.s   .zera
        tst.w   (V_EXON).w
        beq.s   .voo
        tst.w   (V_ACOPLA).w
        bne.s   .zera
        bra.s   .cai
.voo:   tst.w   (V_VOAON).w
        beq.s   .zera
        tst.w   (V_VOAACOPLA).w
        bne.s   .zera
.cai:   st      (R_CAIDO).w
        clr.w   (REVIVE).w
        rts
.zera:  clr.w   (V_VIDAEX).w            ; refaz
        rts
        fimnovo

; Contagem da morte ($B19C: addq.w #1,v_morto, só com v_morto <> 0 e sem a contagem do continue). Em co-op: robô
; caído com o P2 de pé fica em $F (destroço, sem a contagem do continue); os dois caídos -> continua no lugar, sem
; gastar vida (o "checkpoint" do escopo: o jogo não tem checkpoints e o continue renasce onde caiu).
        hook    $00B19C, ContaMorte, 6
        novo
ContaMorte:
        cmpi.w  #$F,(V_MORTO).w
        bcs.s   .soma
        tst.b   (P2_ON).w
        beq.s   .orig
        tst.b   (R_CAIDO).w
        beq.s   .volta
        tst.b   (P2_CAIDO).w
        bne.s   .volta
        tst.w   (V_EXON).w
        beq.s   .segura                 ; plataforma: sem vida própria
        tst.w   (V_VIDAEX).w
        ble.s   .volta
.segura:
        rts
.volta: clr.b   (R_CAIDO).w             ; os dois caídos: continua no lugar ($B0EE sem descontar vida)
        clr.b   (P2_CAIDO).w
        clr.w   (REVIVE).w
        move.w  #$40,(V_INVULN).w
        clr.w   ($FFFFC256).w
        clr.w   (V_MORTO).w
        clr.w   (V_CONTINUA).w
        move.w  #$3E,(V_VIDA).w
        move.w  #$3E,(V_VIDAEX).w
        addq.w  #1,(P2_CKPT).w
        jmp     (LevantaComum).l
.orig:  clr.b   (R_CAIDO).w
        ifndef  SEM_EXTRAS
        jmp     (MorteSolo).l           ; seção 3: sem P2, continua no lugar sem gastar vida (extras.asm)
        endif
.soma:  addq.w  #1,(V_MORTO).w          ; refaz
        rts
        fimnovo

; Destroço do robô pisca ($5648: o desenho do robô morto, 4 peças): pula o desenho em metade das voltas.
        hook    $005648, PiscaRobo, 6
        novo
PiscaRobo:
        move.w  (V_ROBOX).w,d7          ; refaz
        tst.b   (R_CAIDO).w
        beq.s   .f
        btst    #2,(V_VOLTAS+1).w
        beq.s   .f
        addq.l  #4,sp                   ; sai da rotina do robô como o rts de $56C8
.f:     rts
        fimnovo

; Ex-Up destroço não pode ser montado ($6D92: d0 = robô X - Ex-Up X; >= 16 = longe).
        hook    $006D92, MontaP2, 6
        novo
MontaP2:
        move.w  (V_ROBOX).w,d0          ; refaz
        tst.b   (P2_CAIDO).w
        beq.s   .f
        move.w  (V_EXX).w,d0
        addi.w  #$40,d0
.f:     rts
        fimnovo

; Plataforma pilotada pelo P2: não segue o robô ($7BB6: cmpi.w #$B,v_mapa / beq $7BDE; o mapa 11 já não segue) e não
; atira sozinha com o P2 no jogo ($7BDE: tst.w $E528 / beq $7C9A).
        hookjmp $007BB6, VooSegue, 12
        hookjmp $007BDE, VooAtira, 10
        novo
VooSegue:
        tst.b   (P2_VOO).w
        bne.s   .pula
        cmpi.w  #$B,($FFFFF024).w
        beq.s   .pula
        jmp     ($007BC2).l
.pula:  jmp     ($007BDE).l
VooAtira:
        tst.b   (P2_ON).w
        bne.s   .pula
        tst.w   ($FFFFE528).w
        beq.s   .pula
        jmp     ($007BE8).l
.pula:  jmp     ($007C9A).l
        fimnovo

; Pausa no passo a passo ($588 junta a porta 2 na 1): sem o START da porta 2 (o P2 entra e sai com ele).
        remendo $0005C4, 12
        move.b  ($FFFFC11E).w,d0
        andi.b  #$7F,d0
        or.b    d0,($FFFFC11C).w
        fimremendo
