"""CPU readers for pairs of isolated, top-to-bottom MIDV MRZ line crops."""


def make_easyocr():
    """EasyOCR 1.7.2, English generation 2. Skip page detection."""
    from pathlib import Path

    import easyocr
    import numpy as np

    cache = Path(".cache/easyocr")
    reader = easyocr.Reader(
        ["en"], gpu=False, detector=False, recog_network="english_g2",
        model_storage_directory=str(cache / "model"),
        user_network_directory=str(cache / "user_network"),
        verbose=False, quantize=False,
    )

    def read(line):
        result = reader.recognize(np.asarray(line.convert("L")), detail=0, reformat=False)
        return result[0] if result else ""

    def predict(lines):
        top, bottom = lines
        return read(top), read(bottom)

    return predict


def make_ppocr():
    """PaddleOCR PP-OCRv4 recognition weights via RapidOCR ONNX Runtime 1.4.4."""
    from pathlib import Path

    import numpy as np
    import rapidocr_onnxruntime
    from rapidocr_onnxruntime.ch_ppocr_rec import TextRecognizer
    from rapidocr_onnxruntime.utils import read_yaml

    root = Path(rapidocr_onnxruntime.__file__).parent
    config = read_yaml(str(root / "config.yaml"))["Rec"]
    config.update(
        model_path=str(root / "models" / "ch_PP-OCRv4_rec_infer.onnx"),
        use_cuda=False, use_dml=False, intra_op_num_threads=1, inter_op_num_threads=1,
    )
    reader = TextRecognizer(config)

    def predict(lines):
        top, bottom = lines
        # RapidOCR's NumPy interface expects BGR, not Pillow's RGB ordering.
        batch = [np.asarray(line.convert("RGB"))[:, :, ::-1].copy() for line in (top, bottom)]
        result, _ = reader(batch)
        return tuple(text or "" for text, _score in result)

    return predict
