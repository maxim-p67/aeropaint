"""Холст: изображение в памяти, отмена/повтор, сохранение, автосохранение."""

import json
import os
import time
import zlib
from datetime import datetime

import numpy as np

from .config import CanvasConfig


class Canvas:
    def __init__(self, cfg=None):
        self.cfg = cfg or CanvasConfig()
        self.width, self.height = self.cfg.width, self.cfg.height
        self.pixels = np.zeros((self.height, self.width, 3), dtype=np.float32)  # RGB 0..1
        self.meta = {}
        self._undo = []
        self._redo = []
        self._last_autosave = time.time()
        self.clear()

    def clear(self):
        self.pixels[:] = np.asarray(self.cfg.background, dtype=np.float32)
        self._undo.clear()
        self._redo.clear()

    def to_uint8(self):
        return (np.clip(self.pixels, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)

    # -- отмена и повтор: снимки хранятся сжатыми -----------------------------

    def _snapshot(self):
        return zlib.compress(self.to_uint8().tobytes(), 1)

    def _restore(self, blob):
        raw = np.frombuffer(zlib.decompress(blob), dtype=np.uint8)
        self.pixels[:] = raw.reshape(self.height, self.width, 3).astype(np.float32) / 255.0

    def begin_stroke(self):
        """Запомнить состояние перед новым мазком - один шаг отмены."""
        self._undo.append(self._snapshot())
        if len(self._undo) > self.cfg.undo_depth:
            self._undo.pop(0)
        self._redo.clear()

    @property
    def can_undo(self):
        return bool(self._undo)

    @property
    def can_redo(self):
        return bool(self._redo)

    def undo(self):
        return self._step(self._undo, self._redo)

    def redo(self):
        return self._step(self._redo, self._undo)

    def _step(self, source, target):
        if not source:
            return False
        target.append(self._snapshot())
        self._restore(source.pop())
        return True

    # -- файлы ----------------------------------------------------------------

    def export_image(self, path, quality=92):
        from PIL import Image

        img = Image.fromarray(self.to_uint8(), mode="RGB")
        if path.lower().endswith((".jpg", ".jpeg")):
            img.save(path, quality=quality, subsampling=0)
        else:
            img.save(path)
        return path

    def save_project(self, path, meta=None):
        """Файл проекта: 'AEPT', длина заголовка, заголовок JSON, сжатый растр."""
        header = {"format": "aeropaint-project", "version": 1,
                  "width": self.width, "height": self.height,
                  "saved_at": datetime.now().isoformat(timespec="seconds"),
                  "meta": meta or {}}
        head = json.dumps(header, ensure_ascii=False).encode("utf-8")
        with open(path, "wb") as fh:
            fh.write(b"AEPT" + len(head).to_bytes(4, "little") + head)
            fh.write(zlib.compress(self.to_uint8().tobytes(), 6))
        return path

    @classmethod
    def load_project(cls, path) -> "Canvas":
        with open(path, "rb") as fh:
            if fh.read(4) != b"AEPT":
                raise ValueError("файл не является проектом AeroPaint")
            head_len = int.from_bytes(fh.read(4), "little")
            if not 0 < head_len <= 65536:
                raise ValueError("Неверная длина заголовка")
            header = json.loads(fh.read(head_len).decode("utf-8"))
            if not isinstance(header, dict) or header.get("format") != "aeropaint-project" or header.get("version") != 1:
                raise ValueError("Неизвестный формат")
            w, h = header["width"], header["height"]
            for dimension in (w, h):
                if type(dimension) is not int or not 1 <= dimension <= 4096:
                    raise ValueError("Неверный размер холста")
            size = w * h * 3
            decoder = zlib.decompressobj()
            raw = decoder.decompress(fh.read(size + 65536), size + 1)
            if not decoder.eof or len(raw) != size:
                raise ValueError("Повреждён растр")
            raw = np.frombuffer(raw, dtype=np.uint8)
        cfg = CanvasConfig(width=header["width"], height=header["height"])
        canvas = cls(cfg)
        meta = header.get("meta", {})
        if not isinstance(meta, dict):
            raise ValueError("Неверные параметры проекта")
        for key in ("nozzle", "mix"):
            if key in meta and type(meta[key]) in (int, float):
                canvas.meta[key] = meta[key]
        canvas.pixels[:] = raw.reshape(cfg.height, cfg.width, 3).astype(np.float32) / 255.0
        return canvas

    def maybe_autosave(self, directory):
        """Раз в autosave_interval секунд пишет output/autosave.aept."""
        now = time.time()
        if now - self._last_autosave < self.cfg.autosave_interval:
            return None
        self._last_autosave = now
        os.makedirs(directory, exist_ok=True)
        path = os.path.join(directory, "autosave.aept")
        self.save_project(path + ".tmp", {"autosave": True})
        os.replace(path + ".tmp", path)
        return path
