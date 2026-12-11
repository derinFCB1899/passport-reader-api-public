"""Create a bit-for-bit sharded copy of the pinned 2B checkpoint for low-commit Windows hosts."""

import argparse
import hashlib
import json
import shutil
import struct
import tempfile
from pathlib import Path

from passport_reader.config import QWEN_2B

# Hugging Face LFS SHA-256 at QWEN_2B.revision. No tensor is decoded or recast.
SOURCE_SHA = "7de1838c87a5349b016c26a1c3f7d2bc400a3d485f95ef39a7059ffd734977a0"
SHARD_TARGET = 128 * 1024**2


def read_header(handle):
    length, = struct.unpack("<Q", handle.read(8))
    if length > 16 * 1024**2:
        raise ValueError("Unexpected safetensors header size")
    return json.loads(handle.read(length))


def groups(header):
    items = sorted(((k, v) for k, v in header.items() if k != "__metadata__"),
                   key=lambda item: item[1]["data_offsets"][0])
    batch, size = [], 0
    for name, tensor in items:
        start, end = tensor["data_offsets"]
        if batch and size + end - start > SHARD_TARGET:
            yield batch
            batch, size = [], 0
        batch.append((name, tensor))
        size += end - start
    if batch:
        yield batch


def repackage(source, destination):
    path = source / "model.safetensors"
    with path.open("rb") as weights:
        if hashlib.file_digest(weights, "sha256").hexdigest() != SOURCE_SHA:
            raise ValueError("Source differs from the pinned Qwen 2B checkpoint")
        weights.seek(0)
        original = read_header(weights)
        payload_start = weights.tell()
        batches = list(groups(original))
        weight_map = {}
        copied_bytes = 0
        shard_digests = {}
        for i, batch in enumerate(batches, 1):
            name = f"model-{i:05d}-of-{len(batches):05d}.safetensors"
            header = {"__metadata__": original.get("__metadata__", {"format": "pt"})}
            size = 0
            for key, tensor in batch:
                start, end = tensor["data_offsets"]
                if start != copied_bytes + size:
                    raise ValueError("Unexpected non-contiguous tensor layout")
                header[key] = {**tensor, "data_offsets": [size, size + end - start]}
                size += end - start
                weight_map[key] = name
            encoded = json.dumps(header, separators=(",", ":")).encode("utf-8")
            encoded += b" " * (-len(encoded) % 8)
            expected = hashlib.sha256()
            with (destination / name).open("xb") as out:
                out.write(struct.pack("<Q", len(encoded)))
                out.write(encoded)
                remaining = size
                while remaining:
                    chunk = weights.read(min(4 * 1024**2, remaining))
                    if not chunk:
                        raise ValueError("Truncated original tensor payload")
                    expected.update(chunk)
                    out.write(chunk)
                    remaining -= len(chunk)
            # Verify the persisted header, dtype/shape map and every payload byte.
            with (destination / name).open("rb") as out:
                if read_header(out) != header or hashlib.file_digest(out, "sha256").digest() != expected.digest():
                    raise ValueError("Shard integrity check failed")
                out.seek(0)
                shard_digests[name] = hashlib.file_digest(out, "sha256").hexdigest()
            copied_bytes += size
        if payload_start + copied_bytes != path.stat().st_size:
            raise ValueError("Original payload has trailing data")
    for name in ("config.json", "generation_config.json"):
        shutil.copyfile(source / name, destination / name)
    index = {"metadata": {"total_size": copied_bytes}, "weight_map": weight_map}
    (destination / "model.safetensors.index.json").write_text(json.dumps(index), encoding="utf-8")
    manifest = {"repo": QWEN_2B.repo, "revision": QWEN_2B.revision, "source_sha256": SOURCE_SHA,
                "tensors": len(weight_map), "payload_bytes": copied_bytes, "shards": shard_digests}
    (destination / "provenance.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main():
    from huggingface_hub import snapshot_download
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(".model-cache/qwen2b-sharded"))
    destination = parser.parse_args().output.resolve()
    source = Path(snapshot_download(QWEN_2B.repo, revision=QWEN_2B.revision, local_files_only=True))
    if destination.exists():
        parser.exit(1, "Choose an unused directory for the new shard set.\n")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="sbm-shards-", dir=destination.parent) as tmp:
        staging = Path(tmp) / "weights"
        staging.mkdir()
        manifest = repackage(source, staging)
        staging.rename(destination)
    print(f"Verified {manifest['tensors']} tensors across {len(manifest['shards'])} files in {destination}")


if __name__ == "__main__":
    main()
