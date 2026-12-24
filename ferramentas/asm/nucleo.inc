; nucleo.inc - macros comuns a todo mod: detecção do núcleo Wide e espera do VBlank.
; Uso: include "nucleo.inc" no começo do patch/main.asm (o mdpatch.py acha sozinho). Só define macros:
; não gera byte nenhum enquanto não forem chamadas.
; Provado em: X-Men 2 (SondaWide, MargemWide, EsperaVBlank: ROM idêntica à de antes da extração) e Sonic 1
; (SondaWide, EsperaFlag, EsperaVBlank sem GANCHO): ferramentas/testes/teste_nucleo.py.
; As macros têm rótulos próprios: um rótulo ".local" de antes delas não vale depois (use um nome inteiro).

; ---------------------------------------------------------------------------
; 1. Detecção do Genesis Plus GX Wide (400 px)
; ---------------------------------------------------------------------------
; Dois sprites sobrepostos em X de hardware 460 só são desenhados no Wide, e a VDP só liga a flag de colisão
; quando desenha. Sonda de controle em X 40, fora das duas telas: quem conta colisão ali (MAME) fica "normal".
;
;   SondaWide VAR, ST     VAR = byte: 1 no Wide, 0 no normal. ST = 2 bytes livres: status das duas sondas (testes).
;                         Os dois na RAM alta ($FF8000 em diante). Estraga d0-d2/a0-a2.
;   SondaWideDados        a tabela e a sub-rotina da sonda; uma vez por ROM, logo depois da rotina que usa SondaWide
;                         (chamada por bsr.s: a até 127 bytes).
;
; Onde chamar: no boot, uma vez, com a máscara em 7, depois do TMSS e da limpeza da RAM, e ANTES de o jogo iniciar a
; VDP: a sonda reprograma os registradores, usa a VRAM $0020-$003F e $F000-$F0FF (zera as duas no fim), deixa a tela
; desligada e uma V-int pendente. Se o jogo já iniciou a VDP, refaça a iniciação dele depois.
; Custa uns 10 quadros no boot (até 6 s se o emulador não desenhar): muda sorteios que dependem do tempo.
SondaWide macro var,st
        lea     ($C00004).l,a0
        lea     ($C00000).l,a1
        tst.w   (a0)
        lea     SondaWideRegs(pc),a2
        moveq   #(SondaWideRegsFim-SondaWideRegs)/2-1,d1
swReg:  move.w  (a2)+,(a0)
        dbra    d1,swReg
        move.l  #$40200000,(a0)         ; VRAM $0020: tile 1 cheio (cor 1)
        moveq   #7,d1
swTile: move.l  #$11111111,(a1)
        dbra    d1,swTile
        moveq   #40,d0                  ; controle: fora da vista nos dois núcleos
        bsr.s   SondaWideUma
        move.b  d2,(st).w
        moveq   #0,d0
        btst    #5,d2
        bne.s   swFim
        move.w  #460,d0                 ; fora dos 320, dentro dos 400
        bsr.s   SondaWideUma
        move.b  d2,(st+1).w
        moveq   #0,d0
        btst    #5,d2
        beq.s   swFim
        moveq   #1,d0
swFim:  move.b  d0,(var).w
        move.w  #$8134,(a0)             ; tela desligada de novo
        move.l  #$70000003,(a0)         ; apaga os 32 sprites e o tile
        moveq   #63,d1
swZ1:   clr.l   (a1)
        dbra    d1,swZ1
        move.l  #$40200000,(a0)
        moveq   #7,d1
swZ2:   clr.l   (a1)
        dbra    d1,swZ2
        endm

; SondaWideUma: dois sprites 8x8 sobrepostos em (d0, linha 50) e 30 lado a lado na linha 80; d2 = status da VDP
; acumulado em pelo menos 4 quadros inteiros: bit 5 = colisão, bit 6 = excesso de sprites na linha 80, que liga nos
; dois núcleos se o quadro foi desenhado. O Frameskip do RetroArch pula quadros no boot, e quadro pulado não liga nada:
; espera o bit 6 (até 180 quadros). Começar no VBlank tira a colisão dos sprites do jogo que ainda estavam na tela num reset.
SondaWideDados macro {GLOBALSYMBOLS}
SondaWideRegs:
        dc.w    $8004,$8174,$8230,$8338,$8407,$8578,$8700,$8A00,$8B00,$8C81,$8D3D,$8F02,$9001,$9100,$9200
SondaWideRegsFim:
SondaWideUma:
        move.l  #$70000003,(a0)         ; VRAM $F000
        move.w  #128+50,(a1)
        move.w  #$0001,(a1)
        move.w  #$0001,(a1)
        move.w  d0,(a1)
        move.w  #128+50,(a1)
        move.w  #$0002,(a1)
        move.w  #$0001,(a1)
        move.w  d0,(a1)
        moveq   #2,d1                   ; 30 sprites lado a lado na linha 80: excesso (bit 6) = quadro desenhado
.enche: move.w  #128+80,(a1)
        move.w  d1,d2
        addq.w  #1,d2
        cmpi.w  #32,d2
        bne.s   .liga
        moveq   #0,d2
.liga:  move.w  d2,(a1)
        move.w  #$0001,(a1)
        move.w  d1,d2
        lsl.w   #3,d2
        addi.w  #128+16,d2
        move.w  d2,(a1)
        addq.w  #1,d1
        cmpi.w  #32,d1
        bne.s   .enche
.v1:    move.w  (a0),d2                 ; conta só quadros inteiros: espera o próximo VBlank começar
        btst    #3,d2
        bne.s   .v1
.v2:    move.w  (a0),d2
        btst    #3,d2
        beq.s   .v2
        tst.w   (a0)                    ; zera as flags
        moveq   #0,d2
        moveq   #0,d1
.q:     move.w  (a0),d0
        or.w    d0,d2
        btst    #3,d0
        bne.s   .q                      ; espera sair do VBlank
.q2:    move.w  (a0),d0
        or.w    d0,d2
        btst    #3,d0
        beq.s   .q2                     ; e entrar no próximo
        addq.w  #1,d1
        cmpi.w  #4,d1
        blo.s   .q
        btst    #6,d2                   ; nenhum quadro desenhado ainda (frameskip)?
        bne.s   .fim
        cmpi.w  #180,d1                 ; desiste em 3 s
        blo.s   .q
.fim:   rts
        endm

; MargemWide VAR, MARGEM, M, NEGM, TABELA: M (word) = MARGEM no Wide ou 0 no normal, NEGM = -M, e cada variável de
; largura da TABELA = base + mult*M. Registro da TABELA (10 bytes): dc.w endereço curto / dc.l base / dc.w mult /
; dc.w tamanho (2 ou 4); termina em dc.w 0. Modelo: x-men-2/patch/gerar_wide.py. Sai com d1 = M; estraga d0/d2/a0/a1.
; Com M = 0 toda variável volta à constante do original: uma ROM só serve aos dois núcleos.
MargemWide macro var,margem,m,negm,tabela
        moveq   #0,d1
        tst.b   (var).w
        beq.s   mwM
        moveq   #margem,d1
mwM:    move.w  d1,(m).w
        move.w  d1,d0
        neg.w   d0
        move.w  d0,(negm).w
        lea     tabela(pc),a0
mwLaco: move.w  (a0)+,d0                ; endereço curto
        beq.s   mwFim
        movea.w d0,a1
        move.l  (a0)+,d2                ; base
        move.w  (a0)+,d0                ; mult
        muls.w  d1,d0
        add.l   d0,d2
        cmpi.w  #4,(a0)+
        beq.s   mwLong
        move.w  d2,(a1)
        bra.s   mwLaco
mwLong: move.l  d2,(a1)
        bra.s   mwLaco
mwFim:
        endm

; ---------------------------------------------------------------------------
; 2. Espera do VBlank dormindo
; ---------------------------------------------------------------------------
; O laço que espera o VBlank custa ao emulador tanto quanto código útil; dormir com STOP corta 29-44% do tempo de
; emulação a 500% (X-Men 2). Nas duas macros a condição é testada com a máscara em 7 e o STOP a solta: a V-int que
; chega entre o teste e o sono fica pendente e acorda na hora.
; DORME_NOPS: com overclock o Genesis Plus GX ainda executa algumas instruções depois do STOP; se uma delas mascarar a
; V-int, a CPU nunca mais acorda. A que vem depois dos nops abre a máscara; os nops são margem.
; -D DORME=0 monta com a espera acordada, nos mesmos endereços, para comparar.
        ifndef DORME_NOPS
DORME_NOPS      equ     16
        endif
        ifndef DORME
DORME           equ     1
        endif

; EsperaFlag FLAG, SAI, SR: para o jogo que espera uma flag mudada pela V-int
; (laço "tst.b FLAG / bne.s laço / rts", como o Sonic 1 em $29AC).
;   FLAG = operando do tst.b; SAI = desvio tomado quando a espera acabou (beq.s se a V-int zera a flag, bne.s se a
;   liga); SR = o valor do jogo com a máscara aberta ($2300 no Sonic 1), que também fica na saída.
; Só serve onde a espera original depende da interrupção (senão ela travaria também no original). Não estraga registrador.
;       hookjmp $29A8, Espera, 12 / novo / Espera: EsperaFlag ($FFF62A).w,beq.s,$2300 / rts / fimnovo
EsperaFlag macro flag,sai,valsr
efLaco: move.w  #$2700,sr
        tst.b   flag
        sai     efFim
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
        bra.s   efLaco
efFim:  move.w  #valsr,sr
        endm

; EsperaVBlank FEITO, REG1W, REG1B, GANCHO, FUNCAO: para o jogo que espera o bit VB do status da VDP.
; Além de dormir, corrige a corrida do VBlank: o bit sobe antes de a V-int ser aceita, o laço volta a mexer na tabela de
; sprites e a V-int manda metade dela (sprites cortados a 400-500% de CPU). Depois do bit, espera a V-int terminar.
;   FEITO  = byte que a V-int liga ao FIM do trabalho do quadro (a macro o zera). Se o jogo não tem um, ponha um
;            gancho no fim da V-int que o ligue, numa RAM do mod.
;   REG1W, REG1B = cópia na RAM do registrador 1 da VDP: a word e o byte baixo dela.
;   GANCHO, FUNCAO = ponteiro na RAM para o trabalho da V-int e o valor que ele tem quando esse trabalho liga FEITO;
;            omitir os dois se a V-int é fixa.
;   ATENÇÃO, REG1: com a tela desligada o bit VB fica sempre ligado e a espera travaria; é por isso que a macro confere a
;   cópia. Veja se o jogo a mantém em dia: a do Sonic 1 nunca marca a tela ligada, e ali a macro sairia sem esperar.
;   Ela espera o PRÓXIMO VBlank, contado da chamada. Jogo que espera uma flag usa EsperaFlag, não esta.
; Operandos com registrador valem: (-$3A0C,a5). Só dorme com a tela e a V-int ligadas, máscara 0 e SR $2000; no resto,
; espera como o original. Estraga d0. Modelo: NovoWaitVBlank, x-men-2/patch/main.asm.
EsperaVBlank macro feito,reg1w,reg1b,gancho,funcao
        clr.b   feito
        moveq   #$40,d0
        and.w   reg1w,d0                ; tela ligada?
        beq.w   evFim
evSai:  move.w  ($C00004).l,d0          ; espera sair do VBlank
        btst    #3,d0
        bne.s   evSai
        btst    #5,reg1b                ; V-int ligada?
        if      DORME
        beq.s   evEntra
        else
        bra.s   evEntra
        endif
        move.w  sr,d0
        andi.w  #$0700,d0
        bne.s   evEntra
evDorme:
        if      "gancho"<>""
        cmpi.l  #funcao,gancho
        bne.s   evEntra
        endif
        move.w  #$2700,sr
        clr.b   feito
        move.w  ($C00004).l,d0
        btst    #3,d0
        bne.s   evAcorda                ; o VBlank começou: não dorme
        stop    #$2000
        rept    DORME_NOPS
        nop
        endm
evAcorda:
        move.w  #$2000,sr
        tst.b   feito                   ; a V-int fez o trabalho do quadro?
        bne.s   evFim
        move.w  ($C00004).l,d0
        btst    #3,d0
        beq.s   evDorme                 ; outra interrupção no meio da tela: dorme de novo
evEntra:
        move.w  ($C00004).l,d0          ; espera entrar no próximo
        btst    #3,d0
        beq.s   evEntra
        if      "gancho"<>""
        cmpi.l  #funcao,gancho
        bne.s   evFim
        endif
        move.w  sr,d0
        andi.w  #$0700,d0
        cmpi.w  #$0500,d0               ; V-int (nível 6) mascarada: não espera
        bhi.s   evFim
evVint: tst.b   feito                   ; a V-int já fez o trabalho do quadro?
        bne.s   evFim
        move.w  ($C00004).l,d0
        btst    #3,d0
        bne.s   evVint                  ; ainda no VBlank: continua esperando
evFim:
        endm
