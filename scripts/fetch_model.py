"""Fetch exact revisions for offline experiments. Only public model artifacts are transferred."""

import argparse

from huggingface_hub import snapshot_download

from passport_reader.config import EXPERIMENTS


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", choices=EXPERIMENTS)
    base, adapter = EXPERIMENTS[p.parse_args().model]
    snapshot_download(base.repo, revision=base.revision, max_workers=1,
                      allow_patterns=["*.json", "*.safetensors", "*.txt", "*.jinja", "*.model", "LICENSE*"])
    if adapter:
        snapshot_download(adapter.repo, revision=adapter.revision, max_workers=1,
                          allow_patterns=["adapter_config.json", "adapter_model.safetensors", "LICENSE*"])
    print("Local cache contains the requested revision(s).")


if __name__ == "__main__":
    main()
