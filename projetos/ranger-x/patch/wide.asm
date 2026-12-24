; ---------------------------------------------------------------------------------------------------------------------
; Seção 1: vista larga (Genesis Plus GX Wide, 400 px). Incluído pelo main.asm (sem ele: -D SEM_WIDE=1).
; ---------------------------------------------------------------------------------------------------------------------
; O núcleo Wide mostra 40 px a mais de cada lado da vista de 320 (tela x = mundo x - câmera + 40; sprite: x na tela =
; X - 88). O mod DETECTA o núcleo no boot (SondaWide, nucleo.inc) e preenche a margem M: 40 no Wide, 0 no normal. Com
; M = 0 cada variável volta à constante do original e as rotinas novas seguem o caminho do original.
; Como cada endereço foi achado: NOTAS.md, "Widescreen (seção 1)".

; RAM do mod: $FFF700-$FFF7FF (seção 1). Provada livre na seção 0 (teste_ram_livre.py).
WS_WIDE         equ     $FFFFF700       ; b: 1 = núcleo Wide
WS_ST           equ     $FFFFF702       ; 2 b: status da VDP nas sondas (teste)
WS_M            equ     $FFFFF704       ; w: margem M (0 ou 40)
WS_NEGM         equ     $FFFFF706       ; w: -M
WS_MAGICO       equ     $FFFFF708       ; w: $5741 depois da detecção (teste)
SPR_LO          equ     $FFFFF70A       ; w: X de hardware mínimo de uma peça de sprite ($60 - M)
SPR_HI          equ     $FFFFF70C       ; w: X de hardware máximo ($1C0 + M)
JAN_L           equ     $FFFFF70E       ; w: janela dos objetos (acerto do tiro): câmera - JAN_L ($20 + M)
JAN_W           equ     $FFFFF710       ; w: e largura ($160 + 2M)
GRADE_W         equ     $FFFFF712       ; w: grades de colisão e janela de 320: largura ($140 + 2M)
ROBO_E          equ     $FFFFF714       ; w: robô preso na tela: câmera - robô >= ROBO_E (-8 + M)
ROBO_D          equ     $FFFFF716       ; w: câmera - robô <= ROBO_D (-$136 - M)
EX_D            equ     $FFFFF718       ; w: Ex-Up (IA) preso na tela: x na tela <= EX_D ($120 + M)
EX_E            equ     $FFFFF71A       ; w: x na tela >= EX_E (8 - M)
HUD_X0          equ     $FFFFF71C       ; w: X de hardware do HUD da esquerda ($90 - M)
HUD_X1          equ     $FFFFF71E       ; w: idem + $20 ($B0 - M)
COL_D           equ     $FFFFF720       ; w: streamer de colunas: coluna nova à direita = esquerda + COL_D (22 ou 24)
COL_E           equ     $FFFFF722       ; w: à esquerda: esquerda + COL_E (-1 ou -4); a linha começa nela
LIN_N           equ     $FFFFF724       ; w: streamer de linhas: blocos por linha - 1 (23 ou 28)
MAPA_L          equ     $FFFFF726       ; w: fase estreita: primeira coluna de blocos depois da vista (preta)
PRETO_ON        equ     $FFFFF728       ; b: fase mais estreita que a vista: fora da vista do original = bloco preto
PRETO_COR       equ     $FFFFF72A       ; w: índice (1-15, paleta 2) da cor preta desenhada no tile preto; 0 = refazer
MAPA_E          equ     $FFFFF72C       ; w: fase estreita: primeira coluna de blocos da vista (as de antes são pretas)

WS_MARGEM       equ     40

; Buffer de uma linha do streamer (29 blocos x 8 bytes = 232). O original usa $FFC25E (24 blocos).
LIN_BUF         equ     $FFFFF740       ; $F740-$F827

; ---------------------------------------------------------------------------------------------------------------------
; Detecção do núcleo, no boot: em $38A o boot já limpou a RAM ($374-$384) e desliga a tela (reg 1 = $04); depois
; espera e inicia a VDP ($5D2/$6E6). Máscara em 7 (desde $292/$386). A sonda reprograma a VDP; o boot do jogo refaz.
        hook    $00038A, DetectaWide, 8
        novo
DetectaWide:
        movem.l d0-d2/a0-a2,-(sp)
        SondaWide WS_WIDE, WS_ST        ; ferramentas/asm/nucleo.inc
        ifdef   FORCA_WIDE              ; só medição: caminhos do Wide no núcleo normal / MAME (mdtrace)
        move.b  #1,(WS_WIDE).w
        endif
        bsr.w   WsPreenche
        movem.l (sp)+,d0-d2/a0-a2
        move.w  #$8104,($C00004).l      ; refaz: tela desligada
        rts
        SondaWideDados

WsPreenche:
        MargemWide WS_WIDE, WS_MARGEM, WS_M, WS_NEGM, WsTabela
        lea     WsTabela2(pc),a0        ; d1 = M
        bsr.w   PreencheTab
        tst.w   d1
        beq.s   .n
        addq.w  #2,(COL_D).w            ; 24: a coluna nova cai 8 px além da borda direita de 400 (+ scroll fino)
        subq.w  #3,(COL_E).w            ; -4: e 8 px além da esquerda
        addq.w  #5,(LIN_N).w            ; 29 blocos por linha: de -4 a +24
.n:     sf      (PRETO_ON).w
        move.w  #$5741,(WS_MAGICO).w
        rts

WsTabela:                               ; endereço, base (long), mult, tamanho
        dc.w    SPR_LO&$FFFF
        dc.l    $60
        dc.w    -1, 2
        dc.w    SPR_HI&$FFFF
        dc.l    $1C0
        dc.w    1, 2
        dc.w    JAN_L&$FFFF
        dc.l    $20
        dc.w    1, 2
        dc.w    JAN_W&$FFFF
        dc.l    $160
        dc.w    2, 2
        dc.w    GRADE_W&$FFFF
        dc.l    $140
        dc.w    2, 2
        dc.w    ROBO_E&$FFFF
        dc.l    -8
        dc.w    1, 2
        dc.w    ROBO_D&$FFFF
        dc.l    -$136
        dc.w    -1, 2
        dc.w    EX_D&$FFFF
        dc.l    $120
        dc.w    1, 2
        dc.w    EX_E&$FFFF
        dc.l    8
        dc.w    -1, 2
        dc.w    0
; Estas não voltam ao original nas fases estreitas (CamLimites).
WsTabela2:
        dc.w    HUD_X0&$FFFF
        dc.l    $90
        dc.w    -1, 2
        dc.w    HUD_X1&$FFFF
        dc.l    $B0
        dc.w    -1, 2
        dc.w    COL_D&$FFFF
        dc.l    22
        dc.w    0, 2                    ; (o Wide soma 2 em WsPreenche: o mult é inteiro por M)
        dc.w    COL_E&$FFFF
        dc.l    -1
        dc.w    0, 2
        dc.w    LIN_N&$FFFF
        dc.l    23
        dc.w    0, 2
        dc.w    0

; Preenche uma tabela como a do MargemWide (a0 = tabela, d1 = M). Estraga d0/d2/a0/a1.
PreencheTab:
        move.w  (a0)+,d0
        beq.s   .f
        movea.w d0,a1
        move.l  (a0)+,d2
        move.w  (a0)+,d0
        muls.w  d1,d0
        add.l   d0,d2
        addq.l  #2,a0                   ; tamanho: todas são words aqui
        move.w  d2,(a1)
        bra.s   PreencheTab
.f:     rts
        fimnovo

; ---------------------------------------------------------------------------------------------------------------------
; Streamer do plano A (só nas fases com $FFE314 <> 0; NOTAS.md, "Tela"). O plano tem 64 células (32 blocos de 16 px =
; 512) e o original guarda as colunas de blocos [C826 - 1, C826 + 22] (C826 = câmera X / 16): 384 px, nada nas faixas
; novas. No Wide guarda [C826 - 4, C826 + 24] (464 px): a vista de 400 (câmera - 40 a + 360) mais o scroll fino.
; Colunas ($B928): coluna nova à direita em C826 + COL_D e à esquerda em C826 + COL_E.
        remendo $00B96A, 4
        move.w  (COL_D).w,d7
        fimremendo
        remendo $00B990, 4
        move.w  (COL_E).w,d7
        fimremendo
; Plano B, colunas ($B6A0, mapa próprio, câmera $C80A): o mesmo.
        remendo $00B6E2, 4
        move.w  (COL_D).w,d7
        fimremendo
        remendo $00B708, 6              ; moveq #-1,d7 / bra $B712
        move.w  (COL_E).w,d7
        bra.s   $00B712
        fimremendo

; Linhas ($B7DC): a linha nova vai de C826 + COL_E com LIN_N + 1 blocos, no buffer LIN_BUF (o do original, $FFC25E, só
; tem 24). Refaz $B850-$B8BA. O escritor ($B8C4, chamado no fim da volta e na carga) lê do buffer novo.
        hookjmp $00B850, LinhaNova, 8
        remendo $00B8DA, 6
        lea     (LIN_BUF).w,a4
        fimremendo
        remendo $00B8E0, 4
        move.w  (LIN_N).w,d7
        fimremendo
        novo
LinhaNova:                              ; d7 = deslocamento da linha (+14 descendo, -1 subindo)
        movem.l d5-d6,-(sp)
        move.w  ($FFFFC826).w,d0
        add.w   (COL_E).w,d0            ; primeira coluna
        move.w  ($FFFFC828).w,d1
        add.w   d7,d1
        move.w  d0,d2
        move.w  d0,d5                   ; coluna sem máscara (para o bloco preto)
        move.w  d1,d3
        move.w  ($FFFFC82E).w,d4
        lsl.w   d4,d3
        and.w   ($FFFFC834).w,d3
        lea     ($FF0A04).l,a6
        adda.w  d3,a6
        lea     ($FF0000).l,a5
        lea     (LIN_BUF).w,a4
        move.w  (LIN_N).w,d7
.bloco: tst.b   (PRETO_ON).w
        beq.s   .mapa
        cmp.w   (MAPA_E).w,d5
        blt.s   .preto
        cmp.w   (MAPA_L).w,d5
        bge.s   .preto
.mapa:  moveq   #0,d3
        and.w   ($FFFFC832).w,d2
        move.b  (a6,d2.w),d3
        lsl.w   #3,d3
        move.l  (a5,d3.w),(a4)+
        move.l  4(a5,d3.w),(a4)+
.prox:  addq.w  #1,d2
        addq.w  #1,d5
        dbra    d7,.bloco
        move.w  d0,d2                   ; como o original ($B8A2): posição da linha no plano
        move.w  d1,d3
        add.w   d2,d2
        add.w   d3,d3
        andi.w  #$3E,d2
        andi.w  #$1E,d3
        lsl.w   #1,d2
        lsl.w   #7,d3
        move.w  d3,($FFFFC7FE).w
        move.w  d2,($FFFFC800).w
        movem.l (sp)+,d5-d6
        jmp     ($00B8BE).l             ; movem e rts do original
.preto: move.l  #(PRETO_W<<16)|PRETO_W,d6
        move.l  d6,(a4)+
        move.l  d6,(a4)+
        bra.s   .prox
        fimnovo

; Coluna nova ($B9F2, depois de encher o buffer $FFC3AE com 16 blocos): fora da vista numa fase estreita, bloco preto.
        hook    $00B9F2, ColunaPreta, 6 ; move.w d0,d2 / move.w d1,d3 / add.w d2,d2
        novo
ColunaPreta:
        tst.b   (PRETO_ON).w
        beq.s   .f
        cmp.w   (MAPA_E).w,d0
        blt.s   .preto
        cmp.w   (MAPA_L).w,d0
        blt.s   .f
.preto: lea     ($FFFFC3AE).w,a4
        moveq   #16*2-1,d2
.l:     move.l  #(PRETO_W<<16)|PRETO_W,(a4)+
        dbra    d2,.l
.f:     move.w  d0,d2
        move.w  d1,d3
        add.w   d2,d2
        rts
        fimnovo

; Fases mais estreitas que a vista larga (16 e 27: 320 px; 26: 336): a câmera fica onde o original a deixa (fixa) e
; tudo fora da vista de 320 dele, as colunas de blocos antes de MAPA_E e a partir de MAPA_L, sai como um bloco opaco de
; prioridade alta, sobre o plano B: as duas faixas de 40 px ficam pretas e a área de jogo é a do original. Tile do mod
; em VRAM $DFE0 (tile $6FF: zerado em todas as fases, NOTAS.md), paleta 2. Nenhuma cor fica preta o tempo todo (as
; paletas animam), mas a cópia da paleta na RAM ($FFE552, 64 cores) sempre tem um preto na linha 2: a cada volta
; ($C59C, fim da volta) o mod confere a cor do tile e, se ela deixou de ser preta, redesenha o tile com outra que seja.
PRETO_TILE      equ     $6FF
PRETO_W         equ     $8000|$4000|PRETO_TILE
PALETA_RAM      equ     $FFFFE552

        hook    $00C59C, CorPreta, 6    ; move.w ($C80A).w,($C80E).w
        novo
CorPreta:
        move.w  ($FFFFC80A).w,($FFFFC80E).w     ; refaz
        tst.b   (PRETO_ON).w
        beq.s   .f
        movem.l d0-d1/a0,-(sp)
        lea     (PALETA_RAM+2*32).w,a0
        move.w  (PRETO_COR).w,d0
        beq.s   .procura
        add.w   d0,d0
        tst.w   (a0,d0.w)
        beq.s   .ok                     ; continua preta
.procura:
        moveq   #1,d0
.l:     move.w  d0,d1
        add.w   d1,d1
        tst.w   (a0,d1.w)
        beq.s   .achou
        addq.w  #1,d0
        cmpi.w  #16,d0
        bcs.s   .l
        bra.s   .ok                     ; nenhuma preta (clarão na paleta toda): fica como está
.achou: move.w  d0,(PRETO_COR).w
        move.w  d0,d1                   ; d1 = índice repetido nos 8 nibbles
        lsl.w   #4,d1
        or.w    d0,d1
        move.w  d1,d0
        lsl.w   #8,d1
        or.w    d0,d1
        move.w  d1,d0
        swap    d1
        move.w  d0,d1
        move.l  #$40000000|(((PRETO_TILE*32)&$3FFF)<<16)|((PRETO_TILE*32)>>14),($C00004).l
        moveq   #7,d0
.t:     move.l  d1,($C00000).l
        dbra    d0,.t
.ok:    movem.l (sp)+,d0-d1/a0
.f:     rts
        fimnovo

; ---------------------------------------------------------------------------------------------------------------------
; Limites da câmera, na carga da fase ($36FC: máximo X = largura - 320). No Wide a câmera para M antes de cada borda.
; Fase estreita (máximo - mínimo < 2M): limites do original e tela do original no meio, com as faixas pretas; ali as
; variáveis da tabela voltam aos valores do original (robô, Ex-Up, sprites e janelas presos na vista de 320), menos o
; HUD (fica na faixa esquerda) e o streamer (desenha as faixas pretas).
        hook    $0036FC, CamLimites, 8  ; subi.w #$140,($FFC84E).l
        novo
CamLimites:
        subi.w  #$140,($FFFFC84E).w     ; refaz
        movem.l d0-d2/a0-a1,-(sp)
        sf      (PRETO_ON).w
        move.w  (WS_M).w,d1
        beq.s   .fim
        move.w  ($FFFFC84E).w,d0        ; máx - mín
        sub.w   ($FFFFC84A).w,d0
        move.w  d1,d2
        add.w   d2,d2
        cmp.w   d2,d0
        blt.s   .estreita
        add.w   d1,($FFFFC84A).w        ; cabe: M para dentro dos dois lados
        sub.w   d1,($FFFFC84E).w
        bra.s   .tabela                 ; d1 = M
.estreita:
        move.w  ($FFFFC84E).w,d0        ; a câmera do original: o máximo (ele vence o mínimo em $3B82)
        cmp.w   ($FFFFC84A).w,d0
        blt.s   .c
        move.w  ($FFFFC84A).w,d0
.c:     move.w  d0,($FFFFC84A).w
        move.w  d0,($FFFFC84E).w
        asr.w   #4,d0
        move.w  d0,(MAPA_E).w
        addi.w  #20,d0
        move.w  d0,(MAPA_L).w
        clr.w   (PRETO_COR).w           ; CorPreta desenha o tile na primeira volta
        st      (PRETO_ON).w
        moveq   #0,d1
.tabela:
        lea     WsTabela(pc),a0
        jsr     PreencheTab
.fim:   movem.l (sp)+,d0-d2/a0-a1
        rts
        fimnovo

; Robô preso na tela ($50B4/$50C0: câmera - robô >= -8 para à esquerda; <= -$136 para à direita): com M de cada lado.
        remendo $0050B4, 4
        cmp.w   (ROBO_E).w,d2
        fimremendo
        remendo $0050C0, 4
        cmp.w   (ROBO_D).w,d2
        fimremendo

; Ex-Up de moto, IA ($732A/$7354: x na tela entre 8 e 288 ou a IA o freia): com M de cada lado.
        remendo $00732A, 4
        cmp.w   (EX_D).w,d0
        fimremendo
        remendo $007354, 4
        cmp.w   (EX_E).w,d0
        fimremendo

; ---------------------------------------------------------------------------------------------------------------------
; Sprites: corte das peças em X de hardware [$60, $1C0] (tela -32 a 320) com M de cada lado. É também o que liga os
; objetos: o comportamento de quase todos só anda quando a peça entrou na lista ($BB0C devolve d0 = 0). Cinco rotinas:
; $BB0C e $BB6A (uma peça), $7FB4 (objeto de várias peças), $169D6 e $169F6 (objeto "na tela?").
        irp     a,$007FD4,$00BB10,$00BB6E,$0169D6,$0169FA
        remendo a, 4
        cmp.w   (SPR_LO).w,d0
        fimremendo
        endm
        irp     a,$007FDA,$00BB16,$00BB74,$0169DC,$016A0E
        remendo a, 4
        cmp.w   (SPR_HI).w,d0
        fimremendo
        endm

; Grades de colisão da tela ($963E e mais 8: marcam em $FF6A04/$FFE660, células de 16 px, quem está em [câmera,
; câmera + 320]): com M de cada lado. A grade tem 32 colunas (512 px), cabem os 400 + folga.
        irp     a,$009642,$009684,$0096C6,$00972E,$00977E,$0097E6,$009830,$0098A6,$009904
        hook    a, GradeCam, 8          ; move.w ($C094).w,d3 / move.w ($C090).w,d4
        endm
        irp     a,$009652,$009694,$0096D6,$00973E,$00978E,$0097F6,$009840,$0098B6,$009914
        remendo a, 4
        add.w   (GRADE_W).w,d3
        fimremendo
        endm
; Acerto (tiros em objetos e vice-versa) só em [câmera - 32, câmera + 320] ($1207E e mais 6) ou [câmera, + 320] ($1B88C,
; $238C4): com M de cada lado.
        irp     a,$012092,$01217E,$0122C0,$0123E2,$0125CA,$01B7D8,$0237EE
        remendo a, 4
        sub.w   (JAN_L).w,d7
        fimremendo
        endm
        irp     a,$0120A6,$012192,$0122D4,$0123F6,$0125DE,$01B7EC,$023802
        remendo a, 4
        add.w   (JAN_W).w,d7
        fimremendo
        endm
        irp     a,$01B890,$0238C8
        hook    a, JanelaCam, 8         ; move.w ($C094).w,d7 / move.w ($C090).w,d6
        endm
        irp     a,$01B8A4,$0238DC
        remendo a, 4
        add.w   (GRADE_W).w,d7
        fimremendo
        endm
        novo
GradeCam:
        move.w  ($FFFFC094).w,d3
        sub.w   (WS_M).w,d3
        move.w  ($FFFFC090).w,d4
        rts
JanelaCam:
        move.w  ($FFFFC094).w,d7
        sub.w   (WS_M).w,d7
        move.w  ($FFFFC090).w,d6
        rts
        fimnovo

; ---------------------------------------------------------------------------------------------------------------------
; HUD (só sprites, $B1E6): o do robô vai para a margem esquerda (pontos $B218/$B232/$B240, vida $B2EC: -M). O radar e a
; energia ficam no centro e o mostrador da direita ($B422) fica onde está: a faixa direita fica livre para o HUD do P2.
        remendo $00B218, 4
        move.w  (HUD_X0).w,d0
        fimremendo
        remendo $00B232, 4
        move.w  (HUD_X0).w,d0
        fimremendo
        remendo $00B240, 4
        move.w  (HUD_X1).w,d0
        fimremendo
        remendo $00B2EC, 4
        move.w  (HUD_X0).w,d7
        fimremendo
