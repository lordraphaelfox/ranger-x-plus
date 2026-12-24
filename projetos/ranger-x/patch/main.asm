; Ranger X Plus: patch em assembly (asl, sintaxe Motorola) aplicado sobre Ranger X (USA).
; Montar:  python ferramentas\mdpatch.py projetos\ranger-x [--testar]
; Macros (ferramentas/asm/md.inc): hook, hookjmp, remendo/fimremendo, novo/fimnovo.
; Antes de um gancho, veja onde caem as instruções:  python ferramentas\mdis.py ROM $ENDERECO
; Mapa do jogo: projetos/ranger-x/NOTAS.md.
;
; RAM do mod (provada livre na seção 0, teste_ram_livre.py): $FFF700-$FFFBFF (principal) e $FFF100-$FFF5FF (reserva,
; buffers do widescreen). Longe da pilha (desce de $FFFE00 até $FFFD30) e do motor das cenas ($FFF600-$FFF64F).
; O boot confere a soma da ROM ($32C-$354, contra o header): o mdpatch refaz o checksum, então o boot passa.

        include "simbolos.inc"          ; nomes dados no Ghidra (mdghidra.py ranger-x simbolos)
        include "nucleo.inc"            ; ferramentas/asm: SondaWide, MargemWide, EsperaFlag, EsperaVBlank

        ifndef  SEM_WIDE
        include "comum.asm"             ; seção 1: troca H32 -> H40 no meio da imagem (defeito de 1024 px do Wide)
        include "wide.asm"              ; seção 1: vista larga de 400 px (detecta o núcleo; M = 0 no normal)
        endif
        ifndef  SEM_OTIMO
        ifndef  SEM_INTERP
INTERP_ON       equ     1               ; v0.3: quadro intermediário (precisa da espera dormindo da otimo.asm)
        endif
        ifdef   SEM_WIDE
        include "comum.asm"
        endif
        include "otimo.asm"             ; seção 1: esperas do VBlank dormindo (STOP) e sem corrida em overclock
        ifdef   INTERP_ON
        include "interpola.asm"         ; v0.3: 60 quadros/s na tela por quadro intermediário interpolado
        endif
        endif
        ifndef  SEM_COOP
        include "coop.asm"              ; seção 2: co-op, o P2 pilota o Ex-Up (controle 2)
        endif
        ifndef  SEM_EXTRAS
        include "extras.asm"            ; seção 3: sem vidas, save SRAM, controle ágil, PLUS, fase extra
        endif

; Sem nenhuma seção (-D SEM_WIDE=1 -D SEM_OTIMO=1 -D SEM_COOP=1 -D SEM_EXTRAS=1): remendo neutro, a ROM sai igual à
; original (o asl precisa de código).
        ifdef   SEM_WIDE
        ifdef   SEM_OTIMO
        ifdef   SEM_COOP
        ifdef   SEM_EXTRAS
        remendo $A1F6, 8
        cmpi.w  #2,($FFFFC258).w
        bcs.s   $A1F6
        fimremendo
        endif
        endif
        endif
        endif
