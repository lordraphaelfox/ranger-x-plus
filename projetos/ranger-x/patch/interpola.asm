; ---------------------------------------------------------------------------------------------------------------------
; v0.3: 60 quadros/s na tela por QUADRO INTERMEDIÁRIO interpolado, sem mudar a velocidade do jogo. Incluído pelo main.asm
; junto com a otimização (sem ele: -D SEM_INTERP=1, que dá a v0.2). Mapa: NOTAS.md.
;
; O laço da fase roda a 30 Hz. Ordem de uma volta N (medida no trace do MAME e no Ghidra):
;   V-int T0 ... lógica da volta N ... FimQuadro ($A190: monta a SAT N na RAM, ordena) ... espera ($A1F6, dormindo)
;   V-int T1 (a do "meio": no original só conta) ... espera ($B532) ... V-int T2 -> DMA da SAT N, rotina de fundo
;   ($D496: jmp (v_fundo $FFE540)) escreve o H-scroll e a VSRAM da volta N, paleta; streamer do plano A ($C586).
; Ou seja: o jogo já mostra a volta N um quadro depois de terminá-la. Quando a lógica acaba antes de T1, a RAM tem o
; estado N completo e a tela ainda mostra N-1: o quadro de T1 recebe a MÉDIA de N-1 e N, sem atraso nenhum a mais.
; Se a lógica passa de T1 (volta lenta), não há quadro do meio (a tela fica como no original). A 100% da CPU isso é
; quase sempre (a lógica de uma volta leva mais de um quadro; só a fase 26 tem ~40% de voltas com meio); a 200% a
; maioria das fases tem 50-100%, e a 400-500% (a configuração recomendada) todas têm 100%. A escrita do meio só acontece se a
; CPU acordar de T1 até a linha 240 (a V-int às vezes atende um pedido do jogo e devolve a CPU tarde): nunca rasga.
;
; O que se interpola no quadro do meio (escrito pela espera, no VBlank logo depois de T1, como a rotina de fundo faz):
; - Rolagem: as 6 rotinas de fundo ($C526) são refeitas aqui: H-scroll da tela inteira (-câmera, $D4EE/$D49C), por
;   linha (224 linhas da tabela $FFDB10, $D532; deslocada pela câmera Y do plano B em $D56C/$D5B2) e por célula (28,
;   $D5F6); VSRAM dos dois planos. Cada valor = anterior + metade da diferença (arredondado para a câmera ficar
;   inteira e igual à dos sprites); diferença maior que INT_LIMH = salto, vale o novo.
; - Sprites: cada peça escrita na lista ($BB0C, $BB6A e $7FB4, as únicas que escrevem nela) ganha um registro com a
;   chave do dono (endereço de quem chamou + a5, o ponteiro do objeto) e a âncora (a posição da peça, ou a do objeto em
;   $7FB4). Na volta seguinte a peça i da SAT N é ligada à k-ésima peça da mesma chave em N-1; o deslocamento dela na
;   tela, descontada a câmera, anda a metade. Peça nova, sem par ou com salto > INT_LIMS fica onde está em N.
;   O HUD (mesma chave, mesma posição) não anda. A pose (tiles) é a da volta N (animação a 30, aceito).
; - Plano A em linhas de blocos: o plano tem 256 px de altura (16 linhas de 16) e o streamer ($B7DC) só escreve a linha
;   nova de N na VRAM depois de mostrar N ($B8C4). O quadro do meio precisa dela: vai à VRAM antes de T1 quando não
;   aparece na vista de N-1 (o normal) ou logo depois de T1; e o meio vertical fica dentro da janela de linhas de N
;   (raro de cortar). As colunas não precisam: o plano tem 512 px e a vista 400.
; - Sem quadro do meio: primeira volta da fase, troca de fase ou de rotina de fundo, volta que não é a seguinte
;   (pausa não conta volta), câmera que pula mais que INT_LIMC.
; Custo a 100%: os ganchos das peças só gravam na volta seguinte a uma que acabou antes de T1 (INT_GRAVA); sem isso
; não há meio possível e a gravação (~30 linhas por volta) deixava o jogo mais lento.
; A lógica do jogo não muda: os ganchos só gravam na RAM do mod; a SAT e a rolagem da volta N chegam em T2 como no
; original (a RAM do jogo volta a volta é a da v0.2: teste_interpola.py).
; ---------------------------------------------------------------------------------------------------------------------

; RAM do mod: variáveis em $FFF8A0-$FFF8EF (livre, seções 0-3 usam até $FFF89F), buffers em $FF5000-$FF5E3F e
; $FFF100-$FFF47F. $FF4000-$FF5FFF é buffer de cena: o código em RAM ($FF78xx) do título/menu escreve nele; nas fases
; ninguém toca (sentinela no teste_ram_livre). Por isso tudo aqui só grava nele no modo de fase ($FFBE04 = $18).
INT_N1          equ     $FFFFF8A0       ; w: peças da lista 1 nesta volta (FimQuadro, antes de juntar a lista 2)
INT_LADO        equ     $FFFFF8A2       ; b: 0 = registros da volta atual em INT_RECA, 1 = em INT_RECB
INT_OK          equ     $FFFFF8A3       ; b: o estado anterior (N-1) vale
INT_PTR         equ     $FFFFF8A4       ; l: rotina de fundo de N-1
INT_FASE        equ     $FFFFF8A8       ; w: fase de N-1 ($CC76)
INT_VOLTA       equ     $FFFFF8AA       ; w: volta de N-1 ($C14E)
INT_CX          equ     $FFFFF8AC       ; w: câmera X de N-1 ($C094)
INT_CY          equ     $FFFFF8AE       ; w: câmera Y de N-1 ($C090)
INT_VA          equ     $FFFFF8B0       ; w: VSRAM do plano A em N-1
INT_VB          equ     $FFFFF8B2       ; w: e do B
INT_HA          equ     $FFFFF8B4       ; w: H-scroll da tela inteira, plano A, N-1
INT_HB          equ     $FFFFF8B6       ; w: e B
INT_NP          equ     $FFFFF8B8       ; w: peças na SAT de N-1
INT_MODO        equ     $FFFFF8BA       ; w: modo de N-1 (0 nenhum, 1 tela, 4 tela + $100, 2 linha, 5 linha deslocada, 3 célula)
INT_MVA         equ     $FFFFF8BC       ; w: VSRAM A do meio
INT_MVB         equ     $FFFFF8BE       ; w: VSRAM B do meio
INT_MHA         equ     $FFFFF8C0       ; w: H-scroll A do meio (tela inteira)
INT_MHB         equ     $FFFFF8C2       ; w: H-scroll B do meio
INT_HX          equ     $FFFFF8C4       ; w: metade (para baixo) do passo da câmera X
INT_HY          equ     $FFFFF8C6       ; w: e Y
INT_PCUR        equ     $FFFFF8C8       ; w: cursor da busca dos donos em N-1
INT_DESL        equ     $FFFFF8CA       ; b: 1 = interpolação desligada (testes)
INT_MEIOS       equ     $FFFFF8CC       ; w: quadros do meio escritos (testes)
INT_PULOS       equ     $FFFFF8CE       ; w: voltas a tempo sem quadro do meio (estado não vale, salto) (testes)
INT_TARDE       equ     $FFFFF8D0       ; w: voltas que passaram de T1 (testes)
INT_SPR         equ     $FFFFF8D2       ; w: peças interpoladas no último quadro do meio (testes)
INT_SPRN        equ     $FFFFF8D4       ; w: peças sem par no último quadro do meio (testes)
INT_LIN         equ     $FFFFF8D6       ; w: (TESTE) maior custo do preparo, em linhas
INT_LINS        equ     $FFFFF8D8       ; l: (TESTE) soma das linhas
INT_NLIN        equ     $FFFFF8DC       ; w: (TESTE) preparos medidos
INT_MAGICO      equ     $FFFFF8DE       ; w: $4950 = v0.3 presente (testes)
INT_R828        equ     $FFFFF8EC       ; w: linha de blocos do streamer em N-1 ($C828)
INT_LINJA       equ     $FFFFF8EE       ; b: a linha nova de N já foi à VRAM antes de T1
INT_GRAVA       equ     $FFFFF8E4       ; b: os ganchos gravam as peças nesta volta (a anterior acabou antes de T1)
INT_PROX        equ     $FFFFF8E5       ; b: esta volta acabou antes de T1 (vira INT_GRAVA da seguinte)
INT_FORA        equ     $FFFFF8E0       ; w (TESTE): quadros do meio escritos depois do VBlank acabar
INT_FORAL       equ     $FFFFF8E2       ; w (TESTE): a linha mais baixa em que isso aconteceu

INT_VMODO       equ     $FFFFBE04       ; b: modo do laço do boot ($18 = fase)
INT_MJOGO       equ     $18
INT_SAT         equ     $FF5000         ; 81 x 8: SAT do quadro do meio (fonte do DMA)
INT_RECA        equ     $FF5290         ; 81 x 8: registros das peças (chave, âncora x, âncora y, -)
INT_RECB        equ     $FF5520         ; 81 x 8
INT_REC2        equ     $FF57B0         ; 81 x 8: registros da lista 2 ($BB6A) antes de juntar
INT_SCR         equ     $FF5A40         ; 224 x 4: H-scroll por linha/célula de N-1
INT_SCRM        equ     $FFFFF100       ; 224 x 4: H-scroll do quadro do meio ($F100-$F47F)

INT_LIMH        equ     64              ; salto de rolagem (px por volta) que não se interpola
INT_LIMC        equ     48              ; passo da câmera que vira "corte" (sem quadro do meio)
INT_LINVB       equ     16              ; linhas de VBlank que ainda dão para escrever o meio (224-240)
INT_LIMS        equ     48              ; salto de uma peça de sprite na tela (descontada a câmera)

V_SAT           equ     $FFFFC8AC
V_NSPR          equ     $FFFFC8AA
V_FUNDO         equ     $FFFFE540

; ---------------------------------------------------------------------------------------------------------------------
; Registros das peças. $BB0C (lista 1): o gancho fica depois da escrita da peça (d3 = índice novo; a2 = fim da peça).
; Pilha no gancho: retorno do gancho, movem D3/A2 (8), retorno de quem chamou.
        hook    $00BB56, IntRecA, 6     ; move.l a2,($CC6C).w / moveq #0,d0
        hook    $00BBB8, IntRecB, 6     ; move.l a2,($DAEE).w / moveq #0,d0
        hook    $00800A, IntRecC, 6     ; move.l a2,($FFCC70).l
        hookjmp $00A190, IntFimQ, 8     ; movem.l d6-d7,-(sp) / move.w ($C8AA).w,d0
        novo
IntRecA:
        move.l  a2,($FFFFCC6C).w
        tst.b   (INT_GRAVA).w           ; a 100% a lógica quase sempre passa de T1: sem meio possível, não grava
        beq.s   IntRecNao
        cmpi.b  #INT_MJOGO,(INT_VMODO).w  ; só na fase: título, menu e final usam $FF4000-$FF5FFF (buffer de cena)
        bne.s   IntRecNao
        movem.l d0-d1/a0-a1,-(sp)
        move.w  d3,d0
        bsr.w   IntBase
        bra.w   IntRecPeca
IntRecB:
        move.l  a2,($FFFFDAEE).w
        tst.b   (INT_GRAVA).w
        beq.s   IntRecNao
        cmpi.b  #INT_MJOGO,(INT_VMODO).w
        bne.s   IntRecNao
        movem.l d0-d1/a0-a1,-(sp)
        move.w  d3,d0
        subi.w  #$50,d0
        lea     (INT_REC2).l,a0
IntRecPeca:                             ; d0 = índice (1-80), a0 = base; a2 = fim da peça (y, tam, atr, x)
        cmpi.w  #80,d0
        bhi.s   .f
        lsl.w   #3,d0
        adda.w  d0,a0
        move.l  16+12(sp),d0            ; quem chamou $BB0C/$BB6A
        bsr.w   IntChave
        move.w  d0,(a0)+
        move.w  -2(a2),(a0)+            ; âncora = a própria peça
        move.w  -8(a2),(a0)
.f:     movem.l (sp)+,d0-d1/a0-a1
IntRecNao:
        moveq   #0,d0
        rts

; $7FB4 (várias peças de uma tabela em torno da âncora d7/d6): no fim, antes de gravar a contagem nova (d4).
; Pilha: retorno do gancho, movem D3-D7/A2-A3 (28), retorno de quem chamou.
IntRecC:
        move.l  a2,($FFFFCC70).l
        tst.b   (INT_GRAVA).w
        beq.s   .n
        cmpi.b  #INT_MJOGO,(INT_VMODO).w
        bne.s   .n
        movem.l d0-d3/a0-a1,-(sp)
        move.w  (V_NSPR).w,d2           ; contagem antiga
        move.w  d4,d3
        cmp.w   d3,d2
        bcc.s   .f
        move.l  24+32(sp),d0
        bsr.w   IntChave
        bsr.w   IntBase
.l:     addq.w  #1,d2
        cmpi.w  #80,d2
        bhi.s   .f
        move.w  d2,d1
        lsl.w   #3,d1
        move.w  d0,0(a0,d1.w)
        move.w  d7,2(a0,d1.w)
        move.w  d6,4(a0,d1.w)
        cmp.w   d3,d2
        bcs.s   .l
.f:     movem.l (sp)+,d0-d3/a0-a1
.n:     rts

; d0 = endereço de quem chamou -> d0.w = chave (com o a5 do objeto). Estraga d1.
IntChave:
        move.l  d0,d1
        swap    d1
        ror.w   #3,d1
        eor.w   d1,d0
        move.w  a5,d1
        rol.w   #5,d1
        eor.w   d1,d0
        rts

; a0 = registros da volta atual; a1 = os da anterior.
IntBase:
        lea     (INT_RECA).l,a0
        lea     (INT_RECB).l,a1
        tst.b   (INT_LADO).w
        beq.s   .r
        exg     a0,a1
.r:     rts

IntFimQ:
        move.w  (V_NSPR).w,(INT_N1).w
        movem.l d6-d7,-(sp)
        move.w  (V_NSPR).w,d0
        jmp     ($00A198).l

; ---------------------------------------------------------------------------------------------------------------------
; Espera do fim da volta ($A1F2-$A1FD, chamada pela otimo.asm no lugar de VoltasDorme): prepara o quadro do meio se a lógica
; acabou antes de T1, dorme até T1, escreve-o no VBlank e guarda o estado N para a volta seguinte.
IntEspera:
        movem.l d0-d7/a0-a6,-(sp)
        cmpi.b  #INT_MJOGO,(INT_VMODO).w  ; fora da fase: a espera do original (dormindo), sem tocar nos buffers
        beq.s   .jogo
        sf      (INT_OK).w
.so:    move.w  #$2700,sr
        cmpi.w  #2,(V_VINTS).w
        bcc.s   .sai
        DormeSR $2500
        bra.s   .so
.sai:   move.w  #$2500,sr
        movem.l (sp)+,d0-d7/a0-a6
        rts
.jogo:  bsr.w   IntJunta
        moveq   #0,d7
        moveq   #0,d6
        sf      (INT_LINJA).w
        sf      (INT_PROX).w
        move.w  #$2700,sr
        cmpi.w  #2,(V_VINTS).w
        bcc.w   .tarde
        move.w  ($C00004).l,d0          ; a lógica roda com a máscara em 7: V-int do meio pendente = passou de T1
        btst    #7,d0
        bne.w   .tarde
        move.w  #$2500,sr
        st      (INT_PROX).w            ; a lógica acabou antes de T1: a volta seguinte grava as peças
        ifdef   TESTE
        move.b  ($C00008).l,d0
        move.w  d0,-(sp)
        endif
        bsr.w   IntPrepara              ; d7 = 1: quadro do meio pronto
        tst.b   d7
        beq.s   .semlin
        bsr.w   IntLinhaAntes
.semlin:
        ifdef   TESTE
        move.w  (sp)+,d1
        moveq   #0,d0
        move.b  ($C00008).l,d0
        andi.w  #$FF,d1
        sub.w   d1,d0
        bcc.s   .pos
        addi.w  #262,d0
.pos:   cmp.w   (INT_LIN).w,d0
        bls.s   .mx
        move.w  d0,(INT_LIN).w
.mx:    ext.l   d0
        add.l   d0,(INT_LINS).w
        addq.w  #1,(INT_NLIN).w
        endif
.dorme: move.w  #$2700,sr
        cmpi.w  #2,(V_VINTS).w
        bcc.s   .acordou
        DormeSR $2500
        moveq   #1,d6                   ; dormiu até a V-int: estamos no começo do VBlank
        bra.s   .dorme
.tarde: addq.w  #1,(INT_TARDE).w
        bra.s   .dorme
.acordou:
        tst.b   d7
        beq.s   .fim
        tst.b   d6
        beq.s   .fim
        moveq   #0,d0                   ; só no começo do VBlank: a 100% a V-int de T1 às vezes atende um pedido do jogo
        move.b  ($C00008).l,d0          ; ($C254) e devolve a CPU com a tela já desenhando; escrever aí rasgaria a
        subi.w  #224,d0                 ; imagem (e a DMA fora do VBlank é lenta): fica sem o quadro do meio
        cmpi.w  #INT_LINVB,d0
        bhi.s   .perdeu
        bsr.w   IntEscreve
        ifdef   TESTE
        moveq   #0,d0                   ; linha em que a escrita acabou: fora do VBlank (0-223) conta em INT_FORA
        move.b  ($C00008).l,d0
        cmpi.w  #224,d0
        bcc.s   .vb
        addq.w  #1,(INT_FORA).w
        cmp.w   (INT_FORAL).w,d0
        bls.s   .vb
        move.w  d0,(INT_FORAL).w
.vb:
        endif
.fim:   move.w  #$2500,sr
        bsr.w   IntFim
        movem.l (sp)+,d0-d7/a0-a6
        rts
.perdeu:
        addq.w  #1,(INT_TARDE).w
        move.w  #$2500,sr
        bsr.w   IntFim
        movem.l (sp)+,d0-d7/a0-a6
        rts

; Junta os registros da lista 2 ($BB6A) depois dos da lista 1, como o FimQuadro junta as peças na SAT.
IntJunta:
        tst.b   (INT_GRAVA).w
        beq.s   .r0
        bsr.w   IntBase
        move.w  (INT_N1).w,d0
        move.w  (V_NSPR).w,d1
        cmpi.w  #80,d1
        bhi.s   .f
        sub.w   d0,d1
        bls.s   .f
        addq.w  #1,d0
        lsl.w   #3,d0
        adda.w  d0,a0
        lea     (INT_REC2+8).l,a1
        subq.w  #1,d1
.l:     move.l  (a1)+,(a0)+
        move.l  (a1)+,(a0)+
        dbra    d1,.l
.f:
.r0:    rts

; d0 = rotina de fundo -> d2 = modo (0 = desconhecida: sem quadro do meio).
IntModo:
        moveq   #1,d2
        cmpi.l  #$D4EE,d0
        beq.s   .r
        moveq   #4,d2
        cmpi.l  #$D49C,d0
        beq.s   .r
        moveq   #2,d2
        cmpi.l  #$D532,d0
        beq.s   .r
        moveq   #5,d2
        cmpi.l  #$D56C,d0
        beq.s   .r
        cmpi.l  #$D5B2,d0
        beq.s   .r
        moveq   #3,d2
        cmpi.l  #$D5F6,d0
        beq.s   .r
        moveq   #0,d2
.r:     rts

; Valores da volta atual como a rotina de fundo os escreveria (d2 = modo): d0 = VSRAM A, d1 = VSRAM B, a0 = tabela do
; H-scroll (modos 2, 3, 5). Estraga d3.
IntAtual:
        move.w  ($FFFFC090).w,d0
        cmpi.w  #4,d2
        bne.s   .a
        tst.w   ($FFFFEA82).w
        bne.s   .a
        addi.w  #$100,d0
.a:     move.w  ($FFFFC80C).w,d1
        lea     ($FFFFDB10).w,a0
        cmpi.w  #5,d2
        bne.s   .r
        move.w  d1,d3
        add.w   d3,d3
        add.w   d3,d3
        adda.w  d3,a0
.r:     rts

; Meio de dois valores de rolagem: d1 = anterior, d0 = novo -> d0. VSRAM (câmera): para baixo; H-scroll (-câmera,
; IntMeioH): para cima, para dar a mesma câmera inteira. Diferença maior que INT_LIMH: vale o novo. Estraga d3.
IntMeioV:
        move.w  d0,d3
        sub.w   d1,d3
        addi.w  #INT_LIMH,d3
        cmpi.w  #2*INT_LIMH,d3
        bhi.s   .r
        subi.w  #INT_LIMH,d3
        asr.w   #1,d3
        add.w   d1,d3
        move.w  d3,d0
.r:     rts

; Prepara o quadro do meio (interrupções ligadas). d7 = 1 se pronto.
IntPrepara:
        moveq   #0,d7
        tst.b   (INT_DESL).w
        bne.w   .nao
        tst.b   (INT_OK).w
        beq.w   .pula
        move.l  (V_FUNDO).w,d0
        cmp.l   (INT_PTR).w,d0
        bne.w   .pula
        move.w  ($FFFFCC76).w,d0
        cmp.w   (INT_FASE).w,d0
        bne.w   .pula
        move.w  ($FFFFC14E).w,d0
        subq.w  #1,d0
        cmp.w   (INT_VOLTA).w,d0
        bne.w   .pula
        move.w  ($FFFFC094).w,d4        ; d4 = passo da câmera X
        sub.w   (INT_CX).w,d4
        move.w  d4,d0
        addi.w  #INT_LIMC,d0
        cmpi.w  #2*INT_LIMC,d0
        bhi.w   .pula
        move.w  ($FFFFC090).w,d5        ; d5 = passo da câmera Y
        sub.w   (INT_CY).w,d5
        move.w  d5,d0
        addi.w  #INT_LIMC,d0
        cmpi.w  #2*INT_LIMC,d0
        bhi.w   .pula
; rolagem
        move.w  (INT_MODO).w,d2
        bsr.w   IntAtual                ; d0 = VSRAM A, d1 = B, a0 = tabela
        movea.l a0,a4
        move.w  d1,d6
        move.w  (INT_VA).w,d1
        bsr.w   IntMeioV
        move.w  d0,(INT_MVA).w
        move.w  d6,d0
        move.w  (INT_VB).w,d1
        bsr.w   IntMeioV
        move.w  d0,(INT_MVB).w
        cmpi.w  #1,d2
        beq.s   .tela
        cmpi.w  #4,d2
        beq.s   .tela
        move.w  #448-1,d6
        cmpi.w  #3,d2
        bne.s   .tab
        moveq   #56-1,d6
.tab:   lea     (INT_SCR).l,a5
        lea     (INT_SCRM).w,a6
.lin:   move.w  (a5)+,d1
        move.w  (a4)+,d0
        move.w  d0,d3                   ; H-scroll: meio para cima (-câmera)
        sub.w   d1,d3
        addi.w  #INT_LIMH,d3
        cmpi.w  #2*INT_LIMH,d3
        bhi.s   .lsal
        subi.w  #INT_LIMH-1,d3
        asr.w   #1,d3
        add.w   d1,d3
        move.w  d3,d0
.lsal:  move.w  d0,(a6)+
        dbra    d6,.lin
        bra.s   .spr
.tela:  move.w  ($FFFFC094).w,d0
        neg.w   d0
        move.w  (INT_HA).w,d1
        bsr.w   IntMeioH
        move.w  d0,(INT_MHA).w
        move.w  ($FFFFC80A).w,d0
        neg.w   d0
        move.w  (INT_HB).w,d1
        bsr.w   IntMeioH
        move.w  d0,(INT_MHB).w
; sprites: d4/d5 = passo da câmera
.spr:   move.w  d4,d0
        asr.w   #1,d0
        move.w  d0,(INT_HX).w
        move.w  d5,d0
        asr.w   #1,d0
; Linhas do plano A (streamer ligado, $E314): o plano tem 16 linhas de blocos de 16 px; com a câmera Y = 16*$C828 +
; $C814 ($C814 entre -16 e 16), as linhas válidas são de $C828-1 a $C828+14. A linha nova de N vai à VRAM no começo
; do quadro do meio (IntEscreve chama $B8C4), então vale a janela de N: câmera(N-1) + h - 16*$C828 em -16..16. Na
; velocidade normal isso nunca corta o meio; só um passo grande perto da ponta (o meio encosta no limite).
        tst.w   ($FFFFE314).w
        beq.s   .hy
        move.w  (INT_MVA).w,d1
        sub.w   (INT_VA).w,d1           ; d1 = h (passo do meio na VSRAM = na câmera)
        move.w  ($FFFFC828).w,d6
        lsl.w   #4,d6
        neg.w   d6
        add.w   (INT_CY).w,d6           ; d6 = câmera(N-1) - 16*linha(N)
        moveq   #16,d3
        sub.w   d6,d3                   ; h <= 16 - d6
        cmp.w   d3,d1
        ble.s   .hm2
        move.w  d3,d1
.hm2:   moveq   #-16,d3
        sub.w   d6,d3                   ; h >= -16 - d6
        cmp.w   d3,d1
        bge.s   .hm3
        move.w  d3,d1
.hm3:   move.w  (INT_MVA).w,d3
        sub.w   (INT_VA).w,d3
        sub.w   d3,d1                   ; correção
        beq.s   .hy
        add.w   d1,d0
        add.w   d1,(INT_MVA).w
.hy:    move.w  d0,(INT_HY).w
        clr.w   (INT_SPR).w
        clr.w   (INT_SPRN).w
        move.w  #1,(INT_PCUR).w
        lea     (V_SAT).w,a0
        lea     (INT_SAT).l,a2
        move.l  (a0)+,(a2)+             ; peça 0 (fictícia em 1,1)
        move.l  (a0)+,(a2)+
        bsr.w   IntBase                 ; a0 = registros atuais, a1 = anteriores
        movea.l a1,a3                   ; a3 = registros de N-1
        lea     8(a0),a1                ; a1 = registro atual da peça 1
        lea     (V_SAT+8).w,a0          ; a0 = SAT N, peça 1
        move.w  (V_NSPR).w,d6
        beq.w   .pronto
        cmpi.w  #80,d6
        bhi.w   .pula
        subq.w  #1,d6
        move.w  (a1),d2
        not.w   d2                      ; chave "anterior" diferente da primeira
        moveq   #0,d3
        moveq   #0,d7
.p:     move.w  (a1),d0
        cmp.w   d2,d0
        bne.s   .novo
        addq.w  #1,d3
        bra.s   .tem
.novo:  move.w  d0,d2
        moveq   #0,d3
        bsr.w   IntAcha                 ; d7 = primeira peça desta chave em N-1 (0 = nenhuma)
.tem:   tst.w   d7
        beq.s   .sem
        move.w  d7,d0
        add.w   d3,d0
        cmp.w   (INT_NP).w,d0
        bhi.s   .sem
        lsl.w   #3,d0
        lea     0(a3,d0.w),a4
        cmp.w   (a4),d2
        bne.s   .sem
        move.w  2(a1),d0                ; X: deslocamento na tela
        sub.w   2(a4),d0
        move.w  d0,d1
        addi.w  #INT_LIMS,d1
        cmpi.w  #2*INT_LIMS,d1
        bhi.s   .sem
        move.w  d0,d1                   ; meio = anterior + (desl + câmera)/2 - câmera/2 (a câmera do meio é inteira)
        add.w   d4,d1
        asr.w   #1,d1
        sub.w   (INT_HX).w,d1
        sub.w   d0,d1                   ; d1 = correção sobre a posição N
        movea.w d1,a5
        move.w  4(a1),d0                ; Y
        sub.w   4(a4),d0
        move.w  d0,d1
        addi.w  #INT_LIMS,d1
        cmpi.w  #2*INT_LIMS,d1
        bhi.s   .sem
        move.w  d0,d1
        add.w   d5,d1
        asr.w   #1,d1
        sub.w   (INT_HY).w,d1
        sub.w   d0,d1
        move.w  (a0)+,d0
        add.w   d1,d0
        move.w  d0,(a2)+
        move.l  (a0)+,(a2)+             ; tamanho/ligação e atributo
        move.w  (a0)+,d0
        add.w   a5,d0
        bgt.s   .xok
        moveq   #1,d0                   ; X = 0 mascara a linha: nunca
.xok:   move.w  d0,(a2)+
        addq.w  #1,(INT_SPR).w
        bra.s   .prox
.sem:   move.l  (a0)+,(a2)+
        move.l  (a0)+,(a2)+
        addq.w  #1,(INT_SPRN).w
.prox:  addq.l  #8,a1
        dbra    d6,.p
.pronto:
        moveq   #1,d7
        rts
.pula:  addq.w  #1,(INT_PULOS).w
.nao:   moveq   #0,d7
        rts

IntMeioH:                               ; d1 = anterior, d0 = novo -> d0 (H-scroll: para cima). Estraga d3.
        move.w  d0,d3
        sub.w   d1,d3
        addi.w  #INT_LIMH,d3
        cmpi.w  #2*INT_LIMH,d3
        bhi.s   .r
        subi.w  #INT_LIMH-1,d3
        asr.w   #1,d3
        add.w   d1,d3
        move.w  d3,d0
.r:     rts

; Procura a chave d2 nos registros de N-1 (a3), perto do cursor (as peças vêm na mesma ordem). d7 = índice ou 0.
; Estraga d0, d1, a6.
IntAcha:
        move.w  (INT_NP).w,d1
        beq.s   .nao
        move.w  (INT_PCUR).w,d7
        subq.w  #8,d7
        bgt.s   .c
        moveq   #1,d7
.c:     move.w  d7,d0
        lsl.w   #3,d0
        lea     0(a3,d0.w),a6
        moveq   #47,d0
.l:     cmp.w   d1,d7
        bhi.s   .nao
        cmp.w   (a6),d2
        beq.s   .sim
        addq.l  #8,a6
        addq.w  #1,d7
        dbra    d0,.l
.nao:   moveq   #0,d7
        rts
.sim:   move.w  d7,(INT_PCUR).w
        rts

; Escreve o quadro do meio (máscara em 7, logo depois da V-int T1): H-scroll, VSRAM e a SAT, como a rotina de fundo e o
; FimQuadro fazem em T2.
IntEscreve:
        tst.b   (INT_LINJA).w           ; a linha de blocos nova de N (fila do streamer, $C81A/$C25E) vai à VRAM já
        bne.s   .semlin                 ; agora, se não foi antes de T1 (IntLinhaAntes), como o jogo faz depois de
        tst.w   ($FFFFE314).w           ; mostrar N ($B8C4; de novo em T2 ele só reescreve o mesmo): o plano fica com
        beq.s   .semlin                 ; as linhas de N para o quadro do meio
        jsr     ($00B8C4).l
        clr.w   ($FFFFC81A).w
.semlin:
        lea     ($C00004).l,a6
        lea     ($C00000).l,a5
        move.w  (INT_MODO).w,d2
        cmpi.w  #1,d2
        beq.s   .tela
        cmpi.w  #4,d2
        beq.s   .tela
        cmpi.w  #3,d2
        beq.s   .cel
        lea     (INT_SCRM).w,a0         ; por linha: DMA de 224 linhas, como $D532
        move.l  #$1C0,d0
        moveq   #2,d1
        movea.l #$D400,a1
        jsr     ($009A92).l
        bra.s   .vs
.cel:   lea     (INT_SCRM).w,a0         ; por célula: 28 entradas a cada 8 linhas, como $D5F6
        move.w  #$D400,d0
        moveq   #27,d7
.c:     jsr     ($00D930).l
        addi.w  #$20,d0
        move.l  (a0)+,(a5)
        dbra    d7,.c
        bra.s   .vs
.tela:  move.l  #$54000003,(a6)
        move.w  (INT_MHA).w,(a5)
        move.w  (INT_MHB).w,(a5)
.vs:    move.l  #$40000010,(a6)
        move.w  (INT_MVA).w,(a5)
        move.w  (INT_MVB).w,(a5)
        lea     (INT_SAT).l,a0
        moveq   #0,d0
        move.w  (V_NSPR).w,d0
        addq.w  #1,d0
        lsl.w   #2,d0
        moveq   #2,d1
        movea.l #$D800,a1
        jsr     ($009A92).l
        addq.w  #1,(INT_MEIOS).w
        rts

; A linha nova de N ($B8C4) custa ~33 linhas de tela a 100%: se ela não aparece na vista de N-1 (o normal: na descida
; ela entra embaixo, na subida em cima, fora da vista), vai à VRAM antes de T1, com a máscara em 7 (a V-int de T1,
; se cair no meio, espera e o quadro do meio fica para a próxima volta). Linha r (blocos de 16): $C828+14 na descida,
; $C828-1 na subida; visível em N-1 se (16r - VSRAM A de N-1) mod 256 cai fora de 224..240.
IntLinhaAntes:
        tst.w   ($FFFFE314).w
        beq.s   .r
        tst.w   ($FFFFC81A).w
        beq.s   .r
        move.w  ($FFFFC828).w,d0
        moveq   #14,d1
        cmp.w   (INT_R828).w,d0
        bgt.s   .des
        moveq   #-1,d1
.des:   add.w   d1,d0
        lsl.w   #4,d0
        sub.w   (INT_VA).w,d0
        andi.w  #$FF,d0
        cmpi.w  #224,d0
        bcs.s   .r
        cmpi.w  #240,d0
        bhi.s   .r
        move.w  sr,-(sp)
        move.w  #$2700,sr
        jsr     ($00B8C4).l
        clr.w   ($FFFFC81A).w           ; a de T2 não refaz (~33 linhas a 100%); só $B8C4 lê $C81A, e $B7DC o zera
        move.w  (sp)+,sr                ; no começo de cada volta
        st      (INT_LINJA).w
.r:     rts

; Guarda o estado da volta N (o que T2 vai mostrar) para o quadro do meio da volta seguinte.
IntFim:
        move.w  #$4950,(INT_MAGICO).w
        move.l  (V_FUNDO).w,d0
        move.l  d0,(INT_PTR).w
        bsr.w   IntModo
        move.w  d2,(INT_MODO).w
        sne     (INT_OK).w
        tst.b   (INT_GRAVA).w           ; sem as peças gravadas nesta volta, a seguinte não tem meio
        bne.s   .gr
        sf      (INT_OK).w
.gr:    move.b  (INT_PROX).w,(INT_GRAVA).w
        move.w  ($FFFFCC76).w,(INT_FASE).w
        move.w  ($FFFFC14E).w,(INT_VOLTA).w
        move.w  ($FFFFC094).w,(INT_CX).w
        move.w  ($FFFFC090).w,(INT_CY).w
        move.w  ($FFFFC828).w,(INT_R828).w
        move.w  (V_NSPR).w,(INT_NP).w
        bchg    #0,(INT_LADO).w
        tst.w   d2
        beq.s   .f
        bsr.w   IntAtual
        move.w  d0,(INT_VA).w
        move.w  d1,(INT_VB).w
        move.w  ($FFFFC094).w,d0
        neg.w   d0
        move.w  d0,(INT_HA).w
        move.w  ($FFFFC80A).w,d0
        neg.w   d0
        move.w  d0,(INT_HB).w
        cmpi.w  #1,d2
        beq.s   .f
        cmpi.w  #4,d2
        beq.s   .f
        tst.b   (INT_OK).w              ; a tabela só serve ao meio da volta seguinte
        beq.s   .f
        lea     (INT_SCR).l,a1
        move.w  #224/4-1,d1
        cmpi.w  #3,d2
        bne.s   .c
        moveq   #28/4-1,d1
.c:     move.l  (a0)+,(a1)+
        move.l  (a0)+,(a1)+
        move.l  (a0)+,(a1)+
        move.l  (a0)+,(a1)+
        dbra    d1,.c
.f:     rts
        fimnovo
