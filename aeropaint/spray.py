"""Модель распыления: форма факела и нанесение следа (только numpy, без pygame)."""

import math
import random

import numpy as np

from .config import SprayConfig

_KERNEL_CACHE = {}
GRAIN_VARIANTS = 8          # заготовок зернистости факела
MAX_STAMPS_PER_CALL = 256   # защита от зависания при резком взмахе


def _grain(size, seed):
    """Пятнистый шум с зерном около трёх пикселей."""
    rng = np.random.default_rng(seed)
    side = (size + 2) // 3 + 1
    small = rng.random((side, side), dtype=np.float32)
    rows = np.repeat(small, 3, axis=0)
    grains = np.repeat(rows, 3, axis=1)
    return grains[:size, :size]


def spray_kernel(radius, hardness, variant=-1):
    """Профиль плотности факела: 1 в центре, плавно 0 на краю.

    variant >= 0 добавляет зернистую фактуру аэрозоля.
    """
    r = int(max(1, round(radius)))
    key = (r, round(float(hardness), 2), int(variant))
    if key in _KERNEL_CACHE:
        return _KERNEL_CACHE[key]

    size = 2 * r + 1
    coords = np.arange(size, dtype=np.float32) - r
    yy, xx = np.meshgrid(coords, coords, indexing="ij")
    dist = np.sqrt(xx * xx + yy * yy) / float(r)

    sigma = max(0.10, (1.0 - float(hardness)) * 0.55 + 0.13)
    width = 2.0 * sigma * sigma
    kernel = np.exp(-(dist * dist) / width)
    edge = math.exp(-1.0 / width)  # на краю ровно 0, без круглой каймы
    kernel = np.clip((kernel - edge) / (1.0 - edge), 0.0, 1.0).astype(np.float32)
    if variant >= 0:
        kernel = (kernel * (0.45 + 0.55 * _grain(size, 7919 * r + variant))).astype(np.float32)
    kernel[dist >= 1.0] = 0.0

    if len(_KERNEL_CACHE) > 2000:
        _KERNEL_CACHE.clear()
    _KERNEL_CACHE[key] = kernel
    return kernel


def stamp(canvas, x, y, kernel, color, alpha):
    """Один отпечаток факела с альфа-смешиванием (canvas меняется на месте)."""
    if alpha <= 0.0:
        return
    h, w = canvas.shape[:2]
    k = kernel.shape[0]
    x0, y0 = int(round(x)) - k // 2, int(round(y)) - k // 2

    # Обрезка по границам холста.
    sx0, sy0 = max(0, -x0), max(0, -y0)
    sx1, sy1 = k - max(0, x0 + k - w), k - max(0, y0 + k - h)
    if sx0 >= sx1 or sy0 >= sy1:
        return
    dx0, dy0 = max(0, x0), max(0, y0)

    # Каждому пикселю нужна одна и та же доля краски для трёх каналов.
    visible = kernel[sy0:sy1, sx0:sx1]
    opacity = np.clip(visible * float(alpha), 0.0, 1.0)
    opacity = opacity[:, :, None]
    height, width = visible.shape
    region = canvas[dy0:dy0 + height, dx0:dx0 + width]
    region *= 1.0 - opacity
    region += np.asarray(color, dtype=np.float32) * opacity


class SprayGun:
    def __init__(self, cfg=None, seed=None):
        self.cfg = cfg or SprayConfig()
        self.rng = random.Random(seed)
        self._sputter_phase = 0.0
        self.dirty = None  # изменённый прямоугольник - для частичной перерисовки

    def mark_dirty(self, x0, y0, x1, y1):
        box = (math.floor(x0), math.floor(y0), math.ceil(x1), math.ceil(y1))
        if self.dirty is None:
            self.dirty = box
            return
        left, top, right, bottom = self.dirty
        self.dirty = (min(left, box[0]), min(top, box[1]),
                      max(right, box[2]), max(bottom, box[3]))

    def take_dirty(self):
        box, self.dirty = self.dirty, None
        return box

    def radius_for(self, nozzle, distance):
        """Радиус факела: сопло, увеличенное удалением от холста."""
        distance = max(-0.8, distance)
        radius = nozzle * (1.0 + self.cfg.distance_gain * distance)
        return min(self.cfg.max_radius, max(self.cfg.min_radius, radius))

    def paint(self, canvas, p0, p1, nozzle, distance,
              color, trigger, quality, dt):
        """Нанести след от p0 до p1. Возвращает число отпечатков."""
        cfg = self.cfg
        if trigger <= 0.0:
            return 0
        radius = self.radius_for(nozzle, distance)

        # Недомешанная краска бледнее.
        col = np.asarray(color, dtype=np.float32)
        col = col * quality.saturation + float(col.mean()) * (1.0 - quality.saturation)

        alpha = (cfg.alpha_per_stamp * cfg.flow * float(trigger) * quality.density
                 / (1.0 + 0.85 * max(0.0, distance)))
        if quality.sputter > 0.0:  # неровная подача плохо перемешанной краски
            self._sputter_phase += dt * 17.0
            wave = 0.5 + 0.5 * math.sin(self._sputter_phase)
            alpha *= max(0.05, 1.0 - quality.sputter * (0.55 * wave + 0.45 * self.rng.random()))

        (x0, y0), (x1, y1) = p0, p1
        length = math.hypot(x1 - x0, y1 - y0)
        spacing = max(1.0, radius * cfg.spacing_ratio)
        steps = min(MAX_STAMPS_PER_CALL, int(length / spacing))
        for i in range(steps + 1):
            t = i / steps if steps else 0.0
            x = x0 + (x1 - x0) * t
            y = y0 + (y1 - y0) * t
            kernel = spray_kernel(radius, cfg.hardness, self.rng.randrange(GRAIN_VARIANTS))
            stamp(canvas, x, y, kernel, col, alpha)

        pad = radius * 1.2 + 6.0
        self.mark_dirty(min(x0, x1) - pad, min(y0, y1) - pad, max(x0, x1) + pad, max(y0, y1) + pad)
        return steps + 1
