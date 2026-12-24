; ---------------------------------------------------------------------------------------------------------------------
; Seção 1: otimização. As quatro esperas do jogo passam a dormir (STOP) até a V-int, em vez de girar lendo a VDP ou a
; RAM: o emulador não gasta tempo com o laço, e as esperas pelo bit VB do status viram contagem de V-ints, que não
; depende do feixe nem da tela ligada. Incluído pelo main.asm (sem ele: -D SEM_OTIMO=1; -D DORME=0 monta as mesmas
; rotinas sem o STOP, para comparar). Endereços: NOTAS.md, "Esperas".
; A V-int ($FAE) soma 1 em $FFC258 a cada quadro, sempre; depois da iniciação da VDP ela nunca é desligada (reg 1
; $64/$74/$24 em 9000 quadros de título, jogo, pausa, game over e final). Antes disso (VINT_ON = 0, boot) e com a
; máscara em 6 ou 7 as esperas seguem o original.
; ---------------------------------------------------------------------------------------------------------------------
V_VINTS         equ     $FFFFC258       ; w: +1 a cada V-int
V_PEDIDO        equ     $FFFFC254       ; b: trabalho pedido à V-int (ela zera)

; Dorme até a próxima interrupção com a máscara SR (o teste antes é feito com a máscara em 7: a V-int que chega entre o
; teste e o sono fica pendente e acorda na hora). DORME_NOPS: margem do Genesis Plus GX em overclock (nucleo.inc).
DormeSR macro   valsr
        if      DORME
        stop    #valsr
        else
        move.w  #valsr,sr
        nop
        endif
        rept    DORME_NOPS
        nop
        endm
        move.w  #valsr,sr
        endm

; Fim de cada volta do jogo ($A1F6, EsperaVoltas: cmpi.w #2,$C258 / bcs): duas V-ints por volta (30 voltas/s).
        ifdef   INTERP_ON
        hook    $00A1F2, IntEspera, 12  ; v0.3 (interpola.asm): a mesma espera, com o quadro intermediário (pega
                                        ; também o move #$2500,sr de antes, para ver se a V-int do meio está pendente)
        else
        hook    $00A1F6, VoltasDorme, 8
        endif
        novo
VoltasDorme:
        move.w  #$2700,sr
        cmpi.w  #2,(V_VINTS).w
        bcc.s   .f
        DormeSR $2500
        bra.s   VoltasDorme
.f:     move.w  #$2500,sr
        rts
        fimnovo

; Espera do pedido à V-int ($D974: move #$2500,sr / tst.b $C254 / bne / rts).
        hookjmp $00D974, EsperaPedido, 10
        novo
EsperaPedido:
        EsperaFlag (V_PEDIDO).w, beq.s, $2500
        rts
        fimnovo

; Espera do VBlank pelo bit VB do status ($B532, EsperaVB: d0 + 1 quadros; pausa, menus, fades, reset): conta V-ints.
        hookjmp $00B532, EsperaVBNova, 6        ; move.l d1,-(sp) / move #$2500,sr
        novo
EsperaVBNova:
        move.l  d1,-(sp)
        move.w  #$2500,sr
        tst.b   (VINT_ON).w
        beq.s   .orig
.quadro:
        move.w  (V_VINTS).w,d1
.dorme: move.w  #$2700,sr
        cmp.w   (V_VINTS).w,d1
        bne.s   .veio
        DormeSR $2500
        bra.s   .dorme
.veio:  move.w  #$2500,sr
        dbra    d0,.quadro
        move.l  (sp)+,d1
        rts
.orig:  jmp     ($00B538).l
        fimnovo

; A mesma espera no banco das cenas ($60506, EsperaVBCena: um quadro, sem mexer na máscara).
        hookjmp $060506, EsperaVBCenaNova, 8    ; move.l d1,-(sp) / move.w $C00004,d1
        novo
EsperaVBCenaNova:
        move.l  d1,-(sp)
        tst.b   (VINT_ON).w
        beq.s   .orig
        move.w  sr,d1
        andi.w  #$0700,d1
        cmpi.w  #$0500,d1
        bhi.s   .orig                   ; V-int mascarada: como o original
        move.w  sr,-(sp)
        move.w  (V_VINTS).w,d1
.dorme: move.w  #$2700,sr
        cmp.w   (V_VINTS).w,d1
        bne.s   .veio
        move.w  (sp),sr                 ; dorme com a máscara de quem chamou
        if      DORME
        stop    #$2500
        endif
        rept    DORME_NOPS
        nop
        endm
        bra.s   .dorme
.veio:  move.w  (sp)+,sr
        move.l  (sp)+,d1
        rts
.orig:  move.w  ($C00004).l,d1          ; o original ($60508-$60522; o laço dele volta a $60508, coberto aqui)
        btst    #3,d1
        bne.s   .orig
.entra: move.w  ($C00004).l,d1
        btst    #3,d1
        beq.s   .entra
        move.l  (sp)+,d1
        rts
        fimnovo
