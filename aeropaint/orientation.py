"""Ориентация геймпада и перевод её в точку на холсте.

Углы получаются интегрированием гироскопа; наклон слегка подтягивается
к направлению силы тяжести (акселерометр), когда геймпад неподвижен.
"""

import math

from .config import OrientationConfig


def _wrap(angle):
    """Привести угол к диапазону от -pi до pi."""
    return (angle + math.pi) % (2.0 * math.pi) - math.pi


def rotate_grip(vec, degrees):
    """Повернуть показания датчика вокруг продольной оси (поворот хвата)."""
    a = math.radians(degrees % 360.0)
    c, s = math.cos(a), math.sin(a)
    x, y, z = vec
    return (x * c + y * s, -x * s + y * c, z)


class Pose:
    def __init__(self, yaw=0.0, pitch=0.0, roll=0.0):
        self.yaw = yaw      # поворот влево и вправо
        self.pitch = pitch  # наклон вверх и вниз
        self.roll = roll    # крен


class CalibrationError(Exception):
    """Калибровка не удалась: геймпад двигали."""


class OrientationFilter:
    def __init__(self, cfg=None):
        self.cfg = cfg or OrientationConfig()
        self.pose = Pose()
        self.zero = Pose()          # положение, считающееся центром холста
        self.bias = [0.0, 0.0, 0.0]  # собственный дрейф гироскопа
        self.rate = 0.0             # текущая угловая скорость, рад/с (0 - неподвижен)
        self._samples = None  # не None - идёт калибровка

    # -- калибровка -----------------------------------------------------------

    def begin_calibration(self):
        self._samples = []

    @property
    def calibrating(self):
        return self._samples is not None

    @property
    def calibration_progress(self):
        if not self.calibrating:
            return 1.0
        return min(1.0, len(self._samples) / self.cfg.calibration_samples)

    def _finish_calibration(self):
        samples = self._samples
        self._samples = None
        mean = [0.0, 0.0, 0.0]
        for axis in range(3):
            total = 0.0
            for sample in samples:
                total += sample[axis]
            mean[axis] = total / len(samples)

        spread = 0.0
        for sample in samples:
            for axis in range(3):
                error = abs(sample[axis] - mean[axis])
                spread = max(spread, error)
        if spread > self.cfg.calibration_tolerance:
            raise CalibrationError("геймпад двигали, повторите на неподвижном устройстве")
        self.bias = mean
        self.recenter()

    def recenter(self):
        """Текущее направление становится центром холста."""
        self.zero = Pose(self.pose.yaw, self.pose.pitch, self.pose.roll)

    # -- основной шаг ---------------------------------------------------------

    def update(self, gyro, accel, dt):
        cfg, pose = self.cfg, self.pose
        if self.calibrating:
            self._samples.append(tuple(gyro))
            if len(self._samples) >= cfg.calibration_samples:
                self._finish_calibration()
            return pose

        speeds = []
        for axis in range(3):
            speed = gyro[axis] - self.bias[axis]
            if abs(speed) < cfg.gyro_deadzone:
                speed = 0.0
            speeds.append(speed)
        gx, gy, gz = speeds
        pose.pitch = _wrap(pose.pitch + gx * dt)
        pose.yaw = _wrap(pose.yaw + gy * dt)
        pose.roll = _wrap(pose.roll + gz * dt)

        # Подтяжка наклона по силе тяжести - только в покое, иначе она
        # стягивала бы точку обратно к центру прямо во время рисования.
        ax, ay, az = accel
        norm = math.sqrt(ax * ax + ay * ay + az * az)
        rate = self.rate = math.sqrt(gx * gx + gy * gy + gz * gz)
        if 8.4 < norm < 11.2 and rate < cfg.accel_still_rate:
            ax, ay, az = ax / norm, ay / norm, az / norm
            accel_pitch = math.atan2(-az, math.sqrt(ax * ax + ay * ay) or 1e-9)
            accel_roll = math.atan2(ax, ay if abs(ay) > 1e-9 else 1e-9)
            a = min(0.25, dt / max(1e-3, cfg.accel_tau))
            pose.pitch = _wrap(pose.pitch * (1.0 - a) + accel_pitch * a)
            pose.roll = _wrap(pose.roll * (1.0 - a) + accel_roll * a)
        return pose

    # -- перевод в координаты холста -----------------------------------------

    def clamp_to_canvas(self, width, height):
        """Не давать углу уйти дальше края холста. True, если упёрлись в край."""
        k = self.cfg.px_per_rad
        self.pose.yaw, edge_x = self.limit_angle(self.pose.yaw, self.zero.yaw, width / 2 / k)
        self.pose.pitch, edge_y = self.limit_angle(self.pose.pitch, self.zero.pitch, height / 2 / k)
        return edge_x or edge_y

    def limit_angle(self, angle, center, limit):
        delta = _wrap(angle - center)
        if delta > limit:
            return _wrap(center + limit), True
        if delta < -limit:
            return _wrap(center - limit), True
        return angle, abs(delta) >= limit - 1e-9

    def auto_center(self, dt, strength=1.0):
        """Плавно подтянуть точку к центру (strength 0..1 - сила возврата)."""
        tau = self.cfg.auto_center_tau
        if tau <= 0.0 or strength <= 0.0:
            return
        follow = 1.0 - math.exp(-dt / tau)
        floor = self.cfg.auto_center_min_rate * dt
        self.pose.yaw = self.move_towards(self.pose.yaw, self.zero.yaw, follow, floor, strength)
        self.pose.pitch = self.move_towards(self.pose.pitch, self.zero.pitch, follow, floor, strength)

    def move_towards(self, angle, center, follow, floor, strength):
        delta = _wrap(angle - center)
        step = max(abs(delta) * follow, floor) * strength
        if abs(delta) <= step:
            return _wrap(center)
        if delta > 0:
            return _wrap(angle - step)
        return _wrap(angle + step)

    def canvas_point(self, width, height):
        k = self.cfg.px_per_rad
        dx = _wrap(self.pose.yaw - self.zero.yaw) * k
        dy = _wrap(self.pose.pitch - self.zero.pitch) * k
        return (width * 0.5 + dx, height * 0.5 + dy)


class DistanceEstimator:
    """Условное удаление баллончика от холста (для художественного эффекта)."""

    def __init__(self, gain=0.020, hold_time=2.0):
        self.gain = gain
        self.hold_time = hold_time
        self.value = 0.0
        self.velocity = 0.0
        self._still_for = 0.0

    def update(self, axis_accel, dt):
        self._still_for = self._still_for + dt if abs(axis_accel) < 0.9 else 0.0
        self.velocity = self.velocity * 0.90 + axis_accel * dt
        self.value += self.velocity * self.gain
        if self._still_for > self.hold_time:  # без движения плавно возвращается к нулю
            self.value *= 0.90
            self.velocity *= 0.5
        self.value = max(-0.85, min(1.6, self.value))
        return self.value

    def reset(self):
        self.value = self.velocity = self._still_for = 0.0
