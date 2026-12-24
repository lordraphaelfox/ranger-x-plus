#!/usr/bin/env python3
"""mdtrace - debugger headless de Mega Drive (MAME + Lua, sem janela).

Responde "quem escreve neste endereço?", "quando esta rotina roda e com que
registradores?" e "qual código roda neste trecho?", sem abrir emulador.

    mdtrace.py ROM [--frames N] [--input "START@460:5,RIGHT@600:120"]
                   [--watch FFFE12[:1][:w|r|rw]] ...     quem lê/escreve na RAM
                   [--bp 00B10[:CONDICAO]] ...           breakpoint (loga D0-D7/A0-A6/SP e segue)
                   [--max 20]                            limite de logs por bp/watch
                   [--sr]                                watch loga também SR e o contador HV
                   [--leitura 080000:3FFFFF:lidos.txt]   blocos de 256 bytes lidos (acumula)
                   [--escrita FF0000:FFFFFF:escr.txt]    blocos de 16 bytes escritos (acumula)
                   [--banco 400000:080000]               ROM com SSF2: banco fixo na janela
                   [--trace 600:602 --trace-file t.log]  trace de instruções
                   [--ram FF0000:64]                     dump no fim
                   [--cobertura cob.txt]                 PCs executados (acumula entre execuções)
                   [--ate "START:48:8:FF05D7=00,FF12FA&20=20"]  aperta START (8 frames a cada 48)
                                                         até a RAM bater; dali em diante
                                                         --frames/--input/--trace contam do zero
                   [--escreve "FF10C2=0002,FFFB86=01@1"]  grava na RAM no quadro dado
                   [--minimo FFFB84:FFFDFB]              menor endereço escrito (ex.: fundo da pilha)
                   [--log saida.txt]                     grava a saída também em arquivo

Endereços em hexadecimal. CONDICAO usa a sintaxe do debugger do MAME
(ex.: "d0==3", "a0>=ff0000"). PC mostrado = endereço da instrução.
Velocidade: ~8x tempo real com o debugger ligado (mais lento que o mdtest).

--cobertura grava os endereços de todas as instruções executadas (o trace bruto
é descartado), marcando F nas entradas de sub-rotina (destino de jsr/bsr) e J
nos destinos de jmp indireto (tabelas de salto). Rodar de novo com outro
--input soma ao mesmo arquivo. Serve para o "mdghidra.py JOGO semear cob.txt",
que ensina ao Ghidra o código que a análise estática não alcança.
Sem --trace, a cobertura vale do frame 1 ao último (~45 s por 1000 frames).
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
MAME = AQUI / "bin" / "mame" / "mame.exe"

# Botão -> campo de entrada do MAME (controle 3 botões do driver genesis)
CAMPOS = {"UP": "P1 Up", "DOWN": "P1 Down", "LEFT": "P1 Left", "RIGHT": "P1 Right",
          "A": "P1 A", "B": "P1 B", "C": "P1 C", "START": "P1 Start"}

LUA = r'''
local C = CONFIG
local cpu = manager.machine.devices[":maincpu"]
local dbg = manager.machine.debugger
local mem = cpu.spaces["program"]
local pad = manager.machine.ioport.ports[":ctrl1:mdpad:PAD"]
local frame = 0
local function out(s) io.write("@@", s, "\n"); io.flush() end
local function pc() return cpu.state["CURPC"].value end
local t0 = 0                -- nil enquanto o --ate espera; watches só contam depois
if C.ate then t0 = nil end

-- --banco: o MAME não liga o mapeador SSF2 nesta ROM; copia o banco para a janela uma vez (fica sempre mapeado)
if C.banco then
  local reg = manager.machine.memory.regions[":mdslot:cart:rom"]
  for i = 0, C.banco.tam - 2, 2 do reg:write_u16(C.banco.janela + i, reg:read_u16(C.banco.origem + i)) end
end

-- watchpoints como taps de memória (não param a CPU)
TAPS = {}
for i, w in ipairs(C.watch) do
  local n = 0
  local ini, fim = w.addr, w.addr + w.len - 1
  local function cb(kind)
    -- o barramento é de 16 bits: o tap recebe a palavra; separo os bytes pedidos
    return function(off, data, mask)
      if not t0 then return end
      local partes = {}
      if off >= ini and off <= fim and (mask & 0xFF00) ~= 0 then
        partes[#partes+1] = string.format("$%06X=%02X", off, (data >> 8) & 0xFF) end
      if off + 1 >= ini and off + 1 <= fim and (mask & 0x00FF) ~= 0 then
        partes[#partes+1] = string.format("$%06X=%02X", off + 1, data & 0xFF) end
      if #partes == 0 then return end
      n = n + 1
      if n <= C.max then
        local extra = ""
        if C.sr then extra = string.format(" sr=%04X hv=%04X", cpu.state["SR"].value, mem:read_u16(0xC00008)) end
        out(string.format("f%06d %s %s pc=$%06X%s", frame, kind, table.concat(partes, " "), pc(), extra))
        if n == C.max then out(string.format("(watch $%06X: limite de %d atingido)", w.addr, C.max)) end
      end
    end
  end
  local a0, a1 = ini & ~1, fim | 1
  if w.mode:find("w") then TAPS[#TAPS+1] = mem:install_write_tap(a0, a1, "w"..i, cb("W")) end
  if w.mode:find("r") then TAPS[#TAPS+1] = mem:install_read_tap(a0, a1, "r"..i, cb("R")) end
end

-- --minimo: menor endereço escrito numa faixa (sem logar cada escrita)
MINIMOS = {}
for i, m in ipairs(C.minimo) do
  local reg = {menor = nil, pc = 0}
  MINIMOS[i] = reg
  local cb = function(off, data, mask)
    if not t0 then return end
    local a = off
    if (mask & 0xFF00) == 0 then a = off + 1 end
    if a >= m.ini and a <= m.fim and (reg.menor == nil or a < reg.menor) then
      reg.menor = a; reg.pc = pc()
    end
  end
  TAPS[#TAPS+1] = mem:install_write_tap(m.ini & ~1, m.fim | 1, "min"..i, cb)
end

-- --leitura: blocos de 256 bytes lidos numa faixa (CPU, DMA e Z80 passam pelo barramento do 68000)
-- --escrita: o mesmo para escritas (blocos de 16 bytes, para achar RAM livre)
LEIT, ESCR = {}, {}
if C.leitura then
  local L = C.leitura
  TAPS[#TAPS+1] = mem:install_read_tap(L.ini, L.fim | 1, "leit", function(off, data, mask)
    if not t0 then return end
    if L.se and mem:read_u16(L.se) ~= L.val then return end
    local b = off >> 8
    if not LEIT[b] then LEIT[b] = string.format("%d %06X", frame, pc()) end
  end)
end
if C.escrita then
  local L = C.escrita
  TAPS[#TAPS+1] = mem:install_write_tap(L.ini, L.fim | 1, "escr", function(off, data, mask)
    if not t0 or frame < L.q then return end
    local b = off >> 4
    if not ESCR[b] then ESCR[b] = string.format("%d %06X", frame, pc()) end
  end)
end

-- breakpoints: o printf vai para o console do debugger, que é lido a cada frame
local bpcount, bpid = {}, {}
for i, b in ipairs(C.bp) do
  local acao = string.format('printf "BP%d $%%06X D0=%%08X D1=%%08X D2=%%08X D3=%%08X D4=%%08X D5=%%08X D6=%%08X D7=%%08X A0=%%08X A1=%%08X A2=%%08X A3=%%08X A4=%%08X A5=%%08X A6=%%08X SP=%%08X",curpc,d0,d1,d2,d3,d4,d5,d6,d7,a0,a1,a2,a3,a4,a5,a6,sp; g', i)
  bpid[i] = cpu.debug:bpset(b.addr, b.cond, acao)
  bpcount[i] = 0
end
local lidas = #dbg.consolelog

-- --ate: aperta um botão periodicamente até a RAM bater; depois o relógio zera
local bruto = 0
local estavel = 0
local function espera()
  bruto = bruto + 1
  local ok = true
  for _, c in ipairs(C.ate.conds) do
    if (mem:read_u8(c.addr) & c.mask) ~= c.val then ok = false end
  end
  local f = pad.fields[C.ate.campo]
  if ok then
    -- solta o botão e exige a condição estável por 60 frames (o aperto em curso
    -- pode ainda mudar de tela, ex.: pausar)
    if f then f:set_value(0) end
    estavel = estavel + 1
    if estavel >= 60 then
      out(string.format("--ate: condição atingida e estável no frame %d", bruto))
      return true
    end
    return false
  end
  estavel = 0
  if f then f:set_value((bruto % C.ate.intervalo) < C.ate.dur and 1 or 0) end
  if bruto > C.ate.max then out("--ate: condição NÃO atingida"); manager.machine:exit() end
  return false
end

local function aplica_input()
  -- um botão fica apertado se QUALQUER evento dele estiver ativo (vários eventos
  -- do mesmo botão não podem se apagar uns aos outros)
  local estado = {}
  for _, e in ipairs(C.input) do
    local ativo = frame >= e.ini and frame < e.fim
    for _, nome in ipairs(e.campos) do
      estado[nome] = estado[nome] or ativo
    end
  end
  for nome, ativo in pairs(estado) do
    local f = pad.fields[nome]
    if f then f:set_value(ativo and 1 or 0) end
  end
end

emu.register_frame_done(function()
  if not t0 then
    if espera() then t0 = 0 end
    lidas = #dbg.consolelog
    return
  end
  frame = frame + 1
  local log = dbg.consolelog
  for i = lidas + 1, #log do
    local id = tonumber(log[i]:match("^BP(%d+) "))
    if id then
      bpcount[id] = bpcount[id] + 1
      if bpcount[id] <= C.max then out(string.format("f%06d %s", frame, log[i])) end
      if bpcount[id] == C.max then
        out(string.format("(bp $%06X: limite de %d atingido, removido)", C.bp[id].addr, C.max))
        cpu.debug:bpclear(bpid[id])
      end
    end
  end
  lidas = #log
  if C.trace and frame == C.trace.ini then dbg:command('trace "' .. C.trace.arq .. '",maincpu') ; out("trace ligado") end
  if C.trace and frame == C.trace.fim then dbg:command("trace off,maincpu") ; out("trace desligado") end
  for _, e in ipairs(C.escreve) do
    if frame == e.quadro then
      if e.largura == 1 then mem:write_u8(e.addr, e.val) else mem:write_u16(e.addr, e.val) end
    end
  end
  aplica_input()
  if frame >= C.frames then
    for i, m in ipairs(C.minimo) do
      local r = MINIMOS[i]
      if r.menor then out(string.format("menor escrita em $%06X-$%06X: $%06X (pc=$%06X)", m.ini, m.fim, r.menor, r.pc))
      else out(string.format("nenhuma escrita em $%06X-$%06X", m.ini, m.fim)) end
    end
    for _, r in ipairs(C.ram) do
      for a = r.addr, r.addr + r.len - 1, 16 do
        local t = {}
        for k = 0, math.min(15, r.addr + r.len - 1 - a) do t[#t+1] = string.format("%02X", mem:read_u8(a + k)) end
        out(string.format("$%06X  %s", a, table.concat(t, " ")))
      end
    end
    if C.leitura then
      local f = io.open(C.leitura.arq, "a")
      for b, v in pairs(LEIT) do f:write(string.format("%06X %s\n", b << 8, v)) end
      f:close()
    end
    if C.escrita then
      local f = io.open(C.escrita.arq, "a")
      for b, v in pairs(ESCR) do f:write(string.format("%06X %s\n", (b << 4) & 0xFFFFFF, v)) end
      f:close()
    end
    out(string.format("fim: %d frames", frame))
    manager.machine:exit()
  end
end)
'''


def compactar_trace(linhas: list[str], max_periodo: int = 16) -> list[str]:
    """Junta laços: um bloco de até `max_periodo` linhas repetido em sequência
    vira o bloco uma vez + '(laço acima repetido N vezes)'."""
    out, i, n = [], 0, len(linhas)
    while i < n:
        melhor = None
        for p in range(1, max_periodo + 1):
            if i + 2 * p > n:
                break
            bloco = linhas[i:i + p]
            reps = 1
            while linhas[i + reps * p:i + (reps + 1) * p] == bloco:
                reps += 1
            if reps >= 3 and (melhor is None or reps * p > melhor[0] * melhor[1]):
                melhor = (reps, p)
        if melhor:
            reps, p = melhor
            out.extend(linhas[i:i + p])
            out.append(f"        (laço de {p} instrução(ões) acima repetido {reps} vezes)")
            i += reps * p
        else:
            out.append(linhas[i])
            i += 1
    return out


INSTR = re.compile(r"^([0-9A-F]{6}): (\S+)\s*(.*)$")
INDIRETO = re.compile(r"\((?:A\d|SP)\)|,[AD]\d|\(A\d[,)]")


def cobertura(trace: Path, destino: Path) -> tuple[int, int, int]:
    """Lê o trace bruto e soma PCs/entradas ao arquivo de cobertura."""
    marcas: dict[int, str] = {}
    if destino.exists():
        for linha in destino.read_text().splitlines():
            if linha and not linha.startswith("#"):
                pc, _, m = linha.partition(" ")
                marcas[int(pc, 16)] = m
    antes = len(marcas)
    pendente = ""
    with trace.open(encoding="utf-8", errors="replace") as f:
        for linha in f:
            m = INSTR.match(linha)
            if not m:
                continue
            pc = int(m.group(1), 16)
            if pendente and marcas.get(pc, "") != "F":
                marcas[pc] = pendente
            else:
                marcas.setdefault(pc, "")
            op, arg = m.group(2).lower(), m.group(3)
            if op in ("jsr", "bsr", "bsr.s", "bsr.w"):
                pendente = "F"
            elif op == "jmp" and INDIRETO.search(arg):
                pendente = "J"
            else:
                pendente = ""
    linhas = [f"{pc:06X} {m}".rstrip() for pc, m in sorted(marcas.items())]
    cab = "# cobertura mdtrace: PC [F=entrada de sub-rotina | J=destino de jmp indireto]"
    destino.write_text("\n".join([cab, *linhas]) + "\n", encoding="utf-8")
    return len(marcas), len(marcas) - antes, sum(1 for v in marcas.values() if v == "F")


def hexa(s: str) -> int:
    return int(s.strip().lstrip("$"), 16)


def lua_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def montar_config(a, trace_arq: str) -> str:
    watch = []
    for w in a.watch or []:
        partes = w.split(":")
        addr = hexa(partes[0])
        n = int(partes[1]) if len(partes) > 1 and partes[1] else 1
        modo = partes[2].lower() if len(partes) > 2 else "w"
        watch.append(f"{{addr={addr}, len={n}, mode={lua_str(modo)}}}")
    bps = []
    for b in a.bp or []:
        addr, _, cond = b.partition(":")
        bps.append(f"{{addr={hexa(addr)}, cond={lua_str(cond or '1')}}}")
    entradas = []
    for item in filter(None, (x.strip() for x in (a.input or "").split(","))):
        botoes, _, resto = item.partition("@")
        ini, _, dur = resto.partition(":")
        campos = ", ".join(lua_str(CAMPOS[b.upper()]) for b in botoes.split("+"))
        entradas.append(f"{{ini={int(ini)}, fim={int(ini) + int(dur or 2)}, campos={{{campos}}}}}")
    ram = []
    for r in a.ram or []:
        addr, _, n = r.partition(":")
        ram.append(f"{{addr={hexa(addr)}, len={int(n or 64)}}}")
    ate = "nil"
    if a.ate:
        botao, intervalo, dur, conds = a.ate.split(":", 3)
        cs = []
        for c in conds.split(","):
            ad, _, v = c.partition("=")
            ad, _, mask = ad.partition("&")
            cs.append(f"{{addr={hexa(ad)}, mask={hexa(mask or 'FF')}, val={hexa(v)}}}")
        ate = (f"{{campo={lua_str(CAMPOS[botao.upper()])}, intervalo={int(intervalo)}, dur={int(dur)}, "
               f"max={a.ate_max}, conds={{{', '.join(cs)}}}}}")
    escreve = []
    for item in a.escreve or []:
        alvos, _, quadro = item.partition("@")
        for par in alvos.split(","):
            ad, _, v = par.partition("=")
            escreve.append(f"{{addr={hexa(ad)}, val={hexa(v)}, largura={1 if len(v.strip().lstrip('$')) <= 2 else 2}, quadro={int(quadro or 1)}}}")
    minimo = []
    for item in a.minimo or []:
        ini, _, fim = item.partition(":")
        minimo.append(f"{{ini={hexa(ini)}, fim={hexa(fim)}}}")
    trace = "nil"
    if a.trace:
        ini, _, fim = a.trace.partition(":")
        trace = f"{{ini={int(ini)}, fim={int(fim or int(ini) + 1)}, arq={lua_str(trace_arq)}}}"
    leitura = "nil"
    if a.leitura:
        ini, fim, arq = a.leitura.split(":", 2)
        arq, _, cond = arq.partition("@")
        se = ""
        if cond:
            ad, _, v = cond.partition("=")
            se = f", se={hexa(ad)}, val={hexa(v)}"
        leitura = f"{{ini={hexa(ini)}, fim={hexa(fim)}, arq={lua_str(str(Path(arq).resolve()))}{se}}}"
    escrita = "nil"
    if a.escrita:
        ini, fim, arq = a.escrita.split(":", 2)
        arq, _, q = arq.partition("@")
        escrita = f"{{ini={hexa(ini)}, fim={hexa(fim)}, arq={lua_str(str(Path(arq).resolve()))}, q={int(q or 0)}}}"
    banco = "nil"
    if a.banco:
        partes = [hexa(x) for x in a.banco.split(":")]
        banco = f"{{origem={partes[0]}, janela={partes[1]}, tam={partes[2] if len(partes) > 2 else 0x80000}}}"
    return (f"CONFIG = {{frames={a.frames}, max={a.max}, sr={'true' if a.sr else 'false'}, watch={{{', '.join(watch)}}}, leitura={leitura}, "
            f"escrita={escrita}, banco={banco}, "
            f"bp={{{', '.join(bps)}}}, input={{{', '.join(entradas)}}}, "
            f"ram={{{', '.join(ram)}}}, trace={trace}, ate={ate}, "
            f"escreve={{{', '.join(escreve)}}}, minimo={{{', '.join(minimo)}}}}}\n")


def main(argv=None):
    p = argparse.ArgumentParser(prog="mdtrace", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("rom")
    p.add_argument("--frames", type=int, default=600)
    p.add_argument("--input")
    p.add_argument("--watch", action="append")
    p.add_argument("--bp", action="append")
    p.add_argument("--max", type=int, default=20)
    p.add_argument("--sr", action="store_true", help="--watch também loga o SR da CPU e o contador HV da VDP "
                   "(máscara de interrupção de quem escreve; linha/coluna da escrita)")
    p.add_argument("--trace", help="FRAME_INICIO:FRAME_FIM")
    p.add_argument("--trace-file", default="trace.log")
    p.add_argument("--ram", action="append")
    p.add_argument("--log")
    p.add_argument("--cobertura", help="arquivo de PCs executados (acumula)")
    p.add_argument("--ate", help="BOTAO:INTERVALO:DURACAO:ADDR=VAL[,ADDR=VAL] (hex)")
    p.add_argument("--escreve", action="append",
                   help="ADDR=VAL[,ADDR=VAL]@QUADRO: grava na RAM (VAL de 2 dígitos = byte, 4 = palavra)")
    p.add_argument("--minimo", action="append", help="INI:FIM: menor endereço escrito na faixa")
    p.add_argument("--leitura", help="INI:FIM:ARQ[@ADDR=VAL]: acrescenta ao ARQ os blocos de 256 bytes lidos na faixa "
                   "(endereço, primeiro quadro e PC); CPU, DMA e Z80. Com @ADDR=VAL, só enquanto a palavra "
                   "da RAM em ADDR valer VAL (ex.: @FF01B4=0010, só no jogo)")
    p.add_argument("--escrita", help="INI:FIM:ARQ[@QUADRO]: acrescenta ao ARQ os blocos de 16 bytes escritos na faixa "
                   "(endereço, primeiro quadro e PC), a partir do QUADRO (pula a limpeza do boot): achar RAM livre")
    p.add_argument("--banco", help="BANCO:JANELA[:TAM] (hex, ex. 400000:080000): ROM com mapeador SSF2, que o MAME "
                   "não liga sozinho; o banco fica mapeado na janela o tempo todo (escritas no mapeador não fazem nada)")
    p.add_argument("--sistema", default="genesis", help="driver do MAME: genesis (EUA, padrão), megadrij (Japão), "
                   "megadriv (Europa). ROM japonesa com trava de região (Alien Soldier original): megadrij")
    p.add_argument("--ate-max", type=int, default=6000, help="frames máximos esperando o --ate")
    a = p.parse_args(argv)
    if a.cobertura and not a.trace:
        a.trace = f"1:{a.frames}"

    if not MAME.exists():
        sys.exit(f"MAME não encontrado em {MAME} (rode ferramentas\\setup.ps1 mame)")
    sys.path.insert(0, str(AQUI))
    from mdtool import ler_rom

    tmp = Path(tempfile.mkdtemp(prefix="mdtrace_"))
    data, _ = ler_rom(a.rom)
    rom = tmp / "rom.bin"
    rom.write_bytes(data)
    trace_arq = str((tmp / "cob.trace") if a.cobertura else Path(a.trace_file).resolve())
    script = tmp / "mdtrace.lua"
    script.write_text(montar_config(a, trace_arq) + LUA, encoding="utf-8")

    cmd = [str(MAME), a.sistema, "-cart", str(rom), "-video", "none", "-sound", "none",
           "-nothrottle", "-skip_gameinfo", "-debug", "-debugger", "none",
           "-seconds_to_run", str((a.frames + (a.ate_max if a.ate else 0)) // 50 + 30),
           "-autoboot_script", str(script),
           "-homepath", str(tmp), "-cfg_directory", str(tmp / "cfg"),
           "-nvram_directory", str(tmp / "nvram")]
    proc = subprocess.run(cmd, cwd=MAME.parent, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    linhas = [l[2:] for l in proc.stdout.splitlines() if l.startswith("@@")]
    if proc.returncode != 0 or not linhas:
        print(proc.stdout[-3000:], proc.stderr[-3000:], sep="\n", file=sys.stderr)
    saida = "\n".join(linhas)
    print(saida)
    if a.cobertura and Path(trace_arq).exists():
        total, novos, entradas = cobertura(Path(trace_arq), Path(a.cobertura))
        Path(trace_arq).unlink()
        print(f"cobertura -> {a.cobertura}: {total} PCs ({novos} novos), {entradas} entradas de sub-rotina")
    elif a.trace and Path(trace_arq).exists():
        bruto = Path(trace_arq).read_text(encoding="utf-8", errors="replace").splitlines()
        enxuto = compactar_trace(bruto)
        Path(trace_arq).write_text("\n".join(enxuto) + "\n", encoding="utf-8")
        print(f"trace -> {trace_arq} ({len(bruto)} instruções, {len(enxuto)} linhas após juntar laços)")
    if a.log:
        Path(a.log).write_text(saida + "\n", encoding="utf-8")
    sys.exit(proc.returncode)


if __name__ == "__main__":
    main()
