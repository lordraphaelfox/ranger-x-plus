"""mdmame - o MAME com a mesma interface do mdtest (run, r8, w16, ram, vram...), sem janela e sem debugger.

Serve para conferir num segundo emulador o que o Genesis Plus GX talvez perdoe, com os mesmos scripts de teste:
    from mdmame import MDMame
    with MDMame(rom, sram=bytes_da_sram) as md:          # pad=3 para o controle de 3 botões
        md.run(60, "X", "2:C"); md.r16(0xFF1234); md.vram()
Dois controles de 6 botões (X Y Z MODE) ou de 3. Sem savestate. Cerca de 10x tempo real.
Um script Lua lê os comandos da entrada padrão entre um quadro e outro.
"""
import shutil
import subprocess
import tempfile
from pathlib import Path

MAME = Path(__file__).parent / "bin" / "mame" / "mame.exe"
BOTOES = ("UP", "DOWN", "LEFT", "RIGHT", "A", "B", "C", "START", "X", "Y", "Z", "MODE")
LUA = r'''
local TIPO = "@TIPO@"
local cpu = manager.machine.devices[":maincpu"]
local mem = cpu.spaces["program"]
local vdp = manager.machine.devices[":gen_vdp"]
local N = {"Up","Down","Left","Right","A","B","C","Start","X","Y","Z","Mode"}
local falta = 0
local function responde(s) io.write("@@", s, "\n"); io.flush() end
local function campos(j) return manager.machine.ioport.ports[":ctrl"..j..":"..TIPO..":PAD"].fields end
local function hex(f, n) local t = {}; for i = 0, n-1 do t[#t+1] = f(i) end; return table.concat(t) end
local function item(nome) return emu.item(vdp.items["0/"..nome]) end
local primeiro = true
emu.register_frame_done(function()
  if primeiro then primeiro = false; responde("pronto") end
  if falta > 0 then falta = falta - 1; if falta > 0 then return end; responde("ok") end
  while true do
    local l = io.read("l")
    if not l or l == "q" then manager.machine:exit(); return end
    local c, a, b = l:match("^(%a) ?(%x*) ?(%x*)")
    a, b = tonumber(a, 16), tonumber(b, 16)
    if c == "g" then
      for j = 1, 2 do local f = campos(j)
        for i, n in ipairs(N) do local k = f["P"..j.." "..n]
          if k then k:set_value((b >> ((j-1)*12 + i-1)) & 1) end end end
      falta = a; return
    elseif c == "r" then responde(hex(function(i) return string.format("%02X", mem:read_u8(a+i)) end, b))
    elseif c == "w" then mem:write_u8(a, b); responde("ok")
    elseif c == "v" then local m = item("m_vram"); responde(hex(function(i) return string.format("%04X", m:read(i)) end, 0x8000))
    elseif c == "c" then local m = item("m_cram"); responde(hex(function(i) return string.format("%04X", m:read(i)) end, 0x40))
    elseif c == "p" then responde(string.format("%08X", cpu.state["CURPC"].value)) end
  end
end)
'''


class MDMame:
    def __init__(self, rom, sram=None, pad=6):
        self.frame, self.tmp = 0, Path(tempfile.mkdtemp(prefix="mdmame_"))
        tipo = "md6button" if pad == 6 else "mdpad"
        (self.tmp / "rom.bin").write_bytes(Path(rom).read_bytes())
        (self.tmp / "s.lua").write_text(LUA.replace("@TIPO@", tipo))
        if sram:
            (self.tmp / "nv/genesis").mkdir(parents=True)
            # SRAM de 8 bits (bytes ímpares): o arquivo do MAME troca os bytes de cada palavra, então vai nos dois
            (self.tmp / "nv/genesis/rom.nv").write_bytes(bytes(b for i in range(1, len(sram), 2) for b in (sram[i],) * 2))
        self.p = subprocess.Popen(
            [str(MAME), "genesis", "-ctrl1", tipo, "-ctrl2", tipo, "-cart", str(self.tmp / "rom.bin"), "-video", "none",
             "-sound", "none", "-nothrottle", "-skip_gameinfo", "-homepath", str(self.tmp), "-cfg_directory",
             str(self.tmp / "cfg"), "-nvram_directory", str(self.tmp / "nv"), "-autoboot_script", str(self.tmp / "s.lua")],
            cwd=MAME.parent, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self._le()

    def _le(self):
        for li in self.p.stdout:
            if li.startswith("@@"):
                return li[2:].strip()
        raise RuntimeError("o MAME saiu")

    def _cmd(self, s):
        self.p.stdin.write(s + "\n")
        self.p.stdin.flush()
        return self._le()

    def run(self, frames=1, *botoes):
        m = 0
        for b in botoes:
            j, n = (1, b[2:]) if b.startswith("2:") else (0, b)
            m |= 1 << (BOTOES.index(n) + 12 * j)
        if frames > 0:
            self._cmd(f"g {frames:X} {m:X}")
            self.frame += frames
        return self

    def press_until(self, cond, botao="START", max_frames=1800):
        ini = self.frame
        while not cond(self):
            if self.frame - ini > max_frames:
                raise TimeoutError(f"condição não ocorreu em {max_frames} frames (frame {self.frame})")
            self.run(3, botao).run(9)
        return self.frame

    def read(self, addr, n):
        return bytes.fromhex(self._cmd(f"r {addr & 0xFFFFFF:X} {n:X}"))

    def r8(self, a): return self.read(a, 1)[0]
    def r16(self, a): return int.from_bytes(self.read(a, 2), "big")
    def r32(self, a): return int.from_bytes(self.read(a, 4), "big")
    def ram(self): return self.read(0xFF0000, 0x10000)

    def write(self, addr, dados):
        for i, b in enumerate(dados):
            self._cmd(f"w {addr + i & 0xFFFFFF:X} {b:X}")

    def w8(self, a, v): self.write(a, bytes([v & 0xFF]))
    def w16(self, a, v): self.write(a, (v & 0xFFFF).to_bytes(2, "big"))
    def vram(self): return bytes.fromhex(self._cmd("v"))

    def cram(self):
        s = self._cmd("c")
        return [int(s[i:i + 4], 16) for i in range(0, 256, 4)]

    def pc(self): return int(self._cmd("p"), 16)

    def close(self):
        if self.p.poll() is None:
            try:
                self.p.stdin.write("q\n")
                self.p.stdin.flush()
                self.p.wait(20)
            except (OSError, subprocess.TimeoutExpired):
                self.p.kill()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def __enter__(self): return self
    def __exit__(self, *_): self.close()
