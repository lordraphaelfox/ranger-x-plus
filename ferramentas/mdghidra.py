#!/usr/bin/env python3
"""mdghidra - Ghidra sem janela (PyGhidra) para engenharia reversa de ROM de MD.

    mdghidra.py JOGO importar              cria projetos/<JOGO>/ghidra/, importa a ROM
                                           do projeto.ini e analisa
    mdghidra.py JOGO funcs [FILTRO]        lista funções (endereço, tamanho, nome)
    mdghidra.py JOGO decomp ALVO           pseudo-C da função que contém ALVO
    mdghidra.py JOGO dis ALVO [N]          disassembly com rótulos (N instruções, padrão 40)
    mdghidra.py JOGO xrefs ALVO            quem referencia ALVO (código, dados, RAM)
    mdghidra.py JOGO chama ALVO            funções que a função ALVO chama
    mdghidra.py JOGO funcao ADDR [NOME]    cria função em ADDR (código que a análise não achou)
    mdghidra.py JOGO renomear ALVO NOME    renomeia função, ou cria/renomeia rótulo (ROM ou RAM)
    mdghidra.py JOGO comentar ALVO TEXTO   comentário de linha
    mdghidra.py JOGO simbolos [ARQ]        exporta os nomes dados por você como "Nome equ $ADDR"
                                           (padrão: projetos/<JOGO>/patch/simbolos.inc)
    mdghidra.py JOGO lote ARQ|-            vários comandos, um por linha (uma JVM só)
    mdghidra.py JOGO servidor              deixa o projeto aberto; os comandos acima passam a
                                           responder em ~0,1 s em vez de ~15 s
    mdghidra.py JOGO parar                 encerra o servidor

JOGO é o nome da pasta em projetos/ (ou um caminho). ALVO é endereço ($3348,
0x3348, FFFE12) ou nome de função/rótulo. Endereços de RAM aceitam a forma
curta ($FFFE12); o Ghidra guarda os acessos .w como $FFFFFE12 e ambos valem.
"""
from __future__ import annotations

import configparser
import io
import json
import shlex
import socket
import socketserver
import sys
from contextlib import redirect_stdout
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
GHIDRA = AQUI / "bin" / "ghidra" / "ghidra_12.2_PUBLIC"
LOADER = "Sega Mega Drive / Genesis Loader"


# ---------------------------------------------------------------- projeto

def pasta_jogo(jogo: str) -> Path:
    p = Path(jogo)
    if not p.is_dir():
        p = RAIZ / "projetos" / jogo
    if not p.is_dir():
        sys.exit(f"projeto não encontrado: {jogo}")
    return p.resolve()


def rom_do_projeto(pasta: Path) -> Path:
    ini = pasta / "projeto.ini"
    cfg = configparser.ConfigParser(inline_comment_prefixes=(";", "#"))
    cfg.read(ini, encoding="utf-8")
    if not cfg.has_option("rom", "base"):
        sys.exit(f"{ini}: falta [rom] base = roms/...")
    return RAIZ / cfg["rom"]["base"]


def desligar_noreturn(prog):
    """O analisador de "funções que não retornam" erra muito em jogo de 68000
    (marca rotinas com rts e apaga o código depois da chamada). Desliga."""
    from ghidra.program.model.listing import Program
    with_tx = prog.startTransaction("opções de análise")
    try:
        prog.getOptions(Program.ANALYSIS_PROPERTIES).setBoolean("Non-Returning Functions - Discovered", False)
    finally:
        prog.endTransaction(with_tx, True)


def arq_servidor(pasta: Path) -> Path:
    return pasta / "ghidra" / ".servidor"


# ---------------------------------------------------------------- cliente

def via_servidor(pasta: Path, args: list[str]) -> bool:
    """Se houver servidor de pé, manda o comando e imprime a resposta."""
    marca = arq_servidor(pasta)
    if not marca.exists():
        return False
    porta = int(marca.read_text())
    try:
        with socket.create_connection(("127.0.0.1", porta), timeout=3) as s:
            s.settimeout(None)
            s.sendall(json.dumps(args).encode() + b"\n")
            dados = b""
            while chunk := s.recv(65536):
                dados += chunk
    except OSError:
        marca.unlink(missing_ok=True)
        return False
    sys.stdout.write(dados.decode("utf-8"))
    return True


# ---------------------------------------------------------------- Ghidra

class Sessao:
    def __init__(self, pasta: Path):
        import pyghidra
        if not pyghidra.started():
            pyghidra.start(install_dir=GHIDRA)
        self.pg = pyghidra
        self.pasta = pasta
        self.dir = pasta / "ghidra"
        self.nome = pasta.name
        self.proj = None
        self.prog = None
        self.consumer = None
        self._decomp = None

    # abre/fecha
    def abrir(self, criar=False):
        self.dir.mkdir(exist_ok=True)
        self.proj = self.pg.open_project(str(self.dir), self.nome, create=criar)
        arquivos = list(self.proj.getProjectData().getRootFolder().getFiles())
        if arquivos:
            self.prog, self.consumer = self.pg.consume_program(self.proj, arquivos[0].getPathname())

    def fechar(self):
        if self._decomp:
            self._decomp.dispose()
        if self.prog:
            self.prog.release(self.consumer)
        if self.proj:
            self.proj.close()

    def salvar(self, motivo):
        self.prog.save(motivo, self.pg.task_monitor())

    def exige_prog(self):
        if not self.prog:
            raise SystemExit("projeto sem programa: rode 'importar' primeiro")

    # endereços
    def addr(self, alvo: str):
        """Endereço (hex), nome de símbolo ou Nome+$desloc -> Address."""
        self.exige_prog()
        if "+" in alvo:
            base, _, desl = alvo.partition("+")
            return self.addr(base).add(int(desl.strip().lstrip("$").removeprefix("0x"), 16))
        st = self.prog.getSymbolTable()
        simb = list(st.getGlobalSymbols(alvo))
        if simb:
            return simb[0].getAddress()
        f = self._funcao_por_nome(alvo)
        if f:
            return f.getEntryPoint()
        s = alvo.strip().lstrip("$")
        if s.lower().startswith("0x"):
            s = s[2:]
        try:
            v = int(s, 16)
        except ValueError:
            raise SystemExit(f"não é endereço nem símbolo conhecido: {alvo}")
        return self.prog.getAddressFactory().getDefaultAddressSpace().getAddress(v)

    def aliases(self, a):
        """RAM: $FFxxxx e $FFFFxxxx são o mesmo lugar (acesso .w estende o sinal)."""
        v = a.getOffset()
        esp = a.getAddressSpace()
        out = [a]
        if 0xFF0000 <= v <= 0xFFFFFF:
            out.append(esp.getAddress(0xFFFF0000 | (v & 0xFFFF)))
        elif 0xFFFF0000 <= v <= 0xFFFFFFFF:
            out.append(esp.getAddress(0xFF0000 | (v & 0xFFFF)))
        return out

    def _funcao_por_nome(self, nome):
        for f in self.prog.getFunctionManager().getFunctions(True):
            if f.getName() == nome:
                return f
        return None

    def funcao_em(self, a):
        return self.prog.getFunctionManager().getFunctionContaining(a)

    def nome_em(self, a):
        f = self.funcao_em(a)
        if f:
            return f.getName() + (f"+{a.subtract(f.getEntryPoint()):X}" if a != f.getEntryPoint() else "")
        s = self.prog.getSymbolTable().getPrimarySymbol(a)
        return s.getName() if s else ""

    # ------------------------------------------------------------ comandos
    def cmd_importar(self, *_):
        from java.io import File  # noqa: F401
        from ghidra.app.util.opinion import LoaderService
        if self.prog:
            print("o projeto já tem a ROM importada")
            return
        rom = rom_do_projeto(self.pasta)
        ldr = next(l for l in LoaderService.getAllLoaders() if str(l.getName()) == LOADER).getClass()
        with self.pg.program_loader().source(str(rom)).project(self.proj) \
                .projectFolderPath("/").loaders(ldr).load() as res:
            res.save(self.pg.task_monitor())
        arquivos = list(self.proj.getProjectData().getRootFolder().getFiles())
        self.prog, self.consumer = self.pg.consume_program(self.proj, arquivos[0].getPathname())
        print(f"importado: {rom.name} ({self.prog.getLanguageID()})")
        desligar_noreturn(self.prog)
        self.pg.analyze(self.prog)
        self.salvar("análise inicial")
        print(f"análise: {self.prog.getFunctionManager().getFunctionCount()} funções")

    def cmd_funcs(self, filtro=""):
        self.exige_prog()
        n = 0
        for f in self.prog.getFunctionManager().getFunctions(True):
            if filtro.lower() in f.getName().lower():
                print(f"${f.getEntryPoint().getOffset():06X} {f.getBody().getNumAddresses():6d}  {f.getName()}")
                n += 1
        print(f"({n} funções)")

    def decompilador(self):
        if not self._decomp:
            from ghidra.app.decompiler import DecompInterface
            self._decomp = DecompInterface()
            self._decomp.openProgram(self.prog)
        return self._decomp

    def cmd_decomp(self, alvo):
        a = self.addr(alvo)
        f = self.funcao_em(a)
        if not f:
            raise SystemExit(f"nenhuma função contém {alvo} (crie com: funcao {alvo})")
        r = self.decompilador().decompileFunction(f, 60, self.pg.task_monitor())
        if not r.decompileCompleted():
            raise SystemExit(f"falhou: {r.getErrorMessage()}")
        print(f"// {f.getName()} @ ${f.getEntryPoint().getOffset():06X}")
        print(r.getDecompiledFunction().getC())

    def cmd_dis(self, alvo, n="40"):
        a = self.addr(alvo)
        listing = self.prog.getListing()
        it = listing.getCodeUnits(a, True)
        for _ in range(int(n)):
            if not it.hasNext():
                break
            cu = it.next()
            ca = cu.getAddress()
            for s in self.prog.getSymbolTable().getSymbols(ca):
                print(f"{s.getName()}:")
            refs = [self.nome_em(r.getToAddress()) for r in cu.getReferencesFrom()
                    if not r.getToAddress().isStackAddress()]
            refs = [r for r in refs if r]
            com = cu.getComment(0) if hasattr(cu, "getComment") else None  # EOL
            extra = ("  ; -> " + ", ".join(refs) if refs else "") + (f"  ; {com}" if com else "")
            print(f"  ${ca.getOffset():06X}  {cu.toString():<36}{extra}")

    def cmd_xrefs(self, alvo):
        rm = self.prog.getReferenceManager()
        n = 0
        for a in self.aliases(self.addr(alvo)):
            for r in rm.getReferencesTo(a):
                de = r.getFromAddress()
                ins = self.prog.getListing().getCodeUnitAt(de)
                print(f"  ${de.getOffset():06X}  {str(r.getReferenceType()):<16} {self.nome_em(de):<28} {ins or ''}")
                n += 1
        print(f"({n} referências)")

    def cmd_faixa(self, ini, fim):
        """Todas as referências conhecidas para endereços entre INI e FIM (RAM ou ROM)."""
        from ghidra.program.model.address import AddressSet
        rm = self.prog.getReferenceManager()
        a0, a1 = self.addr(ini), self.addr(fim)
        conjunto = AddressSet()
        for x, y in zip(self.aliases(a0), self.aliases(a1)):
            conjunto.add(x, y)
        n = 0
        it = rm.getReferenceDestinationIterator(conjunto, True)
        while it.hasNext():
            dest = it.next()
            for r in rm.getReferencesTo(dest):
                de = r.getFromAddress()
                print(f"  ${dest.getOffset() & 0xFFFFFF:06X} <- ${de.getOffset():06X} {str(r.getReferenceType()):<12} {self.nome_em(de)}")
                n += 1
        print(f"({n} referências)")

    def cmd_chama(self, alvo):
        f = self.funcao_em(self.addr(alvo))
        if not f:
            raise SystemExit(f"nenhuma função contém {alvo}")
        for g in sorted(f.getCalledFunctions(self.pg.task_monitor()), key=lambda g: g.getEntryPoint().getOffset()):
            print(f"  ${g.getEntryPoint().getOffset():06X}  {g.getName()}")

    def cmd_funcao(self, alvo, nome=None):
        from ghidra.app.cmd.disassemble import DisassembleCommand
        from ghidra.app.cmd.function import CreateFunctionCmd
        from ghidra.program.model.symbol import SourceType
        a = self.addr(alvo)
        with self.pg.transaction(self.prog, "criar função"):
            DisassembleCommand(a, None, True).applyTo(self.prog, self.pg.task_monitor())
            CreateFunctionCmd(a).applyTo(self.prog, self.pg.task_monitor())
            f = self.prog.getFunctionManager().getFunctionAt(a)
            if f and nome:
                f.setName(nome, SourceType.USER_DEFINED)
        self.salvar("criar função")
        print(f"função em ${a.getOffset():06X}: {f.getName() if f else 'NÃO criada'}")

    def cmd_renomear(self, alvo, nome):
        from ghidra.program.model.symbol import SourceType
        a = self.addr(alvo)
        with self.pg.transaction(self.prog, "renomear"):
            f = self.prog.getFunctionManager().getFunctionAt(a)
            if f:
                f.setName(nome, SourceType.USER_DEFINED)
                tipo = "função"
            else:
                st = self.prog.getSymbolTable()
                for x in self.aliases(a):   # RAM: nomeia as duas formas
                    s = st.getPrimarySymbol(x)
                    if s and s.getSource() != SourceType.DEFAULT:
                        st.createLabel(x, nome, SourceType.USER_DEFINED).setPrimary()
                    else:
                        st.createLabel(x, nome, SourceType.USER_DEFINED)
                tipo = "rótulo"
        self.salvar("renomear")
        print(f"{tipo} ${a.getOffset():06X} -> {nome}")

    def cmd_comentar(self, alvo, *texto):
        a = self.addr(alvo)
        with self.pg.transaction(self.prog, "comentar"):
            try:
                from ghidra.program.model.listing import CommentType
                self.prog.getListing().setComment(a, CommentType.EOL, " ".join(texto))
            except ImportError:
                self.prog.getListing().setComment(a, 0, " ".join(texto))
        self.salvar("comentar")
        print(f"comentário em ${a.getOffset():06X}")

    def cmd_semear(self, arq):
        """Ensina ao Ghidra o código que o jogo executou (cobertura do mdtrace):
        disassembla cada PC, cria funções nas entradas de sub-rotina, desfaz
        marcas erradas de "não retorna" e reanalisa (duas passadas)."""
        self.exige_prog()
        marcas = {}
        for linha in Path(arq).read_text().splitlines():
            if linha and not linha.startswith("#"):
                pc, _, m = linha.partition(" ")
                marcas[int(pc, 16)] = m
        f0 = self.prog.getFunctionManager().getFunctionCount()
        desligar_noreturn(self.prog)
        for passo in (1, 2):
            with self.pg.transaction(self.prog, "semear cobertura"):
                r = self._semear_passo(marcas)
            print(f"passada {passo}: {r[0]} pontos novos disassemblados, {r[1]} funções criadas,"
                  f" {r[2]} funções deixaram de ser 'não retorna'")
            self.pg.analyze(self.prog)
        self.salvar("semear cobertura")
        fora = self._fora_de_funcao(marcas)
        print(f"{len(marcas)} PCs; funções: {self.prog.getFunctionManager().getFunctionCount()} (antes {f0});"
              f" PCs executados fora de qualquer função: {fora}")

    def _semear_passo(self, marcas):
        from ghidra.app.cmd.disassemble import DisassembleCommand
        from ghidra.app.cmd.function import CreateFunctionCmd
        from ghidra.program.model.address import AddressSet
        esp = self.prog.getAddressFactory().getDefaultAddressSpace()
        mem, listing = self.prog.getMemory(), self.prog.getListing()
        fm, rm = self.prog.getFunctionManager(), self.prog.getReferenceManager()
        mon = self.pg.task_monitor()
        # 1. função marcada "não retorna", mas o jogo executou a instrução depois da chamada
        retorna = 0
        for f in list(fm.getFunctions(True)):
            if not f.hasNoReturn():
                continue
            for r in rm.getReferencesTo(f.getEntryPoint()):
                ins = listing.getInstructionAt(r.getFromAddress())
                if ins and r.getReferenceType().isCall():
                    depois = r.getFromAddress().add(ins.getLength())
                    if depois.getOffset() in marcas:
                        f.setNoReturn(False)
                        retorna += 1
                        break
        # 2. disassembla tudo o que foi executado
        novas = 0
        for pc in sorted(marcas):
            a = esp.getAddress(pc)
            if not mem.contains(a) or listing.getInstructionAt(a):
                continue
            # dado que a análise pôs por cima do código (até 10 bytes: maior instrução)
            for off in range(0, 10, 2):
                d = listing.getDefinedDataContaining(a.add(off))
                if d:
                    listing.clearCodeUnits(d.getAddress(), d.getMaxAddress(), False)
            DisassembleCommand(AddressSet(a), None, True).applyTo(self.prog, mon)
            novas += 1
        # 3. funções nas entradas (F = destino de jsr/bsr, J = destino de jmp indireto)
        funcs = 0
        for pc, m in sorted(marcas.items()):
            if m not in ("F", "J"):
                continue
            a = esp.getAddress(pc)
            ins = listing.getInstructionAt(a)
            # degrau de tabela de salto ("bra Rotina"): a função é o destino
            for _ in range(3):
                if not ins:
                    break
                ft = ins.getFlowType()
                if not (ft.isJump() and not ft.isConditional() and len(ins.getFlows()) == 1):
                    break
                a = ins.getFlows()[0]
                ins = listing.getInstructionAt(a)
            if ins and not fm.getFunctionAt(a) and CreateFunctionCmd(a).applyTo(self.prog, mon):
                funcs += 1
        # 4. o corpo de cada função é calculado quando ela é criada: refaz com o código novo
        for f in list(fm.getFunctions(True)):
            CreateFunctionCmd.fixupFunctionBody(self.prog, f, mon)
        return novas, funcs, retorna

    def _fora_de_funcao(self, marcas):
        esp = self.prog.getAddressFactory().getDefaultAddressSpace()
        fm = self.prog.getFunctionManager()
        return sum(1 for pc in marcas if not fm.getFunctionContaining(esp.getAddress(pc)))

    def cmd_simbolos(self, arq=None):
        from ghidra.program.model.symbol import SourceType
        self.exige_prog()
        destino = Path(arq) if arq else self.pasta / "patch" / "simbolos.inc"
        vistos, linhas = set(), []
        for s in self.prog.getSymbolTable().getAllSymbols(True):
            if s.getSource() != SourceType.USER_DEFINED:
                continue
            v = s.getAddress().getOffset()
            if v >= 0xFFFF0000:
                v = 0xFF0000 | (v & 0xFFFF)
            nome = s.getName()
            if nome in vistos or not s.getAddress().isMemoryAddress():
                continue
            vistos.add(nome)
            linhas.append((v, nome))
        linhas.sort()
        destino.parent.mkdir(parents=True, exist_ok=True)
        corpo = [f"{n:<32} equ ${v:06X}" for v, n in linhas]
        destino.write_text("; gerado por mdghidra.py simbolos (não editar à mão)\n"
                           + "\n".join(corpo) + "\n", encoding="utf-8")
        print(f"{len(linhas)} símbolos -> {destino}")

    def executar(self, args: list[str]):
        if not args:
            return
        cmd, *resto = args
        f = getattr(self, f"cmd_{cmd}", None)
        if not f:
            raise SystemExit(f"comando desconhecido: {cmd}")
        f(*resto)

    def executar_capturando(self, args: list[str]) -> str:
        buf = io.StringIO()
        with redirect_stdout(buf):
            try:
                self.executar(args)
            except SystemExit as e:
                print(e)
            except Exception as e:  # erro Java ou Python: responde e segue
                print(f"erro: {type(e).__name__}: {e}")
        return buf.getvalue()


# ---------------------------------------------------------------- servidor

def servir(sessao: Sessao):
    marca = arq_servidor(sessao.pasta)

    class H(socketserver.StreamRequestHandler):
        def handle(self):
            args = json.loads(self.rfile.readline())
            if args == ["parar"]:
                self.wfile.write("servidor encerrado\n".encode())
                self.server.parar = True
                return
            self.wfile.write(sessao.executar_capturando(args).encode("utf-8"))

    with socketserver.TCPServer(("127.0.0.1", 0), H) as srv:
        srv.parar = False
        marca.write_text(str(srv.server_address[1]))
        print(f"servidor do Ghidra pronto ({sessao.nome}, porta {srv.server_address[1]})", flush=True)
        try:
            while not srv.parar:
                srv.handle_request()
        finally:
            marca.unlink(missing_ok=True)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) < 2:
        sys.exit(__doc__)
    pasta = pasta_jogo(argv[0])
    cmd, args = argv[1], argv[1:]

    if cmd != "servidor" and via_servidor(pasta, args):
        return
    if cmd == "parar":
        print("não há servidor de pé")
        return

    sessao = Sessao(pasta)
    sessao.abrir(criar=(cmd == "importar"))
    try:
        if cmd == "servidor":
            servir(sessao)
        elif cmd == "lote":
            fonte = sys.stdin if args[1:] in ([], ["-"]) else open(args[1], encoding="utf-8")
            for linha in fonte:
                linha = linha.strip()
                if linha and not linha.startswith("#"):
                    print(f"## {linha}")
                    sys.stdout.write(sessao.executar_capturando(shlex.split(linha, posix=True)))
        else:
            sessao.executar(args)
    finally:
        sessao.fechar()


if __name__ == "__main__":
    main()
