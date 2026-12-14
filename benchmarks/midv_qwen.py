"""Qwen3-VL reader for paired MRZ crops. Also runs as a standalone Colab cell."""


def make_qwen():
    """Load the fixed 2B checkpoint once and return a pair of uncorrected transcripts."""
    import json
    import os
    from pathlib import Path

    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoProcessor, Qwen3VLForConditionalGeneration

    if not torch.cuda.is_available():
        raise RuntimeError("Qwen3-VL requires a GPU runtime for this benchmark.")

    repo = "Qwen/Qwen3-VL-2B-Instruct"
    revision = "89644892e4d85e24eaac8bacfd4f463576704203"
    shard_dir = os.getenv("PASSPORT_SHARD_DIR")
    if shard_dir:
        metadata = json.loads((Path(shard_dir) / "provenance.json").read_text(encoding="utf-8"))
        if (metadata["repo"], metadata["revision"]) != (repo, revision):
            raise ValueError("Local Qwen checkpoint does not match the benchmark revision.")
    snapshot = snapshot_download(
        repo, revision=revision, local_files_only=bool(shard_dir),
        allow_patterns=["*.json", "*.txt", "*.jinja", "*.safetensors"],
    )
    processor = AutoProcessor.from_pretrained(
        snapshot, local_files_only=True, trust_remote_code=False
    )
    processor.tokenizer.padding_side = "left"
    model = Qwen3VLForConditionalGeneration.from_pretrained(
        shard_dir or snapshot, use_safetensors=True,
        local_files_only=True, trust_remote_code=False, dtype=torch.float16,
        device_map={"": "cuda"}, attn_implementation="sdpa",
    ).eval()
    prompt = (
        "Transcribe this single passport MRZ line exactly as printed, including every <. "
        "Do not infer, repair or complete missing characters. Return only the line, "
        "with no explanation or formatting. Return an empty answer if unreadable."
    )
    chat = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": prompt}]}]
    text = processor.apply_chat_template(chat, tokenize=False, add_generation_prompt=True)

    @torch.inference_mode()
    def predict(lines):
        # Decode separately in the same batch so a runaway first row cannot consume row two.
        top, bottom = lines
        batch = processor(text=[text, text], images=[top, bottom], padding=True,
                          return_tensors="pt").to("cuda")
        generated = model.generate(**batch, do_sample=False, num_beams=1, max_new_tokens=72)
        tokens = generated[:, batch.input_ids.shape[1]:]
        return tuple(processor.batch_decode(tokens, skip_special_tokens=True,
                                            clean_up_tokenization_spaces=False))

    return predict
