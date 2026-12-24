# Ranger X (USA)

Convenções: "mdtest" = medido no `mdtest.py` (Genesis Plus GX); "mdtrace" = watch/bp/cobertura no MAME; "Ghidra" =
leitura do código (`mdghidra.py ranger-x dis/decomp/xrefs/faixa`); "busca" = varredura de padrão de bytes na ROM inteira.
Nomes entre parênteses são os do Ghidra e do `patch/simbolos.inc`.

## ROM base

- Arquivo No-Intro: `Ranger X (USA).bin` (cópia em `roms/`).
- CRC32 55915915; SHA-1 2611c818ecb53edc7d561fce1a349acad6abff4a.
- Tamanho 1 MiB; região U, só NTSC exportação; I/O "J6" (controle de 6 botões declarado).
- Disassembly pública: não há.
- **O boot confere o checksum** (`$32C-$354`): soma as palavras de `$200` ao fim da ROM do header (`$1A4`) e compara com
  `$18E`; se errar, vai para `$41C` (tela de uma cor só, laço eterno). O `mdpatch` refaz o checksum, então passa.
- Região: `$C14D` lê a versão do console; só exportação NTSC (`$80`) entra no laço; senão `$1264`, tela de região.
- Vetores: SP inicial `$FFFE00`; todas as exceções vão a `$200` (laço eterno nop/nop/bra): crash = jogo congelado.
  V-int `$FAE`, H-int `$FDE` (só `rte`).
- SRAM: nenhuma. Header sem `RA`; 0 referências a `$200000-$3FFFFF` e a `$A130xx` (Ghidra, `faixa`).

## Objetivo do mod

Ranger X Plus: widescreen, otimização, co-op com o P2 no Ex-Up, sem vidas, save no fim da fase, controle ágil.

## Modos e laço

| Endereço | O que é | Como achei |
|---|---|---|
| `$3E8` (LacoModos) | laço do boot: `jsr ($3F8 + v_modo&$1F)` | Ghidra |
| `$FFBE04` (v_modo) | 0 logos `$798`, 6 → `$14D6`, `$0C` título `$14E0`, `$12` menu `$157E`, `$18` jogo `$3184`, `$1E` final `$14F4` (volta a 0) | Ghidra + mdtest |
| `$FFC14E` (v_voltas) | **contador do laço**: +1 por volta em `$AFB0`; 30/s; zerado na demonstração | mdtest (sobe 30 por 60 quadros) + Ghidra |
| `$FFC258` (v_vints) | +1 a cada V-int (`$FAE`); a espera do laço exige 2 e zera | Ghidra |
| `$FFC254` (v_pedidoVint) | pedido à V-int (índice &$3C na tabela `$FDC`); a V-int zera | Ghidra |
| `$FFC252` | contador decrementado na V-int | Ghidra |
| `$FFFFFC` | "init": marca de boot quente | Ghidra |

- Boot frio zera `$FFFE00-$FFFFFF`; todo boot zera `$FF0000-$FFFDFF`.
- **O laço do jogo roda a 30 Hz**: espera 2 V-ints. "Sem lentidão" = 30 voltas/s em `$FFC14E`.

### Todas as esperas do VBlank (busca por padrão de bytes na ROM inteira)

| Endereço | Tipo | Quem chama |
|---|---|---|
| `$A1F6` (EsperaVoltas) | `cmpi.w #2,$C258 / bcs`: contador da V-int. O padrão `0C78 xxxx C258` só aparece aqui | fim de cada volta do jogo (`$A190`, FimQuadro) |
| `$B532` (EsperaVB) | **bit VB do status da VDP**: espera VB=0, depois VB=1, D0+1 vezes | 18 chamadores: pausa, menu, `$13F4`, `$1E90`, `$21BC`, reset `$1284` |
| `$60506` (EsperaVBCena) | mesma espera pelo bit VB, no banco das cenas | `$600D2`, `$60266`, `$60774`, `$6367C`, `$63BC6` |
| `$D974` (EsperaPedidoVint) | `move #$2500,SR / tst.b $C254 / bne` | `$8AE` |
| `$30A`, `$69A`, `$60002`, `$6064A` | esperas de DMA (bit 1 do status), não de VBlank | — |

Nenhum `STOP` na ROM (os 3 `4E72` achados são dados).

Seção 1 (`patch/otimo.asm`): as quatro dormem com `STOP` até a V-int. Fatos usados:
- A V-int (`$FAE`, vetor fixo) soma 1 em `$FFC258` sempre, na primeira instrução depois do `movem`. Depois da iniciação
  da VDP (`$5D2`) o reg 1 nunca perde o bit da V-int: valores medidos no savestate a cada 3 quadros em 9000 quadros de
  título e demonstração e num jogo com pausa, fase, game over e final: `$14`/`$04` só no boot, depois `$74`, `$64`, `$24`.
- `$B532` e `$60506` viram contagem de V-ints (mudança de `$FFC258`). Antes da iniciação (`VINT_ON` = 0) e com a
  máscara em 6-7 seguem o original. **Título, demonstração e final rodam com a máscara em 7** (`$FFC258` parado o tempo
  todo, medido): ali a espera das cenas continua lendo o bit VB, como no original.
- O laço de `$60506` volta para `$60508` (no meio do gancho): o caminho do original foi refeito inteiro na rotina nova
  (a primeira versão pulava para `$60508` e travava o final).
- A 500% (fase 19, 1800 quadros) a emulação gasta 31-40% menos tempo que a mesma ROM com as esperas acordadas
  (`-D DORME=0`).

## Fases

| Endereço | O que é | Como achei |
|---|---|---|
| `$FFCC74` (v_fase) | registro da fase pedida | mdtest (escrever + TRANS=0 carrega) |
| `$FFCC76` (v_faseCarregada) | registro carregado; o laço externo recarrega quando difere de v_fase e TRANS=0 | Ghidra + mdtest |
| `$FFF036` (v_transicao) | contagem da transição; fim de fase grava campo 31×2+2 | Ghidra |
| `$FFF080` (v_conjunto) | conjunto de fases (cópia de `$FFFE08`, 0-3) | Ghidra |
| `$22B8` | primeiro registro de cada conjunto: [0, 15, 29, 43] | Ghidra |
| `$22C0` | registros de `$40` bytes; -1 no registro 57 termina | Ghidra |

Campos do registro (palavras): 0 mapa (`$100` = final); 1 paleta; 6/7 mínimo X/Y (blocos de 16); 8/9 tamanho (blocos;
máximo da câmera = tamanho×16 − 320 / − 224); 10/11 posição inicial; 13 sombra/realce (reg 12 = `$8C89`); 15-17
conjuntos de sprites; 18 abertura (cena; 0 = nenhuma); 19 reg 11, rolagem (0 cheia, 2 por célula, 3 por linha); 20/21
rotina de fundo (`$D71A` pela tabela `$C4E6`, `$E540` pela `$C526`, `$D71E` pela `$BE86`); 23 Ex-Up (1 moto, 2
plataforma voadora, 0 nenhum); 24/25 posição do Ex-Up; 27 reg 7; 28 talvez música; 30/31 TRANS.

Conjunto 1 (normal), medido no mdtest (todas carregam e o robô anda, `teste_base.py`):

| Reg | Mapa | Tamanho (px) | Observação |
|---|---|---|---|
| 15 | 3 | 5936×256 | rolagem 2, Ex 1 (moto), abertura 5 |
| 16 | 12 | 320×256 | arena de chefe, Ex 1 |
| 17 | 5 | 4096×1024 | S/H, Ex 1, abertura 6 |
| 18 | 15 | 3872×224 | rolagem 3, Ex 1 |
| 19 | 2 | 8176×480 | S/H, Ex 2 (plataforma), abertura 7 |
| 20 | 11 | 496×256 | chefe, Ex 2 |
| 21 | 4 | 496×8192 | vertical para cima, começa em Y 7920, Ex 2, abertura 8 |
| 22 | 13 | 2032×464 | Ex 2 |
| 23 | 1 | 8176×496 | S/H, Ex 2, abertura 9 |
| 24 | 14 | 16384×224 | rolagem 3, Ex 1 |
| 25 | 7 | 16384×256 | rolagem 3, Ex 1, abertura 10 |
| 26 | 10 | 336×8192 | vertical para baixo, sem Ex-Up |
| 27 | 6 | 320×224 | chefe final, Ex 1 |
| 28 | `$100` | — | final (cena 3) → logos → título (medido) |

- **Registro 14** (mapa 0, 8192×512, Ex 1, depois do final do conjunto 0): inalcançável no jogo normal, fase escondida. Carrega e o robô
  anda (mdtest).
- Conjuntos 2 e 3 repetem os mapas com outras paletas (dificuldades).
- **Fases mais estreitas que 400 px:** 16 e 27 (320) e 26 (336).
- **Fim de fase:** com v_morto=0 e `$FFE652` (v_alvos, recontado a cada volta) = 0, `$FFF00C` (v_fimFase) sobe até
  `$E0`; então v_fase+1 e TRANS.

## Robô

| Endereço | O que é | Como achei |
|---|---|---|
| `$FFC128`/`$FFC12C` (v_roboX/Y) | posição 16.16 | mdtest (move com o direcional) |
| `$FFC130-$FFC13C` | velocidades (limite ±`$200000`) | Ghidra |
| `$FFD722` (v_vidaRobo) | vida 0-`$3E`; dano em `$A3B6` (DanoRobo) e `$A48E` (DanoAcoplado) | mdtest + Ghidra |
| `$FFD728` (v_morto) | morto: conta até `$F`, depois CONTINUA | mdtest |
| `$FFD6FC` (v_energia) | energia `$F80`; o tiro principal gasta; recarrega acoplado | mdtest |
| `$FFD6FA` (v_arma) | arma atual (via `$F090`) | Ghidra + mdtest |
| `$FFDAFA-$FFDB00` (v_armas) | armas disponíveis; jogo novo [1,1,0,0,0,0,0] | mdtest |
| `$FFD72A` (v_controle) | controle virtual: bit 4 tiro, `$40` olha esq., `$20` olha dir.; `$D72B` bits 2/1/0 = Ex esq./especial/Ex dir. | Ghidra (`$4738`/`$4768`) |
| `$FFD4B8` (v_olha) | lado para onde olha | mdtest |
| `$FFD4BC` (v_virando) | contador de virada: 8 voltas (~267 ms) até mudar v_olha | mdtest (A/C) |
| `$FFF034` (v_invuln) | invulnerável (`$40` no continue); a pausa só pega com 0 | mdtest |
| `$4798` (Robo), `$663E` (ArmasRobo) | rotinas | Ghidra + cobertura |

- **Tiro:** a cadência é por volta; segurar B e tocar B dão o mesmo gasto de energia em 120 quadros (724); o jogo já
  dispara sozinho com B preso (mdtest).

## Ex-Up

Modo 1, moto (`$6D3E`, ExUpMoto):

| Endereço | O que é | Como achei |
|---|---|---|
| `$FFD6CA`/`$FFD6CE` (v_exX/Y) | posição | mdtest |
| `$FFD6D2`/`$FFD6D6` | velocidades (X até 10) | Ghidra |
| `$FFD6C6` (v_exOn) | presente | Ghidra |
| `$FFD6C8` (v_acopla) | 0 solto, 1 montado, 2→3 acoplado, 4 desacoplando | mdtest (`teste_base`) |
| `$FFF016` (v_vidaExUp) | vida; 0 → explode (`$D6E2` ≥ `$14`), o robô segue | mdtest |
| `$FFE530` (v_trocaArma) | 1 = acoplado; libera troca de arma e recarga de energia | mdtest |
| `$FFF01A` | alterna a colisão | Ghidra |

- Montado: robô dentro de X ±16 e Y −16..−22; fica em X = exX, Y = exY − 16. Baixo acopla (só o veículo, pode pular,
  troca arma); cima solta.
- IA solta: fica na tela (X de tela 8..`$120`; constante 288 em `$732A`), segue o direcional esquerda/direita do robô,
  X/Z mandam nele direto, atira quando o robô vira com A/C (`$CC9A/$CC9C`, em `$71AE`), tem gravidade.
- Dano acoplado (`$A48E`) mata os dois. A vida do Ex-Up volta no continue.

Modo 2, plataforma voadora (`$7B9A`, ExUpVoo), fases 19-23: `$FFE318` (v_voaOn), X em `$FFE31A` = f(robô), balança em
seno, atira às vezes (`$E528`). O robô fica em cima; agachado virado à direita acopla (`$FFE52A` 1 → 2, troca arma);
cima solta (3 → 0).

## Câmera

| Endereço | O que é | Como achei |
|---|---|---|
| `$FFC094`/`$FFC090` (v_camX/Y) | câmera | mdtest |
| `$FFC84A/$C84C/$C84E/$C850` | mínimo X/Y, máximo X/Y; máximo X = largura×16 − `$140` em `$36FC` | Ghidra |
| `$FFE544` (v_camDx) | antecipação `$70`/`$D0`, aproxima 1/16 | Ghidra |
| `$FFE546` (v_camDy) | `$80` + velocidade×4, aproxima 1/8 | Ghidra |
| `$3C34` (SegueCamera) | anda até 16 px por volta; chamada de `$55B8` (robô), `$6EF8`, `$6FFE`, `$715A` (Ex-Up) | Ghidra |
| `$3B82` (LimitaCamera) | prende nos limites | Ghidra |
| `$FFC120`/`$FFC122` | câmera − `$80` | Ghidra |
| `$FFEA74` | tremor | Ghidra |

## Tela

- VDP: plano A `$C000`, B `$E000`, janela `$D000` com regs 17/18 = 0 (**sem janela**), SAT `$D800`, H-scroll `$D400`,
  reg 16 = `$01` (64×32 células: plano de 512 px de largura).
- **HUD todo em sprites de alta prioridade** (mdtest, SAT): canto superior esquerdo (x 16-80, y 16-32), inferior
  esquerdo (x 16-80, y 200-216), inferior meio (x 160-240), inferior direito (x 280-312, y 190-214), radar em cima no
  meio (x 144-190, y 16-56), um sprite fictício em (1,1). 26-35 sprites na tela de teste.
- SAT na RAM `$FFC8AC` (v_sat); DMA para `$D800` em `$A226`, depois da espera `$A1F6`. Listas em `$FFCB2C`, `$FFD72E`,
  `$FFD9AE`. `$FFC8AA` conta sprites (até `$4F`).
- **Recorte de sprite** `$BB0C`/`$BB6A`: aceita X (+`$80`) entre `$60` e `$1C0` (até 320 px) e Y entre `$60` e `$160`.
- **Streamer** (quando `$E314` ≠ 0): `$BA9A`; linhas `$B7DC` (StreamerLinhas: 24 blocos de 16 = 384 px por linha,
  quando a câmera Y passa 16 px); colunas `$B928` (StreamerColunas: coluna nova 22 blocos = 352 px à frente, 16 blocos
  de altura). Mapa de blocos em `$FF0A04`, blocos de 8 bytes em `$FF0000`.
- Constantes de largura (busca nos imediatos do código executado): 320 em `$36FC`, `$9652`, `$96D6`, `$973E`, `$97F6`,
  `$9840`, `$98B6`, `$9914`, `$B03E`, `$B1AE`, `$B3AC`, `$1B8A4`, `$1F898`, `$20D04`; 288 em `$732A`, `$14930`,
  `$615D2`; 448 (`$1C0`) em `$7FDA`, `$BB16`, `$BB74`, `$169DC`, `$16A0E`, `$60436`; 352 (`$160`) em `$7FE6`, `$BB22`,
  `$BB80`, `$120A6`, `$12192`, `$122D4`, `$123F6`, `$125DE`, `$169E8`, `$16A14`, `$1B7EC`, `$1E2F2`, `$23802`, `$6043E`,
  `$61600`; 272 em `$A0A4`, `$A136`, `$B1E6`, `$B202`, `$C652-$C6C4`; 336 em `$A14E`; 384 em `$B1F2`, `$16FC2`,
  `$2083C`, `$6126E`, `$614A6`; 160 em `$FB0A`, `$10FB0`, `$152C4`, `$1532C`, `$16FB0`, `$1F658`.
- Tabela de objetos em `$FF7E00`, `$40` bytes por objeto (+`$04` tipo, +`$06` X, +`$0A` Y; a conferir).
- Cenas (abertura, final) num banco próprio a partir de `$60000`, com RAM de trabalho em `$FFF600-$FFF64F` e
  `$FF7800-$FF7DFF` (código copiado para a RAM e executado ali: 273 PCs em `$FF7800+`, cobertura).

## Controles

| Endereço | O que é | Como achei |
|---|---|---|
| `$4A0` (LerPad6) | lê o controle 1 com 6 botões | Ghidra |
| `$FFC11C` (v_pad) | SACBRLDU; `$FFC11D` = MXYZ nos bits 3-0; cima+baixo juntos zeram o direcional | Ghidra + mdtest |
| `$FFC256` (v_padNovo) | apertado agora | mdtest |
| `$4AE` | leitor da porta 2 (`$FFC11E`, `$A10005`) **sem chamador** | Ghidra (`xrefs`) |
| `$588`/`$596` (LerPads3) | a pausa lê as **duas** portas com 3 botões e junta (OR) a porta 2 em v_pad | Ghidra |
| `$FFFE06` (v_esquema) | esquema 0-5, tabelas `$4738` (B, C, A) e `$4768` (X, Y, Z) → v_controle | Ghidra + cobertura dos 6 |

Esquema 0: B tiro; A olha à esquerda; C olha à direita; cima jato; baixo agacha/acopla; X Ex-Up à esquerda; Z Ex-Up à
direita; Y especial. **Troca de arma só acoplado** (v_trocaArma=1): Y anterior, B próxima, animação em `$FFDAF8`.

## Vidas, morte, menu

| Endereço | O que é | Como achei |
|---|---|---|
| `$FFFE02` (v_vidas) | vidas (3 no jogo novo) | mdtest |
| `$FFF01E` (v_continua) | contagem do continue (`$140` voltas) | mdtest |
| `$FFF020` (v_gameOver) | game over, 1..`$E0`, depois modo 0 | mdtest |
| `$FFFE04` (v_opcoesOk) | o menu inicia FE04=1, FE06=0, FE08=1, FE0C=100000 quando FE04=0 | Ghidra + mdtest |
| `$FFFE08` (v_dificuldade) | dificuldade 0-3 = conjunto | Ghidra |
| `$FFFE0A` (v_demo) | 1 demonstração; **2 = gravador de demonstração que sobrou** (grava entradas no ponteiro `$F074`, que aponta para a ROM) | Ghidra |
| `$FFFE0C` (v_proxVida) | HI SCORE (o nome ficou errado; ver "Extras") | Ghidra + mdtest |
| `$FFFE10` (v_pontos) | pontos (zerados ao começar) | Ghidra |
| `$FFF094` (v_codigo) | progresso do código da pausa (11 = aceito) | mdtest |
| `$FFD6C2` (v_passoAPasso) | passo a passo da pausa | Ghidra |

- Morte: com vidas > 0, START na contagem → vidas −1, vida e Ex-Up `$3E`, invulnerável `$40`, **continua no mesmo
  lugar**. **Não há checkpoints.** Sem START, a contagem acaba em game over; com 0 vidas, game over direto. Game over →
  logos → título em 571 quadros (mdtest).
- Menu: cima/baixo escolhem, START/A/B/C confirmam; opções pela tabela `$1DEA`, código em `$1E90-$2000`.
- **Código da pausa** (tabela `$5DBC`): cima baixo cima baixo cima baixo C B A direita esquerda. Na pausa, B pula a fase
  e A liga o passo a passo (mdtest).

## RAM livre (provada)

- Blocos nunca escritos em 52 execuções do MAME (`--escrita`, jogo inteiro: todas as fases dos conjuntos 0, 1 e 3,
  acoplamento, plataforma, morte, game over, final, demonstração, opções, 6 esquemas): `FF4AA0-FF5FFF`,
  `FFF0A0-FFF5FF`, `FFF650-FFFD2F`, `FFFE20-FFFFFF` e pedaços menores (`FFC0A0`, `FFC1D0`, `FFC320`, `FFC430`, `FFC600`,
  `FFC700`, `FFE290`, `FFE360-FFE51F`, `FFEAE0-FFEC7F`, `FFECA0-FFEDFF`, `FFEE10-FFEFFF`).
- `mdghidra faixa`: nenhuma instrução lê ou escreve `FFF0A0-FFF5FF`, `FFF700-FFFBFF` e `FFFE14-FFFEFF` (só "DATA" falso,
  tabelas lidas como ponteiro). `FF4AA0-FF5FFF` é vizinha de buffers do mapa (`$FF4A0C` escrito em `$E7F2`): evitar.
- Pilha: começa em `$FFFE00`; o menor endereço escrito em `$FFF000-$FFFDFF` foi `$FFFD30` (V-int sobre o laço).
- **Sentinela** (`testes/teste_ram_livre.py`, PASSOU): `$FFF100-$FFF5FF`, `$FFF700-$FFFBFF` e `$FFFE20-$FFFEFF` gravadas
  no título ficam intactas depois do menu, das 14 fases jogadas (com acoplamento), de morte, continue, dois game overs,
  código da pausa, final, créditos e 9000 quadros de título/demonstração.
- **Para o mod:** `$FFF700-$FFFBFF` (1280 bytes) principal; `$FFF100-$FFF5FF` (1280) reserva. `$FFFE20-$FFFEFF` sobrevive
  ao boot quente (para dado que deve durar entre jogos).
- **Em uso (v0.3):** `$FFF700-$FFF8EF` (seções 1-3 até `$F89F`, interpolação `$F8A0-$F8EF`), `$FFF100-$FFF47F` (H-scroll
  do quadro do meio) e `$FF5000-$FF5E3F` (SAT e registros do meio, H-scroll de N-1).
- **`$FF4000-$FF5FFF` é buffer de cena, não RAM livre:** o "nunca escrita" do MAME acima estava errado para ela. Na
  troca título → menu, código copiado para a RAM (`$FF78B0`-`$FF7A0C`, a1 = `$FF4C00`...) escreve nela (achado com a
  sentinela do `teste_ram_livre` no original e `mdtrace --watch`). Nas fases ninguém a toca: sentinela intacta nas 14
  fases (entrando pela RAM) e nas 12 passagens de fase de verdade (com as aberturas). Por isso a v0.3 só grava nos
  buffers dela no modo de fase (`$FFBE04` = `$18`), e o `teste_ram_livre` agora grava a sentinela em volta deles ao
  entrar em cada fase.

## Widescreen e velocidade

- Contador do laço principal: `$FFC14E`, 30/s.
- Espera do VBlank: `$A1F6` (contador `$C258` da V-int); fora do jogo `$B532`/`$60506` (bit VB do status). Todas
  dormem desde a seção 1.
- Câmera X/Y e limites: `$FFC094`/`$FFC090`; `$FFC84A-$C850`; máximo X calculado em `$36FC` (largura×16 − 320).
- Streamer: colunas `$B928` (22 blocos à frente), linhas `$B7DC` (24 blocos); plano de 64 células (512 px).
- Lista de sprites: `$FFC8AC`, DMA em `$A226` para `$D800`; recorte em `$BB0C`/`$BB6A` (`$1C0`).
- Constantes de largura: ver "Tela".
- **Original a 100/400/500%** (`teste_velocidade.py`, 13 fases × 1200 quadros, entrada ao acaso, wide e normal):
  100% → 30,0 voltas/s em 11 fases; fase 19 média 28,6-28,8 (mín 21, 1-2 s abaixo de 25) e fase 23 média 27,8-28,2
  (mín 20, 3 s abaixo de 25); pior volta 4 quadros. 400% e 500% → 30,0 em todas, pior volta 2 quadros (a meta). Sem
  crash em nenhuma.

## Widescreen (seção 1, `patch/wide.asm` e `patch/comum.asm`)

| Endereço | O que é | Como achei / o que o mod faz |
|---|---|---|
| `$38A` | boot: RAM limpa, tela desligada, antes de iniciar a VDP | Ghidra; gancho da detecção (`SondaWide`) |
| `$5D2` (IniciaVdp) | escreve os 19 registradores da tabela `$648` (H40 `$8C81`); chamada no boot, `$41C` e entrada no jogo `$3184` | Ghidra; o mod escreve com o feixe nas linhas 32-191 (defeito de 1024 px, abaixo) |
| `$B850-$B8BA` | busca da linha nova do streamer (24 blocos de `C826-1`, buffer `$FFC25E`) | Ghidra; refeita com 29 blocos de `C826-4` no buffer `$FFF740` |
| `$B8DA`/`$B8E0` | escritor da linha: buffer e contagem (`#$17`) | Ghidra; buffer e contagem do mod |
| `$B96A`/`$B990` | colunas novas do plano A: `C826 + 22` / `C826 - 1` | Ghidra; `+24` / `-4` no Wide |
| `$B6E2`/`$B708` | o mesmo no plano B (`moveq #-1` + `bra`) | Ghidra |
| `$B9F2` | coluna buscada (buffer `$FFC3AE`, 16 blocos), antes de calcular a posição | Ghidra; bloco preto nas fases estreitas |
| `$FF0A04` | mapa de blocos do plano A (índice `(linha<<C82E) + coluna`, máscaras `C832`/`C834`); blocos de 8 bytes em `$FF0000` | Ghidra + mdtest (o teste reconstrói a tela por ele) |
| `$C836`/`$C83A`/`$C83E`/`$C842`/`$C844` | o mesmo do plano B (ponteiros, deslocamento e máscaras); câmera do B `$C80A`/`$C80C` | Ghidra |
| `$FFE314`/`$FFDB0E` | streamer do plano A / do B ligado (a 24 e a 27 desenham o A por outra rotina) | Ghidra + mdtest |
| `$36FC` | máximo X da câmera = largura − 320 (mínimo = campo 6 × 16); `$3B82` aplica, o máximo vence o mínimo | Ghidra; gancho dos limites (CamLimites) |
| `$C59C` | fim da volta (`FimVolta`, máscara em 7) | Ghidra; gancho da cor do bloco preto |
| `$FFE552` | cópia da paleta na RAM (64 cores; a linha 2 sempre tem um preto, nas fases estreitas) | mdtest (CRAM comparada com a RAM) |
| `$7FD4/$7FDA`, `$BB10/$BB16`, `$BB6E/$BB74`, `$169D6/$169DC`, `$169FA/$16A0E` | recorte das peças de sprite em X de hardware `$60`/`$1C0`; objeto fora do recorte não anda | Ghidra (busca dos imediatos) |
| `$9642`... `$9914` (9 rotinas) | grades de colisão da tela `$FF6A04`/`$FFE660`: `[câmera, +320]` | Ghidra |
| `$12092/$120A6` e mais 6; `$1B890`, `$238C8` | janelas de acerto `[câmera − 32, +352]` e `[câmera, +320]` | Ghidra |
| `$50B4`/`$50C0` | robô preso na tela: câmera − robô entre `-8` e `-$136` | Ghidra |
| `$732A`/`$7354` | IA do Ex-Up de moto: x na tela entre 8 e `$120`; `$FFD6CA` = x do Ex-Up | Ghidra + mdtest |
| `$B218`, `$B232`, `$B240`, `$B2EC` | X de hardware do HUD da esquerda (`$90`, `$B0`) | Ghidra |
| VRAM `$DFE0` (tile `$6FF`) | zerado em todas as fases (varredura dos tiles nunca usados nas 13 fases; também `$5D8`, `$5FD-$5FE`, `$6BC-$6BF`, `$6E0-$6FF`, `$7B7-$7BF`) | mdtest; tile do bloco preto |

RAM do mod: `$FFF700-$FFF72F` (variáveis; lista no topo do `wide.asm`), `$FFF740-$FFF827` (buffer da linha).

- **Defeito do Genesis Plus GX Wide (medido aqui, vale para qualquer jogo):** se a troca H32 → H40 acontece no VBlank
  (linhas `$E0`-`$FF` e `$01`), o núcleo passa a informar 1024 px de largura (o buffer tem 720 de passo) até a próxima
  troca de modo: no RetroArch a vista de 400 aparece espremida à esquerda e o resto é lixo de quadros velhos. Linhas
  `$10`-`$DF`: 400 certo. O original troca do menu para o jogo no VBlank: o jogo inteiro saía com 1024.
  `md.image()` do mdtest falha nesse caso; `testes/wide.py` (`imagem`) decodifica com o passo e corta 400.
- Título e menu são H32. No original o Wide informava 256 e desenhava a partir do x = 40 (direita cortada: o "X" do
  logotipo, o PLUS e o crédito); com a troca para H32 no meio da imagem (seção 4, `comum.asm`) sai 336, centrado.
- Constantes que não são de largura (conferidas): `$B03E`, `$B1AE`, `$B3AC`, `$14930`, `$FB0A`, `$A0A4`..., `$C652`,
  `$1E2F2` (posições fixas centradas); `$1E3D0`, `$1FE66`, `$2000E` (efeitos sorteados dentro da tela); `$155D6`
  (some a câmera − 256). `$1F898`/`$20D04` (rolagem do plano B dos chefes) ficaram como estão: a 20 confere na imagem.

## Co-op (seção 2, `patch/coop.asm`)

Achados novos do jogo (Ghidra + mdtest, sessão da seção 2):

| Endereço | O que é | Como achei |
|---|---|---|
| `$3B24`/`$3B28` | `bsr ExUpMoto` / `bsr ExUpVoo` no laço da fase (`$3B1A`) | Ghidra (`dis $3B1A`) |
| `$FFD72A` (v_controle) | a IA da moto lê o byte baixo: bit 0 = "Ex-Up à direita" (Z), bit 2 = à esquerda (X); bits 3/2 do alto = direcional do robô, que ela segue | Ghidra (`$6D3E`) |
| `$FFCC9A`/`$FFCC9C` | "robô virou com A/C": dispara o tiro solto do Ex-Up em `$71AE` (escritos pelo Robo em `$49CA-$4A02`) | Ghidra + mdtest |
| `$FFD6DA` | lado do Ex-Up (1 direita), só mudado no ramo acoplado `$7012-$708C`; o sprite usa | Ghidra |
| `$FFD70C` | no chão = 2, desce 1 por volta; o pulo da IA na parede põe vy = −6 | Ghidra + mdtest |
| `$FFD6E2` | quadro do destroço do Ex-Up (= `$D728` + `$14`, `$7A50`); não desenha com `$F01E` ≠ 0 | Ghidra |
| `$7BB6`/`$7BDE` | plataforma: seguir o robô em X (exceto mapa `$B`, fase 20) / tiro automático nos alvos | Ghidra |
| `$82F6` | cria projétil: copia `$C85C-$C89B` num dos 32 slots de `$FFCCA4` (`$40` bytes); não gasta energia | Ghidra |
| `$DC52` | tabela de direção: 256 longs (x, y) de módulo 64; ângulo 0 cima, `$40` direita | Ghidra |
| `$B4E2` | teste de acerto no robô (caixa `$D4A6/$D4AA` 32×32 contra d0-d3), 44 chamadores | Ghidra (`xrefs`) |
| `$A3B6`/`$A48E` | DanoRobo / DanoAcoplado (d0 = dano); a morte zera `$D722` e `$F016` (`$A418`) | Ghidra |
| `$B19C` | InicioVolta: `addq $D728` (contagem da morte); em > `$F` põe `$F01E` = `$140` | Ghidra + mdtest |
| `$B0EE` | continuar: `$F034`=`$40`, vida e vida do Ex-Up `$3E`, `$FE02` − 1 | Ghidra |
| `$5648` | desenho do destroço do robô (`$563E-$56C8`, 4 peças) | Ghidra |
| `$6D92` | moto: teste de "robô em cima" (monta) | Ghidra |
| `$5C4` | passo a passo da pausa: já lia a porta 2 e misturava em `$C11C` (o mod tira o START dela) | Ghidra |
| `$D980` | sorteio: LFSR determinístico (`$C118`); o contador HV só é lido nas esperas → ciclos a mais não mudam o jogo | Ghidra |

Ganchos (todos em instrução inteira, conferidos no relatório do `mdpatch`): `$FB2` V-int (lê a porta 2), `$3B24`
(antes/entre/depois de ExUpMoto e ExUpVoo), `$55B8` (câmera do robô → ponto médio), `$B4E2` (acerto na moto do P2),
`$A3B6`/`$A48E` (dano no P2), `$A418` (robô morto com P2 vivo: guarda a vida do Ex-Up), `$B19C` (destroço segurado /
volta ao ponto), `$5648` (destroço pisca), `$6D92` (moto caída não monta), `$7BB6`/`$7BDE` (plataforma do P2), `$5C4`.

RAM do mod (`$FFF840-$FFF86C`): `F840` porta 2 presa (S A C B R L D U), `F841` apertos novos (V-int), `F843` P2 no
controle, `F844` ócio (quadros, 1800 = sai), `F846` barra de pairar (45), `F848` ângulo da mira, `F84A` espera do tiro,
`F84C` moto caída, `F84D` robô caído segurado, `F84E` reviver (45 voltas), `F850` invulnerável da moto, `F852` acerto
foi na moto, `F853` plataforma do P2 nesta volta, `F854` contagem do teleporte, `F858` apertos da volta, `F85A` fase (zera
ao trocar), `F85C-F861` entradas da IA guardadas, `F862` câmera no meio; contadores para os testes: `F863` pulos,
`F864` teleportes, `F866` revividas (alto robô, baixo moto), `F868` voltas ao ponto, `F86A` tiros do atirador e da
plataforma; `F86C` gatilho de dano (só build `TESTE`). Tiles do HUD: VRAM `$DC00` (tiles `$6E0-$6F4`).

## Extras (seção 3, `patch/extras.asm`)

| Endereço | O que é | Como achei |
|---|---|---|
| `$B0EE-$B188` | continue do jogo: invuln `$40`, `$C256`=0, **`subq` vidas (`$B0FC`)**, morto=0, continua=0, vida/Ex `$3E`, `$CC7A-$CC86`=-1, `$C130-$C13C`=0 | Ghidra |
| `$B19C` | `addq.w #1,v_morto` (morto ≠ 0, sem contagem); passa de `$F` → `v_continua = $140` (`$B1AE`) | Ghidra |
| `$3B6E` | saída do game over: v_modo=0, `$C89C`=0, `rts` do TelaJogo | Ghidra |
| `$FFFE02` | vidas: só aparecem na tela do continue (`$B0BE`); bônus do final `$20CCA` (vidas x 10^7); vida extra a cada 200 mil (`$FFBE`, máx. 9) | Ghidra |
| `$FFFE0C` | na verdade o HI SCORE (mostrado no título), não "próxima vida" | mdtest |
| `$FFEA6C` | pontos (acumulador do SomaPontos); `$FFFE10` é a cópia mostrada | Ghidra + mdtest |
| `$FFDB06` | cópia de v_arma (`$6758`) | Ghidra |
| `$3184` TelaJogo | `$31D2` arma=0, `$31DA` conjunto=dificuldade, `$3220` vidas=3, `$3238-$3268` armas [1,1,0..], `$3270` pontos=0, **`$3290` v_fase = 1ª do conjunto** (8 bytes), `$3298` laço de cada fase (alvo do `bne` em `$3B68`), **`$329E` move.w v_fase,d0**; mapa `$100` → v_modo `$1E` | Ghidra |
| `$C5C6`/`$C60C` | fim de fase: `tst v_alvos`; `$FFF00C` até `$E0`; **`$C60C` addq.w #1,v_fase** (6 bytes, só no fim de verdade) | Ghidra + mdtest |
| `$5CA4`-`$5CF6` | pausa: `tst d7` (código aceito), A → passo a passo, B → `$5CC8` pula a fase (`$5CF2` addq v_fase) | Ghidra |
| `$22B8` | primeiro registro de cada conjunto [0, 15, 29, 43]; registro 13/28 = final, 14 = fase escondida | Ghidra |
| `$17B6` | menu do título: `lea $1C80` (linha em branco) + START linha 16 / OPTIONS 18, cursor `$20A2` (d0 col, d1 linha, d2 char), confirmar `$C256 & $F000`; jogo novo `$186A`, opções `$1890` | Ghidra + mdtest |
| `$2132` | texto no plano A do título: a3 texto, d2 coluna, d3 linha; tile = ASCII - `$20`, atributo `$E000` | Ghidra |
| `$16CC` | `jsr $2132` do "GAU ENTERTAINMENT" (linha 24); linha 27 livre | Ghidra + VRAM |
| `$1602-$1668`, `$163C` | zoom do logotipo (15 peças da tabela `$1506`, d7 `$200`→`$40`); `$163C jsr $21BC` manda a lista de sprites | Ghidra |
| `$BB0C` | põe uma peça de sprite: d0 x, d1 y, a0 atributo, a1 tamanho | Ghidra |
| VRAM `$7780-$803F` | zerada no título (tiles `$3BC-$401` livres); o PLUS usa `$3C0-$3D7` | mdtest (VRAM) |
| `$4862-$48CA` | v_controle do P1 pelos esquemas `$4738` (ABC) e `$4768` (XYZ → bit 2 Ex esq., 1 especial, 0 Ex dir.); `$48CA move.w d7,v_controle`; a demonstração regrava logo depois (`$48D0`) | Ghidra |
| `$7376`/`$7380` | ExUpMoto lê os bits 2/0 de `$FFD72B` (únicos leitores); bit 1 lido em `$67B0` (troca acoplado) | Ghidra (`xrefs`) |
| `$663E` ArmasRobo, `$678E` | troca: `tst v_trocaArma`/`beq $68A0`; `$67E0` caminho comum (d7 anterior, d6 próxima); animação `$FFDAF8`, arma nova em `$674E` | Ghidra |
| `$4A30`/`$4A60` | `addq.w #1,v_virando` (vira em 8 voltas; tiro bloqueado enquanto vira, `$4B34`) | Ghidra + mdtest |
| `$4F9A`/`$4FBC` | jato: cima e combustível `$FFCC8C` > 0; vy `$FFC134` -= `$C000` (mín. -8 px); gasto = Δvy>>14; recarga +1 a cada 2 voltas até `$C0` (`$500A`) | Ghidra + mdtest |
| `$61612` | 8 ponteiros de página dos créditos (lidos por `$6154A`, depois do final normal, no modo `$0C`): flag 0 fonte pequena (`$6749E`, ASCII - `$20`), 1 fonte grande (`$674D2`, `;` = espaço); `$61744` produtor; a página `$61766` "THE END" não apareceu no final normal | Ghidra + mdtest (VRAM) |
| `$63C9E`, `$63DF8` | "DEBUG MODE" de cena: `$FFF602 == $100D` numa cena 3D (`$63B3A` → `$FF8C00`=1) | Ghidra |
| `$A05A` | conta um alvo (v_alvos recontado a cada volta, d0/d1 = posição do alvo); fase 14: alvos em (2784, 320) e (3520, 320) | Ghidra + mdtrace `--bp` |

- O final fácil (registro 13) só mostra "CONGRATULATIONS / LET'S CHALLENGE NORMAL RANK"; os créditos rolam depois do
  normal (registro 28), já no modo do título.
- Fase 14: o robô passa a pé e acoplado até x ≈ 3618 (pilar); o radar aponta para trás; os testes ao acaso não a
  terminaram (o v_alvos chega a 0 por instantes, porque os alvos fora de alcance não são contados).
- RAM do mod (seção 3): `$FFF880-$FFF89C` (nomes em `extras.asm` e `testes/rx.py`). SRAM: progresso em `$200010`
  ("RX", fase, conjunto, arma, `$DB06`, 7 armas, pontos, soma), zerado em `$200040` ("RZ", n, n xor `$5A5A`).
- Gancho do mod: `$B19C` (só com `SEM_COOP`; senão o ContaMorte da seção 2 chama `MorteSolo`), `$C60C`, `$17B6`,
  `$3290`, `$329E`, `$5CA4`, `$48CA`, `$678E`, `$4A30`/`$4A60` (remendo para `addq #4`), `$4FBC`, `$163C`, `$16CC`,
  `$6162A` (ponteiro da página do produtor), header `$1B0` (SRAM); só no build de teste, `$C5C6`.

## Fechamento (seção 4)

| Endereço | O que é | Como achei |
|---|---|---|
| `$6068E` | `move.w #$8C00,$C00004`: a única troca para H32 do jogo (cenas: créditos do começo, título, menu, opções, final e créditos), logo depois da tabela H40 de `$6065E` escrita em `$6060E` | `mdtrace --watch C00004:2:w` do boot ao fim do final (registro 28), filtro `=8C` |
| `$65002` | `move.w #$8C81,$C00004`: volta a H40 no fim do final | idem |
| `$3430`/`$343C` | `$8C81`/`$8C89` (S/H) na entrada da fase: H40 → H40, sem efeito no Wide | idem |

- **Ganchos** (`comum.asm`, `CenaH32`/`FinalH40`/`TrocaModo`): a escrita do registro 12 espera o feixe entre as linhas
  32 e 191 (`EsperaLinhaMeio`, a mesma da `$5D2`). No Wide a tela H32 sai com 336 px (antes 256 cortada); no normal
  nada muda além de alguns microssegundos.
- **Faixas das telas H32 no Wide:** pretas no menu, nas opções, no PRESS START e no final. Os créditos do começo mostram
  a paisagem do plano A nas faixas (plano de 64 células, a paisagem continua sem emenda; conferido por imagem) e o
  logotipo, ao entrar com zoom, passa letras pelas faixas por ~20 quadros. Aceitos (não é lixo).
- **Sprites por linha** (SAT lida a cada 6 quadros, 2400 quadros por fase, jogo ao acaso, limite 20/320 px no normal e
  25/320 px no Wide): o original já perde sprites nas fases cheias (23: ~6400 sprite-linhas perdidas em 400 amostras).
  O mod perde mais com o P2 (15: 6960 contra 1996 do original; 21: 5888 contra 1358; 23: 13719 contra 6488) porque a
  vista larga desenha mais objetos e o jogo ao acaso de dois vai a lugares mais cheios; a contagem varia muito entre
  sementes. O HUD do P2 (9 sprites nas linhas 16-59) entra cedo na lista (posições 10-23): nunca some, e as perdas
  na faixa dele não sobem com o P2 (513-598 contra 625-2080 sem ele). Tiros do P2 vivos: 0,8 em média. Decisão: sem
  mudança de código; o `.opt` da entrega liga `no_sprite_limit` (como Castle e QuackShot).
- **Fase extra (registro 14):** 6 jogos ao acaso de 40000 quadros, invencível: o robô chega ao pilar de x = 3620 e não
  passa, derruba 1 dos 3 alvos e os outros 2 ficam (contador 2 até o fim). Teleporte pela RAM não pega (o robô volta
  ao ponto anterior no quadro seguinte). Sem fim alcançável provado: a saída é pausa + B.

## Quadro intermediário (v0.3, `patch/interpola.asm`)

| Endereço | O que é | Como achei |
|---|---|---|
| `$A190` (FimQuadro) | monta a SAT N na RAM (`$FFC8AC`), lista 1 (`$BB0C`/`$7FB4`) e depois a 2 (`$D72E`/`$D9AE`, de `$BB6A`), ordena em `$99CA` (só os links) | Ghidra + trace |
| `$A1F2-$A1FC` | a espera de 2 V-ints (`$C258`), com `move #$2500,sr` antes: gancho `IntEspera` (pega o `move` para ver a V-int pendente) | trace do MAME (máscaras) |
| `$A204`, `$B532` | máscara 7, zera o contador; espera mais uma V-int (T2) e faz a DMA da SAT (`$9A92`: a0 fonte, d0 palavras, d1 = 2, a1 destino) | trace |
| `$D496` | `movea.l $E540,a0 / jmp (a0)`: a rotina de fundo da fase (tabela `$C526`, campo 20 da fase) escreve H-scroll e VSRAM; `$D638` espera a linha `$E8` e escreve a paleta de `$FFE5D2` | Ghidra |
| `$D4EE`, `$D49C` | tela inteira: H-scroll A = -`$C094`, B = -`$C80A` em `$D400`; VSRAM A = `$C090` (`$D49C`: +`$100` se `$EA82` = 0), B = `$C80C` | idem |
| `$D532`, `$D56C`, `$D5B2` | por linha: DMA de `$1C0` palavras de `$FFDB10` (os dois últimos deslocam a tabela por `$C80C`*4) | idem |
| `$D5F6` | por célula: 28 longs de `$FFDB10` em `$D400+i*$20` (`$D930` põe o endereço); chama `$B8C4` | idem |
| Fases (conj. 1) | 15 → `$D5F6`; 16/22 → `$D49C`; 14/17/21/23/26 → `$D4EE`; 18/20/24/27 → `$D532`; 19 → `$D5B2`; 25 → `$D56C` | RAM `$E540` por fase |
| `$BB0C`, `$BB6A`, `$7FB4` | as únicas que escrevem peças na lista (fora o título `$21xx`): d0 x, d1 y, a0 atributo, a1 tamanho, d2 chave de ordem; `$7FB4` = objeto de várias peças (âncora d0/d1 → d7/d6, tabela a1). a5 = o objeto ("self"): vira a identidade do dono | Ghidra + `--watch` na lista |
| Ganchos | `$BB56`, `$BBB8`, `$800A` (registro de cada peça: chave = quem chamou + a5, âncora); `$A190` (`IntFimQ`, guarda quantas da lista 1) | `mdpatch` (instruções inteiras) |
| `$B7DC` / `$B8C4` | streamer de linhas do plano A: na lógica, soma o passo da câmera Y em `$C814`; passou 16 → `$C828` ±1 e põe a linha `$C828`+14 (descida) ou `$C828`-1 (subida) na fila `$C25E` (`$C81A` = 1). `$B8C4` leva a fila à VRAM só na apresentação de N (T2). Câmera Y = 16*`$C828` + `$C814`, sempre | `mdis` + sonda por quadro |
| `$FAE` | V-int: +1 em `$C258`; se `$C254` ≠ 0, atende um pedido (tabela `$FDC`). A 100% isso às vezes devolve a CPU 10-70 linhas depois do VBlank | sonda da linha ao acordar |

- **Tempo da volta:** a tela mostra a volta N em T2, um quadro depois de a lógica acabar. A 100% a lógica quase sempre
  passa de T1 (fase 15: 80 de 80 voltas; só a 26 acaba antes em ~40%); a 200% 30-100% conforme a fase; a 400% e 500%
  100% (a do meio sai em todas as voltas). Com a lógica rodando de máscara 7 (`$AE8A`), "passou de T1" = bit 7 do
  status da VDP (V-int pendente) ou `$C258` ≥ 2.
- **Custo** (linhas de tela gastas no preparo, `INT_LIN*` no build de teste, Wide, jogo ao acaso): 500% média 14-37;
  400% média 17-49, máx. 67; 200% média 31-98; 100% média 40-146 (nas raras voltas a tempo). A escrita no VBlank: H-scroll, VSRAM, SAT por DMA e a linha do
  streamer (`$B8C4`, ~33 linhas a 100%: por isso vai antes de T1 quando não aparece em N-1, e zera `$C81A` para a apresentação de N
  não refazer).
- **Gravação só quando serve:** os ganchos das peças só gravam na volta seguinte a uma que acabou antes de T1
  (`INT_GRAVA`); gravando sempre, a 100% o jogo perdia 2-4% de voltas.
- **RAM:** variáveis `$FFF8A0-$FFF8EF`, buffers `$FF5000-$FF5E3F` (só no modo de fase) e `$FFF100-$FFF47F` (ver
  "RAM livre").

## Espaço livre na ROM

- Não medido ainda; o código novo vai depois do fim da ROM (expande; liberado). Seções 1 a 3 ocupam `$100000-$101DFF`
  (aprox.; o relatório do `mdpatch` dá o fim exato).

## Ghidra

- Cobertura `cob.txt`: 23847 PCs (57 execuções); 746 funções (408 antes).
- 94 nomes (rotinas e RAM) → `patch/simbolos.inc`.

## Diário

- 2026-12-18: primeiros achados.
- 2026-12-19: seção 0: mapa acima, bateria (`rx.py`, `teste_base`, `teste_ram_livre`, `teste_velocidade`).
- 2026-12-19: seção 1: widescreen e esperas dormindo (`wide.asm`, `comum.asm`, `otimo.asm`; `teste_wide`,
  `teste_otimo`, `wide.py`).
- 2026-12-19: seção 2: co-op, P2 no Ex-Up (`coop.asm`, `coop_tiles.inc`; `teste_coop`, P2 no `teste_velocidade`).
- 2026-12-19: seção 3: extras (`extras.asm`, `titulo_dados.inc`, `gerar_titulo.py`; `teste_extras`, morte sem vidas
  no `teste_base`, `teste_ram_livre` e `teste_coop`).
- 2026-12-19: seção 4: troca H32/H40 no meio da imagem (`comum.asm`), `teste_telas`, sprites por linha, fase extra,
  bateria final, BPS v0.2, entrega.
- 2026-12-19: v0.3: quadro intermediário (`interpola.asm`, `teste_interpola`; `confere_planos(tol=)` no `wide.py`,
  sentinela nova no `teste_ram_livre`).
