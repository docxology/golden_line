"""Generated API reference pages stay current and cover the public exports."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

from golden_line.api_docs import (
    GENERATED_MODULES,
    PUBLIC_MODULES,
    check_api_docs,
    generated_pages,
    public_exports,
    render_index_page,
    render_module_page,
    write_api_docs,
)

ROOT = Path(__file__).resolve().parents[1]


def _project_copy(tmp_path: Path) -> Path:
    clone = tmp_path / "golden_line"
    shutil.copytree(
        ROOT / "src" / "golden_line",
        clone / "src" / "golden_line",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copytree(ROOT / "docs" / "api", clone / "docs" / "api")
    return clone


def test_committed_api_docs_match_source() -> None:
    assert check_api_docs() == []


def test_generated_pages_cover_public_modules_and_exports() -> None:
    pages = generated_pages()
    assert set(PUBLIC_MODULES) <= set(GENERATED_MODULES)
    assert "release_evidence" in GENERATED_MODULES
    exports = public_exports()
    assert set(PUBLIC_MODULES) <= set(exports)
    for module, names in exports.items():
        page = pages[f"docs/api/{module}.md"]
        for name in names:
            assert f"`{name}`" in page, (module, name)
    assert (
        "python -m golden_line.release_evidence"
        in pages["docs/api/release_evidence.md"]
    )
    index = pages["docs/api/index.md"]
    assert index == render_index_page()
    for module in GENERATED_MODULES:
        assert f"]({module}.md)" in index


def test_generated_pages_are_deterministic_and_free_of_machine_paths() -> None:
    pages = generated_pages()
    for module in GENERATED_MODULES:
        page = pages[f"docs/api/{module}.md"]
        assert render_module_page(module) == page
        assert str(ROOT) not in page
        assert re.search(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", page) is None
        assert f"](../../src/golden_line/{module}.py)" in page


def test_drift_check_detects_stale_missing_and_unlinked_pages(tmp_path: Path) -> None:
    clone = _project_copy(tmp_path)
    assert check_api_docs(clone) == []
    analysis_page = clone / "docs" / "api" / "analysis.md"
    original = analysis_page.read_text(encoding="utf-8")
    analysis_page.write_text(original + "\nstale paragraph\n", encoding="utf-8")
    assert check_api_docs(clone) == ["stale generated API page: docs/api/analysis.md"]
    analysis_page.unlink()
    assert check_api_docs(clone) == ["missing generated API page: docs/api/analysis.md"]
    write_api_docs(clone)
    assert check_api_docs(clone) == []
    version_page = clone / "docs" / "api" / "version.md"
    version_page.unlink()
    assert check_api_docs(clone) == ["missing generated API page: docs/api/version.md"]
    write_api_docs(clone)
    readme = clone / "docs" / "api" / "README.md"
    original_readme = readme.read_text(encoding="utf-8")
    readme.write_text(
        original_readme.replace("](analysis.md)", "](missing.md)"),
        encoding="utf-8",
    )
    assert check_api_docs(clone) == ["docs/api/README.md does not link to analysis.md"]
    readme.write_text(original_readme, encoding="utf-8")
    write_api_docs(clone)
    index_page = clone / "docs" / "api" / "index.md"
    index_page.write_text("# stale index\n", encoding="utf-8")
    assert check_api_docs(clone) == ["stale generated API page: docs/api/index.md"]
    write_api_docs(clone)
    readme.write_text(
        original_readme.replace("](index.md)", "](missing.md)"),
        encoding="utf-8",
    )
    assert check_api_docs(clone) == ["docs/api/README.md does not link to index.md"]
    readme.write_text(original_readme, encoding="utf-8")
    (clone / "docs" / "api" / "stale-module.md").write_text(
        "# stale\n", encoding="utf-8"
    )
    assert check_api_docs(clone) == ["unexpected API page: docs/api/stale-module.md"]


def test_write_api_docs_regenerates_modified_pages(tmp_path: Path) -> None:
    clone = _project_copy(tmp_path)
    page = clone / "docs" / "api" / "models.md"
    page.write_text("# outdated\n", encoding="utf-8")
    written = write_api_docs(clone)
    assert len(written) == len(GENERATED_MODULES) + 1
    assert check_api_docs(clone) == []
    assert page.read_text(encoding="utf-8") == render_module_page("models", clone)


def test_gen_api_docs_check_cli_reports_current_docs() -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "gen_api_docs.py"), "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "PASS" in result.stdout
    assert "FAIL" not in result.stdout
