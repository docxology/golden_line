"""Version agreement, canonical citation URLs, licensing, and disclosure boundaries."""

from __future__ import annotations

import fnmatch
import json
import re
import shutil
import subprocess
import tomllib
from pathlib import Path, PurePosixPath

import pytest
import yaml

from golden_line import __version__

ROOT = Path(__file__).resolve().parents[1]
CITATION = ROOT / "CITATION.cff"
ZENODO = ROOT / ".zenodo.json"
CONFIG = ROOT / "docs" / "manuscript" / "config.yaml"
LICENSE = ROOT / "LICENSE"
REUSE = ROOT / "REUSE.toml"
MIT_LICENSE = ROOT / "LICENSES" / "MIT.txt"
CC_LICENSE = ROOT / "LICENSES" / "CC-BY-4.0.txt"

SELF = "golden_line"
# Retained citation cohort, not an exhaustive membership declaration.
SIBLINGS = (
    "red_line",
    "black_line",
    "white_line",
    "green_line",
    "blue_line",
    "violet_line",
    "silver_line",
    "copper_line",
    "iron_line",
    "line_set",
    "witness_register",
)
PUBLICATION = ROOT / "docs" / "publication.md"


def _config_paper_version() -> str:
    text = CONFIG.read_text(encoding="utf-8")
    in_paper = False
    for line in text.splitlines():
        if line.strip() and not line.startswith((" ", "#")):
            in_paper = line.strip() == "paper:"
            continue
        if in_paper:
            match = re.match(r'\s+version:\s*"([^"]+)"\s*$', line)
            if match:
                return match.group(1)
    raise AssertionError("paper.version not found in manuscript/config.yaml")


def _cff_field(name: str) -> str:
    for line in CITATION.read_text(encoding="utf-8").splitlines():
        match = re.match(rf'{name}:\s*"([^"]+)"\s*$', line)
        if match:
            return match.group(1)
    raise AssertionError(f"{name} not found in CITATION.cff")


def test_the_four_version_statements_agree() -> None:
    """Package, manuscript, CITATION.cff, and .zenodo.json state one version."""

    zenodo = json.loads(ZENODO.read_text(encoding="utf-8"))
    assert _cff_field("version") == __version__
    assert zenodo["version"] == __version__
    assert _config_paper_version() == __version__


def test_the_citation_names_this_repository_exactly() -> None:
    expected = f"https://github.com/docxology/{SELF}"
    assert _cff_field("repository-code") == expected
    zenodo = json.loads(ZENODO.read_text(encoding="utf-8"))
    supplements = [
        item["identifier"]
        for item in zenodo["related_identifiers"]
        if item["relation"] == "isSupplementTo"
    ]
    assert supplements == [expected]


def test_retained_citation_cohort_uses_exact_repository_urls() -> None:
    citation = CITATION.read_text(encoding="utf-8")
    zenodo = json.loads(ZENODO.read_text(encoding="utf-8"))
    publication = PUBLICATION.read_text(encoding="utf-8")
    identifiers = {item["identifier"] for item in zenodo["related_identifiers"]}
    for sibling in SIBLINGS:
        url = f"https://github.com/docxology/{sibling}"
        assert f'repository-code: "{url}"' in citation, sibling
        assert url in identifiers, sibling
        assert url in publication, sibling


def test_zenodo_url_relations_are_canonical() -> None:
    zenodo = json.loads(ZENODO.read_text(encoding="utf-8"))
    by_url = {
        item["identifier"]: item["relation"]
        for item in zenodo["related_identifiers"]
        if item["scheme"] == "url"
    }
    self_url = f"https://github.com/docxology/{SELF}"
    assert by_url.pop(self_url) == "isSupplementTo"
    expected = {
        f"https://github.com/docxology/{sibling}": (
            "isPartOf" if sibling == "line_set" else "references"
        )
        for sibling in SIBLINGS
    }
    assert by_url == expected


def test_zenodo_doi_relations_match_citation_and_publication() -> None:
    citation = yaml.safe_load(CITATION.read_text(encoding="utf-8"))
    zenodo = json.loads(ZENODO.read_text(encoding="utf-8"))
    zenodo_dois = {
        item["identifier"]: item["relation"]
        for item in zenodo["related_identifiers"]
        if item["scheme"] == "doi"
    }
    references = citation["references"]
    cff_dois = {ref["doi"].lower() for ref in references if "doi" in ref}
    publication = PUBLICATION.read_text(encoding="utf-8")
    publication_dois = set(re.findall(r"10\.5281/zenodo\.\d+", publication))
    assert set(zenodo_dois) == cff_dois == publication_dois
    sibling_dois = {
        ref["doi"].lower()
        for ref in references
        if "doi" in ref and "repository-code" in ref
    }
    historical = cff_dois - sibling_dois
    assert historical
    assert all(zenodo_dois[doi] == "references" for doi in historical)
    assert all(zenodo_dois[doi] == "cites" for doi in sibling_dois)
    for ref in references:
        if ref.get("doi", "").lower() in historical:
            notes = ref.get("notes", "").lower()
            assert "historical" in notes or "previously" in notes
    superseded = {
        "10.5281/zenodo.21754236",
        "10.5281/zenodo.21754244",
        "10.5281/zenodo.21754246",
    }
    assert superseded.isdisjoint(zenodo_dois)


def test_only_line_set_is_marked_part_of_golden_line() -> None:
    zenodo = json.loads(ZENODO.read_text(encoding="utf-8"))
    part_of = {
        item["identifier"]
        for item in zenodo["related_identifiers"]
        if item["relation"] == "isPartOf"
    }
    assert part_of == {"https://github.com/docxology/line_set"}


def test_active_documentation_has_no_private_sibling_claims() -> None:
    active = (
        ROOT / "README.md",
        ROOT / "docs" / "README.md",
        ROOT / "docs" / "architecture.md",
        ROOT / "docs" / "evidence-records.md",
        PUBLICATION,
        ROOT / "docs" / "manuscript" / "01_introduction.md",
        ROOT / "docs" / "manuscript" / "01b_line_set_relationship.md",
        ROOT / ".agents" / "skills" / "golden-line" / "SKILL.md",
        ROOT / "src" / "golden_line" / "evidence_records.py",
    )
    for path in active:
        text = path.read_text(encoding="utf-8")
        assert "access-controlled" not in text.lower(), path
        assert "daf-golden-line" not in text, path
        assert "daf-skills" not in text, path


def test_the_license_declares_both_halves() -> None:
    text = LICENSE.read_text(encoding="utf-8")
    assert "MIT License" in text
    assert "CC BY 4.0" in text or "CC-BY-4.0" in text
    assert "creativecommons.org/licenses/by/4.0" in text
    assert "Permission is hereby granted, free of charge" in text


def test_pyproject_declares_dual_license_metadata() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]
    assert project["license"] == "MIT AND CC-BY-4.0"
    license_files = project["license-files"]
    assert set(license_files) == {
        "LICENSE",
        "LICENSES/MIT.txt",
        "LICENSES/CC-BY-4.0.txt",
    }
    for relative in license_files:
        assert (ROOT / relative).is_file(), relative


def test_license_texts_match_root_license() -> None:
    root_text = LICENSE.read_text(encoding="utf-8")
    mit_text = MIT_LICENSE.read_text(encoding="utf-8")
    cc_text = CC_LICENSE.read_text(encoding="utf-8")
    assert "MIT License" in mit_text
    assert "Copyright (c) 2026 Daniel Ari Friedman" in mit_text
    assert "Permission is hereby granted, free of charge" in mit_text
    _, mit_section = root_text.split("---\n\n", 1)
    assert mit_section.strip() == mit_text.strip()
    assert len(cc_text) > 10_000
    assert cc_text.startswith("Attribution 4.0 International")
    assert "Creative Commons Attribution 4.0 International Public License" in cc_text
    for number in range(1, 9):
        assert f"Section {number} --" in cc_text
    assert "creativecommons.org/licenses/by/4.0/legalcode" in root_text


def test_reuse_map_covers_paths_with_valid_identifiers() -> None:
    data = tomllib.loads(REUSE.read_text(encoding="utf-8"))
    assert data["version"] == 1
    annotations = data["annotations"]
    assert annotations
    parsed: list[tuple[list[str], str]] = []
    allowed = {"MIT", "CC-BY-4.0"}
    for annotation in annotations:
        raw_paths = annotation["path"]
        paths = [raw_paths] if isinstance(raw_paths, str) else list(raw_paths)
        assert paths
        for pattern in paths:
            assert not pattern.startswith("/")
            assert ".." not in PurePosixPath(pattern).parts
            assert list(ROOT.glob(pattern)), pattern
        copyrights = annotation["SPDX-FileCopyrightText"]
        if isinstance(copyrights, str):
            copyrights = [copyrights]
        assert copyrights
        assert all(isinstance(item, str) and item.strip() for item in copyrights)
        expression = annotation["SPDX-License-Identifier"]
        identifiers = [
            part.strip() for part in re.split(r"\s+(?:AND|OR)\s+", expression)
        ]
        assert identifiers
        assert set(identifiers) <= allowed
        for identifier in identifiers:
            text_path = ROOT / "LICENSES" / f"{identifier}.txt"
            assert text_path.is_file()
            assert text_path.stat().st_size > 0
        parsed.append((paths, expression))
    expected = {
        "src/golden_line/progress.py": "MIT",
        "tests/test_publication_metadata.py": "MIT",
        "scripts/check_artifacts.py": "MIT",
        "pyproject.toml": "MIT",
        ".github/workflows/validate.yml": "MIT",
        "docs/manuscript/02a_formalism.md": "CC-BY-4.0",
        "docs/api/README.md": "CC-BY-4.0",
        "data/claim_ledger.yaml": "CC-BY-4.0",
        "output/figures/horizon_decision_path.png": "CC-BY-4.0",
        "docs/assets/architecture-overview.svg": "CC-BY-4.0",
        "README.md": "CC-BY-4.0",
        "CITATION.cff": "CC-BY-4.0",
        "LICENSE": "MIT AND CC-BY-4.0",
    }
    for relative, expected_id in expected.items():
        assert (ROOT / relative).is_file(), relative
        matching = [
            expression
            for paths, expression in parsed
            if any(fnmatch.fnmatchcase(relative, pattern) for pattern in paths)
        ]
        assert matching, relative
        assert matching[-1] == expected_id, relative


def test_no_absolute_local_path_is_shipped() -> None:
    """A path from the author's machine is both noise and a small leak."""

    skip_dirs = {
        ".git",
        ".venv",
        "output",
        "htmlcov",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        "node_modules",
    }
    text_suffixes = {
        ".py",
        ".md",
        ".toml",
        ".cff",
        ".json",
        ".yaml",
        ".yml",
        ".bib",
        ".txt",
        ".sh",
        ".cfg",
    }
    offenders = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix not in text_suffixes:
            continue
        if any(part in skip_dirs for part in path.parts):
            continue
        if path.name == "test_publication_metadata.py":
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        # Derive the machine-local prefix at runtime to avoid hardcoding
        # a path literal that would trip the lexical no-local-path guards.
        _home_parent = str(Path.home().parent) + "/"
        if _home_parent in content:
            offenders.append(str(path.relative_to(ROOT)))
    assert not offenders, f"absolute local paths in: {offenders}"


def test_codemeta_matches_citation_pyproject_and_license() -> None:
    codemeta = json.loads((ROOT / "codemeta.json").read_text(encoding="utf-8"))
    assert codemeta["name"] == SELF
    assert codemeta["version"] == __version__
    assert codemeta["codeRepository"] == f"https://github.com/docxology/{SELF}"
    assert codemeta["license"] == [
        "https://spdx.org/licenses/MIT",
        "https://spdx.org/licenses/CC-BY-4.0",
    ]
    assert "date-released:" not in CITATION.read_text().split("references:", 1)[0]
    assert "datePublished" not in codemeta
    assert codemeta["dateModified"] == "-".join(__version__.split(".")[:3])
    assert "dateCreated" not in codemeta
    assert "compliance-" not in json.dumps(codemeta)


def test_active_files_do_not_leak_a_compliance_repository_name() -> None:
    for relative in (
        "CONTRIBUTING.md",
        "codemeta.json",
        "docs/verification.md",
        "docs/documentation-index.md",
        "docs/guides/versioning-and-releases.md",
        "docs/releases/v0.7.0.md",
    ):
        text = (ROOT / relative).read_text(encoding="utf-8")
        assert "compliance-golden_line" not in text, relative


def test_changelog_has_one_current_version_heading_and_unreleased_section() -> None:
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## [Unreleased]" in text
    released = re.findall(r"^## (?:\[)?(\d+\.\d+\.\d+)", text, re.MULTILINE)
    assert released
    assert released[0] == __version__
    assert len(released) == len(set(released))
    assert "## [0.7.0] - 2026-12-26" not in text
    assert "## 0.7.0 — 2026-11-09" in text
    unreleased, _, remainder = text.partition("## 0.7.0")
    assert "Align repository metadata" in unreleased
    assert "Align repository metadata" not in remainder


def _reuse_annotations() -> list[tuple[list[str], str]]:
    data = tomllib.loads(REUSE.read_text(encoding="utf-8"))
    parsed: list[tuple[list[str], str]] = []
    for annotation in data["annotations"]:
        raw_paths = annotation["path"]
        paths = [raw_paths] if isinstance(raw_paths, str) else list(raw_paths)
        parsed.append((paths, annotation["SPDX-License-Identifier"]))
    return parsed


def _tracked_paths() -> list[str]:
    if shutil.which("git") is None:
        pytest.skip("git is not installed, so tracked paths cannot be enumerated")
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=ROOT,
        capture_output=True,
        timeout=60,
        check=True,
    )
    return [item.decode("utf-8") for item in result.stdout.split(b"\0") if item]


def _uncovered_paths(
    paths: list[str], annotations: list[tuple[list[str], str]]
) -> list[str]:
    uncovered = []
    for relative in paths:
        if not any(
            fnmatch.fnmatchcase(relative, pattern)
            for patterns, _expression in annotations
            for pattern in patterns
        ):
            uncovered.append(relative)
    return uncovered


def test_reuse_map_covers_every_tracked_path_and_rejects_an_unmapped_file() -> None:
    annotations = _reuse_annotations()
    tracked = _tracked_paths()
    assert len(tracked) >= 100, "a truncated file list would make this vacuous"
    assert _uncovered_paths(tracked, annotations) == []
    assert _uncovered_paths(["unmapped/tracked_file.txt"], annotations) == [
        "unmapped/tracked_file.txt"
    ]
