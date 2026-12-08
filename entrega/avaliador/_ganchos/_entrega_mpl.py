"""Backend do matplotlib usado na avaliação: igual ao Agg, mas cada `plt.show()`
(e, no fim do processo, toda figura ainda aberta) vira um PNG em $ENTREGA_FIGURAS.

Ativado com MPLBACKEND=module://_entrega_mpl e esta pasta no PYTHONPATH.
Qualquer falha aqui é engolida: o gancho nunca pode quebrar o código do aluno.
"""

import atexit
import os

from matplotlib.backend_bases import FigureManagerBase
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

FigureCanvas = FigureCanvasAgg
FigureManager = FigureManagerBase

_contador = [0]
_savefig_original = Figure.savefig


def _savefig_marcando(self, *args, **kwargs):
    # Figura que o aluno já salvou não é capturada de novo no show().
    self._entrega_salva = True
    return _savefig_original(self, *args, **kwargs)


Figure.savefig = _savefig_marcando


def _salvar_abertas() -> None:
    destino = os.environ.get("ENTREGA_FIGURAS")
    if not destino:
        return
    try:
        from matplotlib import _pylab_helpers

        os.makedirs(destino, exist_ok=True)
        for gerente in _pylab_helpers.Gcf.get_all_fig_managers():
            fig = gerente.canvas.figure
            if getattr(fig, "_entrega_salva", False) or not fig.axes:
                continue
            _contador[0] += 1
            fig.savefig(os.path.join(destino, f"figura_{_contador[0]:02d}.png"), dpi=110, bbox_inches="tight")
    except Exception:  # noqa: BLE001
        pass


def show(*args, **kwargs):
    # Como numa janela de verdade: depois do show a figura sai de cena e o
    # próximo gráfico começa numa figura nova.
    _salvar_abertas()
    try:
        import matplotlib.pyplot as plt

        plt.close("all")
    except Exception:  # noqa: BLE001
        pass


atexit.register(_salvar_abertas)
