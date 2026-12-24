"""Seção 1, otimização: as esperas dormem (STOP) e o jogo continua igual.

- monta duas variantes do patch em build/: sem a seção 1 (-D SEM_WIDE=1 -D SEM_OTIMO=1), que tem de ser igual byte a
  byte à ROM original (o patch não mexe em nada fora das duas partes), e a mesma ROM com as esperas acordadas
  (-D DORME=0: as mesmas rotinas, sem o STOP);
- fase 19 (a mais pesada) jogada 1800 quadros a 500% de CPU no Wide, mod e variante acordada em processos separados
  ao mesmo tempo: o mod roda o laço a 30 voltas/s e gasta pelo menos 20% menos tempo de emulação (medido: ~40%);
- 100%: fase 19 no mod a 100% sem crash e com o laço andando (lento permitido).

    python teste_otimo.py [ROM]
"""
import json
import subprocess
import sys
import time

import rx
from rx import confere


def montar(defs, arq):
    saida = rx.PROJ / "build" / arq
    cmd = [sys.executable, str(rx.RAIZ / "ferramentas" / "mdpatch.py"), str(rx.PROJ), "-o", str(saida)]
    for d in defs:
        cmd += ["-D", d]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not saida.is_file():
        raise RuntimeError("mdpatch falhou: " + r.stdout[-800:] + r.stderr[-800:])
    return saida


def medir(rom, oc, reg=19, quadros=1800):
    md = rx.abrir(rom, oc=oc)
    rx.ate_jogo(md)
    rx.ir_fase(md, reg)
    md.run(200)
    v = md.r16(rx.VOLTAS)
    t = time.perf_counter()
    for i in range(quadros):
        md.w16(rx.VIDA, 0x3E)
        if md.r16(rx.CONTINUA):
            md.run(4, "START")
        md.run(1, "RIGHT", *(["B"] if i % 3 else []))
    return {"s": time.perf_counter() - t, "voltas": (md.r16(rx.VOLTAS) - v) & 0xFFFF, "quadros": quadros}


def main():
    if len(sys.argv) > 2 and sys.argv[2] == "--um":
        print(json.dumps(medir(sys.argv[1], int(sys.argv[3]))))
        return
    rom = rx.rom_do_argumento()
    neutra = montar(["SEM_WIDE=1", "SEM_OTIMO=1", "SEM_COOP=1", "SEM_EXTRAS=1"], "teste_neutro.bin")
    confere(neutra.read_bytes() == rx.ROMB, "sem as seções 1 a 3 o patch dá a ROM original byte a byte")
    acordada = montar(["DORME=0"], "teste_acordado.bin")
    ps = {nome: subprocess.Popen([sys.executable, __file__, str(r), "--um", oc], stdout=subprocess.PIPE, text=True)
          for nome, r, oc in (("mod500", rom, "500"), ("acordado500", acordada, "500"), ("mod100", rom, "100"))}
    res = {}
    for nome, p in ps.items():
        out, _ = p.communicate()
        try:
            res[nome] = json.loads(out.strip().splitlines()[-1])
        except Exception:
            res[nome] = None
    m, a, c = res["mod500"], res["acordado500"], res["mod100"]
    confere(m and a and m["voltas"] >= 895 and a["voltas"] >= 895,
            f"500%: laço a 30 voltas/s nas duas ({m and m['voltas']} e {a and a['voltas']} em 1800 quadros)")
    if m and a:
        confere(m["s"] <= 0.8 * a["s"], f"500%: dormindo gasta {100 * (1 - m['s'] / a['s']):.0f}% menos tempo de "
                f"emulação ({m['s']:.2f} s contra {a['s']:.2f} s acordado)")
    confere(c and c["voltas"] > 600, f"100%: fase 19 sem crash, laço andando ({c and c['voltas']} voltas em 1800 "
            f"quadros; lento permitido)")
    for arq in (neutra, acordada):
        arq.unlink(missing_ok=True)
        arq.with_suffix(".lst").unlink(missing_ok=True)
    rx.fim()


if __name__ == "__main__":
    main()
