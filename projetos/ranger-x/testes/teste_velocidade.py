"""Critério de velocidade (CLAUDE.md), com o laço deste jogo a 30 Hz: cada fase jogada ao acaso a 100, 400 e 500% de
CPU Speed, nos núcleos Wide e normal, com o P2 jogando no Ex-Up (o caso mais pesado; --p2 nao desliga). Sem crash nas três; a 400% a lentidão é medida (voltas do laço, $FFC14E, a cada
60 quadros; 30 = sem lentidão; "lento" = abaixo de 25, o equivalente aos 50/60 do critério): nenhuma sequência pode
passar de 3 s abaixo de 25 (--so-informa só mostra). "pior" = maior intervalo entre duas voltas, em quadros
(2 = em dia).

    python teste_velocidade.py [ROM] [--oc 100,400,500] [--nucleos wide,normal] [--fases 15,16,...] [--quadros 1200]

Um MD por processo: cada velocidade, núcleo e lote de fases roda num subprocesso, 12 em paralelo.
"""
import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import rx


def um(rom, oc, fases, quadros, wide=True, p2=False):
    md = rx.abrir(rom, oc=oc, wide=wide)
    rx.ate_jogo(md)
    res = {}
    for reg in fases:
        try:
            rx.ir_fase(md, reg)
        except TimeoutError as e:
            res[reg] = {"crash": f"não chegou: {e}"}
            continue
        md.run(200)                                   # o overclock só pega ~150 quadros depois do boot e da carga
        r = rx.jogar_e_medir(md, quadros, semente=reg, p2=p2)
        res[reg] = {"crash": r["crash"], "pior": r["pior"], **rx.resumo_lentidao(r["amostras"])}
    print(json.dumps(res))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rom", nargs="?", default=str(rx.ROM_ORIGINAL))
    ap.add_argument("--oc", default="100,400,500")
    ap.add_argument("--fases", default=",".join(str(r) for r, _ in rx.fases(1)))
    ap.add_argument("--quadros", type=int, default=1200)
    ap.add_argument("--nucleos", default="wide,normal")
    ap.add_argument("--lotes", type=int, default=2)
    ap.add_argument("--so-informa", dest="estrito", action="store_false",
                    help="400%%: só informa a lentidão (o padrão cobra no máximo 3 s seguidos abaixo de 25)")
    ap.add_argument("--p2", default="sim", help="sim: o P2 entra e joga ao acaso (co-op, seção 2); nao: só o P1")
    ap.add_argument("--nucleo", default="wide", help=argparse.SUPPRESS)
    ap.add_argument("--um", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    fases = [int(x) for x in a.fases.split(",")]
    if a.um:
        return um(a.rom, a.oc, fases, a.quadros, a.nucleo == "wide", a.p2 == "sim")
    tarefas = []
    for nuc in a.nucleos.split(","):
        for oc in a.oc.split(","):
            for k in range(a.lotes):
                lote = fases[k::a.lotes]
                if lote:
                    tarefas.append((nuc, oc, lote))

    def roda(t):
        nuc, oc, lote = t
        cmd = [sys.executable, __file__, a.rom, "--um", "--oc", oc, "--quadros", str(a.quadros), "--nucleo", nuc,
               "--p2", a.p2, "--fases", ",".join(map(str, lote))]
        p = subprocess.run(cmd, capture_output=True, text=True)
        try:
            return (nuc, oc), json.loads(p.stdout.strip().splitlines()[-1])
        except Exception:
            return (nuc, oc), {str(x): {"crash": "processo: " + (p.stderr.strip().splitlines() or ["?"])[-1]} for x in lote}

    with ThreadPoolExecutor(min(12, len(tarefas))) as ex:
        saidas = list(ex.map(roda, tarefas))
    tab = {}
    for chave, r in saidas:
        for k, v in r.items():
            tab.setdefault(chave, {})[int(k)] = v
    for chave in tab:
        print(f"{chave[0]}, CPU {chave[1]}%: fase  média  mín  s<25  maior seq.  pior volta")
        for reg in fases:
            v = tab[chave].get(reg, {"crash": "sem resultado"})
            if v.get("crash"):
                print(f"   {reg:4} CRASH {v['crash']}")
                continue
            print(f"   {reg:4} {v['media']:6.1f} {v['min']:4} {v['lentos']:4}/{v['n']:<3} {v['seq']:5}  {v['pior']:6} q")
    for nuc in a.nucleos.split(","):
        crashes = [(c[1], i) for c in tab if c[0] == nuc for i, v in tab[c].items() if v.get("crash")]
        rx.confere(not crashes, f"{nuc}: sem crash em {a.oc}% ({len(fases)} fases) {crashes}")
        if (nuc, "400") in tab:
            t4 = tab[(nuc, "400")]
            piores = [(i, v["seq"]) for i, v in t4.items() if not v.get("crash") and v["seq"] > 3]
            boas = [v["media"] for v in t4.values() if not v.get("crash")]
            if a.estrito:
                rx.confere(not piores, f"{nuc} 400%: sem lentidão (no máximo 3 s seguidos abaixo de 25; "
                           f"média mínima {min(boas or [0]):.1f}) {piores}")
            else:
                print(f"info: {nuc}, fases com mais de 3 s seguidos abaixo de 25 a 400%: {piores or 'nenhuma'}")
    rx.fim()


if __name__ == "__main__":
    main()
