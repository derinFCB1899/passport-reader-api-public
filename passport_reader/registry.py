"""One model per worker, with serialized initialization and inference."""

from gc import collect
from threading import Lock
from time import perf_counter

from .config import EXPERIMENTS, FAST_ID, OCR_ID, Settings
from .ocr import TesseractAdapter
from .reliability import Adapter, DateFormat, resolve, withhold_conflicts
from .engine import FIELDS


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
        for key in [OCR_ID, FAST_ID, *EXPERIMENTS]:
            base, adapter = EXPERIMENTS.get(key, (None, None))
            backend = {OCR_ID: "tesseract", FAST_ID: "fastmrz"}.get(key, "transformers")
            rows.append({"id": key, "enabled": key in self.settings.enabled,
                         "loaded": key == self._id, "backend": backend,
                         "base": vars(base) if base else None, "adapter": vars(adapter) if adapter else None,
                         "device": "cpu" if base is None else self.settings.device,
                         "precision": None if base is None else self.settings.precision})
        return rows

    def predict(self, image, key, start, *, seven_fields=False, date_format: DateFormat = "mrz"):
        if key not in self.settings.enabled:
            raise ValueError("Model is disabled")
        with self._lock:
            if key != self._id:
                self._adapter, self._id = None, None
                collect()
                if key == OCR_ID:
                    self._adapter = TesseractAdapter(model_id=key)
                elif key == FAST_ID:
                    try:
                        from .fast_td3 import FastAdapter
                        self._adapter = FastAdapter(key)
                    except (ImportError, OSError) as exc:
                        raise ModelUnavailable("Install requirements-fastmrz.txt") from exc
                else:
                    from .vlm import QwenAdapter
                    self._adapter = QwenAdapter(key, self.settings)
                self._id = key
            evidence = self._adapter.observe(image)
            if seven_fields:
                aliases = {"birth_date": "date_of_birth", "expiry_date": "date_of_expiry"}
                fields = {k: evidence.agreed_mrz_fields.get(aliases.get(k, k)) for k in FIELDS}
                return withhold_conflicts(fields, evidence.visual, evidence.visual_confirmed,
                                          date_format=date_format)
            return resolve(evidence, self._adapter.info, round(1000 * (perf_counter() - start), 3))

    def runtime(self):
        """Describe the resident adapter after inference without loading another model."""
        with self._lock:
            if self._adapter is None:
                return None
            if self._id in (OCR_ID, FAST_ID):
                return {"backend": "fastmrz" if self._id == FAST_ID else "tesseract",
                        "device": "cpu", "revision": self._adapter.info.revision}
            base, adapter = EXPERIMENTS[self._id]
            return {**self._adapter.runtime(), "base": vars(base),
                    "adapter": vars(adapter) if adapter else None}
