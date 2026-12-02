# SparkRing Recipes

Model serving profiles, checkpoint pins, derived-checkpoint recipes, container
image locks, model-specific vLLM/SparkCache plugins, and benchmark records for
[**SparkRing**](https://github.com/FujitsuPolycom/sparkring) across two to eight
directly cabled NVIDIA DGX Sparks.

- **Core transport, fabric & installer:** [`FujitsuPolycom/sparkring`](https://github.com/FujitsuPolycom/sparkring) (switchless RDMA fabric, drop-in `libnccl.so.2` via `libsircl`, SIRCL ring sessions, host controller, Web/TUI dashboard, and Install Builder).
- **This repository (`sparkring-recipe-repo/v1`):** Versioned serving profiles, pinned Hugging Face checkpoints, container image locks (`runtime/releases/`), model overrides (`overrides/`), model-specific plugins (`integrations/`), and benchmark receipts (`performance/`).

## Profiles

| Model | Checkpoint | Sparks | `--profile` value | Context | KV tokens | Thinking |
|---|---|---|---|---|---|---|
| Qwen3.8-Flash-Next | [CSF (NVFP4/MXFP8), Local Inference Lab](https://huggingface.co/local-inference-lab/Qwen3.8-Flash-Next-NVFP4-MXFP8-CSF-QAD) | 2 | `qwen38-flash-next-tp2` | 262K | [2.5M](performance/records/images/dev-20261010-kraken-csf-sircl032-libsircl060cd-plugins-status036-kv-pools-20261012.md) | on · xhigh |
| Qwen3.8-Flash-Next | [NVFP4 QAD, Local Inference Lab](https://huggingface.co/local-inference-lab/Qwen3.8-Flash-Next-NVFP4) | 4 | `qwen38-flash-next-tp4` | 262K | [2.8M](performance/records/images/dev-20261010-kraken-csf-sircl032-libsircl060cd-plugins-status036-release-2026.10.3-plain-tp4-20261013.md) | on · xhigh |
| GLM-5.3-Flash | [CSF (NVFP4/MXFP8)](https://huggingface.co/local-inference-lab/GLM-5.3-Flash-NVFP4-MXFP8-CSF-QAD) | 2 | `glm53-flash-tp2` | 1M | [1.5M](performance/records/images/dev-20261010-kraken-csf-sircl032-libsircl060cd-plugins-status036-glm53-flash-nvfp4-spark-tp2-dcp2-pair-20261013.md) | always · high |
| GLM-5.3-Flash | [CSF (NVFP4/MXFP8)](https://huggingface.co/local-inference-lab/GLM-5.3-Flash-NVFP4-MXFP8-CSF-QAD), DCP2 | 2 | `glm53-flash-tp2-dcp2` | 1M | [4.1M](performance/records/images/dev-20261010-kraken-csf-sircl032-libsircl060cd-plugins-status036-glm53-flash-nvfp4-spark-tp2-dcp2-pair-20261013.md) | always · high |
| GLM-5.3-Flash | [CSF (NVFP4/MXFP8)](https://huggingface.co/local-inference-lab/GLM-5.3-Flash-NVFP4-MXFP8-CSF-QAD) | 4 | `glm53-flash-tp4` | 1M | [5.7M](performance/records/images/dev-20261010-kraken-csf-sircl032-libsircl060cd-plugins-status036-release-2026.10.3-plain-tp4-20261013.md) | always · high |
| GLM-5.3 | [NVFP4, Local Inference Lab](https://huggingface.co/local-inference-lab/GLM-5.3-NVFP4) | 8 | `glm53-nvfp4-tp8` | 1M | [3.4M](performance/records/images/dev-20261010-kraken-csf-sircl032-libsircl060cd-plugins-status036-kv-pools-20261012.md) | always · high |
| MiMo-V2.6-Flash-MOPD | [Xiaomi MiMo](https://huggingface.co/XiaomiMiMo/MiMo-V2.6-Flash-MOPD) | 2 | `mimo-v26-flash-mopd-tp2` | 262K | [656K](performance/records/images/dev-20261004-kraken-matrix-20261004.md) | on |
| MiMo-V2.6-Flash-MOPD | [Xiaomi MiMo](https://huggingface.co/XiaomiMiMo/MiMo-V2.6-Flash-MOPD) | 4 | `mimo-v26-flash-mopd-tp4` | 262K | [2.2M](performance/records/images/dev-20261004-kraken-matrix-20261004.md) | on |
| DeepSeek-V4.1-Flash | [FP8/MXFP4, DeepSeek](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash) | 4 | `deepseek-v41-flash-tp4` | 1M | [12.8M](performance/records/images/dev-20261013-dcp2prefill-status038-sircl-tp6-deepseek-v41-flash-tp4-kv-ring8-20261014.md) | on · high |
| Swift-1.5-Qwen3.8-Flash-Next | [NVFP4 experts/BF16, UkisAI](https://huggingface.co/ukisai/Swift-1.5-Qwen3.8-Flash-Next-NVFP4) | 2 | `swift15-qwen38-flash-next-tp2` | 262K | [2.9M](performance/records/images/dev-20261004-kraken-matrix-20261004.md) | on · xhigh |
| Swift-1.5-Qwen3.8-Flash-Next | [NVFP4 experts/BF16, UkisAI](https://huggingface.co/ukisai/Swift-1.5-Qwen3.8-Flash-Next-NVFP4) | 4 | `swift15-qwen38-flash-next-tp4` | 262K | [3.1M](performance/records/images/dev-20261004-kraken-matrix-20261004.md) | on · xhigh |

`glm53-flash-tp2-dcp2` splits the KV cache across the pair (decode-context
parallelism 2). It, `glm53-nvfp4-tp8`, and `swift15-qwen38-flash-next-tp4` are
research-only; the other rows are implemented. The six-Spark GLM-5.3 profile
`glm53-nvfp4-csf-tp6` runs on positions 0-5 of an eight-Spark ring
(research-only). More profiles and options: [profile catalog](profiles/README.md).

## Speed

> **Historical baseline (release `2026.10.2` only):** The table below records
> output tok/s measured with `llm-inference-bench 0.7.6` at temperature 1 and
> 32K context on release `2026.10.2`'s image (one start per profile without
> research options). Releases `2026.10.4` and `2026.10.5` do not have a
> matching full-matrix speed sweep yet; treat these numbers as a historical
> reference for `2026.10.2`, not current release benchmarks. See
> [Benchmarks and test results](performance/benchmarks.md) for methodology and
> per-profile receipts.

Records:
[every cell's raw source](performance/records/images/release-2026.10.2-speed-32k-20261012.md),
[rings of four](performance/records/images/dev-20261010-kraken-csf-sircl032-libsircl060cd-plugins-status036-release-2026.10.3-plain-ring4-20261012.md),
[ring of eight](performance/records/images/dev-20261010-kraken-csf-sircl032-libsircl060cd-plugins-status036-release-2026.10.3-plain-ring8-20261012.md),
[paths of four](performance/records/images/dev-20261010-kraken-csf-sircl032-libsircl060cd-plugins-status036-release-2026.10.3-plain-tp4-20261013.md).

| Model | Checkpoint | Sparks | `--profile` | Decode, 1 / 4 / 8 streams | Prefill, 32K prompt | Coding peak | Layout |
|---|---|---|---|---|---|---|---|
| DeepSeek-V4.1-Flash | FP8/MXFP4 | 8 | `deepseek-v41-flash-tp8` | 74 / 174 / 259 | 4,851 | 134 | ring of eight |
| DeepSeek-V4.1-Flash | FP8/MXFP4 | 4 | `deepseek-v41-flash-tp4` | 71 / 137 / 194 | 4,388 | 102 | ring of four |
| DeepSeek-V4.1-Flash | FP8/MXFP4 | 4 | `deepseek-v41-flash-tp4` | 70 / 139 / 198 | 4,426 | 102 | path of four |
| GLM-5.3 | NVFP4 | 8 | `glm53-nvfp4-tp8` | 46 / 94 / 129 | 1,387 | 51 | ring of eight |
| GLM-5.3-Flash | CSF | 4 | `glm53-flash-tp4` | 68 / 135 / 204 | 3,165 | 80 | path of four |
| GLM-5.3-Flash | CSF | 2 | `glm53-flash-tp2` | 38 / 83 / 113 | 2,420 | 49 | pair |
| Qwen3.8-Flash-Next | QAD step 5500 | 4 | `qwen38-flash-next-tp4` | 73 / 204 / 288 | 4,553 | 112 | ring of four |
| Qwen3.8-Flash-Next | QAD step 5500 | 4 | `qwen38-flash-next-tp4` | 78 / 210 / 274 | 4,377 | 111 | path of four |
| Qwen3.8-Flash-Next | CSF | 2 | `qwen38-flash-next-tp2` | 68 / 150 / 219 | 3,716 | 91 | pair |

## Quick start

1. Install [**SparkRing**](https://github.com/FujitsuPolycom/sparkring) on your
   cabled DGX Sparks (or configure commands with the
   [Install Builder](https://fujitsupolycom.github.io/sparkring/)).
2. Point SparkRing at a local checkout or unpacked release of this repository
   (100% offline, zero outbound network calls):

```bash
# Explicit local directory
sudo sparkring install --recipes-dir /path/to/sparkring-recipes --profile glm53-flash-tp4

# Environment override (for scripts, CI, or local checkouts)
export SPARKRING_RECIPES_DIR=/path/to/sparkring-recipes
sparkring models
sparkring images --profile glm53-flash-tp4
```

### Offline & airgapped `.deb` / tarball packaging

Each tagged release publishes both a verified tarball
(`sparkring-recipes-<tag>.tar.gz` + `.sha256`) and a companion Debian package
(`sparkring-recipes_<ver>_all.deb`, `Architecture: all`):

```bash
# Install on Node A beside sparkring_*_arm64.deb (drops verified recipes into /usr/share/sparkring/recipes/)
sudo apt install ./sparkring_*_arm64.deb ./sparkring-recipes_*_all.deb

# SparkRing auto-detects /usr/share/sparkring/recipes/ with zero outbound internet calls
sudo sparkring install --profile glm53-flash-tp4
```

Build both release artifacts locally from a clean commit:

```bash
python scripts/build_recipes_deb.py --output dist
```

## Archived Gen-1 / Legacy Runtimes

Retired Generation-1 model runtimes (`runtime/glm53-spark-mtp3-mesh/`,
`runtime/glm53-flash-jj-r8-gb10/`, `runtime/sparkring/jovian-r33/`) and the
legacy profiles tied exclusively to them are **not** carried forward into this
repository. They remain preserved permanently in Git history at tag
[`FujitsuPolycom/sparkring@pre-recipes-split`](https://github.com/FujitsuPolycom/sparkring/tree/pre-recipes-split)
(commit `e4b210edba3a2f0a2c151f09df74dcea62a4f6fc`).

## Repository Layout & Validation

- [`recipes.json`](recipes.json) — `sparkring-recipe-repo/v1` manifest (`core_api_version: 1`)
- [`profiles/`](profiles/README.md) — 40 active serving/deployment profiles (25 catalog + 15 research), checkpoint pin manifests, thinking tables, storage policy, and generated Compose examples
- [`overrides/`](overrides/experimental-overrides.json) — experimental serving overrides and SparkCache debug logging contracts
- [`derivations/`](derivations/README.md) — derived-checkpoint recipes (`runtime/common/csf_serving.py`, `runtime/common/mxfp8_attention.py`)
- [`runtime/releases/`](runtime/releases/README.md) — pinned installer image locks (`dev-*`), `installer-releases.json`, and `installer-capabilities.json`
- [`runtime/images/`](runtime/images/README.md) — model image compositions and `derive_*` layer builders
- [`integrations/`](integrations/sparkcache/README.md) — model-specific vLLM plugins (`ds41_row_shard`, `qwen4_prefill`) and SparkCache integration
- [`performance/`](performance/README.md) — model benchmark records, enhancement catalog ([`enhancements.md`](performance/enhancements.md)), KV capacity table, and validation/A-B harnesses

Validate this repository offline against a pinned `FujitsuPolycom/sparkring` checkout:

```bash
python ../sparkring/scripts/validate_recipes.py --recipes-dir . --core-root ../sparkring --check-generated
```

## Attribution & Licenses

SparkRing recipes reference models created by Local Inference Lab, Inc. and
licensed under the Local Inference Lab License, Version 1.0
(https://local-inference-lab.ai/), as well as checkpoints published by DeepSeek,
Xiaomi MiMo, UkisAI, JMNI Labs, and NVIDIA.

Code and metadata in this repository are licensed under [Apache-2.0](LICENSE).
Model weights and third-party components keep their own terms; see the model
cards and [third-party notices](THIRD_PARTY_NOTICES.md).
