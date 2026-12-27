#!/usr/bin/env python3
"""Запуск AeroPaint.

    py run.py                      геймпад, а если его нет - мышь
    py run.py --backend mouse      принудительно мышь
    py run.py --size 1920x1080     размер холста
"""

import argparse
import math
import sys


def main():
    parser = argparse.ArgumentParser(description="AeroPaint")
    parser.add_argument("--backend", choices=("sdl", "mouse"), help="источник данных о движении")
    files = parser.add_mutually_exclusive_group()
    files.add_argument("--open", help="открыть сохранённый проект .aept")
    files.add_argument("--size", help="размер холста, например 1600x900")
    parser.add_argument("--debug", action="store_true", help="сразу показать отладочный слой")
    parser.add_argument("--sensitivity", type=float, help="пикселей холста на радиан поворота")
    parser.add_argument("--grip", type=int, choices=(0, 90, 180, 270),
                        help="поворот хвата: 0 - обычный, 90 - как баллончик (по умолчанию)")
    args = parser.parse_args()

    try:
        import pygame
    except ImportError:
        print("Не установлен pygame. Выполните: pip install -r requirements.txt")
        return 1

    from aeropaint.app import AeroPaint
    from aeropaint.config import AppConfig

    cfg = AppConfig()
    if args.size:
        try:
            w, h = args.size.lower().split("x")
            cfg.canvas.width, cfg.canvas.height = int(w), int(h)
            if not (640 <= cfg.canvas.width <= 4096 and 480 <= cfg.canvas.height <= 4096):
                parser.error("Допустимый размер от 640x480 до 4096x4096")
        except ValueError:
            print("Размер задаётся как ШИРИНАxВЫСОТА, например 1600x900")
            return 1
    if args.sensitivity is not None:
        if not math.isfinite(args.sensitivity) or args.sensitivity <= 0:
            parser.error("Чувствительность должна быть положительным числом")
        cfg.orientation.px_per_rad = args.sensitivity
    if args.grip is not None:
        cfg.orientation.grip_rotation = float(args.grip)
    cfg.debug_overlay = args.debug

    project = None
    if args.open:
        import zlib
        from aeropaint.canvas import Canvas
        try:
            project = Canvas.load_project(args.open)
        except (OSError, ValueError, KeyError, TypeError, zlib.error):
            parser.error("Не удалось открыть проект. Проверьте путь и формат .aept.")
    AeroPaint(cfg, backend_name=args.backend, project=project).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
