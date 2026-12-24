# Ranger X Plus

[English](README.md) | **Português**

Um mod de Ranger-X para Mega Drive. Um segundo jogador dirige o Ex-Up, a moto do robô. A imagem é widescreen e anda a 60 quadros por segundo, não há vidas, e o jogo salva o seu progresso. Versão 0.3 beta.

![O robô e a moto do segundo jogador sob ataque na fase 1, na imagem de 400 pixels](imagens/tela-larga.png)

**[Baixe o mod (ranger-x-plus.bps)](../../raw/main/patches/ranger-x-plus.bps)**

O arquivo tem 7 KB e guarda só as mudanças. Para jogar, você precisa da sua própria ROM de Ranger-X.

> **O mod foi feito para o núcleo Genesis Plus GX Wide do RetroArch, com CPU Speed (overclock) em 500%.** A imagem larga só existe nesse núcleo, e os 60 quadros só saem completos com o overclock.

Este é o oitavo mod que eu publico. Os outros são [Urban Strike Plus](https://github.com/lordraphaelfox/urban-strike-plus), [Zero Tolerance Plus](https://github.com/lordraphaelfox/zero-tolerance-plus), [The Immortal Plus](https://github.com/lordraphaelfox/the-immortal-plus), [X-Men 2 Plus](https://github.com/lordraphaelfox/x-men-2-plus), [Landstalker Plus](https://github.com/lordraphaelfox/landstalker-plus), [Alien Soldier Plus](https://github.com/lordraphaelfox/alien-soldier-plus) e [Castle of Illusion Plus](https://github.com/lordraphaelfox/castle-of-illusion-plus).

- [O que o mod muda](#o-que-o-mod-muda)
- [Como aplicar o mod](#como-aplicar-o-mod)
- [Como jogar](#como-jogar)
- [O que ainda falta e o que pode dar errado](#o-que-ainda-falta-e-o-que-pode-dar-errado)
- [Como o mod foi feito](#como-o-mod-foi-feito)
- [As ferramentas](#as-ferramentas)
- [Como montar o mod a partir do código](#como-montar-o-mod-a-partir-do-código)
- [Créditos e licença](#créditos-e-licença)

## O que o mod muda

### O segundo jogador dirige o Ex-Up

No original, o Ex-Up segue o robô sozinho. Agora o START do controle 2 entrega a moto a um amigo, em qualquer ponto da fase. Outro START, ou 30 segundos sem tocar no controle, devolve o Ex-Up ao jogo.

- **A moto** anda, atira, pula e paira. Pairar gasta uma barra própria, que enche no chão.
- **A plataforma voadora** das fases aéreas se move para todos os lados e atira.
- **Com o robô acoplado**, o jogador 1 dirige e o jogador 2 vira atirador, com mira em 8 direções e tiro automático.
- **Quem cai vira destroço** no lugar. O parceiro fica perto por um segundo e meio e o levanta. Se os dois caírem, o jogo continua do mesmo ponto.
- **A câmera** segue o meio do caminho entre os dois. Se a moto ficar presa, ela é teleportada até o robô.

![O segundo jogador na plataforma enquanto o robô luta embaixo](imagens/coop.png)

### Sem vidas

- **Morrer custa um segundo.** O robô explode e volta no mesmo lugar, com a vida cheia. Não há contagem nem game over.
- **O jogo salva** no fim de cada fase: fase, dificuldade, armas e pontos. O menu ganha CONTINUE e NEW GAME.
- **Uma fase escondida.** A ROM tem uma que não dá para alcançar no original. Depois que você zera, ela aparece no menu como EXTRA STAGE.

### Controle

- **X e Z trocam de arma** a qualquer hora, no controle de 6 botões. No original era preciso estar acoplado.
- **O robô vira** em 67 milésimos de segundo. Eram 267.
- **O jato** acelera o dobro, com o mesmo tanque de combustível.

### Imagem e velocidade

- **Widescreen.** São 400 pixels no núcleo Genesis Plus GX Wide. Três fases têm mapas mais estreitos que isso e ficam com a vista original no meio. A mesma ROM roda em 4:3 no núcleo comum.
- **60 quadros por segundo, na velocidade original.** O jogo se atualiza 30 vezes por segundo. O mod desenha mais um quadro entre cada dois, com o cenário e os sprites no meio do caminho. Nada fica mais rápido, e o controle não ganha atraso.

![Uma fase mais adiante, em widescreen](imagens/base.png)

## Como aplicar o mod

Você vai juntar dois arquivos: a sua ROM e o `.bps` deste repositório. A ROM tem que ser esta:

| | |
|---|---|
| Nome | Ranger X (USA) |
| Tamanho | 1 MB (1.048.576 bytes) |
| CRC32 | `55915915` |
| MD5 | `4e8a318ba7f70b42816fbdafd2624bef` |
| SHA-1 | `2611c818ecb53edc7d561fce1a349acad6abff4a` |

O resultado tem 1.114.112 bytes, CRC32 `A8E111E0` e MD5 `fe8282be78257e5f6b25ef082041c65e`. A Ex-Ranza europeia e a versão japonesa não servem. Por favor, não peça a ROM nas Issues. Ela não está aqui e não vai estar.

### No navegador

1. Baixe o [ranger-x-plus.bps](../../raw/main/patches/ranger-x-plus.bps).
2. Se a sua ROM estiver num `.zip`, extraia antes.
3. Abra o [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/).
4. Em **ROM file**, escolha a sua ROM.
5. Em **Patch file**, escolha o `.bps`.
6. Clique em **Apply patch** e guarde o arquivo que ele baixar. Esse é o jogo com o mod.

Se der erro de checksum, a sua ROM não é a da tabela. Compare o CRC32.

### No Windows, com o Flips

1. Baixe o [Flips](https://github.com/Sir-Walrus/Flips) e abra.
2. Clique em **Apply Patch**, escolha o `.bps` e depois a ROM.
3. Salve com outro nome, para não perder a ROM original.

## Como jogar

1. No [RetroArch](https://www.retroarch.com/), vá em **Online Updater > Core Downloader** e baixe o Genesis Plus GX Wide.
2. Abra a ROM com esse núcleo.
3. Nas opções do núcleo, ponha **CPU Speed** em 500%.
4. Também nas opções do núcleo, ligue **Remove Per-Line Sprite Limit**. Na imagem larga cabem mais inimigos, e sem isso alguns sprites piscam nas fases cheias.
5. Ponha o controle 1 em 6 botões.

A 400% e a 500%, nos testes, o quadro extra sai em todas as atualizações das 13 fases. A 200%, só em parte delas. A 100% o jogo roda sem travar, mas a imagem fica em 30 quase sempre, e as fases 5 e 9 ficam lentas por alguns segundos.

| Jogador 1 | O que faz |
|---|---|
| A / C | olha para a esquerda / direita e atira com a arma principal |
| B ou Y | arma especial (gasta energia) |
| X / Z | arma anterior / seguinte |
| CIMA | jato |
| BAIXO | agacha; em cima do Ex-Up, acopla |
| START | pausa |

| Jogador 2 | O que faz |
|---|---|
| START | entra e sai |
| Direcional | dirige a moto, move a plataforma ou mira, quando acoplado |
| B | atira; acoplado, trava a mira |
| C | pula; segurando, paira |
| A | vira |

Esses são os botões padrão do jogador 1. O OPTIONS continua com os outros cinco esquemas. O jogador 2 pode usar um controle de 3 botões.

## O que ainda falta e o que pode dar errado

- **Falta gente jogando.** Quase todo o teste desta versão é automático, com um robô apertando botões ao acaso nos dois controles. Ainda não tenho relato de uma partida inteira, sozinho ou em dupla. O pulo da moto e a velocidade da plataforma foram escolhidos por medição e podem parecer estranhos na mão.
- **A moto leva dano quando o segundo jogador dirige.** A plataforma voadora não leva.
- **O segundo jogador fica de fora da descida vertical**, perto do fim. Essa fase não tem Ex-Up.
- **A EXTRA STAGE talvez não tenha fim.** Ela é sobra de desenvolvimento, e os testes nunca a terminaram. Para sair, pause e aperte B.
- **As poses ainda mudam 30 vezes por segundo.** Só o movimento é a 60.
- **No último chefe**, um efeito de fundo aparece nas faixas laterais.
- Ninguém testou num console de verdade.

Achou outra coisa? Abra uma [Issue](../../issues) com o emulador, o núcleo, a fase e o que aconteceu. Se quiser mexer no código, mande um pull request.

## Como o mod foi feito

Eu não sou programador. Como os meus outros mods, este é um experimento com IA. Não quero ganhar dinheiro com ele. Quero trocar conhecimento e me divertir junto com quem jogou esses jogos.

O Claude escreveu o código, pelo Claude Code. Eu respondi onze rodadas de perguntas sobre o que o jogo deveria ser antes da primeira linha, e disse o que estava errado quando vi.

### Os números

| | |
|---|---|
| Tempo | 2 dias, 18 e 19 de dezembro de 2026 |
| Código do mod | cerca de 3.200 linhas de assembly |
| Testes automáticos | 9 |

### 1. Sem mapa

Não achei nenhuma disassembly pública de Ranger-X. O único outro hack que conhecíamos era o patch de save do BillyTime!, de 2022. O Claude rodou o jogo 57 vezes no MAME, anotando que código rodava, e usou isso para guiar o Ghidra. As rotinas encontradas foram de 408 para 746.

### 2. Duas telas no meu celular

A primeira versão que eu abri no celular mostrava o jogo espremido de um lado, com pedaços velhos da imagem repetidos ao lado. A causa era o momento em que o jogo troca a resolução do menu pela da fase. Se a troca cai com a tela apagada, o núcleo Wide informa 1.024 pixels em vez de 400. Agora o mod troca no meio da imagem. O título tinha o defeito contrário e perdia a borda direita.

### 3. A IA já sabia dirigir

O segundo jogador não tem física própria. A IA do Ex-Up já obedecia às ordens de ir para a esquerda e para a direita dos botões X e Z do robô. O mod põe o segundo controle nesse lugar, e a gravidade, as paredes e as colisões continuam sendo as do jogo. Sem ninguém no controle 2, os testes encontram a mesma memória, atualização por atualização, de uma versão montada sem o co-op.

### 4. O quadro do meio

Eu perguntei se dava para o jogo rodar a 60 quadros sem ficar mais rápido. O jogo já esperava um quadro antes de mostrar o que tinha calculado. O mod usa essa espera: pega as posições anteriores e as novas e desenha a média. Para conferir que nada mais mudou, os testes comparam a memória do jogo com e sem o quadro extra.

As lições deste mod estão em [docs/licoes.md](docs/licoes.md). O método para mudar um jogo sem ter o código-fonte está no [README do Urban Strike Plus](https://github.com/lordraphaelfox/urban-strike-plus/blob/main/README.pt-BR.md). As instruções que o Claude lê neste projeto estão no [CLAUDE.md](CLAUDE.md).

## As ferramentas

Feitas para este projeto, na pasta [ferramentas](ferramentas).

| Ferramenta | O que faz |
|---|---|
| `mdtest.py` | Roda o jogo sem janela, aperta botões, lê a memória e salva a tela |
| `mdtrace.py` | Mostra que código escreve num endereço e que partes rodam |
| `mdghidra.py` | Comanda o Ghidra pela linha de comando |
| `mdpatch.py` | Monta o código novo, aplica na ROM, gera o `.bps` e roda os testes |
| `mdis.py` | Mostra as instruções de um trecho da ROM |
| `mdmame.py` | Roda os scripts de teste no MAME |
| `mdtool.py` | Lê o header da ROM, corrige o checksum, compara arquivos e exporta gráficos |

Feitas por outras pessoas, e sem elas não haveria mod.

- [Genesis Plus GX](https://github.com/libretro/Genesis-Plus-GX) e [Genesis Plus GX Wide](https://github.com/libretro/Genesis-Plus-GX-Wide): emulação
- [MAME](https://github.com/mamedev/mame): depuração
- [Ghidra](https://github.com/NationalSecurityAgency/ghidra) e [ghidra_sega_ldr](https://github.com/lab313ru/ghidra_sega_ldr): engenharia reversa
- [AS](https://github.com/flamewing/asl-releases): assembler
- [Flips](https://github.com/Sir-Walrus/Flips) e [Rom Patcher JS](https://github.com/marcrobledo/RomPatcher.js): patches

A lista completa está em [docs/ferramentas.md](docs/ferramentas.md). O que a gente descobriu dentro do jogo está em [NOTAS.md](projetos/ranger-x/NOTAS.md).

## Como montar o mod a partir do código

Você só precisa disto para mudar o código. É preciso ter Windows, Python 3.10 ou mais novo e git.

1. Baixe as ferramentas.

   ```powershell
   powershell -ExecutionPolicy Bypass -File ferramentas\setup.ps1 asl flips mame libretro
   pip install pillow numpy
   ```

2. Ponha a sua ROM em `roms\Ranger X (USA).bin`.

3. Gere as letras do PLUS. Elas saem da fonte do próprio jogo, por isso não estão no repositório.

   ```powershell
   python projetos\ranger-x\patch\gerar_titulo.py
   ```

4. Monte e teste.

   ```powershell
   python ferramentas\mdpatch.py projetos\ranger-x --testar
   ```

O jogo sai em `projetos\ranger-x\build\ranger-x-plus.bin`, com o CRC32 do resultado dado acima.

## Créditos e licença

Mod de SteveMauCarater, 2026, com código escrito pelo Claude, da Anthropic.

- **BillyTime!**, pela ideia de salvar no fim de cada fase, do patch de save de Ranger-X. O código daqui foi escrito do zero.
- **[The Cutting Room Floor](https://tcrf.net/Ranger-X)** e **[Sega Retro](https://segaretro.org/Ranger-X/Hidden_content)**, pelas notas sobre o conteúdo escondido do jogo.

O mod, os textos e as imagens que são meus estão sob [CC BY-NC-SA 4.0](LICENSE). Você pode modificar e republicar, com crédito e sem vender. As ferramentas da pasta `ferramentas` estão sob [MIT](ferramentas/LICENSE).

Ranger-X foi feito pela Gau Entertainment e publicado pela Sega em 1993. Este projeto não tem ligação com nenhuma das duas.
