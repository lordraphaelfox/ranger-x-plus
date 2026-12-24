; ---------------------------------------------------------------------------------------------------------------------
; Seção 3: extras. Incluído pelo main.asm (sem ele: -D SEM_EXTRAS=1).
; Endereços e como foram achados: NOTAS.md, "Extras (seção 3)".
;
; 1. Sem vidas e sem game over (1P): o robô destruído explode (v_morto conta até $F, como no original), fica parado
;    1 s e continua no mesmo lugar, sem descontar vida e sem a contagem "aperte START" (o caminho do continue do jogo,
;    $B0EE, sem o subq das vidas). Em co-op a seção 2 já cuida (destroço, reviver, os dois caídos = volta ao ponto);
;    o caminho "sem P2" dela vem para cá. Na demonstração tudo segue o original.
; 2. Save em SRAM ($200000, 64 KiB, palavras, header "RA" $E0 $20): grava só no fim de cada fase ($C60C, onde o jogo
;    soma 1 à fase): próxima fase, conjunto (dificuldade), arma atual, armas ganhas e pontos. Passar da última fase
;    (a próxima é o final) apaga o progresso e marca "zerado", que libera a fase extra. Menu do título com save:
;    CONTINUE / NEW GAME / [EXTRA STAGE] / OPTIONS; sem save nenhum, o menu do original (START / OPTIONS).
; 3. Controle ágil: os comandos do Ex-Up do P1 (X/Z no esquema 0) viram arma anterior/próxima (a mesma animação da
;    troca acoplado, agora em qualquer lugar), a IA do Ex-Up age sozinha; virar leva 2 voltas em vez de 8; o jato
;    acelera o dobro e freia a queda, com o mesmo gasto de combustível por volta. O tiro automático já é do original
;    (segurar B, A, C ou Y dispara na cadência máxima: medido).
; 4. PLUS no título (sprites com as cores do logotipo, patch/gerar_titulo.py) e o crédito no rodapé do título.
; 5. Fase escondida (registro 14) como EXTRA STAGE no menu depois de zerar; ao terminá-la, volta ao título.
; ---------------------------------------------------------------------------------------------------------------------

; RAM do mod: $FFF880-$FFF89F (livre, seção 0; as seções 1 e 2 usam até $FFF86F). O boot zera tudo isto.
EX_MAG          equ     $FFFFF880       ; w: $5333 ("S3") = seção 3 presente (testes)
SV_CARREGA      equ     $FFFFF882       ; b: CONTINUE escolhido (o TelaJogo carrega o save)
SV_EXTRA        equ     $FFFFF883       ; b: jogando a fase extra
SV_GRAVOU       equ     $FFFFF884       ; w: gravações feitas (testes)
SV_CARREGOU     equ     $FFFFF886       ; w: CONTINUEs carregados (testes)
MORTE_T         equ     $FFFFF888       ; w: voltas do robô destruído parado em v_morto = $F
MORTES          equ     $FFFFF88A       ; w: continuações sem vida (testes)
XZ_ANT          equ     $FFFFF88C       ; b: comandos do Ex-Up do P1 na volta anterior (bits 2 e 0 de v_controle+1)
XZ_PEND         equ     $FFFFF88D       ; b: apertos novos ainda não atendidos (bit 2 anterior, bit 0 próxima)
TROCAS          equ     $FFFFF88E       ; w: trocas de arma por X/Z (testes)
MENU_N          equ     $FFFFF890       ; w: itens do menu
MENU_SEL        equ     $FFFFF892       ; w: item escolhido
MENU_IT         equ     $FFFFF894       ; 4 b: ação de cada item (0 NEW, 1 CONTINUE, 2 EXTRA, 3 OPTIONS)
MENU_PASSO      equ     $FFFFF898       ; w: linhas entre itens
EXTRA_FIM       equ     $FFFFF89A       ; w: fases extras terminadas (testes)
TESTE_FIM       equ     $FFFFF89C       ; b: só no build de teste: o fim de fase vê 0 alvos (fim de fase de verdade)

MORTE_ESPERA    equ     30              ; 1 s parado antes de continuar (depois dos 0,5 s da explosão)
JATO_AC         equ     $18000          ; aceleração do jato (original $C000)
FASE_EXTRA      equ     14              ; registro da fase escondida (depois do final do conjunto 0)
MENU_L0         equ     16              ; primeira linha do menu (a do START no original)
MENU_COL        equ     12
CRED_LIN        equ     27
CRED_COL        equ     2

V_FASE          equ     $FFFFCC74
V_CONJ          equ     $FFFFF080
V_DIFIC         equ     $FFFFFE08
V_DEMO3         equ     $FFFFFE0A
V_MORTO3        equ     $FFFFD728
V_ARMA          equ     $FFFFD6FA
V_ARMAS         equ     $FFFFDAFA
V_PONTOS        equ     $FFFFFE10
V_PONTOSAC      equ     $FFFFEA6C       ; acumulador dos pontos (SomaPontos); v_pontos é cópia dele
V_ARMAANT       equ     $FFFFDB06
V_ANIMARMA      equ     $FFFFDAF8
V_PADNOVO       equ     $FFFFC256
V_VY            equ     $FFFFC134
V_COMB          equ     $FFFFCC8C       ; combustível do jato (0-$C0)

; SRAM (64 KiB de palavras em $200000; a ROM tem 1,06 MiB, longe dos 2 MiB)
SR_BASE         equ     $200000
SR_REG          equ     SR_BASE+$10     ; progresso
SR_ZER          equ     SR_BASE+$40     ; zerado
REG_MAG         equ     $5258           ; "RX"
ZER_MAG         equ     $525A           ; "RZ"
R_MAG           equ     $00
R_FASE          equ     $02             ; registro da próxima fase (tabela $22C0)
R_CONJ          equ     $04             ; conjunto = dificuldade (0-3)
R_ARMA          equ     $06             ; v_arma
R_ARMAANT       equ     $08             ; $FFDB06
R_ARMAS         equ     $0A             ; 7 bytes de v_armas (+ 1 zero)
R_PONTOS        equ     $12             ; long: $FFEA6C
R_SOMA          equ     $16             ; soma das palavras $02-$14 + $5A5A

        remendo $0001B0, 12             ; header: SRAM de 64 KiB, 16 bits, em $200000 (como os outros mods)
        dc.b    "RA",$E0,$20
        dc.l    SR_BASE, SR_BASE+$FFFF
        fimremendo

; =====================================================================================================================
; 1. Sem vidas
; =====================================================================================================================
        ifdef   SEM_COOP
; Contagem da morte ($B19C: addq.w #1,v_morto; só com v_morto <> 0 e sem a contagem do continue). Com a seção 2, o
; gancho é o ContaMorte dela, que chama MorteSolo quando não há P2.
        hook    $00B19C, MorteSolo, 6
        endif
        novo
; Chamada no lugar de "addq.w #1,v_morto". v_morto sobe até $F (explosão, como no original); ali fica MORTE_ESPERA
; voltas e o robô continua no lugar: o que o continue do jogo faz ($B0EE-$B160), menos o "subq #1,v_vidas". Sem
; voltar 1 em v_morto ele nunca passa de $F e a contagem do continue ($B1AE) não começa.
MorteSolo:
        tst.w   (V_DEMO3).w
        bne.s   .soma
        cmpi.w  #$F,(V_MORTO3).w
        bcs.s   .soma
        addq.w  #1,(MORTE_T).w
        cmpi.w  #MORTE_ESPERA,(MORTE_T).w
        bcs.s   .fim
        clr.w   (MORTE_T).w
        addq.w  #1,(MORTES).w
        move.w  #$40,($FFFFF034).w      ; invulnerável, como ao continuar
        clr.w   (V_PADNOVO).w
        clr.w   (V_MORTO3).w
        clr.w   ($FFFFF01E).w
        move.w  #$3E,($FFFFD722).w
        move.w  #$3E,($FFFFF016).w
        move.w  #-1,($FFFFCC7A).w
        move.w  #-1,($FFFFCC7E).w
        move.w  #-1,($FFFFCC82).w
        move.w  #-1,($FFFFCC86).w
        clr.l   ($FFFFC130).w
        clr.l   ($FFFFC134).w
        clr.l   ($FFFFC138).w
        clr.l   ($FFFFC13C).w
.fim:   rts
.soma:  clr.w   (MORTE_T).w
        addq.w  #1,(V_MORTO3).w         ; refaz
        rts
        fimnovo

; =====================================================================================================================
; 2. Save em SRAM e menu NEW/CONTINUE
; =====================================================================================================================
; Fim de fase ($C60C: addq.w #1,v_fase, depois de $FFF00C chegar a $E0). O código da pausa (B pula a fase, $5CF2) não
; passa aqui e não grava.
        hook    $00C60C, FimFase, 6
        novo
FimFase:
        addq.w  #1,(V_FASE).w           ; refaz
        movem.l d0-d2/a0,-(sp)
        tst.w   (V_DEMO3).w
        bne.s   .f
        tst.b   (SV_EXTRA).w
        bne.s   .f
        move.w  (V_FASE).w,d0
        bsr.w   MapaDe
        cmpi.w  #$100,d1
        beq.s   .zerou
        cmpi.w  #-1,d1
        beq.s   .f
        bsr.w   GravaProgresso
        bra.s   .f
.zerou: bsr.w   GravaZerou
.f:     movem.l (sp)+,d0-d2/a0
        rts

; d0 = registro de fase -> d1 = mapa (palavra 0 do registro; $100 = final, -1 = fim da tabela)
MapaDe:
        move.l  a0,-(sp)
        move.w  d0,d1
        lsl.w   #6,d1
        lea     ($0022C0).l,a0
        move.w  (a0,d1.w),d1
        movea.l (sp)+,a0
        rts

GravaProgresso:
        lea     (SR_REG).l,a0
        clr.w   (R_MAG,a0)              ; inválido até terminar
        move.w  (V_FASE).w,(R_FASE,a0)
        move.w  (V_CONJ).w,(R_CONJ,a0)
        move.w  (V_ARMA).w,(R_ARMA,a0)
        move.w  (V_ARMAANT).w,(R_ARMAANT,a0)
        move.w  (V_ARMAS).w,(R_ARMAS,a0)
        move.w  (V_ARMAS+2).w,(R_ARMAS+2,a0)
        move.w  (V_ARMAS+4).w,(R_ARMAS+4,a0)
        moveq   #0,d0
        move.b  (V_ARMAS+6).w,d0
        lsl.w   #8,d0
        move.w  d0,(R_ARMAS+6,a0)
        move.w  (V_PONTOSAC).w,(R_PONTOS,a0)
        move.w  (V_PONTOSAC+2).w,(R_PONTOS+2,a0)
        bsr.s   SomaReg
        move.w  d0,(R_SOMA,a0)
        move.w  #REG_MAG,(R_MAG,a0)
        addq.w  #1,(SV_GRAVOU).w
        rts

; Zerou (a próxima fase é o final): o progresso acaba e a fase extra fica liberada para sempre.
GravaZerou:
        lea     (SR_REG).l,a0
        clr.w   (R_MAG,a0)
        lea     (SR_ZER).l,a0
        bsr.s   ZeradoValido
        beq.s   .um
        move.w  (2,a0),d0               ; vezes que zerou + 1
        addq.w  #1,d0
        bne.s   .novo
.um:    moveq   #1,d0
.novo:  clr.w   (a0)
        move.w  d0,(2,a0)
        eori.w  #$5A5A,d0
        move.w  d0,(4,a0)
        move.w  #ZER_MAG,(a0)
        addq.w  #1,(SV_GRAVOU).w
        rts

; Soma do registro de progresso a0 -> d0 (palavras $02-$14, girando, + $5A5A)
SomaReg:
        move.l  d1,-(sp)
        moveq   #0,d0
        moveq   #2,d1
.s:     rol.w   #1,d0
        add.w   (a0,d1.w),d0
        addq.w  #2,d1
        cmpi.w  #R_SOMA,d1
        bcs.s   .s
        addi.w  #$5A5A,d0
        move.l  (sp)+,d1
        rts

; Registro "zerado" válido? a0 = SR_ZER. NE = sim.
ZeradoValido:
        move.l  d0,-(sp)
        cmpi.w  #ZER_MAG,(a0)
        bne.s   .nao
        move.w  (2,a0),d0
        beq.s   .nao
        eori.w  #$5A5A,d0
        cmp.w   (4,a0),d0
        bne.s   .nao
        move.l  (sp)+,d0
        moveq   #1,d0
        rts
.nao:   move.l  (sp)+,d0
        moveq   #0,d0                   ; EQ
        rts

; Progresso válido? a0 = SR_REG. NE = sim. Confere marca, soma e cada campo (fase do conjunto antes do final, arma
; 0-6 e disponível, armas 0/1).
SaveValido:
        movem.l d0-d2/a1,-(sp)
        cmpi.w  #REG_MAG,(R_MAG,a0)
        bne.s   .nao
        bsr.s   SomaReg
        cmp.w   (R_SOMA,a0),d0
        bne.s   .nao
        move.w  (R_CONJ,a0),d2
        cmpi.w  #3,d2
        bhi.s   .nao
        add.w   d2,d2
        lea     ($0022B8).l,a1
        move.w  (a1,d2.w),d0            ; primeira fase do conjunto
        move.w  (R_FASE,a0),d2
        cmp.w   d0,d2
        blt.s   .nao
.c:     bsr.w   MapaDe                  ; anda até a fase do save sem passar pelo final
        cmpi.w  #$100,d1
        beq.s   .nao
        cmpi.w  #-1,d1
        beq.s   .nao
        cmp.w   d0,d2
        beq.s   .fase
        addq.w  #1,d0
        bra.s   .c
.fase:  lea     (R_ARMAS,a0),a1
        moveq   #6,d0
.a:     cmpi.b  #1,(a1)+
        bhi.s   .nao
        dbra    d0,.a
        tst.b   (a1)
        bne.s   .nao
        move.w  (R_ARMA,a0),d0
        cmpi.w  #6,d0
        bhi.s   .nao
        tst.b   (R_ARMAS,a0,d0.w)
        beq.s   .nao
        cmpi.w  #6,(R_ARMAANT,a0)
        bhi.s   .nao
        movem.l (sp)+,d0-d2/a1
        moveq   #1,d0
        rts
.nao:   movem.l (sp)+,d0-d2/a1
        moveq   #0,d0
        rts

; d6 <- bit 0: progresso válido, bit 1: zerado
LeSave:
        move.l  a0,-(sp)
        moveq   #0,d6
        lea     (SR_REG).l,a0
        bsr.w   SaveValido
        beq.s   .z
        moveq   #1,d6
.z:     lea     (SR_ZER).l,a0
        bsr.w   ZeradoValido
        beq.s   .f
        addq.w  #2,d6
.f:     movea.l (sp)+,a0
        rts
        fimnovo

; Menu depois do START do título ($17B6: lea $1C80,a3 da linha em branco que apaga o PRESS START). Sem save, o original;
; com save, a lista nova. Os textos usam as rotinas do jogo: $2132 (a3 texto, d2 coluna, d3 linha, fonte = ASCII - $20)
; e $20A2 (d0 coluna, d1 linha, d2.b caractere).
        hookjmp $0017B6, MenuNovo, 6
        novo
MenuNovo:
        move.w  #$5333,(EX_MAG).w
        bsr.w   LeSave
        tst.b   d6
        bne.s   .meu
        lea     ($001C80).l,a3          ; original
        jmp     ($0017BC).l
.meu:   lea     (MENU_IT).w,a0
        btst    #0,d6
        beq.s   .n1
        move.b  #1,(a0)+                ; CONTINUE
.n1:    clr.b   (a0)+                   ; NEW GAME
        btst    #1,d6
        beq.s   .n2
        move.b  #2,(a0)+                ; EXTRA STAGE
.n2:    move.b  #3,(a0)+                ; OPTIONS
        suba.w  #MENU_IT&$FFFF,a0
        move.w  a0,(MENU_N).w
        moveq   #2,d0
        cmpa.w  #4,a0
        bcs.s   .p
        moveq   #1,d0                   ; 4 itens: uma linha só entre eles (o rodapé começa na 22)
.p:     move.w  d0,(MENU_PASSO).w
        clr.w   (MENU_SEL).w
        lea     ($001C80).l,a3          ; apaga a linha do PRESS START, como o original
        moveq   #0,d2
        moveq   #$11,d3
        jsr     ($002132).l
        moveq   #0,d5
.it:    lea     (MENU_IT).w,a0
        moveq   #0,d0
        move.b  (a0,d5.w),d0
        add.w   d0,d0
        add.w   d0,d0
        lea     Rotulos(pc),a0
        movea.l (a0,d0.w),a3
        move.w  d5,d0
        bsr.w   LinhaItem
        move.w  d1,d3
        moveq   #MENU_COL,d2
        move.w  d5,-(sp)
        jsr     ($002132).l
        move.w  (sp)+,d5
        addq.w  #1,d5
        cmp.w   (MENU_N).w,d5
        bcs.s   .it
        moveq   #0,d0
        moveq   #$3E,d2                 ; ">"
        bsr.w   Cursor
.laco:  jsr     ($00043A).l             ; LerControle
        moveq   #0,d0
        jsr     ($00B532).l             ; EsperaVB
        move.w  (MENU_SEL).w,d5
        move.w  d5,d4
        btst    #0,(V_PADNOVO).w
        beq.s   .b
        tst.w   d5
        beq.s   .b
        subq.w  #1,d5
.b:     btst    #1,(V_PADNOVO).w
        beq.s   .c
        addq.w  #1,d5
        cmp.w   (MENU_N).w,d5
        bcs.s   .c
        subq.w  #1,d5
.c:     cmp.w   d4,d5
        beq.s   .ok
        move.w  d5,(MENU_SEL).w
        move.w  d4,d0
        moveq   #$20,d2
        bsr.s   Cursor
        move.w  (MENU_SEL).w,d0
        moveq   #$3E,d2
        bsr.s   Cursor
.ok:    move.w  (V_PADNOVO).w,d0
        andi.w  #$F000,d0               ; START, A, C ou B confirmam
        beq.s   .laco
        lea     (MENU_IT).w,a0
        move.w  (MENU_SEL).w,d0
        move.b  (a0,d0.w),d0
        clr.b   (SV_CARREGA).w
        clr.b   (SV_EXTRA).w
        cmpi.b  #3,d0
        beq.s   .opt
        cmpi.b  #1,d0
        bne.s   .x
        st      (SV_CARREGA).w
.x:     cmpi.b  #2,d0
        bne.s   .jogo
        st      (SV_EXTRA).w
.jogo:  jmp     ($00186A).l             ; o jogo novo do original (o TelaJogo carrega o save ou a fase extra)
.opt:   jmp     ($001890).l

; d0 = item -> d1 = linha
LinhaItem:
        move.w  d0,d1
        mulu.w  (MENU_PASSO).w,d1
        addi.w  #MENU_L0,d1
        rts

; d0 = item, d2 = caractere (">" ou espaço) na coluna antes do texto
Cursor:
        bsr.s   LinhaItem
        moveq   #MENU_COL-1,d0
        jmp     ($0020A2).l

Rotulos:
        dc.l    TxtNovo, TxtCont, TxtExtra, TxtOpc
TxtNovo:        dc.b    "NEW GAME",0
TxtCont:        dc.b    "CONTINUE",0
TxtExtra:       dc.b    "EXTRA STAGE",0
TxtOpc:         dc.b    "OPTIONS",0
TxtCredito:     dc.b    "MOD BY STEVEMAUCARATER - 2026",0
        align   2
        fimnovo

; Começo do jogo ($3290: v_fase = primeira fase do conjunto). CONTINUE: fase, conjunto, armas e pontos do save (o
; TelaJogo já pôs os valores do jogo novo; aqui eles são trocados). EXTRA STAGE: o registro 14.
        hook    $003290, CarregaJogo, 8
        novo
CarregaJogo:
        move.w  (a0,d0.w),(V_FASE).w    ; refaz
        move.w  #$5333,(EX_MAG).w
        clr.b   (XZ_PEND).w
        tst.w   (V_DEMO3).w
        bne.s   .f
        tst.b   (SV_EXTRA).w
        beq.s   .c
        move.w  #FASE_EXTRA,(V_FASE).w
        rts
.c:     tst.b   (SV_CARREGA).w
        beq.s   .f
        clr.b   (SV_CARREGA).w
        movem.l d0/a0,-(sp)
        lea     (SR_REG).l,a0
        bsr.w   SaveValido
        beq.s   .r
        move.w  (R_CONJ,a0),(V_CONJ).w
        move.w  (R_CONJ,a0),(V_DIFIC).w
        move.w  (R_FASE,a0),(V_FASE).w
        move.w  (R_ARMA,a0),(V_ARMA).w
        move.w  (R_ARMAANT,a0),(V_ARMAANT).w
        move.w  (R_ARMAS,a0),(V_ARMAS).w
        move.w  (R_ARMAS+2,a0),(V_ARMAS+2).w
        move.w  (R_ARMAS+4,a0),(V_ARMAS+4).w
        move.b  (R_ARMAS+6,a0),(V_ARMAS+6).w
        move.w  (R_PONTOS,a0),(V_PONTOSAC).w
        move.w  (R_PONTOS+2,a0),(V_PONTOSAC+2).w
        move.l  (V_PONTOSAC).w,(V_PONTOS).w
        addq.w  #1,(SV_CARREGOU).w
.r:     movem.l (sp)+,d0/a0
.f:     rts
        fimnovo

; Carga de cada fase ($329E: move.w v_fase,d0). Fase extra terminada (v_fase passou do 14): volta aos logos e ao
; título pelo mesmo caminho do game over ($3B6E: v_modo = 0, $C89C = 0, rts do TelaJogo).
        hook    $00329E, ExtraFim, 6
        novo
ExtraFim:
        tst.b   (SV_EXTRA).w
        beq.s   .o
        cmpi.w  #FASE_EXTRA,(V_FASE).w
        beq.s   .o
        clr.b   (SV_EXTRA).w
        addq.w  #1,(EXTRA_FIM).w
        move.b  #0,($FFFFBE04).w
        clr.w   ($FFFFC89C).w
        addq.l  #4,sp
        rts
.o:     move.w  (V_FASE).w,d0           ; refaz
        rts
        fimnovo

; Saída da fase extra: ela é a fase de teste que o jogo esconde (só pelo código), com 3 alvos que o radar nem sempre
; conta; para nunca prender o jogador (não há game over), na pausa da fase extra o B volta ao título. É o mesmo
; caminho do código da pausa ($5CC8: pula a fase); com v_fase = 15, o ExtraFim leva ao título. Fora da fase extra a
; pausa segue o original ($5CA4: tst.w d7 = código da pausa digitado).
        hookjmp $005CA4, PausaExtra, 6
        novo
PausaExtra:
        tst.w   d7
        bne.s   .cod
        tst.b   (SV_EXTRA).w
        beq.s   .nada
        btst    #4,($FFFFC11C).w        ; B
        beq.s   .nada
        jmp     ($005CC8).l
.cod:   jmp     ($005CAA).l
.nada:  jmp     ($005CFA).l
        fimnovo

; =====================================================================================================================
; 3. Controle ágil
; =====================================================================================================================
; Controle virtual do P1 ($48CA: move.w d7,v_controle, depois dos esquemas $4738/$4768). Os bits dos comandos do Ex-Up
; (byte baixo, bit 2 = X e bit 0 = Z no esquema 0) saem de v_controle (a IA do Ex-Up não os recebe mais) e viram
; pedidos de troca de arma. Na demonstração (v_demo = 1) o jogo regrava v_controle logo depois: segue o original.
        hook    $0048CA, ControleXZ, 6
        novo
ControleXZ:
        move.w  d7,($FFFFD72A).w        ; refaz
        tst.w   (V_DEMO3).w
        bne.s   .f
        movem.l d0-d1,-(sp)
        move.b  d7,d0
        andi.b  #5,d0
        move.b  (XZ_ANT).w,d1
        move.b  d0,(XZ_ANT).w
        not.b   d1
        and.b   d1,d0
        or.b    d0,(XZ_PEND).w
        andi.b  #$FA,($FFFFD72B).w
        movem.l (sp)+,d0-d1
.f:     rts
        fimnovo

; Troca de arma ($678E: tst.w v_trocaArma / beq $68A0). Original: só acoplado, especial = anterior, tiro = próxima.
; Agora também X = anterior e Z = próxima, acoplado ou não, pelo mesmo caminho ($67E0: som, animação $DAF8, v_arma em
; $674E na metade dela). Apertos durante a animação esperam o fim dela.
        hookjmp $00678E, TrocaArma, 10
        novo
TrocaArma:
        tst.w   (V_ANIMARMA).w
        bne.s   .nada
        moveq   #0,d7
        moveq   #0,d6
        tst.w   ($FFFFE530).w           ; v_trocaArma (acoplado)
        beq.s   .xz
        btst    #1,($FFFFF093).w        ; o cálculo do original ($67A6-$67DE)
        bne.s   .a
        btst    #1,($FFFFD72B).w
        beq.s   .a
        moveq   #1,d7
.a:     btst    #4,($FFFFF092).w
        bne.s   .b
        btst    #4,($FFFFD72A).w
        beq.s   .b
        moveq   #1,d6
.b:     cmpi.w  #3,($FFFFF09C).w
        blt.s   .xz
        exg     d7,d6
.xz:    move.b  (XZ_PEND).w,d0
        beq.s   .v
        clr.b   (XZ_PEND).w
        addq.w  #1,(TROCAS).w
        btst    #2,d0
        beq.s   .z
        moveq   #1,d7
.z:     btst    #0,d0
        beq.s   .v
        moveq   #1,d6
.v:     move.w  d7,d0
        or.w    d6,d0
        beq.s   .nada
        jmp     ($0067E0).l
.nada:  jmp     ($0068A0).l
        fimnovo

; Virar: o contador v_virando ($FFD4BC) sobe 4 por volta em vez de 1 (vira em 2 voltas, 67 ms, em vez de 8, 267 ms;
; o tiro fica bloqueado enquanto vira, $4B34).
        remendo $004A30, 2
        dc.w    $5879                   ; addq.w #4,(abs).l
        fimremendo
        remendo $004A60, 2
        dc.w    $5879
        fimremendo

; Jato ($4FBC, cima no ar com combustível): o original tira $C000 da velocidade vertical por volta (mín. -8 px) e gasta
; o combustível pela variação dela (3 por volta acelerando, 1 na velocidade máxima). Agora acelera JATO_AC e, caindo,
; freia também metade da queda; o gasto é calculado com a variação que o original teria (o mesmo por volta de jato).
        hookjmp $004FBC, Jato, 6
        novo
Jato:
        movem.l d0/d3-d4,-(sp)
        move.l  (V_VY).w,d2             ; velocidade antes
        move.l  d2,d3                   ; d3: a do original
        subi.l  #$C000,d3
        cmpi.l  #-$80000,d3
        bge.s   .o1
        move.l  #-$80000,d3
.o1:    move.l  d2,d4                   ; d4: a nova
        subi.l  #JATO_AC,d4
        tst.l   d2
        ble.s   .o2
        move.l  d2,d0
        asr.l   #1,d0
        sub.l   d0,d4
.o2:    cmpi.l  #-$80000,d4
        bge.s   .o3
        move.l  #-$80000,d4
.o3:    move.l  d4,(V_VY).w
        move.w  #1,($FFFFCC88).w
        sub.l   d3,d2                   ; o gasto do original ($4FEA-$5002)
        asr.l   #8,d2
        asr.w   #6,d2
        blt.s   .f
        sub.w   d2,(V_COMB).w
        bge.s   .f
        clr.w   (V_COMB).w
.f:     movem.l (sp)+,d0/d3-d4
        jmp     ($00500A).l
        fimnovo

; =====================================================================================================================
; 4. PLUS e crédito no título
; =====================================================================================================================
; Logotipo ($163C: jsr $21BC, a lista de sprites vai para a VDP; d7 = zoom, $40 = tamanho final). No quadro final o
; PLUS entra embaixo do "-X": 24 tiles em $3C0 (VRAM $7800, livres no título) e dois sprites 4x3 de prioridade, paleta
; 0 (a do logotipo). Fica na tabela de sprites durante o PRESS START e o menu, como o logotipo.
PLUS_TILE       equ     $3C0
PLUS_X          equ     $80+190
PLUS_Y          equ     $80+76
        hook    $00163C, PlusTitulo, 6
        novo
PlusTitulo:
        cmpi.w  #$40,d7
        bgt.s   .f
        movem.l d0-d3/a0-a2,-(sp)
        move.w  sr,-(sp)
        move.w  #$2700,sr
        move.l  #$40000000|(((PLUS_TILE*32)&$3FFF)<<16)|((PLUS_TILE*32)>>14),($C00004).l
        lea     PlusTiles(pc),a0
        lea     ($C00000).l,a1
        move.w  #(PlusTilesFim-PlusTiles)/4-1,d0
.t:     move.l  (a0)+,(a1)
        dbra    d0,.t
        move.w  (sp)+,sr
        moveq   #0,d2
        move.w  #PLUS_X,d0
        move.w  #PLUS_Y,d1
        movea.w #$8000|PLUS_TILE,a0
        movea.w #$0E00,a1
        jsr     ($00BB0C).l
        moveq   #0,d2
        move.w  #PLUS_X+32,d0
        move.w  #PLUS_Y,d1
        movea.w #$8000|(PLUS_TILE+12),a0
        movea.w #$0E00,a1
        jsr     ($00BB0C).l
        movem.l (sp)+,d0-d3/a0-a2
.f:     jmp     ($0021BC).l             ; refaz

        include "titulo_dados.inc"
        fimnovo

; Rodapé do título ($16CC: jsr $2132 do "GAU ENTERTAINMENT", linha 24): o crédito na última linha (27), centrado como
; as outras (coluna 16), com a fonte e a cor do jogo.
        hook    $0016CC, CreditoTitulo, 6
        novo
CreditoTitulo:
        jsr     ($002132).l             ; refaz
        move.w  #$5333,(EX_MAG).w
        movem.l d2-d3/a3,-(sp)
        lea     TxtCredito(pc),a3
        moveq   #CRED_COL,d2
        moveq   #CRED_LIN,d3
        jsr     ($002132).l
        movem.l (sp)+,d2-d3/a3
        rts
        fimnovo

; =====================================================================================================================
; Só no build de teste: fim de fase de verdade sem caçar os alvos ($C5C6: tst.w v_alvos / beq). Com TESTE_FIM o teste
; vê 0 alvos: $FFF00C sobe até $E0 e a fase acaba pelo caminho do jogo (o teste pode adiantar $FFF00C).
; =====================================================================================================================
        ifdef   TESTE
        hook    $00C5C6, TesteAlvos, 6
        novo
TesteAlvos:
        tst.b   (TESTE_FIM).w
        bne.s   .z
        tst.w   ($FFFFE652).w           ; refaz
        rts
.z:     ori     #4,ccr                  ; Z = 1: "nenhum alvo"
        rts
        fimnovo
        endif

; =====================================================================================================================
; Créditos do final (os nomes que passam sobre a cena das naves depois do final, $6154A): a última página que aparece,
; a do produtor ($61744, ponteiro 6 da tabela $61612), ganha duas linhas na fonte pequena (tile = ASCII - $20).
; =====================================================================================================================
        remendo $06162A, 4
        dc.l    PaginaProdutor
        fimremendo
        novo
PaginaProdutor:
        dc.b    0,2,0,"PRODUCER    ",0
        dc.b    1,2,2,"I:;MIZOGUCHI",0
        dc.b    0,2,6,"RANGER X PLUS",0
        dc.b    0,2,7,"MOD BY STEVEMAUCARATER - 2026",0
        dc.b    $FF,$FF
        align   2
        fimnovo
