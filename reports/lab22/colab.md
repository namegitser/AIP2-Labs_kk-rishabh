# Part A — the fine-tune run (Kaggle, in place of Colab)

We ran the handout notebook on Kaggle instead of Colab. Two cells were edited: paths changed to read from
`/kaggle/input` and write to `/kaggle/working`. The training recipe was not changed. The full log is in
`kaggle/kaggle_log_file_lab22.txt`.

| Item | Value |
|---|---|
| Platform | Kaggle notebook, 2× Tesla T4 (15,360 MiB each); Unsloth used **1** GPU |
| Versions | unsloth 2026.12.6, transformers 5.18.0, torch 2.11.0+cu130, CUDA toolkit 13.0, Triton 3.6.0 |
| Base | Qwen2.5-3B-Instruct, 4-bit QLoRA |
| Data | `train_set/` (manifest hash eccbf461ccf7e95e): 800 examples, 1 epoch |
| Steps | 100 (batch 2 × grad-accum 4 = 8) |
| Trainable params | 29,933,568 of 3,115,872,256 (0.96%) |
| Training wall time | **25.4 min** |
| Peak GPU memory | **9.94 GiB** |
| Final eval loss | **0.0019**. The per-step training-loss table did not survive in the downloaded log. |
| Export | merged 16-bit → GGUF f16 → **Q4_K_M, 1.93 GB** (`Qwen2.5-3B-Instruct.Q4_K_M.gguf`); export took ~5 min |
| Whole notebook | ~34 min (2,036 s) |

An eval loss of 0.0019 is very low. The model has learnt the output *format* and the training
distribution almost perfectly, so it tells us nothing about the 120 test tickets. Only the paired
scoring in `paired.txt` does.

**Served locally**: `ollama create aip2-lab22-ft` from the unchanged Unsloth Modelfile. The harness
sends temperature 0.0, which overrides the Modelfile's 1.5, so the base and the fine-tune are both scored greedily
with the same prompt, extractor and context (8192).

**Sovereignty**: the training data left our machine for Kaggle (Google infrastructure). That is fine for this
synthetic data. With real customer tickets it would not be, and training would have to run on
our own GPU or the HPC. Inference afterwards is fully local (Ollama, CPU).

**Hold-out run**: not done, to save time. See report.md for the reference row.
