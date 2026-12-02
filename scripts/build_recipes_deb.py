#!/usr/bin/env python3
"""Build reproducible offline release artifacts for ``FujitsuPolycom/sparkring-recipes``.

Produces from a clean Git commit (or ``--allow-dirty`` working tree for local
rehearsal):

1. ``sparkring-recipes-<tag>.tar.gz`` + ``.sha256`` — deterministic PAX gzip
   archive containing the verified recipes payload (``recipes.json``,
   ``profiles/``, ``overrides/``, ``derivations/``, active ``runtime/``
   locks/recipes, model-specific ``integrations/``, active launcher scripts,
   and license/pointer docs), excluding ``performance/`` dumps and all Python
   test suites (``test_*.py``, ``*_test.py``, ``conftest.py``, ``tests/``).
2. ``sparkring-recipes_<debver>_all.deb`` + ``.deb.sha256`` — ``Architecture: all``
   Debian package installing that exact verified payload into
   ``/usr/share/sparkring/recipes/`` for airgapped and offline SparkRing sites.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
INSTALL_PREFIX = "usr/share/sparkring/recipes"
DISTRIBUTION_SCHEMA = "sparkring-recipes-distribution/v1"

PAYLOAD_ROOT_FILES = frozenset({
    "recipes.json",
    "README.md",
    "LICENSE",
    "NOTICE",
    "THIRD_PARTY_NOTICES.md",
})
PAYLOAD_TOP_DIRS = frozenset({
    "profiles",
    "overrides",
    "derivations",
    "docs",
    "integrations",
    "runtime",
    "scripts",
})
EXCLUDED_SUBTREES = (
    "performance/",
    "runtime/common/fixtures/",
    "runtime/images/",
    "scripts/config/",
    ".github/",
)
EXCLUDED_SCRIPT_PREFIXES = (
    "build_",
    "check_",
    "generate_",
    "pin_",
)
ACTIVE_RELEASE_TOP_FILES = frozenset({
    "runtime/releases/README.md",
    "runtime/releases/installer-releases.json",
    "runtime/releases/installer-capabilities.json",
})
ACTIVE_RELEASE_CONFIG_NAMES = frozenset({
    "installer-image.json",
    "release.json",
    "publication.json",
    "glm-profile-contract.json",
})
EXCLUDED_ARCHIVE_SUFFIXES = (".tar.gz", ".tgz", ".gz")


def is_test_path(parts: list[str]) -> bool:
    """Whether POSIX path components belong to a Python test file or ``tests/`` directory."""
    if "tests" in parts[:-1] or parts[-1] == "tests":
        return True
    name = parts[-1]
    return name == "conftest.py" or (
        name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py"))
    )


def is_recipes_payload_path(relative: str) -> bool:
    """Whether ``relative`` belongs in the slim offline recipes payload."""
    normalized = str(relative).lstrip("./").rstrip("/")
    if not normalized:
        return False
    if any(
        normalized == prefix.rstrip("/") or normalized.startswith(prefix)
        for prefix in EXCLUDED_SUBTREES
    ):
        return False
    if normalized.lower().endswith(EXCLUDED_ARCHIVE_SUFFIXES):
        return False
    parts = normalized.split("/")
    if is_test_path(parts):
        return False
    if len(parts) == 1:
        return normalized in PAYLOAD_ROOT_FILES
    if parts[0] not in PAYLOAD_TOP_DIRS:
        return False
    if parts[0] == "scripts":
        if len(parts) != 2:
            return False
        name = parts[1]
        if any(name.startswith(prefix) for prefix in EXCLUDED_SCRIPT_PREFIXES):
            return False
        return name.endswith((".sh", ".py"))
    if parts[0] == "runtime" and len(parts) >= 2:
        sub = parts[1]
        if sub == "releases":
            if normalized in ACTIVE_RELEASE_TOP_FILES:
                return True
            if len(parts) == 4 and parts[3] in ACTIVE_RELEASE_CONFIG_NAMES:
                return True
            if len(parts) == 5 and parts[3] == "sources" and parts[4] == "manifest.json":
                return True
            return False
        if sub == "sparkring":
            return normalized == "runtime/sparkring/source_image/glm53-tp4-lock.json"
    return True


def deb_version_from_tag(tag: str) -> str:
    """Convert a release tag (e.g. ``v2026.10.5-recipes.1``) into a Debian version."""
    cleaned = tag.strip()
    if cleaned.startswith(("v", "V")):
        cleaned = cleaned[1:]
    cleaned = cleaned.replace("-", "+")
    if not re.fullmatch(r"[0-9][A-Za-z0-9.+~]*", cleaned):
        raise ValueError(
            f"Tag {tag!r} does not produce a valid Debian upstream version: {cleaned!r}"
        )
    return cleaned


def deb_file_name(version: str) -> str:
    """Debian package file name with ``~`` written as ``.`` for GitHub release compatibility."""
    return f"sparkring-recipes_{version.replace('~', '.')}_all.deb"


def tarball_file_name(tag: str) -> str:
    """Tarball release asset name for ``tag``."""
    safe_tag = tag.strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", safe_tag):
        raise ValueError(f"Tag {tag!r} contains unsupported filename characters")
    return f"sparkring-recipes-{safe_tag}.tar.gz"


def git_identity(root: Path, *, allow_dirty: bool = False) -> tuple[str, int]:
    """Return ``(commit_sha, commit_epoch)`` from ``root``, refusing dirty trees by default."""
    if not allow_dirty:
        dirty = subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=root, text=True
        ).strip()
        if dirty:
            raise ValueError(
                "Repository has uncommitted changes; commit first or pass --allow-dirty"
            )
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=root, text=True
    ).strip()
    epoch = int(
        subprocess.check_output(
            ["git", "show", "-s", "--format=%ct", revision], cwd=root, text=True
        ).strip()
    )
    return revision, epoch


def _collect_payload_files(
    root: Path, revision: str, *, allow_dirty: bool = False
) -> dict[str, tuple[bytes, int]]:
    """Collect ``{posix_rel: (bytes, mode)}`` for every selected recipes payload file."""
    collected: dict[str, tuple[bytes, int]] = {}
    if not allow_dirty:
        raw_tar = subprocess.check_output(
            ["git", "archive", "--format=tar", revision], cwd=root
        )
        with tarfile.open(fileobj=io.BytesIO(raw_tar), mode="r:") as archive:
            for member in archive.getmembers():
                if not member.isfile() and not member.isdir():
                    raise ValueError(f"Archive contains non-regular entry: {member.name}")
                if not member.isfile():
                    continue
                if not is_recipes_payload_path(member.name):
                    continue
                extracted = archive.extractfile(member)
                assert extracted is not None
                mode = 0o755 if (member.mode & 0o111) else 0o644
                collected[member.name] = (extracted.read(), mode)
    else:
        for path in sorted(root.rglob("*")):
            if path.is_symlink():
                raise ValueError(f"Source tree contains symlink: {path}")
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            if rel.startswith(".git/") or not is_recipes_payload_path(rel):
                continue
            mode = 0o755 if (rel.endswith(".sh") or (path.stat().st_mode & 0o111)) else 0o644
            collected[rel] = (path.read_bytes(), mode)

    if "recipes.json" not in collected:
        raise ValueError("Payload is missing required root recipes.json manifest")
    manifest = json.loads(collected["recipes.json"][0].decode("utf-8"))
    if manifest.get("schema") != "sparkring-recipe-repo/v1":
        raise ValueError("recipes.json must declare schema 'sparkring-recipe-repo/v1'")
    return dict(sorted(collected.items()))


def write_deterministic_tarball(
    files: dict[str, tuple[bytes, int]],
    output_tar_gz: Path,
    *,
    epoch: int,
) -> str:
    """Write a reproducible PAX ``.tar.gz`` of ``files`` and return its SHA-256."""
    buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buf, compresslevel=6, mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as archive:
            for rel, (data, mode) in sorted(files.items()):
                info = tarfile.TarInfo(name=rel)
                info.size = len(data)
                info.mtime = epoch
                info.mode = mode
                info.uid = 0
                info.gid = 0
                info.uname = ""
                info.gname = ""
                archive.addfile(info, io.BytesIO(data))
    raw = buf.getvalue()
    output_tar_gz.parent.mkdir(parents=True, exist_ok=True)
    output_tar_gz.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    sha_path = output_tar_gz.with_name(output_tar_gz.name + ".sha256")
    sha_path.write_text(f"{digest}  {output_tar_gz.name}\n", encoding="utf-8", newline="\n")
    return digest


def build(
    root: Path,
    output: Path,
    *,
    tag: str | None = None,
    version: str | None = None,
    tarball_only: bool = False,
    allow_dirty: bool = False,
    dpkg_deb: str | None = None,
) -> dict:
    """Build deterministic ``.tar.gz`` (+ ``.sha256``) and ``_all.deb`` (+ ``.sha256``)."""
    root = Path(root).resolve()
    output = Path(output).resolve()
    revision, epoch = git_identity(root, allow_dirty=allow_dirty)

    if tag is None:
        tag = f"v0.1.0-dev.{epoch}+git{revision[:12]}"
    if version is None:
        if re.fullmatch(r"v0\.1\.0-dev\.\d+\+git[0-9a-f]+", tag):
            version = f"0.1.0~dev.{epoch}+git{revision[:12]}"
        else:
            version = deb_version_from_tag(tag)
    if not re.fullmatch(r"[0-9][A-Za-z0-9.+~]*", version):
        raise ValueError("Use a Debian upstream version without a revision suffix")

    output.mkdir(parents=True, exist_ok=True)
    tarball_path = output / tarball_file_name(tag)
    deb_path = output / deb_file_name(version)
    if tarball_path.exists() or (not tarball_only and deb_path.exists()):
        raise ValueError("Output artifact already exists; choose a separate output directory")

    files = _collect_payload_files(root, revision, allow_dirty=allow_dirty)
    digests = {rel: hashlib.sha256(data).hexdigest() for rel, (data, _) in files.items()}
    distribution_doc = {
        "schema": DISTRIBUTION_SCHEMA,
        "revision": revision,
        "tag": tag,
        "version": version,
        "source_date_epoch": epoch,
        "architecture": "all",
        "install_prefix": "/" + INSTALL_PREFIX,
        "file_count": len(digests),
        "files": digests,
    }
    dist_bytes = (json.dumps(distribution_doc, indent=2, sort_keys=True) + "\n").encode("utf-8")
    packaged_files = dict(sorted({**files, "recipes-distribution.json": (dist_bytes, 0o644)}.items()))

    tarball_sha256 = write_deterministic_tarball(packaged_files, tarball_path, epoch=epoch)

    result: dict = {
        "revision": revision,
        "tag": tag,
        "version": version,
        "source_date_epoch": epoch,
        "file_count": len(packaged_files),
        "tarball": str(tarball_path),
        "tarball_sha256": tarball_sha256,
        "deb": None,
        "deb_sha256": None,
    }
    if tarball_only:
        return result

    dpkg_bin = dpkg_deb or shutil.which("dpkg-deb")
    if not dpkg_bin:
        raise ValueError(
            "dpkg-deb not found on PATH; run on Linux/WSL or pass --tarball-only"
        )

    with tempfile.TemporaryDirectory(prefix="sparkring-recipes-deb-") as temp:
        package = Path(temp) / "package"
        payload_dir = package / INSTALL_PREFIX
        control_dir = package / "DEBIAN"
        payload_dir.mkdir(parents=True)
        control_dir.mkdir(parents=True)

        for rel, (data, mode) in packaged_files.items():
            dest = payload_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            dest.chmod(mode)

        installed_kib = max(
            1, sum(len(data) for data, _ in packaged_files.values()) // 1024
        )
        control_text = (
            "Package: sparkring-recipes\n"
            f"Version: {version}\n"
            "Section: admin\n"
            "Priority: optional\n"
            "Architecture: all\n"
            "Maintainer: SparkRing contributors\n"
            "Recommends: sparkring (>= 0.1.0)\n"
            f"Installed-Size: {installed_kib}\n"
            "Description: Offline model serving profiles, pins, and image locks for SparkRing\n"
            " Installs verified SparkRing model recipes, checkpoint pin manifests,\n"
            " derived-checkpoint recipes, overrides, and container image locks into\n"
            " /usr/share/sparkring/recipes/ for offline and airgapped clusters.\n"
        )
        (control_dir / "control").write_text(control_text, encoding="utf-8", newline="\n")

        for path in [package, *package.rglob("*")]:
            if path.is_dir():
                path.chmod(0o755)
            os.utime(path, (epoch, epoch))

        env = {**os.environ, "SOURCE_DATE_EPOCH": str(epoch), "TZ": "UTC", "LC_ALL": "C"}
        subprocess.run(
            [dpkg_bin, "--root-owner-group", "-Zxz", "-z6", "--build", str(package), str(deb_path)],
            check=True,
            env=env,
            stdout=sys.stderr,
        )

    deb_sha256 = hashlib.sha256(deb_path.read_bytes()).hexdigest()
    deb_path.with_name(deb_path.name + ".sha256").write_text(
        f"{deb_sha256}  {deb_path.name}\n", encoding="utf-8", newline="\n"
    )
    result["deb"] = str(deb_path)
    result["deb_sha256"] = deb_sha256
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    parser.add_argument("--tag", default=None, help="release tag (e.g. v2026.10.5-recipes.1)")
    parser.add_argument("--version", default=None, help="explicit Debian upstream version")
    parser.add_argument(
        "--tarball-only",
        action="store_true",
        help="build only sparkring-recipes-<tag>.tar.gz + .sha256 without invoking dpkg-deb",
    )
    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="allow building from a working tree with uncommitted changes",
    )
    args = parser.parse_args(argv)
    try:
        summary = build(
            ROOT,
            args.output,
            tag=args.tag,
            version=args.version,
            tarball_only=args.tarball_only,
            allow_dirty=args.allow_dirty,
        )
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"Recipes package build failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
