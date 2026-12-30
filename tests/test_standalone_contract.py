"""Repository-local documentation links and bibliography closure."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import yaml

from golden_line.figures import FIGURES

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MANUSCRIPT = PROJECT_ROOT / "docs" / "manuscript"
BIBLIOGRAPHY = MANUSCRIPT / "references.bib"
LEGACY_MANUSCRIPT_DIR = PROJECT_ROOT / "docs" / "releases" / "legacy-manuscript"
LEGACY_MANUSCRIPT = LEGACY_MANUSCRIPT_DIR / "02a_formalism.md"
LEGACY_ASSETS = LEGACY_MANUSCRIPT_DIR / "ASSETS.md"
_LEGACY_ASSET_ROW = re.compile(
    r"^\|\s*`(?P<legacy>\.\./output/figures/[^`]+)`\s*\|\s*"
    r"`(?P<current>output/figures/[^`]+)`\s*\|",
    re.MULTILINE,
)

#: Generated, vendored, and tooling trees are not authored documentation.
SKIP_DIRS = frozenset(
    {
        ".git",
        ".venv",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        "__pycache__",
        "htmlcov",
        "output",
        "build",
    }
)

#: ``[text](target)`` with an optional pandoc title; angle-bracket autolinks and
#: bare URLs are handled by the scheme test in :func:`_relative_links`.
_LINK = re.compile(r"\[(?P<text>[^\]\n]*)\]\((?P<target>[^)\s]+)(?:\s+\"[^\"]*\")?\)")
_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")

#: Cross-reference anchors share the citation syntax but are not bibliography
#: keys; they are resolved by the renderer against the manuscript itself.
#: ``fig:`` and friends belong to pandoc-crossref; ``def:`` and ``prop:``
#: belong to the formalism filter, which consumes them before the citation
#: machinery runs. Excluding them here is not a hole: that they all resolve to
#: a declared block is exactly what ``tests/test_formalism_syntax.py`` checks,
#: from the manuscript files rather than from the bibliography.
_CROSSREF_PREFIXES = ("fig:", "tbl:", "eq:", "sec:", "lst:", "def:", "prop:")
_CITATION = re.compile(r"\[@(?P<key>[A-Za-z][A-Za-z0-9_:.-]*)")
_BIB_ENTRY = re.compile(r"^@\w+\{(?P<key>[^,\s]+),", re.MULTILINE)


def _markdown_files() -> tuple[Path, ...]:
    """Every authored markdown file in the repository."""

    files = [
        path
        for path in sorted(PROJECT_ROOT.rglob("*.md"))
        if SKIP_DIRS.isdisjoint(path.relative_to(PROJECT_ROOT).parts)
    ]
    assert files, "the documentation scan found zero markdown files"
    return tuple(files)


def _relative_links() -> tuple[tuple[Path, int, str], ...]:
    """Return ``(file, line, target)`` for every non-URL markdown link."""

    found: list[tuple[Path, int, str]] = []
    for path in _markdown_files():
        text = path.read_text(encoding="utf-8")
        for match in _LINK.finditer(text):
            target = match.group("target")
            if _SCHEME.match(target) or target.startswith(("#", "//")):
                continue
            line = text.count("\n", 0, match.start()) + 1
            found.append((path, line, target))
    assert found, "no relative markdown links were scanned; the guard is vacuous"
    return tuple(found)


def _located(path: Path, line: int, target: str) -> str:
    """Format one finding so a failure names the file, line, and link."""

    return f"{path.relative_to(PROJECT_ROOT)}:{line} -> {target}"


def _legacy_asset_map() -> dict[str, str]:
    """Read the documented legacy-reference to current-figure mapping."""

    assert LEGACY_ASSETS.is_file(), f"missing {LEGACY_ASSETS.relative_to(PROJECT_ROOT)}"
    mappings = {
        match.group("legacy"): match.group("current")
        for match in _LEGACY_ASSET_ROW.finditer(
            LEGACY_ASSETS.read_text(encoding="utf-8")
        )
    }
    assert mappings, "legacy assets page documents no figure mappings"
    return mappings


def _legacy_figure_status(
    path: Path, line: int, target: str, mapping: dict[str, str]
) -> str | None:
    """Classify a legacy snapshot link: None if not legacy, "" if documented."""

    if path.parent != LEGACY_MANUSCRIPT_DIR or not target.startswith(
        "../output/figures/"
    ):
        return None
    current = mapping.get(target)
    if current is None:
        return (
            f"{_located(path, line, target)} (undocumented legacy figure link; "
            "map it in docs/releases/legacy-manuscript/ASSETS.md)"
        )
    current_path = PROJECT_ROOT / current
    if not current_path.is_file():
        return (
            f"{_located(path, line, target)} (documented replacement "
            f"{current} is missing; run scripts/build_figures.py)"
        )
    return ""


def test_no_relative_link_escapes_the_repository_root() -> None:
    """A link out of the repository is a dependency on a checkout we do not ship.

    This is the guard that would have caught the audited defect: four links to
    ``docs/line-set.md`` sitting above the project root, two of them inside the
    manuscript and therefore inside the rendered publication. Companion works
    are named by repository URL instead, which resolves for a reader holding
    only this repository.
    """

    escaping = [
        _located(path, line, target)
        for path, line, target in _relative_links()
        if not str((path.parent / target.split("#")[0]).resolve()).startswith(
            str(PROJECT_ROOT) + "/"
        )
    ]
    assert not escaping, (
        "relative links resolve above the repository root: " + ", ".join(escaping)
    )


def test_every_relative_link_resolves_to_a_file_that_ships() -> None:
    """Links that stay inside the repository must also point at something real."""

    broken = []
    legacy_map = _legacy_asset_map()
    for path, line, target in _relative_links():
        without_anchor = target.split("#")[0]
        if not without_anchor:
            continue
        if (path.parent / without_anchor).exists():
            continue
        legacy_status = _legacy_figure_status(path, line, without_anchor, legacy_map)
        if legacy_status is not None:
            if legacy_status:
                broken.append(legacy_status)
            continue
        if re.search(r"^(?:\.\./)+output/", without_anchor):
            # The maintained manuscript embeds its plates outside the docs
            # tree; tests/test_manuscript_images.py and the artifact gate
            # verify those targets against the figure builder.
            source_dir = path.parent.relative_to(PROJECT_ROOT).as_posix()
            if source_dir == "docs/manuscript":
                continue
        broken.append(_located(path, line, target))
    assert not broken, "relative links point at absent files: " + ", ".join(broken)


def test_legacy_manuscript_figure_links_are_documented_and_resolve() -> None:
    """Archived snapshot links are allowed only through the assets map."""

    profile = (PROJECT_ROOT / "compliance_profile.yaml").read_text(encoding="utf-8")
    assert len(re.findall(r"^links\s*:", profile, re.MULTILINE)) == 1
    assert yaml.safe_load(profile)["links"]["exclude"] == [
        LEGACY_MANUSCRIPT.relative_to(PROJECT_ROOT).as_posix()
    ]
    assert hashlib.sha256(LEGACY_MANUSCRIPT.read_bytes()).hexdigest() == (
        "a6d8852fe50678c7d75089e26f1481fb759bf6cb3d2b4086826f326f4bd6b157"
    )
    mapping = _legacy_asset_map()
    targets = re.findall(
        r"!\[[^\]]*\]\(([^)]+)\)",
        LEGACY_MANUSCRIPT.read_text(encoding="utf-8"),
    )
    assert targets
    assert set(targets) == set(mapping)
    figures_dir = (PROJECT_ROOT / "output" / "figures").resolve()
    builder_pngs = {f"{name}.png" for name, *_ in FIGURES}
    for target in targets:
        original = (LEGACY_MANUSCRIPT.parent / target).resolve()
        assert PROJECT_ROOT in original.parents and not original.exists(), target
        current = mapping[target]
        assert current.startswith("output/figures/")
        current_path = (PROJECT_ROOT / current).resolve()
        assert current_path.parent == figures_dir
        assert current_path.name in builder_pngs, current
        assert current_path.is_file(), current


def _bibliography_keys() -> frozenset[str]:
    """Every key defined in the manuscript's own bibliography."""

    keys = frozenset(
        match.group("key")
        for match in _BIB_ENTRY.finditer(BIBLIOGRAPHY.read_text(encoding="utf-8"))
    )
    assert keys, "the bibliography defines no entries; citation guards are vacuous"
    return keys


def _cited_keys(path: Path) -> frozenset[str]:
    """Bibliography keys cited by one manuscript file, crossref anchors removed."""

    return frozenset(
        match.group("key")
        for match in _CITATION.finditer(path.read_text(encoding="utf-8"))
        if not match.group("key").startswith(_CROSSREF_PREFIXES)
    )


def test_every_manuscript_citation_resolves_in_this_repositorys_bibliography() -> None:
    """The manuscript's references must ship with the manuscript."""

    defined = _bibliography_keys()
    cited: set[str] = set()
    for path in sorted(MANUSCRIPT.glob("*.md")):
        cited |= _cited_keys(path)
    assert cited, "no manuscript citations were scanned; the guard is vacuous"
    assert not (cited - defined), (
        f"citations without a bibliography entry: {cited - defined}"
    )
