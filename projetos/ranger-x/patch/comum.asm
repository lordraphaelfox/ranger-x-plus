; ---------------------------------------------------------------------------------------------------------------------
; Comum às duas partes da seção 1 (incluído pelo main.asm se uma delas estiver ligada).
; ---------------------------------------------------------------------------------------------------------------------
VINT_ON         equ     $FFFFF72E       ; b: a iniciação da VDP ($5D2) já ligou a V-int: as esperas podem dormir

; ---------------------------------------------------------------------------------------------------------------------
; Troca de H32 para H40. O Genesis Plus GX Wide, quando a troca H32 -> H40 cai no VBlank (linhas 224-261 e a 0-1),
; passa a informar 1024 px de largura ao RetroArch até a próxima troca de modo: a imagem sai com a vista de 400 px e 624
; px de lixo do quadro anterior à direita (que apareceu num teste no celular como "cena repetida e blocos de lixo"). Com a troca no meio
; da imagem (linhas 16-208, medido linha a linha) a largura fica certa: 400. A iniciação da VDP ($5D2, tabela $648:
; boot, $41C e a entrada no jogo $3184) troca para H40 onde o feixe estiver; aqui a tabela é escrita com a linha da VDP
; ($C00008) entre 32 e 191. Vale para os dois núcleos (no normal a troca no meio do quadro só muda aquele quadro, que
; está com a tela desligada ou é o último do título).
        hookjmp $0005D2, IniciaVdp, 6   ; lea $C00004,a0 (o resto de $5D2 até $5EC é refeito aqui)
        novo
IniciaVdp:
        lea     ($C00004).l,a0
        lea     ($C00000).l,a1
        lea     ($000648).l,a2
        move.w  sr,-(sp)
        move.w  #$2700,sr
        bsr.s   EsperaLinhaMeio
        moveq   #$12,d7
.r:     move.w  (a2)+,(a0)
        dbra    d7,.r
        st      (VINT_ON).w             ; daqui em diante a V-int fica ligada (reg 1 $64/$74/$24, medido)
        move.w  (sp)+,sr
        jmp     ($0005EC).l
; Espera a linha da VDP ficar entre 32 e 191 (meio da imagem). Estraga d0. Limite de ~65 mil voltas (se a VDP não
; contar, segue).
EsperaLinhaMeio:
        move.l  d1,-(sp)
        move.w  #$FFFF,d1
.l:     move.b  ($C00008).l,d0
        cmpi.b  #32,d0
        bcs.s   .n
        cmpi.b  #192,d0
        bcs.s   .f
.n:     dbra    d1,.l
.f:     move.l  (sp)+,d1
        rts
        fimnovo


; Troca para H32 (cenas: créditos do começo, título, menu, opções, final) e a volta para H40 no fim do final. O Wide só
; mostra H32 direito (336 px: os 256 do jogo no meio e 40 de cada lado) se a troca cai no meio da imagem; trocando no
; VBlank, como o original faz no título, informa 256 px mas desenha os 256 a partir do x = 40: a direita do título sai
; cortada em 40 px (o "X" do logotipo, o PLUS e o fim do crédito). Todas as trocas para H32 do jogo passam por $6068E
; (mdtrace --watch C00004 do boot ao fim do final); a volta do final para H40 é $65002 (mesmo defeito de 1024 px).
        hookjmp $06068E, CenaH32, 8     ; move.w #$8C00,($C00004).l
        hookjmp $065002, FinalH40, 8    ; move.w #$8C81,($C00004).l
        novo
CenaH32:
        movem.l d0-d1,-(sp)
        move.w  #$8C00,d1
        bsr.s   TrocaModo
        movem.l (sp)+,d0-d1
        jmp     ($060696).l
FinalH40:
        movem.l d0-d1,-(sp)
        move.w  #$8C81,d1
        bsr.s   TrocaModo
        movem.l (sp)+,d0-d1
        jmp     ($06500A).l
; Escreve d1 no controle da VDP (registro 12) com o feixe no meio da imagem.
TrocaModo:
        move.w  sr,-(sp)
        move.w  #$2700,sr
        bsr.w   EsperaLinhaMeio
        move.w  d1,($C00004).l
        move.w  (sp)+,sr
        rts
        fimnovo
