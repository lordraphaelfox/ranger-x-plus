#!/usr/bin/env python3
"""mdtest - roda ROMs de Mega Drive sem janela (headless) para testes automáticos.

Usa o núcleo libretro do Genesis Plus GX (ferramentas/bin/libretro/) por ctypes:
sem vídeo na tela, sem som, sem limite de velocidade (milhares de fps).

Como biblioteca (testes em projetos/<jogo>/testes/*.py):

    import sys; sys.path.insert(0, r"...\\ferramentas")
    from mdtest import MD
    md = MD("roms/Jogo.bin")
    md.run(300)                      # 300 frames (5 s NTSC)
    md.press("START", 5)             # segura START por 5 frames
    md.run(120)
    assert md.r8(0xFFFE10) == 3      # lê a RAM do 68000 pelo endereço real
    md.shot("tela.png")              # salva a tela atual
    s = md.save_state(); ...; md.load_state(s)

Linha de comando:

    mdtest.py run ROM [--frames N] [--input "START@300:5,A@400"] [--shot a.png]
                      [--shot-every N --shot-dir D] [--ram FF0000:64] [--watch FFF600:2]

Botões: UP DOWN LEFT RIGHT A B C X Y Z START MODE. Controle 2: prefixo "2:"
(md.run(10, "RIGHT", "2:A") = P1 à direita e P2 no A ao mesmo tempo).
Controle: MD(rom, pad=3) para 3 botões (alguns jogos, como os da EA, se
confundem com o de 6); o padrão (pad=6) é o de 6 botões; pad=0 é o automático do
emulador, que escolhe pelo header da ROM ($190: "J" = 3, "J6" = 6).
"""
from __future__ import annotations

import argparse
import atexit
import ctypes as C
import os
import shutil
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
NUCLEO = AQUI / "bin" / "libretro" / "genesis_plus_gx_libretro.dll"

# --- constantes libretro
ENV_EXPERIMENTAL = 0x10000
ENV_GET_CAN_DUPE = 3
ENV_GET_SYSTEM_DIRECTORY = 9
ENV_SET_PIXEL_FORMAT = 10
ENV_GET_VARIABLE = 15
ENV_GET_SAVE_DIRECTORY = 31
ENV_GET_INPUT_BITMASKS = 51
MEM_SAVE_RAM, MEM_SYSTEM_RAM, MEM_VIDEO_RAM = 0, 2, 3
DEVICE_JOYPAD = 1
PAD3 = (1 << 8) | DEVICE_JOYPAD      # RETRO_DEVICE_SUBCLASS(JOYPAD, 0): MD 3 botões no GPGX
PAD6 = (2 << 8) | DEVICE_JOYPAD      # RETRO_DEVICE_SUBCLASS(JOYPAD, 1): MD 6 botões
JOYPAD_MASK = 256
VRAM_NO_STATE = 0x12425   # deslocamento da VRAM no savestate do GPGX 1.7.x

# Botão do Mega Drive -> id do RetroPad, no mapeamento padrão do Genesis Plus GX
BOTOES = {
    "B": 0, "A": 1, "MODE": 2, "START": 3, "UP": 4, "DOWN": 5, "LEFT": 6,
    "RIGHT": 7, "C": 8, "Y": 9, "X": 10, "Z": 11,
}


class GameInfo(C.Structure):
    _fields_ = [("path", C.c_char_p), ("data", C.c_void_p), ("size", C.c_size_t), ("meta", C.c_char_p)]


class Geometry(C.Structure):
    _fields_ = [("base_width", C.c_uint), ("base_height", C.c_uint), ("max_width", C.c_uint),
                ("max_height", C.c_uint), ("aspect_ratio", C.c_float)]


class Timing(C.Structure):
    _fields_ = [("fps", C.c_double), ("sample_rate", C.c_double)]


class AVInfo(C.Structure):
    _fields_ = [("geometry", Geometry), ("timing", Timing)]


class Variable(C.Structure):
    _fields_ = [("key", C.c_char_p), ("value", C.c_char_p)]


ENV_CB = C.CFUNCTYPE(C.c_bool, C.c_uint, C.c_void_p)
VIDEO_CB = C.CFUNCTYPE(None, C.c_void_p, C.c_uint, C.c_uint, C.c_size_t)
AUDIO_CB = C.CFUNCTYPE(None, C.c_int16, C.c_int16)
AUDIO_BATCH_CB = C.CFUNCTYPE(C.c_size_t, C.c_void_p, C.c_size_t)
POLL_CB = C.CFUNCTYPE(None)
STATE_CB = C.CFUNCTYPE(C.c_int16, C.c_uint, C.c_uint, C.c_uint, C.c_uint)

_instancia = None  # o núcleo é global: uma ROM por processo


class _Silencio:
    """Redireciona stdout/stderr do processo (nível de fd, pega o printf do C)."""

    def __init__(self):
        sys.stdout.flush(); sys.stderr.flush()
        self.salvos = [os.dup(1), os.dup(2)]
        nulo = os.open(os.devnull, os.O_WRONLY)
        os.dup2(nulo, 1); os.dup2(nulo, 2); os.close(nulo)

    def fim(self):
        C.cdll.msvcrt.fflush(None) if os.name == "nt" else None
        os.dup2(self.salvos[0], 1); os.dup2(self.salvos[1], 2)
        for fd in self.salvos:
            os.close(fd)


class MD:
    """Um Mega Drive headless. Só pode haver um por processo (limite do libretro)."""

    def __init__(self, rom: str | Path, opcoes: dict[str, str] | None = None, nucleo: Path = NUCLEO,
                 pad: int = 6):
        global _instancia
        if _instancia is not None:
            raise RuntimeError("Já existe um MD aberto neste processo; use md.reset() ou outro processo.")
        if not Path(nucleo).exists():
            raise FileNotFoundError(f"Núcleo não encontrado: {nucleo} (rode ferramentas\\setup.ps1)")
        sys.path.insert(0, str(AQUI))
        from mdtool import ler_rom  # aceita .zip/.smd

        self.rom_bytes, self.rom_nome = ler_rom(rom)
        opcoes = dict(opcoes or {})
        oc = os.environ.get("MD_OC")                # MD_OC=400: CPU Speed (overclock) do Genesis Plus GX
        if oc:
            for k in ("genesis_plus_gx_overclock", "genesis_plus_gx_wide_overclock"):
                opcoes.setdefault(k, oc.rstrip("%"))
        self.opcoes = {k.encode(): v.encode() for k, v in opcoes.items()}
        self.frame = 0
        self.botoes: set[tuple[int, int]] = set()   # (porta, id do RetroPad)
        self._fmt = 2  # RGB565 até o núcleo dizer outra coisa
        self._video = None  # (bytes, w, h, pitch)
        self._tmp = tempfile.mkdtemp(prefix="mdtest_")
        # A pasta leva uma cópia da ROM: sem apagar, os testes deixaram 140 GB no %TEMP%
        # (dez/2026). close() apaga; o atexit cobre quem sai sem chamar close().
        atexit.register(shutil.rmtree, self._tmp, True)
        self._dir = self._tmp.encode()

        self.lib = C.CDLL(str(nucleo))
        L = self.lib
        L.retro_get_memory_data.restype = C.c_void_p
        L.retro_get_memory_size.restype = C.c_size_t
        L.retro_serialize_size.restype = C.c_size_t
        L.retro_serialize.restype = C.c_bool
        L.retro_serialize.argtypes = [C.c_void_p, C.c_size_t]
        L.retro_unserialize.restype = C.c_bool
        L.retro_unserialize.argtypes = [C.c_void_p, C.c_size_t]
        L.retro_load_game.restype = C.c_bool
        L.retro_load_game.argtypes = [C.POINTER(GameInfo)]

        # Guardar referências: se o GC levar os callbacks, o processo cai.
        self._cbs = [ENV_CB(self._env), VIDEO_CB(self._video_cb), AUDIO_CB(lambda l, r: None),
                     AUDIO_BATCH_CB(lambda d, n: n), POLL_CB(lambda: None), STATE_CB(self._state)]
        mudo = _Silencio()  # o núcleo imprime caminhos de BIOS no stdout ao carregar
        L.retro_set_environment(self._cbs[0])
        L.retro_init()
        L.retro_set_video_refresh(self._cbs[1])
        L.retro_set_audio_sample(self._cbs[2])
        L.retro_set_audio_sample_batch(self._cbs[3])
        L.retro_set_input_poll(self._cbs[4])
        L.retro_set_input_state(self._cbs[5])

        ext = Path(self.rom_nome).suffix.lower()
        nome = "rom" + (ext if ext in (".bin", ".gen", ".md", ".32x") else ".bin")
        self._rom_path = os.path.join(self._tmp, nome)
        Path(self._rom_path).write_bytes(self.rom_bytes)
        self._rom_buf = C.create_string_buffer(self.rom_bytes, len(self.rom_bytes))
        info = GameInfo(self._rom_path.encode(), C.cast(self._rom_buf, C.c_void_p), len(self.rom_bytes), None)
        ok = L.retro_load_game(C.byref(info))
        mudo.fim()
        if not ok:
            raise RuntimeError("O núcleo recusou a ROM")
        for porta in (0, 1):
            L.retro_set_controller_port_device(porta, {3: PAD3, 0: DEVICE_JOYPAD}.get(pad, PAD6))
        av = AVInfo()
        L.retro_get_system_av_info(C.byref(av))
        self.fps = av.timing.fps
        _instancia = self

    # ----------------------------------------------------------- callbacks
    def _env(self, cmd, data):
        cmd &= ~ENV_EXPERIMENTAL
        if cmd == ENV_SET_PIXEL_FORMAT:
            fmt = C.cast(data, C.POINTER(C.c_int)).contents.value
            if fmt in (0, 1, 2):
                self._fmt = fmt
                return True
            return False
        if cmd in (ENV_GET_SYSTEM_DIRECTORY, ENV_GET_SAVE_DIRECTORY):
            C.cast(data, C.POINTER(C.c_char_p))[0] = self._dir
            return True
        if cmd == ENV_GET_CAN_DUPE:
            C.cast(data, C.POINTER(C.c_bool))[0] = True
            return True
        if cmd == ENV_GET_INPUT_BITMASKS:
            return True
        if cmd == ENV_GET_VARIABLE:
            v = C.cast(data, C.POINTER(Variable)).contents
            if v.key in self.opcoes:
                v.value = self.opcoes[v.key]
                return True
            v.value = None      # o Wide lê value mesmo com False: sem isto herda a opção anterior
            return False
        return False

    def _video_cb(self, data, w, h, pitch):
        if data:  # data nulo = frame repetido
            self._video = (C.string_at(data, pitch * h), w, h, pitch)

    def _state(self, port, device, index, id_):
        if port > 1 or (device & 0xFF) != DEVICE_JOYPAD:
            return 0
        if id_ == JOYPAD_MASK:
            m = 0
            for p, b in self.botoes:
                if p == port:
                    m |= 1 << b
            return m
        return 1 if (port, id_) in self.botoes else 0

    @staticmethod
    def _botao(nome: str) -> tuple[int, int]:
        nome = nome.upper()
        if nome.startswith("2:"):
            return 1, BOTOES[nome[2:]]
        return 0, BOTOES[nome.removeprefix("1:")]

    # ----------------------------------------------------------- execução
    def run(self, frames: int = 1, *botoes: str) -> "MD":
        """Avança N frames segurando os botões dados (soltos ao final)."""
        self.botoes = {self._botao(b) for b in botoes}
        for _ in range(frames):
            self.lib.retro_run()
            self.frame += 1
        self.botoes = set()
        return self

    def press(self, botao: str | list[str], frames: int = 2, depois: int = 1) -> "MD":
        """Aperta botão(ões) por N frames e solta por `depois` frames."""
        bs = [botao] if isinstance(botao, str) else botao
        self.run(frames, *bs)
        return self.run(depois)

    def run_until(self, cond, max_frames: int = 3600, *botoes: str) -> int:
        """Roda até cond(md) ser verdadeira; devolve o frame ou levanta TimeoutError."""
        for _ in range(max_frames):
            if cond(self):
                return self.frame
            self.run(1, *botoes)
        raise TimeoutError(f"condição não ocorreu em {max_frames} frames (frame {self.frame})")

    def press_until(self, cond, botao: str = "START", max_frames: int = 1800) -> int:
        """Aperta e solta o botão repetidamente até cond(md). Segurar direto não
        serve: os jogos costumam reagir à borda (apertou agora), não ao botão preso."""
        inicio = self.frame
        while self.frame - inicio < max_frames:
            if cond(self):
                return self.frame
            self.press(botao, 2, 8)
        raise TimeoutError(f"condição não ocorreu em {max_frames} frames (frame {self.frame})")

    def reset(self) -> "MD":
        self.lib.retro_reset()
        return self

    def seconds(self, s: float, *botoes: str) -> "MD":
        return self.run(round(s * self.fps), *botoes)

    # ----------------------------------------------------------- memória
    def _mem(self, tipo):
        p, n = self.lib.retro_get_memory_data(tipo), self.lib.retro_get_memory_size(tipo)
        if not p or not n:
            raise RuntimeError(f"memória {tipo} indisponível")
        return p, n

    def ram(self) -> bytes:
        """Os 64 KiB da RAM do 68000 ($FF0000-$FFFFFF), na ordem real dos bytes.
        (O Genesis Plus GX guarda a RAM com os bytes de cada palavra trocados.)"""
        p, n = self._mem(MEM_SYSTEM_RAM)
        raw = C.string_at(p, n)
        out = bytearray(n)
        out[0::2], out[1::2] = raw[1::2], raw[0::2]
        return bytes(out)

    def vram(self) -> bytes:
        """Os 64 KiB da VRAM, na ordem real dos bytes. O núcleo não expõe a VRAM
        pela API; ela é lida do savestate (layout do Genesis Plus GX 1.7.x:
        work RAM, Z80 RAM, cache da SAT, VRAM, CRAM, VSRAM)."""
        st = self.save_state()
        if not st.startswith(b"GENPLUS-GX 1.7"):
            raise RuntimeError("layout de savestate desconhecido: " + st[:16].decode(errors="replace"))
        raw = st[VRAM_NO_STATE:VRAM_NO_STATE + 0x10000]
        out = bytearray(0x10000)
        out[0::2], out[1::2] = raw[1::2], raw[0::2]
        return bytes(out)

    def cram(self) -> list[int]:
        """As 64 cores da CRAM (palavras 0000BBB0GGG0RRR0), lidas do savestate."""
        st = self.save_state()
        raw = st[VRAM_NO_STATE + 0x10000:VRAM_NO_STATE + 0x10080]
        return [raw[i] | raw[i + 1] << 8 for i in range(0, 128, 2)]

    @staticmethod
    def _off(addr: int) -> int:
        return addr & 0xFFFF

    def r8(self, addr: int) -> int:
        p, _ = self._mem(MEM_SYSTEM_RAM)
        return C.c_uint8.from_address(p + (self._off(addr) ^ 1)).value

    def r16(self, addr: int) -> int:
        return (self.r8(addr) << 8) | self.r8(addr + 1)

    def r32(self, addr: int) -> int:
        return (self.r16(addr) << 16) | self.r16(addr + 2)

    def read(self, addr: int, n: int) -> bytes:
        return bytes(self.r8(addr + i) for i in range(n))

    def w8(self, addr: int, valor: int) -> None:
        p, _ = self._mem(MEM_SYSTEM_RAM)
        C.c_uint8.from_address(p + (self._off(addr) ^ 1)).value = valor & 0xFF

    def w16(self, addr: int, valor: int) -> None:
        self.w8(addr, valor >> 8)
        self.w8(addr + 1, valor)

    def write(self, addr: int, dados: bytes) -> None:
        """Escreve um bloco na RAM do 68000 (endereço real, ex. 0xFF0000)."""
        p, n = self._mem(MEM_SYSTEM_RAM)
        buf = (C.c_ubyte * n).from_address(p)
        base = addr & 0xFFFF
        for i, b in enumerate(dados):
            buf[(base + i) ^ 1] = b

    def sram(self) -> bytes:
        p, n = self.lib.retro_get_memory_data(MEM_SAVE_RAM), self.lib.retro_get_memory_size(MEM_SAVE_RAM)
        return C.string_at(p, n) if p and n else b""

    def load_sram(self, dados: bytes) -> "MD":
        """Carrega a SRAM do cartucho (como ligar o console com um save). Só antes
        do primeiro run(): depois disso o núcleo informa só a parte já usada."""
        p, n = self._mem(MEM_SAVE_RAM)
        if self.frame:
            raise RuntimeError("load_sram só antes do primeiro run()")
        C.memmove(p, bytes(dados), min(n, len(dados)))
        return self

    # ----------------------------------------------------------- estados
    def save_state(self) -> bytes:
        n = self.lib.retro_serialize_size()
        buf = C.create_string_buffer(n)
        if not self.lib.retro_serialize(buf, n):
            raise RuntimeError("falha ao salvar estado")
        return buf.raw

    def load_state(self, s: bytes) -> "MD":
        buf = C.create_string_buffer(s, len(s))
        if not self.lib.retro_unserialize(buf, len(s)):
            raise RuntimeError("falha ao carregar estado")
        return self

    # ----------------------------------------------------------- vídeo
    def image(self):
        """Tela atual como PIL.Image RGB."""
        from PIL import Image
        if self._video is None:
            raise RuntimeError("nenhum frame ainda; rode md.run() antes")
        data, w, h, pitch = self._video
        if self._fmt == 1:  # XRGB8888
            return Image.frombuffer("RGBX", (w, h), data, "raw", "BGRX", pitch, 1).convert("RGB")
        modo = "BGR;16" if self._fmt == 2 else "BGR;15"
        return Image.frombuffer("RGB", (w, h), data, "raw", modo, pitch, 1)

    def shot(self, caminho: str | Path, escala: int = 1) -> Path:
        img = self.image()
        if escala > 1:
            from PIL import Image
            img = img.resize((img.width * escala, img.height * escala), Image.NEAREST)
        caminho = Path(caminho)
        caminho.parent.mkdir(parents=True, exist_ok=True)
        img.save(caminho)
        return caminho

    def screen_hash(self) -> str:
        """Hash da tela, para comparar frames (ex.: tela travada, mudou de cena)."""
        import hashlib
        return hashlib.sha1(self.image().tobytes()).hexdigest()[:12]

    def close(self):
        global _instancia
        self.lib.retro_unload_game()
        self.lib.retro_deinit()
        _instancia = None
        shutil.rmtree(self._tmp, ignore_errors=True)


# ----------------------------------------------------------------- CLI

def _num(s: str) -> int:
    """Endereços sempre em hexadecimal: FF0000, $FF0000 ou 0xFF0000."""
    s = s.strip().lstrip("$")
    return int(s, 16)


def _parse_input(spec: str) -> dict[int, tuple[list[str], int]]:
    """'START@300:5,A+B@400' -> {300: (['START'], 5), 400: (['A','B'], 2)}"""
    eventos = {}
    for item in filter(None, (x.strip() for x in spec.split(","))):
        botoes, _, resto = item.partition("@")
        frame, _, dur = resto.partition(":")
        eventos[int(frame)] = (botoes.upper().split("+"), int(dur or 2))
    return eventos


def cmd_run(a):
    md = MD(a.rom, pad=a.pad)
    eventos = _parse_input(a.input or "")
    watch = []
    for w in a.watch or []:
        addr, _, n = w.partition(":")
        watch.append((_num(addr), int(n or 1)))
    ultimo = {}
    segurando, ate = [], -1
    for f in range(a.frames):
        if f in eventos:
            segurando, dur = eventos[f]
            ate = f + dur
        md.run(1, *(segurando if f < ate else []))
        for addr, n in watch:
            v = md.read(addr, n).hex().upper()
            if ultimo.get(addr) != v:
                print(f"frame {md.frame:>6}  ${addr:06X} = {v}")
                ultimo[addr] = v
        if a.shot_every and md.frame % a.shot_every == 0:
            md.shot(Path(a.shot_dir) / f"f{md.frame:06d}.png", a.escala)
    print(f"{md.frame} frames rodados ({md.frame / md.fps:.1f} s de jogo a {md.fps:.2f} fps)")
    for r in a.ram or []:
        addr, _, n = r.partition(":")
        addr, n = _num(addr), int(n or "64")
        dados = md.read(addr, n)
        for i in range(0, n, 16):
            print(f"${addr + i:06X}  {dados[i:i + 16].hex(' ').upper()}")
    if a.shot:
        print(f"tela -> {md.shot(a.shot, a.escala)}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="mdtest", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("run", help="roda a ROM headless")
    x.add_argument("rom")
    x.add_argument("--pad", type=int, default=6, choices=(0, 3, 6), help="controle de 3 ou 6 botões; 0 = automático, pelo header da ROM")
    x.add_argument("--frames", type=int, default=600)
    x.add_argument("--input", help='ex.: "START@300:5,A+B@400:10"')
    x.add_argument("--shot", help="PNG da tela no fim")
    x.add_argument("--shot-every", type=int, help="PNG a cada N frames")
    x.add_argument("--shot-dir", default="shots")
    x.add_argument("--escala", type=int, default=1)
    x.add_argument("--ram", action="append", help="dump no fim: ENDERECO:BYTES (hex), ex. FF0000:64")
    x.add_argument("--watch", action="append", help="imprime quando muda: ENDERECO:BYTES")
    x.set_defaults(f=cmd_run)
    a = p.parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    main()
