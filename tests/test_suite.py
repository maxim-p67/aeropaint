"""Запуск всех трёх сценариев командой python -m unittest discover -v."""

import subprocess
import sys
import unittest


class AeroPaintTests(unittest.TestCase):
    # Отдельные процессы нужны, чтобы заглушка не заменяла настоящий pygame.
    def test_core(self):
        subprocess.run([sys.executable, "-m", "tests.test_core"], check=True)

    def test_interface(self):
        subprocess.run([sys.executable, "-m", "tests.test_app_headless"], check=True)

    def test_pygame(self):
        subprocess.run([sys.executable, "-m", "tests.smoke_pygame"], check=True)
