; md.inc - macros para patch em assembly (asl) sobre uma ROM de Mega Drive.
; O mdpatch.py inclui este arquivo antes do patch e define:
;   ROM_FIM   tamanho da ROM base (primeiro endereço depois dela)
;   LIVRE     onde começa o código novo (padrão: ROM_FIM, ou seja, expande a ROM)
;
; Uso típico (ver projetos/_modelo/patch/main.asm):
;
;       hook    $3348, MinhaRotina, 6   ; troca 6 bytes em $3348 por jsr + nops
;       novo                            ; daqui em diante, código no espaço livre
;   MinhaRotina:
;       move.b  #3,($FFFE12).w          ; refaz o que o hook sobrescreveu
;       ...
;       rts
;       fimnovo                         ; volta para onde estava
;
;       remendo $1234, 4                ; sobrescreve até 4 bytes em $1234
;       moveq   #9,d0
;       fimremendo                      ; confere o tamanho e completa com nop

        cpu     68000
        supmode on

__livre_pos     set LIVRE
__volta         set 0
__rem_ini       set 0
__rem_fim       set 0

; hook ORIGEM, DESTINO, TAM: em ORIGEM, "jsr DESTINO" (6 bytes) + nop até TAM.
; TAM tem de cobrir instruções inteiras do código original (confira com
; "mdtool.py dis ROM ORIGEM"). DESTINO deve refazer o que foi sobrescrito.
hook    macro   origem,destino,tam
        if      (tam)<6
        error   "hook: precisa de pelo menos 6 bytes"
        endif
        org     origem
        jsr     (destino).l
        rept    ((tam)-6)/2
        nop
        endm
        endm

; hookjmp ORIGEM, DESTINO, TAM: igual, mas com jmp (o destino não volta por rts).
hookjmp macro   origem,destino,tam
        if      (tam)<6
        error   "hookjmp: precisa de pelo menos 6 bytes"
        endif
        org     origem
        jmp     (destino).l
        rept    ((tam)-6)/2
        nop
        endm
        endm

; remendo ORIGEM, TAM ... fimremendo: sobrescreve no lugar, no máximo TAM bytes.
remendo macro   origem,tam
__rem_ini       set origem
__rem_fim       set (origem)+(tam)
        org     origem
        endm

fimremendo macro
        if      * > __rem_fim
        error   "remendo passou do tamanho declarado"
        endif
        while   * < __rem_fim-1
        nop
        endm
        endm

; novo ... fimnovo: escreve no espaço livre e depois volta para a posição anterior.
novo    macro
__volta set     *
        org     __livre_pos
        endm

fimnovo macro
        align   2
__livre_pos     set *
        org     __volta
        endm
