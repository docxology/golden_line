"""Version agreement, canonical citation URLs, licensing, and disclosure boundaries."""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

from golden_line import __version__

ROOT = Path(__file__).resolve().parents[1]
CITATION = ROOT / "CITATION.cff"
ZENODO = ROOT / ".zenodo.json"
CONFIG = ROOT / "docs" / "manuscript" / "config.yaml"
LICENSE = ROOT / "LICENSE"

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
