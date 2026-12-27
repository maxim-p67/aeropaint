"""Общий вид источника движения: приложение не знает, откуда идут данные."""

import time


class SprayState:
    """Данные одного кадра, одинаковые для мыши и геймпада."""

    def __init__(self, connected=False, note=""):
        self.connected = connected
        self.note = note
        self.gyro = (0.0, 0.0, 0.0)
        self.accel = (0.0, 0.0, 0.0)
        self.trigger = 0.0
        self.buttons = {}
        self.battery = "неизвестно"
        self.rate_hz = 0.0

    def pressed(self, action):
        return bool(self.buttons.get(action))


class RateMeter:
    """Считает, сколько раз в секунду приходят данные (для отладки)."""

    def __init__(self, window=0.5):
        self.window = window
        self._count = 0
        self._since = time.perf_counter()
        self.value = 0.0

    def tick(self):
        self._count += 1
        now = time.perf_counter()
        if now - self._since >= self.window:
            self.value = self._count / (now - self._since)
            self._count, self._since = 0, now
        return self.value


class EdgeTracker:
    """Срабатывает один раз в момент нажатия кнопки, а не пока она удерживается."""

    def __init__(self):
        self._previous = {}

    def just_pressed(self, state, action):
        now = state.pressed(action)
        was = self._previous.get(action, False)
        self._previous[action] = now
        return now and not was
