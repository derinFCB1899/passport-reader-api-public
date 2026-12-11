"""One model per worker, with serialized initialization and inference."""

from gc import collect
from threading import Lock
from time import perf_counter

from .config import EXPERIMENTS, OCR_ID, Settings
from .ocr import TesseractAdapter
from .reliability import Adapter, resolve


class ModelUnavailable(RuntimeError):
    """Local dependencies, weights or resources are unavailable."""


class AdapterRegistry:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._lock = Lock()
        self._id = None
        self._adapter: Adapter | None = None

    def catalog(self):
        rows = []
        for key in [OCR_ID, *EXPERIMENTS]:
            base, adapter = EXPERIMENTS.get(key, (None, None))
            rows.append({"id": key, "enabled": key in self.settings.enabled,
                         "loaded": key == self._id, "backend": "tesseract" if base is None else "transformers",
                         "base": vars(base) if base else None, "adapter": vars(adapter) if adapter else None,
                         "device": "cpu" if base is None else self.settings.device,
                         "precision": None if base is None else self.settings.precision})
        return rows

    def predict(self, image, key, start):
        if key not in self.settings.enabled:
            raise ValueError("Model is disabled")
        with self._lock:
            if key != self._id:
                self._adapter, self._id = None, None
                collect()
                if key == OCR_ID:
                    self._adapter = TesseractAdapter(model_id=key)
                else:
                    from .vlm import QwenAdapter
                    self._adapter = QwenAdapter(key, self.settings)
                self._id = key
            evidence = self._adapter.observe(image)
            return resolve(evidence, self._adapter.info, round(1000 * (perf_counter() - start), 3))

    def runtime(self):
        """Describe the resident adapter after inference without loading another model."""
        with self._lock:
            if self._adapter is None:
                return None
            if self._id == OCR_ID:
                return {"backend": "tesseract", "device": "cpu", "revision": self._adapter.info.revision}
            base, adapter = EXPERIMENTS[self._id]
            return {**self._adapter.runtime(), "base": vars(base),
                    "adapter": vars(adapter) if adapter else None}
