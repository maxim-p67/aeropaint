"""Встряхивание баллончика и состояние краски (чистая логика, без pygame)."""

import math
from .config import ShakeConfig


class PaintQuality:
    def __init__(self, density, saturation, sputter, clogged):
        self.density = density        # плотность
        self.saturation = saturation  # насыщенность
        self.sputter = sputter        # перебои подачи
        self.clogged = clogged        # очень слабый след

    @property
    def is_clean(self):
        return self.density >= 0.999


class ShakeDetector:
    """Считает взмахи: смена направления ускорения, превысившего порог."""

    def __init__(self, cfg=None):
        self.cfg = cfg or ShakeConfig()
        self._sign = 0
        self._last_t = -1e9
        self._time = 0.0
        self._armed = True   # ускорение должно успокоиться между взмахами
        self.total_strokes = 0

    def update(self, accel, dt):
        """Одна выборка. Возвращает 1, если засчитан взмах, иначе 0."""
        cfg = self.cfg
        self._time += dt
        since = self._time - self._last_t
        if since > cfg.max_stroke_interval:
            self._sign = 0  # серия закончилась, направление снова любое
        if abs(accel) < cfg.accel_threshold * 0.4:
            self._armed = True
        if abs(accel) < cfg.accel_threshold:
            return 0
        sign = 1 if accel > 0 else -1
        if sign == self._sign or since < cfg.min_stroke_interval or not self._armed:
            return 0
        self._armed = False
        self._sign = sign
        self._last_t = self._time
        self.total_strokes += 1
        return 1


class SprayCan:
    """Уровень перемешивания краски и вытекающее из него качество."""

    def __init__(self, cfg=None, mix=0.0):
        self.cfg = cfg or ShakeConfig()
        self.detector = ShakeDetector(self.cfg)
        self.mix = mix

    def update_motion(self, accel, dt):
        strokes = self.detector.update(accel, dt)
        self.mix = min(1.0, self.mix + self.cfg.mix_per_stroke * strokes)
        return strokes

    def update_settling(self, dt, spraying):
        decay = self.cfg.idle_decay
        if spraying:
            decay += self.cfg.spray_decay
        self.mix = max(0.0, self.mix - decay * dt)

    @property
    def needs_shaking(self):
        return self.mix < self.cfg.warn_mix

    @property
    def strokes_to_good(self):
        return max(0, math.ceil((self.cfg.good_mix - self.mix) / self.cfg.mix_per_stroke))

    def quality(self):
        c, m = self.cfg, self.mix
        if m >= c.good_mix:
            return PaintQuality(1.0, 1.0, 0.0, False)
        t = min(1.0, max(0.0, (c.good_mix - m) / c.good_mix))  # 0 - хорошо, 1 - совсем плохо
        density = 1.0 - 0.62 * t
        sputter = 0.0
        if m < c.warn_mix:
            sputter = min(0.85, (c.warn_mix - m) / c.warn_mix)
        clogged = m < c.clog_mix
        if clogged:
            density *= 0.25
        return PaintQuality(density, 1.0 - 0.45 * t, sputter, clogged)


def gravity_free_axis_accel(accel, gravity):
    """Линейное ускорение вдоль оси баллончика (Y): показания минус тяжесть.

    Если движение идёт в основном по другим осям, берётся полная величина
    ускорения со знаком проекции на Y, чтобы не терять взмахи.
    """
    x = accel[0] - gravity[0]
    along = accel[1] - gravity[1]
    z = accel[2] - gravity[2]
    magnitude = math.sqrt(x * x + along * along + z * z)
    if magnitude > abs(along) * 1.5:
        return math.copysign(magnitude, along if along != 0.0 else 1.0)
    return along


class GravityEstimator:
    """Медленно усреднённое направление силы тяжести."""

    def __init__(self, alpha=0.04):
        self.alpha = alpha
        self.value = None

    def update(self, accel):
        if self.value is None:
            self.value = list(accel)
        else:
            updated = []
            for i in range(3):
                difference = accel[i] - self.value[i]
                updated.append(self.value[i] + difference * self.alpha)
            self.value = updated
        return self.value
