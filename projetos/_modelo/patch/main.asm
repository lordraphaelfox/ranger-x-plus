; Patch em assembly (asl, sintaxe Motorola) aplicado sobre a ROM original.
; Montar:  python ferramentas\mdpatch.py projetos\<jogo> [--testar]
; Macros (ferramentas/asm/md.inc): hook, hookjmp, remendo/fimremendo, novo/fimnovo.
; Antes de um hook, veja onde caem as instruções:  python ferramentas\mdis.py ROM $ENDERECO

        include "simbolos.inc"          ; nomes dados no Ghidra (mdghidra.py <jogo> simbolos)
        include "nucleo.inc"            ; ferramentas/asm: SondaWide, MargemWide, EsperaFlag, EsperaVBlank

; Exemplo (Sonic 1): vidas iniciais 3 -> 9
;       hook    $3348, VidasIniciais, 6 ; em $3348: move.b #3,($FFFE12).w (6 bytes)
;       novo
;VidasIniciais:
;       move.b  #9,($FFFE12).w          ; refaz, com o valor novo, o que o hook cobriu
;       rts
;       fimnovo
