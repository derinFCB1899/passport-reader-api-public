"""Print a privacy-safe inventory for the demo and comparable experiment reports."""

import json
import os
import platform
import shutil
import subprocess
from importlib import metadata

import psutil


def inventory():
    packages = {}
    for key in ("fastapi", "uvicorn", "starlette", "pydantic", "python-multipart", "Pillow", "psutil",
                "torch", "torchvision", "transformers", "peft", "accelerate", "bitsandbytes"):
        try:
            packages[key] = metadata.version(key)
        except metadata.PackageNotFoundError:
            packages[key] = None
    result = {"os": platform.platform(), "python": platform.python_version(), "cpu": platform.processor(),
              "logical_cores": os.cpu_count(), "memory_gib": round(psutil.virtual_memory().total / 2**30, 2),
              "available_memory_gib": round(psutil.virtual_memory().available / 2**30, 2),
              "packages": packages, "gpu_inventory": None, "torch_cuda": None}
    if tool := shutil.which("nvidia-smi"):
        run = subprocess.run([tool, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=15)
        if run.returncode == 0:
            result["gpu_inventory"] = run.stdout.strip().splitlines()
    if packages["torch"]:
        import torch
        result["torch_cuda"] = {"runtime": torch.version.cuda, "available": torch.cuda.is_available()}
    return result


if __name__ == "__main__":
    print(json.dumps(inventory(), indent=2))
