# Ferramentas de mod de Mega Drive (estado da arte, dez/2026)

Versões conferidas na API do GitHub em 01/12/2026. Onde está "instala o setup",
o `ferramentas/setup.ps1` baixa para `ferramentas/bin/` (fora do git).

## 1. Os dois caminhos de um mod

| Caminho | Quando usar | Ferramentas centrais |
|---|---|---|
| **Disassembly** (fonte remontável) | O jogo já tem disassembly pública (Sonic 1/2/3K, Kid Chameleon, Phantasy Star, Streets of Rage etc.) | git + assembler (AS ou asm68k/clownassembler) |
| **Patch direto na ROM** | Jogo sem disassembly: tradução, hack de dificuldade, troca de gráfico, correção de bug | Ghidra/IDA + emulador com debugger + hex editor + tile editor |

No mundo Sonic, editar a ROM direto é considerado obsoleto: tudo parte da
disassembly e se remonta a ROM. Para os demais jogos, o fluxo é engenharia
reversa com Ghidra + debugger e patch versionado como BPS.

Lista de disassemblies conhecidas: <https://info.sonicretro.org/Disassemblies>.

## 2. Emuladores e debuggers

| Ferramenta | Versão | Para quê | Setup |
|---|---|---|---|
| **BizHawk** (núcleo Genesis Plus GX) | 2.11.1 (mai/2026) | Debugger, memória, **Lua scripting** (automatizar testes, ler RAM, savestates), TAS | instala |
| **BlastEm** | nightly 1.0.1-pre (26/11/2026) | Emulador mais preciso; debugger interno e **gdb remoto** (breakpoint, watchpoint) | baixado de <https://www.retrodev.com/blastem/nightlies/> |
| **ClownMDEmu** | 1.6.12 (set/2026) | Emulador leve com depuradores de VDP/CRAM/VRAM e de som; do mesmo autor do clownassembler | instala |
| **Exodus** | 2.1 (antigo) | Debugger mais completo já feito para MD (VDP, Z80, YM2612, trace); pesado, só Windows | **não instalado**: o site oficial estava fora do ar em 01/12/2026 e o GitHub não tem release |
| **MAME** | 0.289 (jul/2026) | Debugger + Lua sem janela (`-video none -debug -debugger none`): breakpoints, taps de memória, trace. Base do `mdtrace.py` | instala |
| **Genesis Plus GX (libretro)** | nightly do buildbot | Núcleo carregado por ctypes no `mdtest.py`: testes sem janela a ~30x tempo real | instala |
| **ares** | v148 (mai/2026) | Multi-sistema preciso, bom para conferir comportamento | opcional |

Regra prática: **teste final em BlastEm** (é o que mais se aproxima do console);
**investigação em BizHawk** (Lua + RAM watch + savestate); **Exodus** quando
precisar de trace fino de VDP/Z80.

## 3. Engenharia reversa

| Ferramenta | Versão | Observação |
|---|---|---|
| **Ghidra** | 12.2 (out/2026) | 68000 nativo. **Exige JDK 25** (`Microsoft.OpenJDK.25`, já apontado em `support/launch.properties`). Configuração portátil em `ferramentas/bin/ghidra/config/` (o `launch.properties` define `application.settingsdir`), então extensões e preferências ficam dentro do projeto. |
| **PyGhidra** | 3.2 (vem no Ghidra 12.2) | Ghidra dentro do Python, sem janela. Base do `mdghidra.py`. Instala offline das wheels em `Ghidra/Features/PyGhidra/pypkg/dist`. |
| **ghidra_sega_ldr** (lab313ru) | v2.3 + correção para Ghidra 12 | Loader de ROM MD/32X/Sega CD (vetores, header, mapa de memória, registradores de I/O). O release oficial é para Ghidra 11; a API de `load()` mudou no 12, e o loader abre dois diálogos (32X? Sega CD?) que travam o modo sem janela. As duas correções estão em `ferramentas/ghidra_sega_ldr-ghidra12.patch`; recompilado e instalado. Para recompilar: `support\gradle\gradlew.bat -p <fonte> -PGHIDRA_INSTALL_DIR=<ghidra> buildExtension` com `JAVA_HOME` no JDK 25, e o jar tem de se chamar `ghidra_sega_ldr.jar` (com outro nome o Ghidra não acha o loader). |
| **smd_ida_tools2** (lab313ru) | v3.4 (nov/2026) | Para quem tem IDA Pro: loader + debugger ligado ao emulador (Genesis Plus GX embutido). O mais integrado que existe, mas IDA é pago. |
| **ImHex** | 1.38.1 | Hex editor com *pattern language* (dá para descrever o header e estruturas do jogo) e diff. `winget install WerWolv.ImHex` |
| **Rhombus** | — | Disassembler *tracing* 68000+Z80, útil para começar uma disassembly do zero. |

### Ferramentas próprias de engenharia reversa e patch

| Script | Faz |
|---|---|
| `mdghidra.py` | Ghidra sem janela: importar, semear com cobertura, xrefs, descompilar, renomear, exportar símbolos; modo servidor (~0,4 s por consulta). |
| `mdtrace.py --cobertura` | PCs executados de verdade (MAME), para o Ghidra achar o código que só se alcança por tabela de salto. |
| `mdpatch.py` + `asm/md.inc` | Monta `patch/main.asm` com o asl e aplica sobre a ROM: hooks, remendos, código novo em espaço livre ou expansão, checksum, BPS, testes. |
| `mdmame.py` | O MAME com a interface do `mdtest` (run, r8, w16, vram), dois controles de 6 botões, SRAM; sem savestate. Para conferir num segundo emulador. |
| `mdis.py` | Disassembly rápida de um trecho (unidasm do MAME), para conferir limites de instrução antes de um hook. |

Alternativa avaliada: o **GhidraMCP** (LaurieWired) expõe o Ghidra como
servidor MCP, mas pede o Ghidra aberto com janela. O `mdghidra.py servidor` faz
o mesmo papel sem janela e com os comandos que o fluxo de MD precisa
(cobertura, símbolos para o asl).

## 4. Assemblers e toolchain

| Ferramenta | Versão | Uso |
|---|---|---|
| **AS (asl) da flamewing** | snapshot 1.4.2 (28/11/2026) | Assembler das disassemblies Sonic 2, 3K e várias outras. Instala. |
| **clownassembler** | 1.1.3 (out/2026) | Clone livre do **asm68k** (SN 68k); `clownassembler_asm68k.exe` é drop-in para disassemblies estilo asm68k (Sonic 1). Instala. |
| **vasm (m68k, mot syntax)** | — | Assembler genérico, bom para patches pequenos fora de disassembly. |
| **SGDK** | 2.11 (abr/2025; master ativo em nov/2026) | Kit em C (GCC 13) para homebrew. Útil para escrever rotinas novas em C e enxertar, ou para protótipos. Instala. |
| **md-modules / MD Debugger** (vladikcomper) | 2.6 | Tela de erro + console de debug embutidos na ROM (AS e asm68k). Indispensável em hack de disassembly. |

## 5. Gráficos

| Ferramenta | Versão | Uso |
|---|---|---|
| **Flex 2** | 1.6.0 (nov/2026) | Editor de sprites/mappings/DPLC (formatos Sonic e genéricos). |
| **ClownMapEd** | 1.3.0.4 (ago/2026) | Clone livre e multiplataforma do SonMapEd. |
| **SonLVL** | — | Editor de fases dos jogos Sonic (via disassembly). |
| **PlaneEd** | 1.2 | Editor de plane mappings (telas de título, menus). |
| **YY-CHR / Tile Molester** | — | Visualizar e editar tiles crus 4bpp em ROM sem disassembly. |
| `mdtool.py tiles` (deste projeto) | — | Exporta uma faixa da ROM como folha de tiles PNG, para achar gráficos. |

## 6. Compressão

Muitos jogos comprimem arte e mapas. Formatos Sega comuns: **Nemesis**,
**Kosinski (+ Moduled)**, **Enigma**, **Saxman**, **Comper**.

- **mdcomp** (flamewing): compressores ótimos de todos esses formatos.
- **clownnemesis** 1.1.1 e **accurate-kosinski** (Clownacy): implementações em C
  que reproduzem byte a byte a saída do compressor original.
- KENS / "Nemesis MD Programs": obsoletos, não usar.

Jogos fora da Sega (Konami, Treasure, Capcom) usam formatos próprios: identificar
no debugger a rotina que descomprime e reimplementar.

## 7. Som

| Ferramenta | Uso |
|---|---|
| **Furnace** 0.6.8.3 | Tracker multi-chip (YM2612 + SN76489). Exporta VGM. |
| **furnace-smps-export** (fork) | Exporta música Furnace para SMPS2ASM (driver dos jogos Sega/Sonic). Ainda em desenvolvimento; só instrumentos FM. |
| **SMPS2ASM** | Formato texto das músicas SMPS nas disassemblies. |
| **XGM2** (SGDK) / **MDSDRV** / **Echo** | Drivers de som para código novo. |

## 8. Patches e distribuição

- **Flips** 1.98 (agora em `Sir-Walrus/Flips`): cria/aplica **BPS** (preferido:
  tem checksum do original e do resultado) e IPS. Instala.
- Distribui-se **só o patch**, nunca a ROM. Sites: **Romhack.ing (RHDI)**, que
  substituiu o romhacking.net (este ficou só leitura em ago/2024, arquivo no
  Internet Archive), e o fórum Sonic Retro para hacks de Sonic.
- Depois de editar a ROM sem disassembly, **corrigir o checksum do header**
  (`mdtool.py fixsum`). Alguns jogos travam com checksum errado.

## 9. Documentação de referência

- **Plutiedev** — <https://plutiedev.com/> (o melhor guia moderno de programação MD: VDP, DMA, controles, Z80, mapper SSF).
- **Sega Retro** — <https://segaretro.org/> (documentação oficial digitalizada, comparação de emuladores).
- **Sonic Retro / SCHG** — <https://info.sonicretro.org/> (guias de hack, formatos, utilidades).
- **SpritesMind (gendev)** — <https://gendev.spritesmind.net/forum/> (fórum técnico).
- **Data Crystal** — <https://datacrystal.tcrf.net/> (mapas de RAM/ROM por jogo) e **TCRF** (conteúdo cortado).
- **Documento do VDP de Charles MacDonald** (`genvdp.txt`) e **68000 Programmer's Reference Manual** (Motorola).
