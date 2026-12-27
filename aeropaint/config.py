"""Все настраиваемые числа программы. Единицы: м/с², рад/с, радианы, секунды."""


class OrientationConfig:
    accel_tau = 1.0           # за сколько секунд наклон подтягивается по силе тяжести
    accel_still_rate = 0.12   # ниже этой угловой скорости геймпад считается неподвижным
    gyro_deadzone = 0.010     # шум гироскопа ниже этого значения отбрасывается
    px_per_rad = 700.0        # пикселей холста на один радиан поворота
    grip_rotation = 90.0      # поворот хвата: 0, 90, 180, 270 (клавиша G)

    # Плавный возврат точки к центру после бездействия.
    auto_center_delay = 3.0            # через сколько секунд начать
    auto_center_delay_offscreen = 10.0  # то же, если точка упёрлась в край
    auto_center_ramp = 1.0             # за сколько секунд возврат набирает силу
    auto_center_tau = 0.5              # скорость сближения (меньше - быстрее), 0 = выкл
    auto_center_min_rate = 0.05        # минимальная скорость, чтобы дойти до центра

    calibration_samples = 180      # сколько замеров усредняется при калибровке
    calibration_tolerance = 0.35  # допустимый разброс замеров


class ShakeConfig:
    accel_threshold = 6.0      # ускорение, с которого движение считается взмахом
    min_stroke_interval = 0.07  # быстрее - дребезг
    max_stroke_interval = 0.80  # медленнее - уже не встряхивание
    mix_per_stroke = 0.085     # прирост перемешивания за взмах (~12 взмахов до полного)
    idle_decay = 1.0 / 240.0   # краска расслаивается сама
    spray_decay = 0.018        # и расходуется при распылении
    good_mix = 0.75            # выше - краска ложится ровно
    warn_mix = 0.30            # ниже - предупреждение
    clog_mix = 0.12            # ниже - сильно снижается плотность
    rumble_ms = 55               # длительность вибрации на взмах


class SprayConfig:
    base_radius = 38.0
    min_radius = 6.0
    max_radius = 170.0
    hardness = 0.45        # 0 - размытое облако, 1 - резкий край
    flow = 1.0
    spacing_ratio = 0.12   # шаг между отпечатками в долях радиуса
    distance_gain = 0.9    # как сильно удаление увеличивает пятно
    alpha_per_stamp = 0.055  # прозрачность одного отпечатка


class CanvasConfig:
    def __init__(self, width=1600, height=900):
        self.width = width
        self.height = height

    background = (0.96, 0.95, 0.92)
    undo_depth = 24
    autosave_interval = 120.0


class AppConfig:
    def __init__(self):
        # У каждого запуска свои настройки.
        self.orientation = OrientationConfig()
        self.shake = ShakeConfig()
        self.spray = SprayConfig()
        self.canvas = CanvasConfig()

    target_fps = 120
    debug_overlay = False


# Восемь ячеек быстрой палитры (цифры 1-8).
DEFAULT_PALETTE = [
    (0.07, 0.07, 0.08), (0.91, 0.16, 0.18), (0.98, 0.58, 0.02), (0.99, 0.85, 0.12),
    (0.16, 0.72, 0.35), (0.11, 0.45, 0.91), (0.55, 0.22, 0.79), (0.98, 0.98, 0.98),
]
