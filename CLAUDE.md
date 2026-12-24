# Mods de Mega Drive

Projeto de mods (hacks) de jogos de Mega Drive / Genesis. Ferramentas e estado
da arte: `docs/ferramentas.md`. Fluxo de trabalho: `docs/fluxo.md`.

**Lições aprendidas: `docs/licoes.md`.** Ler antes de escolher RAM para o mod,
pôr gancho em rotina do jogo, investigar tela preta no boot, montar testes ou
afirmar que um caminho do jogo nunca roda.

## ROMs: onde ficam e como tratar

- As ROMs originais ficam numa pasta que é **somente leitura** para o Claude.
  Para trabalhar, copio a ROM para `roms/` deste projeto (`mdtool.py importar`),
  que fica fora do git. O `mdtool.py` lê `.zip` direto.
- ROM nunca entra no git nem é publicada. O que se distribui é o patch BPS
  (`patches/`).

## Antes de montar

Não há disassembly pública do Ranger X. O mapa do jogo está em `projetos/ranger-x/NOTAS.md`. Num clone novo, rode
primeiro `projetos/ranger-x/patch/gerar_titulo.py`, que tira da ROM original as letras do PLUS.

## Estrutura

- `roms/` — cópias de trabalho das ROMs originais (ignorado pelo git). Nunca
  editar a original: o mod sai em `projetos/<jogo>/build/`.
- `projetos/<jogo>/` — um mod por pasta, copiado de `projetos/_modelo/`.
  `NOTAS.md` guarda o que se descobriu do jogo (endereços de RAM, rotinas,
  formato de texto e gráficos); isso é o conhecimento que mais vale.
- `ferramentas/mdtool.py` — CLI própria: info do header, checksum, conversão
  SMD→BIN, diff, busca (inclusive busca relativa para achar texto), exportar
  tiles para PNG, criar/aplicar BPS via Flips.
- `projetos/<jogo>/projeto.ini` — ROM base e onde ficam o patch e a saída;
  lido pelo `mdpatch.py` e pelo `mdghidra.py`.
- `ferramentas/setup.ps1` — baixa as ferramentas externas para
  `ferramentas/bin/` (ignorado pelo git).

## Testes headless: `ferramentas/mdtest.py`

Para testar um mod **não abro emulador**: uso o `mdtest.py`, que roda a ROM pelo
núcleo libretro do Genesis Plus GX (`ferramentas/bin/libretro/`) sem janela e
sem som, a ~1800 fps (30x tempo real). Dá para avançar frames, apertar botões,
ler e escrever a RAM do 68000 pelo endereço real (`md.r8(0xFFFE12)`), salvar
e carregar estado, e gravar a tela em PNG.

- Linha de comando: `python ferramentas\mdtest.py run ROM --frames 900 --input "START@460:5" --watch FFF600:1 --shot tela.png`
- Em script: `from mdtest import MD`; modelo em `projetos/_modelo/testes/teste_exemplo.py` (sai 0/1).
- Jogos reagem ao botão **apertado agora**, não ao preso: para passar de tela
  use `md.press_until(cond, "START")`, não `run(N, "START")`.
- Telas de título costumam ignorar o controle nos primeiros segundos.
- Para ver a tela, o PNG já é pequeno (320x224); ainda assim passa pelo
  `imgmin`. Preferir verificar por RAM ou `screen_hash()` a olhar imagem.
- Um MD por processo (limite do libretro). Para comparar original x mod, dois
  processos ou `save_state`/`load_state`.
- Botões: UP DOWN LEFT RIGHT A B C X Y Z START MODE. Controle 2 com prefixo
  `2:` (`md.run(10, "RIGHT", "2:A")`). `MD(rom, pad=3)` simula controle de 3
  botões: jogos da EA e outros não respondem ao de 6.
- `md.vram()` e `md.cram()` leem VRAM e CRAM do savestate (o núcleo não as
  expõe); a CRAM vem em 9 bits por cor. `md.write(addr, bytes)` grava um bloco
  de RAM (savestate não serve entre ROMs diferentes: o núcleo trava).

## Debugger headless: `ferramentas/mdtrace.py`

Engenharia reversa sem janela, pelo debugger do MAME 0.289 comandado por Lua
(~8x tempo real). Responde "quem escreve neste endereço", "com que
registradores esta rotina roda" e "que código roda neste trecho".

```
python ferramentas\mdtrace.py ROM --frames 900 --input "START@470:5,RIGHT@750:120" ^
    --watch FFFE12:1:w --bp 0B10:d0==3 --max 20 --trace 800:801 --trace-file t.log --ram FFD008:2
```

- `--watch ADDR[:BYTES][:w|r|rw]` loga frame, valor e PC de quem acessou
  (sem parar a CPU). `--bp ADDR[:COND]` loga D0-D7, A0-A6, SP e segue.
  `--max` limita os logs por item (o padrão é 20).
- `--trace INI:FIM` grava a disassembly de cada instrução executada entre esses
  frames; laços repetidos são juntados.
- Entrada pelo MAME só tem controle de 3 botões (UP DOWN LEFT RIGHT A B C START).
  Os frames do MAME e do mdtest batem só aproximadamente: confira pelo watch.
- `--ate "START:48:8:FF470B=01,FF12FA&20=20"` aperta um botão periodicamente até
  a RAM bater (estável por 60 quadros) e só então começa a contar `--frames`,
  `--input`, `--trace` e os `--watch`. É o jeito de chegar a uma tela no MAME,
  cujo tempo não bate com o do mdtest.
- `--escreve "FF10C2=0002,FFFB86=01@1"` grava na RAM num quadro (2 dígitos =
  byte, 4 = palavra): escolher fase, ligar opção do mod. `--minimo INI:FIM`
  informa o menor endereço escrito na faixa (fundo da pilha).
- Porta 2 do MAME fica sem controle: lê "tudo apertado".
- `--cobertura cob.txt` grava só os PCs executados (F = entrada de sub-rotina,
  J = destino de jmp indireto) e soma a cada execução; ~45 s por 1000 frames.
  Rode com `--input` diferentes (fases, menus) para cobrir mais código.
- Fluxo típico: `mdtest` (rápido) para achar o endereço de RAM, `mdtrace
  --watch` para achar o código que escreve nele, Ghidra para entender a rotina.

## Ghidra sem janela: `ferramentas/mdghidra.py`

Ghidra 12.2 comandado por PyGhidra; o projeto fica em `projetos/<jogo>/ghidra/`.

```
python ferramentas\mdghidra.py <jogo> importar             # ROM do projeto.ini + análise (~25 s)
python ferramentas\mdtrace.py ROM --frames 3000 --input ... --cobertura projetos\<jogo>\cob.txt
python ferramentas\mdghidra.py <jogo> semear projetos\<jogo>\cob.txt
python ferramentas\mdghidra.py <jogo> servidor             # em segundo plano (run_in_background)
python ferramentas\mdghidra.py <jogo> xrefs FFFE12 | decomp ALVO | dis ALVO 30 | chama ALVO | funcs FILTRO
python ferramentas\mdghidra.py <jogo> faixa FF8000 FF85FF  # tudo que referencia o intervalo
python ferramentas\mdghidra.py <jogo> renomear ALVO Nome | funcao ADDR Nome | comentar ALVO texto
python ferramentas\mdghidra.py <jogo> simbolos             # -> patch/simbolos.inc (equ do asl)
python ferramentas\mdghidra.py <jogo> parar
```

- **Sempre semear com cobertura.** Jogo de MD chama quase tudo por tabela de
  salto, que a análise estática não segue: no Sonic 1 a análise sozinha acha
  174 funções; com a cobertura de 1500 frames, 420, e a tela de título passa a
  descompilar. O `semear` também desliga o analisador de "funções que não
  retornam", que no 68000 apaga código bom depois de chamadas.
- **Servidor:** sem ele cada comando paga ~20 s de JVM; com ele, ~0,4 s. Enquanto
  o servidor está de pé ele segura o projeto, e os comandos passam por ele sozinhos.
  `lote ARQ` roda vários comandos numa JVM só, sem servidor.
- Endereço de RAM vale curto ou longo (`FFFE12` = `FFFFFE12`, que é como o
  Ghidra guarda acesso `.w`). ALVO aceita endereço, nome (`TelaTitulo`) ou
  nome com deslocamento em hex (`TelaTitulo+430`).
- Nomeie no Ghidra o que entender (rotinas, variáveis de RAM): o `simbolos`
  leva esses nomes para o patch, e o `NOTAS.md` registra o porquê.

## Patch em assembly: `ferramentas/mdpatch.py`

Código novo e alterações escritos em `projetos/<jogo>/patch/main.asm` (asl,
sintaxe Motorola), montados e aplicados por cima da ROM original:

```
python ferramentas\mdis.py ROM $3348 32           # onde caem as instruções (unidasm do MAME)
python ferramentas\mdpatch.py projetos\<jogo> --testar
```

- Macros (`ferramentas/asm/md.inc`, incluído sozinho): `hook ORIGEM, DESTINO, TAM`
  (jsr + nops; o destino refaz o que foi coberto), `hookjmp`, `remendo ORIGEM,
  TAM` ... `fimremendo` (troca no lugar, confere o tamanho), `novo` ... `fimnovo`
  (código no espaço livre e volta). Constantes `ROM_FIM` e `LIVRE`.
- O código novo vai, por padrão, depois do fim da ROM: o `mdpatch` expande (em
  blocos de 64 KiB, com $FF), atualiza o fim da ROM no header e o checksum.
  `livre =` no `projeto.ini` usa espaço interno.
- O relatório lista cada faixa alterada; se sobrescreve código original, mostra
  a disassembly coberta e avisa quando o fim cai no meio de uma instrução.
  Leia sempre esse relatório.
- `--testar` roda `testes/teste_*.py` com a ROM nova (o teste recebe a ROM
  como primeiro argumento). `bps =` no `projeto.ini` gera o patch junto.
- O `include "simbolos.inc"` do modelo traz os nomes do Ghidra; dá para usar
  `TelaTitulo+$430` no asm.
- Tela preta no boot, RAM para o mod e diferenças de tempo entre original e mod:
  ver `docs/licoes.md` (procedimentos e opções `fim_header` e `[protecao]`).

## Ferramentas instaladas (`ferramentas/bin/`)

| O quê | Executável |
|---|---|
| BizHawk 2.11.1 | `bizhawk/EmuHawk.exe` |
| BlastEm 1.0.1-pre | `blastem/blastem-win64-*/blastem.exe` |
| ClownMDEmu 1.6.12 | `clownmdemu/clownmdemu-*.exe` |
| Ghidra 12.2 + loader MD | `ghidra/ghidra_12.2_PUBLIC/ghidraRun.bat` (sem janela: `mdghidra.py`, via PyGhidra) |
| AS (asl) | `asl/asw.exe`, `asl/p2bin.exe`, `asl/p2hex.exe` (usados pelo `mdpatch.py`) |
| clownassembler / asm68k | `clownassembler/clownassembler.exe`, `clownassembler/asm68k.exe` |
| SGDK 2.11 | `sgdk/` (GCC em `sgdk/bin`) |
| md-modules (MD Debugger) | `md-modules/` |
| Flips | `flips/flips.exe` |
| Flex 2, ClownMapEd | `flex2/Flex2.exe`, `clownmaped/ClownMapEd-*.exe` |
| ImHex | `C:\Program Files\ImHex\imhex.exe` (winget) |
| MAME 0.289 | `mame/mame.exe` (`mdtrace.py`), `mame/unidasm.exe` (`mdis.py`) |
| Genesis Plus GX (libretro) | `libretro/genesis_plus_gx_libretro.dll` (usado pelo `mdtest.py`) |
| Genesis Plus GX Wide (400 px) | `libretro/wide/genesis_plus_gx_wide_libretro.dll` (`MD(rom, nucleo=...)`) |

- Ghidra usa o **JDK 25** (`C:\Program Files\Microsoft\jdk-25*`) e guarda a
  configuração em `ferramentas/bin/ghidra/config/`, não no AppData. O
  PyGhidra 3.2 foi instalado no Python 3.10 a partir das wheels que vêm no Ghidra.
- O loader de MD (`ghidra_sega_ldr`) foi corrigido para o Ghidra 12 e para não
  abrir diálogos sem janela (perguntava de 32X e Sega CD e travava);
  `ferramentas/ghidra_sega_ldr-ghidra12.patch`. No código Java o nome do
  loader é a string "Sega Mega Drive / Genesis Loader".
- Exodus não está instalado (site fora do ar em 01/12/2026).

## Regras

- Depois de alterar a ROM fora de uma disassembly, rodar `mdtool.py fixsum`
  (o `mdpatch.py` já faz).
- Mudança na ROM sem disassembly sai do `patch/main.asm` via `mdpatch.py`, não
  de edição manual em hex editor: assim o mod é reprodutível e revisável.
- Antes de dar um mod por pronto: bateria headless no modelo de
  `projetos/ranger-x/testes/` e um teste com gente jogando no emulador alvo.
- **Critério de velocidade (CPU Speed do núcleo, opção `genesis_plus_gx[_wide]_overclock`):**
  a 100% o jogo roda sem crash, com lentidão permitida; a 400% roda sem crash e sem
  lentidão; a 500% roda sem crash. A bateria inteira roda com overclock por `MD_OC=400`
  (o `mdtest` põe a opção nos dois núcleos). No Ranger X, `testes/teste_velocidade.py` mede.
- **Meta de otimização:** 60 quadros por segundo na tela sem acelerar o jogo (no Ranger X, `patch/interpola.asm`).
- Todo endereço descoberto vai para o `NOTAS.md` do jogo, com como foi achado.
- Python 3.10 (`python`); Pillow está instalado.
