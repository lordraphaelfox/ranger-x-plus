# Fluxo de trabalho de um mod

## 0. Começar um jogo

```powershell
python ferramentas\mdtool.py importar "C:\Roms\Nome do Jogo (USA).zip"
Copy-Item -Recurse projetos\_modelo projetos\nome-do-jogo
python ferramentas\mdtool.py info roms\Nome do Jogo (USA).bin
```

`importar` copia para `roms/`, converte SMD→BIN se preciso e imprime header,
checksum, CRC32/SHA-1 (para conferir com o No-Intro). Anote no `NOTAS.md`.

Antes de tudo, procure uma disassembly pública do jogo
(<https://info.sonicretro.org/Disassemblies>, GitHub). Se existir, siga o
caminho A; senão, o B.

## A. Com disassembly

1. `git clone` da disassembly em `projetos/<jogo>/src/`.
2. Montar sem alterar e conferir que a ROM sai **idêntica** à original
   (`mdtool.py diff`). Isso valida assembler e ambiente.
3. Incluir o MD Debugger (md-modules) para ter tela de erro.
4. Alterar, montar, testar no emulador. Commit a cada passo que funciona.

## B. Sem disassembly (patch direto)

Tudo sem janela; os comandos estão no `CLAUDE.md`.

1. **Projeto**: `projeto.ini` com a ROM base. `mdghidra.py <jogo> importar`.
2. **Cobertura**: `mdtrace.py ROM --cobertura projetos/<jogo>/cob.txt` com
   entradas que passem pelas partes do jogo que interessam (título, menus,
   fases). Depois `mdghidra.py <jogo> semear projetos/<jogo>/cob.txt`. Rodar de
   novo quando chegar numa parte do jogo ainda não coberta.
3. **Mapear a RAM**: `mdtest.py` (procura de valores: vidas, HP, fase,
   posição). Anotar no `NOTAS.md`.
4. **Achar o código**: `mdghidra.py <jogo> xrefs ENDERECO`; se a referência for
   indireta (por registrador), `mdtrace.py --watch ENDERECO` dá o PC exato.
5. **Entender**: `decomp`, `dis`, `chama`. Nomear no Ghidra (`renomear`,
   `comentar`) e registrar no `NOTAS.md`.
6. **Alterar**: `mdghidra.py <jogo> simbolos`, escrever `patch/main.asm`
   (`hook`, `remendo`, `novo`), `mdis.py` para conferir os limites das
   instruções cobertas, `mdpatch.py projetos/<jogo> --testar`.
7. **Texto** (tradução): `mdtool.py relsearch` acha a tabela de caracteres;
   montar a `.tbl` em `projetos/<jogo>/`.
8. **Gráficos**: `mdtool.py tiles` para achar tiles crus; se estiverem
   comprimidos, achar a rotina de descompressão (Ghidra + mdtrace).

## Testar sem abrir emulador

Cada mod tem `projetos/<jogo>/testes/` com scripts que usam o `mdtest.py`
(Genesis Plus GX headless): rodam até um ponto do jogo, conferem a RAM e salvam
telas em `testes/saida/`. Ver o modelo em `projetos/_modelo/testes/`. O teste
final de jogabilidade continua sendo no BlastEm, com gente jogando.

## Publicar

Toda publicação diz, em destaque e perto do começo, que o mod foi feito para o núcleo **Genesis Plus GX Wide** com
**CPU Speed (overclock) em 500%**, e que essa é a configuração da experiência perfeita. As instruções de instalação
mandam pôr 500%, não 400%. Fora disso (núcleo comum, 100%), dizer só o que foi testado. Antes de publicar, a
velocidade cheia tem que estar medida também a 500%.

```powershell
python ferramentas\mdtool.py bps roms\Original.bin projetos\<jogo>\build\mod.bin patches\<jogo>-v1.0.bps
```

O vídeo que vai nos links (Reddit, GitHub, RHDN) é a vitrine do mod, feita pela skill `vitrine-mod`; o link sai do
`video_id` em `projetos/<jogo>/video/youtube.json`.

Distribuir só o `.bps`, com o README do mod dizendo a ROM base (nome No-Intro e
CRC32).
