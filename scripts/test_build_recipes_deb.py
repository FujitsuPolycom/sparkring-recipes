"""Unit tests for ``scripts/build_recipes_deb.py``."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile

import pytest

from scripts import build_recipes_deb as builder


def _init_sample_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    files = {
        "recipes.json": json.dumps(
            {
                "schema": "sparkring-recipe-repo/v1",
                "core_api_version": 1,
                "catalogs": {"main": "profiles/catalog.json"},
            },
            indent=2,
        )
        + "\n",
        "README.md": "# Sample Recipes\n",
        "LICENSE": "Apache-2.0\n",
        "profiles/catalog.json": json.dumps({"schema": "sparkring-catalog/v1", "profiles": []}) + "\n",
        "profiles/demo/profile.json": '{"schema":"sparkring-deployment/v1"}\n',
        "overrides/experimental-overrides.json": '{"schema":"sparkring-experimental-overrides/v1","overrides":{}}\n',
        "derivations/README.md": "# Derivations\n",
        "runtime/common/csf_serving.py": "VALUE = 1\n",
        "runtime/common/test_csf_serving.py": "def test_skip(): pass\n",
        "runtime/releases/installer-releases.json": "{}\n",
        "runtime/releases/installer-capabilities.json": "{}\n",
        "runtime/releases/dev-sample/installer-image.json": "{}\n",
        "runtime/releases/dev-sample/notes.md": "ignored non-config note\n",
        "integrations/vllm/ds41_row_shard/plugin.py": "OK = True\n",
        "integrations/vllm/ds41_row_shard/tests/test_plugin.py": "def test_skip(): pass\n",
        "performance/records/demo.md": "benchmark dump excluded\n",
        "performance/enhancements.json": "{}\n",
        "scripts/deepseek_v4_pair_serve.sh": "#!/usr/bin/env bash\necho ok\n",
        "scripts/build_recipes_deb.py": "# excluded builder\n",
        "scripts/test_build_recipes_deb.py": "# excluded test\n",
        ".github/workflows/ci.yml": "name: CI\n",
    }
    for rel, content in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")

    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
        "GIT_AUTHOR_DATE": "1760000000 +0000",
        "GIT_COMMITTER_DATE": "1760000000 +0000",
    }
    subprocess.run(["git", "init", "-b", "main"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "add", "."], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "seed"], cwd=repo, check=True, env=env, capture_output=True)
    return repo


def test_payload_filter_excludes_performance_tests_and_ci() -> None:
    assert builder.is_recipes_payload_path("recipes.json")
    assert builder.is_recipes_payload_path("profiles/catalog.json")
    assert builder.is_recipes_payload_path("overrides/experimental-overrides.json")
    assert builder.is_recipes_payload_path("derivations/README.md")
    assert builder.is_recipes_payload_path("runtime/common/csf_serving.py")
    assert builder.is_recipes_payload_path("runtime/releases/installer-releases.json")
    assert builder.is_recipes_payload_path("runtime/releases/dev-1/installer-image.json")
    assert builder.is_recipes_payload_path("runtime/releases/shared-1/sources/manifest.json")
    assert builder.is_recipes_payload_path("integrations/vllm/ds41_row_shard/plugin.py")
    assert builder.is_recipes_payload_path("scripts/deepseek_v4_pair_serve.sh")

    assert not builder.is_recipes_payload_path("performance/records/foo.md")
    assert not builder.is_recipes_payload_path("performance/enhancements.json")
    assert not builder.is_recipes_payload_path("runtime/common/test_csf_serving.py")
    assert not builder.is_recipes_payload_path("integrations/vllm/ds41_row_shard/tests/test_x.py")
    assert not builder.is_recipes_payload_path("scripts/test_build_recipes_deb.py")
    assert not builder.is_recipes_payload_path("scripts/build_recipes_deb.py")
    assert not builder.is_recipes_payload_path("scripts/generate_profiles.py")
    assert not builder.is_recipes_payload_path(".github/workflows/ci.yml")
    assert not builder.is_recipes_payload_path("runtime/releases/dev-1/extra.tar.gz")
    assert not builder.is_recipes_payload_path("runtime/releases/dev-1/README.md")


def test_version_and_filename_helpers() -> None:
    assert builder.deb_version_from_tag("v2026.10.5-recipes.1") == "2026.10.5+recipes.1"
    assert builder.deb_file_name("0.1.0~dev.1+gitabcdef123456") == "sparkring-recipes_0.1.0.dev.1+gitabcdef123456_all.deb"
    assert builder.tarball_file_name("v2026.10.5-recipes.1") == "sparkring-recipes-v2026.10.5-recipes.1.tar.gz"
    with pytest.raises(ValueError):
        builder.deb_version_from_tag("not-a-version")


def test_reproducible_tarball_build_and_manifest(tmp_path: Path) -> None:
    repo = _init_sample_repo(tmp_path)
    out1 = tmp_path / "out1"
    out2 = tmp_path / "out2"

    r1 = builder.build(repo, out1, tag="v2026.10.5-recipes.1", tarball_only=True)
    r2 = builder.build(repo, out2, tag="v2026.10.5-recipes.1", tarball_only=True)

    assert r1["tarball_sha256"] == r2["tarball_sha256"]
    tar_path = Path(r1["tarball"])
    assert tar_path.name == "sparkring-recipes-v2026.10.5-recipes.1.tar.gz"
    sha_file = tar_path.with_name(tar_path.name + ".sha256")
    assert sha_file.read_text(encoding="utf-8") == f"{r1['tarball_sha256']}  {tar_path.name}\n"
    assert hashlib.sha256(tar_path.read_bytes()).hexdigest() == r1["tarball_sha256"]

    with tarfile.open(tar_path, "r:gz") as archive:
        names = set(archive.getnames())
        assert "recipes.json" in names
        assert "recipes-distribution.json" in names
        assert "profiles/demo/profile.json" in names
        assert "overrides/experimental-overrides.json" in names
        assert "runtime/common/csf_serving.py" in names
        assert "runtime/releases/dev-sample/installer-image.json" in names
        assert "scripts/deepseek_v4_pair_serve.sh" in names
        assert not any(n.startswith("performance/") for n in names)
        assert not any("test_" in n or "/tests/" in n for n in names)
        assert "runtime/releases/dev-sample/notes.md" not in names
        dist = json.loads(archive.extractfile("recipes-distribution.json").read().decode("utf-8"))
        assert dist["schema"] == builder.DISTRIBUTION_SCHEMA
        assert dist["architecture"] == "all"
        assert dist["install_prefix"] == "/usr/share/sparkring/recipes"


def test_dirty_tree_refused_without_allow_dirty(tmp_path: Path) -> None:
    repo = _init_sample_repo(tmp_path)
    (repo / "README.md").write_text("# Modified\n", encoding="utf-8", newline="\n")
    with pytest.raises(ValueError, match="uncommitted changes"):
        builder.build(repo, tmp_path / "out", tag="v2026.10.5-recipes.1", tarball_only=True)


def test_deb_build_with_real_dpkg_deb(tmp_path: Path) -> None:
    if not shutil.which("dpkg-deb"):
        pytest.skip("dpkg-deb is not installed on this host")
    repo = _init_sample_repo(tmp_path)
    out = tmp_path / "deb-out"
    res = builder.build(repo, out, tag="v2026.10.5-recipes.1")
    deb = Path(res["deb"])
    assert deb.is_file()
    assert deb.name == "sparkring-recipes_2026.10.5+recipes.1_all.deb"
    assert hashlib.sha256(deb.read_bytes()).hexdigest() == res["deb_sha256"]

    info = subprocess.check_output(["dpkg-deb", "--info", str(deb)], text=True)
    assert "Package: sparkring-recipes" in info
    assert "Architecture: all" in info
    assert "Version: 2026.10.5+recipes.1" in info

    contents = subprocess.check_output(["dpkg-deb", "--contents", str(deb)], text=True)
    assert "/usr/share/sparkring/recipes/recipes.json" in contents
    assert "/usr/share/sparkring/recipes/recipes-distribution.json" in contents
    assert "/usr/share/sparkring/recipes/performance/" not in contents
    assert "test_csf_serving.py" not in contents
