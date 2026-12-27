"""Выбор управления при запуске."""

from .mouse import MouseBackend
from .sdl_sensor import SdlSensorBackend


def create_backend(preferred=None, px_per_rad=900.0, log=print):
    if preferred != "mouse":
        gamepad = SdlSensorBackend()
        try:
            if gamepad.start():
                log("Источник ввода: " + gamepad.name)
                return gamepad
            reason = gamepad.note
        except Exception as error:
            reason = str(error)

        gamepad.close()
        log("Переключение на мышь: " + reason)

    mouse = MouseBackend(px_per_rad)
    mouse.start()
    log("Источник ввода: мышь")
    return mouse
