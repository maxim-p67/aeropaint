"""Проверка настоящего pygame без окна. Запускать отдельным процессом."""
import os
import tempfile
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame
from aeropaint.app import AeroPaint
from aeropaint.config import AppConfig
from aeropaint.canvas import Canvas


def main():
    cfg = AppConfig()
    cfg.canvas.width, cfg.canvas.height = 800, 600
    app = AeroPaint(cfg, backend_name="mouse")
    app.step(1 / 60)
    app.can.mix = 0.8
    app.change_nozzle(6)
    app.debug = True
    app.step(1 / 60)
    app.save_png()
    saved = next(Path("output").glob("*.aept"))
    project = Canvas.load_project(saved)
    pygame.event.post(pygame.event.Event(pygame.QUIT))
    app.run()

    second = AeroPaint(project=project)
    assert second.nozzle == app.nozzle and second.can.mix == app.can.mix
    second.step(1 / 60)
    pygame.event.post(pygame.event.Event(pygame.QUIT))
    second.run()
    print("Оба запуска pygame прошли успешно")


if __name__ == "__main__":
    original = Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        try:
            os.chdir(tmp)
            main()
        finally:
            os.chdir(original)
