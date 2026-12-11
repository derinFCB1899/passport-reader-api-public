"""OCR candidates for the benchmark. Each uses the API's two-view TD3 reader."""

from functools import partial
from importlib import metadata
from pathlib import Path

from passport_reader import engine


MODEL_IDS = ("tesseract-fast", "tesseract-best", "ppocr-v4")
RAPIDOCR_VERSION = "1.4.4"
PP_MODEL = "models/ch_PP-OCRv4_rec_infer.onnx"


def _ppocr_recognizer():
    # Import the optional inference stack only when this model is selected.
    package = metadata.distribution("rapidocr-onnxruntime")
    if package.version != RAPIDOCR_VERSION:
        raise ValueError(f"Expected rapidocr-onnxruntime=={RAPIDOCR_VERSION}, found {package.version}")
    import numpy as np
    from rapidocr_onnxruntime.ch_ppocr_rec import TextRecognizer
    from rapidocr_onnxruntime.utils import read_yaml

    directory = Path(package.locate_file("rapidocr_onnxruntime"))
    config = read_yaml(str(directory / "config.yaml"))["Rec"]
    config.update(model_path=str(directory / PP_MODEL), intra_op_num_threads=1, inter_op_num_threads=1)
    recognizer = TextRecognizer(config)

    def recognize(view, pieces):
        # The ONNX model expects three channels. All three contain the same gray
        # pixels from the shared crop. Only the recognition model runs here.
        strips = [np.asarray(piece.strip(view).convert("RGB")) for piece in pieces]
        readings, _ = recognizer(strips)
        results = {}
        for piece, (value, score) in zip(pieces, readings, strict=True):
            if piece.field == "marker":
                # This decoder has no word boxes. Require all five cells before
                # accepting its leading P as the document marker.
                is_passport = (len(value) == 5 and value.startswith("P")
                               and all(char in engine.LETTERS + "<" for char in value))
                results[piece] = "P" if is_passport else None
            else:
                results[piece] = engine.accepted_text(piece, value, 100 * score)
        return results

    return recognize


def build_extractor(model_id: str, *, tessdata_dir: str | Path | None = None):
    """Load one model once and return a PIL image → seven-field dictionary callable."""
    if model_id not in MODEL_IDS:
        raise ValueError(f"Unknown OCR model {model_id!r}. Available models: {', '.join(MODEL_IDS)}")
    if model_id == "ppocr-v4":
        if tessdata_dir is not None:
            raise ValueError("tessdata_dir applies only to Tesseract models")
        recognizer = _ppocr_recognizer()
    else:
        if model_id == "tesseract-best" and tessdata_dir is None:
            raise ValueError("tesseract-best requires its own tessdata_dir")
        if tessdata_dir is not None:
            tessdata_dir = Path(tessdata_dir).resolve()
            if not (tessdata_dir / "eng.traineddata").is_file():
                raise FileNotFoundError(tessdata_dir / "eng.traineddata")
        recognizer = engine.tesseract_recognizer(tessdata_dir)
    return partial(engine.extract, recognizer=recognizer)
