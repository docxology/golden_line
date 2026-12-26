"""Local release-evidence runner and command-line entry point."""

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from .paths import PROJECT_ROOT
from .raster import renderer_provenance
from .registry import GOLDEN_ASPIRATIONS
from .serialization import registry_digest

_COVERAGE_REPORT_ARG = "--cov-report=json:output/evidence/coverage.json"

LOCAL_GATES = (
    (
        "uv",
        "run",
        "pytest",
        "tests/",
        "--cov=src",
        "--cov-branch",
        "--cov-report=term-missing",
        _COVERAGE_REPORT_ARG,
    ),
    ("uv", "run", "ruff", "check", "src", "tests", "scripts"),
    ("uv", "run", "ruff", "format", "--check", "src", "tests", "scripts"),
    ("uv", "run", "mypy", "src/golden_line"),
    ("uv", "run", "python", "scripts/check_registry.py"),
    ("uv", "run", "python", "scripts/build_figures.py"),
    ("uv", "run", "python", "scripts/check_artifacts.py"),
    ("uv", "run", "python", "scripts/gen_api_docs.py", "--check"),
    ("uv", "run", "python", "scripts/gen_formalism_ledger.py", "--check"),
)


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        [
            "git",
            "--no-optional-locks",
            "-c",
            "core.fsmonitor=false",
            "-C",
            str(root),
            *args,
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _untracked(root: Path) -> list[str]:
    return [
        name
        for name in _git(
            root, "ls-files", "--others", "--exclude-standard"
        ).splitlines()
        if not name.startswith("graft/")
    ]


def _source_snapshot(root: Path) -> dict[str, str]:
    """Bind current tracked and non-ignored source bytes, not only HEAD."""
    names = subprocess.run(
        [
            "git",
            "--no-optional-locks",
            "-c",
            "core.fsmonitor=false",
            "-C",
            str(root),
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "-z",
        ],
        check=True,
        capture_output=True,
    ).stdout.split(b"\0")
    snapshot = {}
    for raw_name in sorted(set(names)):
        if not raw_name:
            continue
        name = raw_name.decode(sys.getfilesystemencoding(), "surrogateescape")
        if name.startswith("graft/"):
            continue
        path = root / name
        if path.is_symlink():
            snapshot[name] = hashlib.sha256(
                ("symlink:" + str(path.readlink())).encode("utf-8")
            ).hexdigest()
        elif path.is_file():
            snapshot[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        else:
            snapshot[name] = "missing"
    return snapshot


def _snapshot_digest(snapshot: dict[str, str]) -> str:
    return hashlib.sha256(
        json.dumps(
            snapshot, sort_keys=True, ensure_ascii=True, separators=(",", ":")
        ).encode("ascii")
    ).hexdigest()


def _resolve_commands(
    commands: tuple[tuple[str, ...], ...], destination: Path
) -> tuple[tuple[str, ...], ...]:
    coverage = f"--cov-report=json:{(destination / 'coverage.json').resolve()}"
    return tuple(
        tuple(coverage if part == _COVERAGE_REPORT_ARG else part for part in command)
        for command in commands
    )


def collect_evidence(
    root: Path,
    destination: Path,
    *,
    commands: tuple[tuple[str, ...], ...] = LOCAL_GATES,
) -> dict:
    """Run real commands and record exact-revision evidence, even on failure.

    Success requires clean tracked source and zero exit status for every gate.
    External manuscript rendering is a separate receipt, never inferred here.
    """
    destination.mkdir(parents=True, exist_ok=True)
    complete_gate_surface = commands == LOCAL_GATES
    resolved_commands = _resolve_commands(commands, destination)
    commit = _git(root, "rev-parse", "HEAD")
    untracked = _untracked(root)
    tracked_status = _git(root, "status", "--porcelain", "--untracked-files=no")
    dirty = bool(tracked_status) or bool(untracked)
    source_snapshot = _source_snapshot(root)
    outputs = []
    for index, command in enumerate(resolved_commands, start=1):
        try:
            result = subprocess.run(
                command, cwd=root, capture_output=True, text=True, check=False
            )
            status, output = result.returncode, result.stdout + result.stderr
        except OSError as exc:
            status, output = 127, str(exc)
        filename = f"gate-{index:02d}.log"
        (destination / filename).write_text(output, encoding="utf-8")
        outputs.append(
            {
                "argv": list(command),
                "exit_status": status,
                "output_file": filename,
                "output_sha256": hashlib.sha256(output.encode("utf-8")).hexdigest(),
            }
        )
    renderer_issue = None
    try:
        _, renderer = renderer_provenance()
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        renderer = {}
        renderer_issue = str(exc)
    unchanged = (
        _git(root, "rev-parse", "HEAD") == commit
        and _git(root, "status", "--porcelain", "--untracked-files=no")
        == tracked_status
        and _untracked(root) == untracked
        and _source_snapshot(root) == source_snapshot
    )
    artifacts = {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for folder in ("figures", "pdf", "web", "html", "epub")
        for path in sorted((root / "output" / folder).rglob("*"))
        if path.is_file()
    }
    manifest = {
        "schema_version": "golden-line.release-evidence/1.0",
        "source_commit": commit,
        "tracked_source_dirty": dirty,
        "untracked_source_paths": untracked,
        "working_source_sha256": _snapshot_digest(source_snapshot),
        "working_source_files": source_snapshot,
        "complete_gate_surface": complete_gate_surface,
        "source_unchanged": unchanged,
        "recorded_at": datetime.now(UTC).isoformat(),
        "python": platform.python_version(),
        "python_prefix": str(Path(sys.prefix).resolve()),
        "python_base_prefix": str(Path(sys.base_prefix).resolve()),
        "lock_sha256": hashlib.sha256((root / "uv.lock").read_bytes()).hexdigest(),
        "renderer": renderer,
        "renderer_issue": renderer_issue,
        "registry_digest": registry_digest(GOLDEN_ASPIRATIONS),
        "commands": outputs,
        "artifact_sha256": artifacts,
        "external_render": {
            "status": "not_run",
            "reason": "separate external toolchain receipt required",
        },
        "passed": complete_gate_surface
        and not dirty
        and unchanged
        and renderer_issue is None
        and all(record["exit_status"] == 0 for record in outputs),
    }
    (destination / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output", type=Path, default=PROJECT_ROOT / "output" / "evidence"
    )
    args = parser.parse_args()
    manifest = collect_evidence(PROJECT_ROOT, args.output)
    print(json.dumps(manifest, indent=2))
    return 0 if manifest["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
