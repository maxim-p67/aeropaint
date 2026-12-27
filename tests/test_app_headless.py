"""Прогон главного цикла приложения на заглушке pygame.

Тест не проверяет внешний вид: он ловит ошибки в коде проекта -
опечатки в именах, несовпадение подписей функций, падения на границах.
Запуск: python -m tests.test_app_headless
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests import stub_pygame

from types import SimpleNamespace
import numpy as np
from aeropaint.config import AppConfig

FAILED = []


def check(name, condition, detail=""):
    if condition:
        print(f"  OK   {name}")
    else:
        print(f"  FAIL {name} {detail}")
        FAILED.append(name)


def make_app(tmp):
    from aeropaint.app import AeroPaint
    os.chdir(tmp)
    cfg = AppConfig()
    cfg.canvas.width = 480
    cfg.canvas.height = 320
    return AeroPaint(cfg, backend_name="mouse")


def run_frames(app, n, dt=1.0 / 60.0):
    for _ in range(n):
        app.hud.update(dt)
        app.step(dt)


def main():
    pg = stub_pygame.install()
    from aeropaint.app import AeroPaint
    from aeropaint.inputs.base import SprayState
    with tempfile.TemporaryDirectory() as tmp:
        cwd = os.getcwd()
        try:
            print("\nЗапуск приложения")
            app = make_app(tmp)
            check("приложение создалось", app.canvas.width == 480)
            check("источник ввода - мышь", app.backend.name == "мышь")
            check("звук отключился без устройства", app.audio.enabled is False)

            print("\nХолостые кадры")
            pg.mouse.delta = (0, 0)
            pg.mouse.buttons = (False, False, False)
            run_frames(app, 30)
            check("краска не появилась сама", app.can.mix == 0.0)
            check("холст чист", np.allclose(
                app.canvas.pixels[10, 10], app.cfg.canvas.background, atol=1e-3))

            print("\nПодсказка и блокировка рисования")
            font = app.hud.f.big
            app.can.mix = 0.29
            app.hud.draw_shake_prompt(app.screen, app.can, True)
            check("видна команда встряхнуть", font.last_text == "ВСТРЯХНИТЕ БАЛЛОНЧИК")
            font.last_text = ""
            app.can.mix = 0.30
            app.hud.draw_shake_prompt(app.screen, app.can, True)
            check("при 30 % подсказка исчезает", font.last_text == "")
            app.can.mix = 0
            pad = SprayState()
            pad.buttons["palette"] = True
            app.handle_actions(pad)
            app.handle_actions(pad)
            check("удержание A открывает палитру один раз", app.palette_open)
            app.paint_stroke((90, 90), 0, 1, 0.01)
            check("при открытой палитре нет мазка", not app.canvas.can_undo)
            app.palette_open = False

            print("\nВстряхивание мышью")
            for i in range(120):
                pg.mouse.delta = (70 if (i // 4) % 2 == 0 else -70, 0)
                app.step(1.0 / 60.0)
            check("краска перемешалась", app.can.mix > 0.3, f"mix={app.can.mix:.2f}")
            check("взмахи посчитаны", app.can.detector.total_strokes > 3,
                  f"{app.can.detector.total_strokes}")

            print("\nРисование")
            app.filter.recenter()
            pg.mouse.buttons = (True, False, False)
            before = app.canvas.pixels.copy()
            for i in range(40):
                pg.mouse.delta = (4, 0)
                app.step(1.0 / 60.0)
            check("след появился", not np.allclose(before, app.canvas.pixels))
            check("история отмены пополнилась", app.canvas.can_undo)

            pg.mouse.buttons = (False, False, False)
            app.step(1.0 / 60.0)
            check("распыление прекратилось", not app.spraying)

            print("\nВыход точки за границы холста")
            painted = app.canvas.to_uint8()
            app.recenter()
            app.select_palette(1)
            pg.mouse.buttons = (True, False, False)
            for _ in range(60):
                pg.mouse.delta = (90, 0)
                app.step(1.0 / 60.0)
            check("точка достигла края", app.at_limit)
            at_edge = app.canvas.to_uint8()
            check("второй мазок изменил рисунок", not np.array_equal(painted, at_edge))
            pg.mouse.delta = (90, 0)
            app.step(1.0 / 60.0)
            check("за границей холста краска не ложится",
                  np.array_equal(at_edge, app.canvas.to_uint8()))
            pg.mouse.buttons = (False, False, False)
            app.step(1.0 / 60.0)

            print("\nДействия интерфейса")
            app.undo()
            check("отмена вернула первый мазок", np.array_equal(app.canvas.to_uint8(), painted))
            app.redo()
            check("повтор вернул второй мазок", np.array_equal(app.canvas.to_uint8(), at_edge))
            app.select_palette(3)
            check("цвет сменился", app.color == app.palette[3])
            app.change_nozzle(500.0)
            check("сопло ограничено сверху", app.nozzle == app.cfg.spray.max_radius)
            app.change_nozzle(-500.0)
            check("сопло ограничено снизу", app.nozzle == app.cfg.spray.min_radius)

            app.palette_open = True
            app.hsv = [0.3, 0.8, 0.9]
            app.apply_hsv()
            check("правка цвета сохраняется в ячейку",
                  app.palette[app.color_index] == app.color)
            run_frames(app, 3)
            check("при открытой палитре краска не идёт", not app.spraying)
            app.palette_open = False

            print("\nКалибровка")
            app.calibrate()
            check("калибровка началась", app.filter.calibrating)
            run_frames(app, app.cfg.orientation.calibration_samples + 5)
            check("калибровка завершилась", not app.filter.calibrating)

            print("\nОтладочный слой и состояние")
            app.debug = True
            rows = app.debug_rows(app.backend.poll(1 / 60), (10, 10), 0.0)
            check("в отладке есть все поля", len(rows) == 14, f"{len(rows)}")
            lines = app.status_lines(app.backend.poll(1 / 60))
            check("строка состояния заполнена", len(lines) >= 4)
            run_frames(app, 3)

            print("\nСохранение")
            app.save_png()
            out = os.path.join(tmp, "output")
            files = os.listdir(out)
            check("PNG сохранён", any(f.endswith(".png") for f in files), str(files))
            check("проект сохранён", any(f.endswith(".aept") for f in files))

            from aeropaint.canvas import Canvas
            from PIL import Image
            with Image.open(os.path.join(out, next(f for f in files if f.endswith(".jpg")))) as img:
                check("JPEG верного размера", img.format == "JPEG" and img.size == (480, 320))
            name = next(f for f in files if f.startswith("aeropaint_") and f.endswith(".aept"))
            loaded = Canvas.load_project(os.path.join(out, name))
            reopened = AeroPaint(backend_name="mouse", project=loaded)
            check("рисунок восстановлен", np.array_equal(reopened.canvas.to_uint8(), app.canvas.to_uint8()))
            check("сопло и смесь восстановлены", reopened.nozzle == app.nozzle and reopened.can.mix == app.can.mix)

            print("\nКлавиатура")
            for key in (pg.K_z, pg.K_y, pg.K_p, pg.K_F1, pg.K_1,
                        pg.K_LEFTBRACKET, pg.K_RIGHTBRACKET, pg.K_r, pg.K_n):
                app.handle_key(SimpleNamespace(key=key))
            check("N очищает историю и холст", not app.canvas.can_undo and
                  np.allclose(app.canvas.pixels, app.cfg.canvas.background))

            app.handle_key(SimpleNamespace(key=pg.K_ESCAPE))
            check("Esc завершает работу", not app.running)
        finally:
            os.chdir(cwd)

    print("\n" + "=" * 56)
    if FAILED:
        print(f"ПРОВАЛЕНО: {len(FAILED)}")
        for f in FAILED:
            print("  -", f)
        return 1
    print("Оболочка отработала без ошибок")
    return 0


if __name__ == "__main__":
    sys.exit(main())
