"""Punto de entrada de Mei's Player."""

import sys

from meisplayer.app.application import MeisPlayerApplication


def abrir_principal(app=None, single_instance_guard=None):
    """Compatibilidad con llamadas directas desde pruebas o configurador."""
    runner = MeisPlayerApplication()
    runner._app = app
    runner._guard = single_instance_guard
    return runner.open_main_window()


def iniciar_app() -> int:
    return MeisPlayerApplication(sys.argv).run()


if __name__ == "__main__":
    sys.exit(iniciar_app())
