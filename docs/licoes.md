# Lições aprendidas

As que saíram do Ranger X Plus. As dos mods anteriores estão no [X-Men 2 Plus](https://github.com/lordraphaelfox/x-men-2-plus/blob/main/docs/licoes.md).

## Núcleo Wide com 1024 px de largura: troca H32 → H40 no VBlank (Ranger X, 19/12/2026)

- **Sintoma:** no RetroArch, a vista de 400 px espremida à esquerda e "cena repetida e blocos de lixo" no resto da
  tela, o jogo inteiro. No mdtest, `md.image()` falha ("cannot decode image data") e `md._video` informa largura 1024
  com passo de 1440 bytes (720 px): os primeiros 400 px são a imagem certa, o resto é resto de quadros velhos.
- **Causa (medida trocando o modo linha a linha):** o Genesis Plus GX Wide calcula a largura errada quando o registro 12
  passa de H32 para H40 durante o VBlank (linhas `$E0`-`$FF` e `$01`); com a troca entre as linhas `$10` e `$DF` sai
  400. Vale até a próxima troca de modo. Jogo que vai de um menu H32 para a fase H40 escrevendo a tabela da VDP logo
  depois de esperar o VBlank cai nisso sempre.
- **Correção:** escrever os registradores com o feixe no meio da imagem (ler o contador V em `$C00008` até 32-191,
  máscara em 7). Inofensivo no núcleo normal.
- **Teste:** conferir a largura informada pelo núcleo (`md._video[1]`) em todo o jogo, não só a imagem: o defeito não
  aparece em captura cortada a 400. Antes de culpar o jogo por lixo nas margens, olhe a largura.
- **O mesmo vale para H40 → H32 (seção 4):** trocando no VBlank, o Wide informa 256 px mas desenha a tela H32 a partir
  do x = 40: os 40 px da direita somem (no Ranger X, o "X" do logotipo, o PLUS e o fim do crédito do mod). Trocando no
  meio da imagem informa **336** (os 256 no meio e 40 de cada lado, com o que o plano tiver ali: preto ou o cenário).
  Ache todas as escritas do registro 12 com `mdtrace --watch C00004:2:w` do boot ao fim do jogo (filtrar `=8C`) e passe
  cada troca de modo pela espera do feixe; no Ranger X são só `$5D2` (H40), `$6068E` (H32 das cenas) e `$65002` (H40
  no fim do final). Assim não precisa refazer telas H32 em H40.
- **Teste de todas as telas** (`ranger-x/testes/teste_telas.py`): largura ∈ {400, 336} no Wide e {320, 256} no normal
  a cada 10 quadros, faixas de uma cor só fora da ação, e o meio (x 40-295) do menu H32 do Wide igual ao menu do
  normal. "Fora da ação" = laço da fase parado; trocar de fase escrevendo a RAM no meio da ação congela o último quadro
  da fase anterior na carga (falso positivo): passe pelas fases com o fim de fase de verdade.

## Fase mais estreita que a vista larga: bloco preto com cor procurada a cada quadro (Ranger X, 19/12/2026)

- Arena de 320 px num jogo com streamer: o que a vista larga mostra fora do mapa é o mapa repetido. O streamer pode
  escrever um bloco opaco de prioridade alta (tile do mod) nas colunas fora da vista do original: faixas pretas que
  cobrem o plano B e os sprites de prioridade baixa, sem mexer na lógica da fase.
- Nenhuma cor da paleta fica preta o tempo todo (paletas animam). Em vez de fixar um índice, procure a cada volta uma
  cor preta na cópia da paleta na RAM (mesma linha da paleta do tile) e redesenhe o tile (32 bytes) só quando ela muda.
  Nos clarões que pintam a paleta toda a faixa clareia junto com a tela, o que não parece lixo.
- Conferir a tela larga célula a célula contra o mapa da RAM (`projetos/ranger-x/testes/wide.py`, `confere_planos`)
  pega o que a imagem não pega: o original só mostra lixo depois de rolagem vertical e na carga da fase, porque rolando
  na horizontal o plano de 512 px ainda guarda as colunas certas.

## Gancho que cobre o destino de um laço do original (Ranger X, 19/12/2026)

- Um `hookjmp` de 8 bytes em `$60506` cobriu a instrução `$60508`, destino do `bne` do próprio laço de espera; o
  caminho "como o original" da rotina nova pulava para `$60508`, no meio do `jmp`, e o final do jogo travou. O relatório
  do `mdpatch` não avisa (o gancho termina numa instrução inteira). Antes de voltar ao original depois de um gancho,
  confira se algum desvio do trecho coberto aponta para dentro dele; se apontar, refaça o laço inteiro na rotina nova.

## Co-op com o P2 num veículo de IA: trocar as entradas que a IA lê (Ranger X, 19/12/2026)

- **Em vez de escrever física nova, faça a IA obedecer ao P2.** A IA do Ex-Up já tinha os comandos "vá à esquerda/
  direita" (X/Z do P1) e o tiro disparado por uma flag. O mod guarda essas entradas, põe as do P2, chama a rotina
  original e devolve as do P1 depois: gravidade, colisão, paredes e desenho seguem iguais. O que não existia (pulo
  comandado, pairar, mira) entra mexendo só na velocidade antes da rotina.
- **"Sem P2 = original" se prova pela RAM volta a volta contra a mesma ROM montada sem a seção** (`-D SEM_COOP=1`),
  não contra a original (a seção 1 já muda tudo). Rodar a 400% para cada foto cair entre duas voltas; a 100% a volta
  atravessa quadros e as fotos pegam estados no meio. Ignorar só a RAM do mod, a pilha e os contadores da V-int e das
  telas de logo (esses mudam com ciclos de CPU, não com lógica).
- **Toque de 1 quadro some se o laço lê o controle preso a 30 Hz**: junte as bordas na V-int (OR num byte) e consuma
  no laço. Isso vale para entrar com START e para zerar o contador de ócio.
- **Morte e dano em teste: chamar a rotina do próprio jogo**, não escrever a vida. Um gatilho em RAM só no build de
  teste (`ifdef TESTE`, `[testes] defs = TESTE=1`) chama DanoRobo/DanoAcoplado no laço; o teste exercita o mesmo
  caminho de um tiro inimigo.
- **Teste de "preso" com dois jogadores**: encostar na borda esperando o parceiro é normal. Só conta como preso quando os
  dois estão em bordas opostas (um não alcança o outro) ou o veículo saiu da vista na vertical.

## Extras de um mod: sem vidas, save, menu, controle (Ranger X, 19/12/2026)

- **"Sem vidas" pelo caminho do continue do jogo, sem o desconto.** Em vez de inventar um retorno, o mod espera a
  explosão acabar e faz o que o START do continue faz (vida, invulnerável, velocidades zeradas), menos o `subq` das
  vidas. A contagem do continue nunca começa porque o contador da explosão para em `$F` em vez de passar dele.
- **Fim de fase de verdade em teste: fazer o jogo ver 0 alvos**, não escrever a fase seguinte. Um gancho só no build de
  teste no `tst` dos alvos (`ifdef TESTE`) leva ao caminho real do fim de fase, onde o save grava; escrever `v_fase`
  pula exatamente o código que se quer testar.
- **Desligar e ligar = outro processo com a SRAM gravada.** O `mdtest` aceita um MD por processo e `load_sram` só antes
  do primeiro quadro; depois disso `md.sram()` devolve só a parte usada (completar com `$FF` antes de recarregar).
- **Medir controle contra a ROM original a partir do mesmo estado, e longe de teto e chão.** O jato pareceu gastar
  mais e frear menos até se ver que o robô do mod, mais rápido, batia no teto da fase (velocidade zerada) no meio da
  medição. Medir em poucas voltas, num ponto aberto, e conferir a sequência volta a volta antes de confiar no número.
- **"Mesmo combustível" com aceleração maior:** calcular o gasto com a variação que o original teria (a partir da
  velocidade atual) mantém o gasto por volta em voo; a arrancada fica mais barata porque dura menos voltas.
- **Texto no menu do jogo: usar as rotinas de texto dele** (texto, cursor) e só trocar a lista; o laço de cima/baixo
  e o "confirmar" ficam no mod, mas a saída (jogo novo, opções) volta para o código original.
- **Fase escondida sem fim garantido: dar uma saída** (aqui, pausa + B, o caminho do código da pausa) antes de
  oferecê-la num menu, ainda mais num mod sem game over, onde não há outro jeito de sair.
- **Créditos do final podem rolar em outro modo** (aqui depois do final normal, no modo do título, e só no normal):
  procurar o texto na VRAM ao longo do final inteiro antes de concluir que uma página não aparece.

## Fechamento de um mod: telas, sprites por linha e conteúdo sem fim (Ranger X, 19/12/2026)

- **Varra as telas pela largura, não só pela imagem:** um roteiro por núcleo (ciclo do título sem tocar, menu e opções,
  as fases em sequência pelo fim de fase de verdade, o final até o título) amostrando `md._video[1]` a cada 10
  quadros pega defeito de modo de vídeo que captura nenhuma mostra (`ranger-x/testes/teste_telas.py`, ~15 s).
- **Sprites por linha: meça na SAT, separado por dono.** Ler a lista (registro 5, links) de um savestate a cada 6
  quadros e contar, por linha, quem passa de 20/25 sprites ou 320 px dá o que some e de quem é (tile). Compare com o
  original na mesma fase, mas saiba que o jogo ao acaso diverge (outra semente = outro lugar = outra contagem, até 5x):
  conclua pelo que é do mod (HUD, tiros do P2: posição na lista e linhas que ocupam), não pelo total. HUD do mod cedo
  na lista nunca some; o `.opt` com `no_sprite_limit` resolve no RetroArch.
- **Fase de desenvolvimento liberada como extra:** prove o fim antes de prometer. Teleporte pela RAM pode não pegar
  (o Ranger X devolve o robô ao ponto anterior no quadro seguinte); jogo ao acaso longo e invencível diz até onde se
  chega. Sem fim provado, deixe uma saída (pausa + botão) e diga isso na entrega.

## Jogo a 30 Hz: quadro intermediário interpolado dá 60 na tela sem acelerar o jogo (Ranger X, 19/12/2026)

**Regra geral (19/12/2026): toda otimização de mod busca 60 quadros/s na tela sem acelerar o
jogo.** Jogo cuja lógica roda a 30 Hz (espera 2 V-ints por volta) ganha um quadro intermediário interpolado; a
lógica, a leitura do controle e os tempos ficam como estão. Código para reaproveitar: `ranger-x/patch/interpola.asm`;
testes: `ranger-x/testes/teste_interpola.py`.

- **Ache primeiro quando a volta N aparece.** No Ranger X a lógica acaba, a espera conta T1 (a V-int "do meio", que no
  original só soma o contador) e só em T2 a SAT e a rolagem de N vão à VDP. Ou seja, o jogo já mostra N um quadro
  depois de terminá-la: se a lógica acaba antes de T1, a RAM tem N inteiro e a tela ainda mostra N-1, e o quadro de T1
  pode receber a média dos dois **sem atraso nenhum a mais**. Se o jogo mostrasse N logo que termina, o meio exigiria
  atrasar a imagem meio passo (um quadro a mais de atraso): meça com o trace do MAME (máscara, `IRQ 6`, onde a
  rolagem e a DMA da SAT são escritas) antes de escolher.
- **Rolagem:** refaça as rotinas que escrevem H-scroll e VSRAM (tela inteira, por linha, por célula) com o valor de
  N-1 guardado + metade da diferença; diferença grande = salto (troca de fase, teleporte), vale o novo. Arredonde
  H-scroll e VSRAM para a câmera do meio ser inteira e a mesma que os sprites usam.
- **Sprites sem saber de objeto:** enganche as rotinas que põem peça na lista (no Ranger X são três) e grave, para
  cada peça, uma chave do dono (endereço de quem chamou + o ponteiro do objeto, a5) e a posição. Na volta seguinte a
  k-ésima peça de uma chave em N liga com a k-ésima da mesma chave em N-1; a peça anda metade do deslocamento
  descontada a câmera: `meio = N-1 + (desl + câmera)/2 - câmera/2` (com a câmera do meio inteira, o HUD, que não
  muda, não treme). Peça nova, sem par ou com salto fica onde está em N. A pose (tiles) é a de N: animação a 30.
- **Streamer de plano: a linha nova pode não estar na VRAM.** O plano A tem 256 px de altura e o streamer escreve a
  linha nova de N só depois de mostrar N; o meio, meio passo à frente de N-1, mostrava a linha do outro lado do plano.
  Leve a linha de N à VRAM antes do meio (antes de T1 se ela não aparece na vista de N-1, que é o normal; depois de
  T1 se aparece) e prenda o meio vertical na janela de linhas válidas. Colunas não precisaram (plano 512, vista 400).
  Confira com o `confere_planos` nos quadros do meio (`tol` = meio passo).
- **Escreva só no VBlank.** A 100% a V-int de T1 às vezes atende um pedido do jogo e devolve a CPU 10-70 linhas depois
  do VBlank; DMA nessa hora é lenta e rasga a imagem. Teste o contador V ao acordar e desista do meio se passou do
  começo do VBlank; meça no build de teste se alguma escrita acabou fora dele.
- **Não cobre o custo de quem não ganha:** gravar as peças em toda volta custava ~30 linhas na lógica e deixava o jogo
  2-4% mais lento a 100%, onde quase nunca há meio. Grave só na volta seguinte a uma que acabou a tempo; compare a
  velocidade a 100% com o build sem, em jogadas longas (3600 quadros), porque o jogo ao acaso diverge.
- **A 100% da CPU quase não há meio**, porque a lógica do Ranger X passa de T1 em quase toda volta (só uma fase acaba
  antes em ~40%). A 200% sai na maioria das voltas e a 400-500% em todas. O que dá 60 a 100% é otimizar a própria
  lógica até ela caber antes de T1. Volta lenta fica como no original, sem meio e sem dano.
- **Buffers grandes: confira a RAM "livre" com sentinela antes de usar.** Os 3,5 KB do Ranger X foram para uma faixa
  que o `mdtrace --escrita` dava como nunca escrita, mas a sentinela no mdtest mostrou o título/menu escrevendo nela
  (código copiado para a RAM). Livre só nas fases: os ganchos só gravam nela no modo de fase.
- **Prove que o jogo não mudou:** a mesma entrada, a RAM do jogo volta a volta (md5, ignorando a RAM do mod, a pilha e
  o contador de V-ints) e o quadro em que cada volta acaba têm de ser iguais aos do build sem a interpolação
  (`-D SEM_INTERP=1`), com e sem P2, a 400%.
- **Testes que pegam defeito de verdade:** cada valor de rolagem do meio entre o anterior e o seguinte (224 linhas,
  VSRAM, H-scroll), mudança a cada quadro em movimento constante (60/s contra 30/s no build sem), a SAT do meio igual
  à de N com as peças a meio passo, peças pareadas por tile entre N-1 e N, nenhum meio na pausa e no título, planos
  contra o mapa nos quadros do meio, e o custo (linhas gastas, voltas com meio) a 100/200/400/500%.

**Segundo caso, Beyond Oasis (24/12/2026), `beyond-oasis/patch/interpola.asm`:** o que mudou da receita acima.
- **Lista de sprites só de N-1 na mão em T1:** quando os tiles das animações de N só vão à VRAM em T2, use no meio a
  lista de N-1 (pose e tiles já na VRAM) com as peças andando até N. Se o jogo monta a lista de N depois de T1, a de
  N-1 ainda está inteira na RAM: ande as peças nela mesma, sem buffer.
- **Marca por objeto em vez de por peça:** se um laço único desenha todos os objetos, marque ali a primeira peça e a
  posição do objeto (8 bytes cada). Custa muito menos que chave por peça, e nada se liga a posição sem relação: quem
  nasce, some, troca de tipo ou salta fica parado no mundo. Sombra é marca à parte (não segue a altura).
- **Procure a passada que já usa T1.** Tiles que não couberam no DMA faziam o jogo refazer a lista e mandá-la em T1; ~10%
  das passadas ficavam sem meio em salas cheias, e só o teste sala a sala mostrou.
- **Meio da rolagem nas voltas:** H-scroll dá a volta em 512 ou 1024 e a VSRAM na altura do plano (256): tire a
  diferença nesse tamanho antes de dividir. E se a V-int só regrava a rolagem quando pedem, peça-a de novo para T2,
  senão a tela fica com a do meio.
- **Comparar a lógica com o build sem:** o endereço das rotinas e o tempo dentro do quadro mudam; copie a RAM de um
  build para o outro, amostre com a passada assentada e ignore só o que se prova ser de desenho (lista, streamer),
  com o motivo escrito ao lado de cada faixa.
