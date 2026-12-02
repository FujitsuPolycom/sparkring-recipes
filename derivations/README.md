# Derived Checkpoint Recipes

New derived-checkpoint transformation modules (referenced by
`sparkring-derived-checkpoint/v1` manifests under `profiles/checkpoints/`)
belong in this `derivations/` directory.

The two existing derived checkpoints keep their revision-bound recipe paths
under `runtime/common/` so their derived revision IDs (SHA-256 of base, donor,
recipe path, and recipe bytes) remain unchanged:

- [`runtime/common/csf_serving.py`](../runtime/common/csf_serving.py) — NVFP4-CSF serving layout derivation (`sparkring-derived/GLM-5.3-NVFP4-CSF-Serving`)
- [`runtime/common/mxfp8_attention.py`](../runtime/common/mxfp8_attention.py) — Qwen3.8-Flash-Next MXFP8 attention derivation (`sparkring-derived/Qwen3.8-Flash-Next-NVFP4-QAD5500-MXFP8-Attention`)
