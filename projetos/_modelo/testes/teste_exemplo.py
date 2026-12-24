"""Teste headless de exemplo (Sonic 1). Copie e adapte para o jogo do projeto.

Rodar:  python projetos\\<jogo>\\testes\\teste_exemplo.py [ROM]
Sai com código 0 se passou, 1 se falhou; telas vão para testes/saida/.
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "ferramentas"))
from mdtest import MD  # noqa: E402

ROM = sys.argv[1] if len(sys.argv) > 1 else r"C:\Roms\Sonic The Hedgehog (USA, Europe).zip"
SAIDA = Path(__file__).parent / "saida"

# Endereços de RAM do jogo (vêm do NOTAS.md)
MODO_JOGO = 0xFFF600   # $04 título, $0C fase
VIDAS = 0xFFFE12
SONIC_X = 0xFFD008


def main():
    md = MD(ROM)
    md.run_until(lambda m: m.r8(MODO_JOGO) == 0x04, 900)
    # o título ignora o controle por uns segundos: aperta START até entrar na fase
    md.press_until(lambda m: m.r8(MODO_JOGO) & 0x7F == 0x0C, "START", 1200)
    md.run(120)
    assert md.r8(VIDAS) == 3, f"vidas = {md.r8(VIDAS)}"
    x0 = md.r16(SONIC_X)
    md.run(120, "RIGHT")
    assert md.r16(SONIC_X) > x0, "Sonic não andou para a direita"
    md.shot(SAIDA / "fase.png")
    print(f"OK (frame {md.frame})")


if __name__ == "__main__":
    try:
        main()
    except (AssertionError, TimeoutError) as e:
        print(f"FALHOU: {e}")
        sys.exit(1)
