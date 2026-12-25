import json
import shutil
from pathlib import Path

import pytest

from golden_line.formalism_ledger import build_ledger


def test_ledger_source_check_rejects_mutation_on_a_copy(tmp_path):
    root = Path(__file__).resolve().parents[1]
    shutil.copytree(root / "docs" / "manuscript", tmp_path / "docs" / "manuscript")
    (tmp_path / "data").mkdir()
    assert "citation rows" in build_ledger(project_root=tmp_path)
    assert "verified" in build_ledger(check=True, project_root=tmp_path)
    (tmp_path / "data" / "formalism_claim_ledger.json").write_text("{}")
    with pytest.raises(ValueError, match="differs from source"):
        build_ledger(check=True, project_root=tmp_path)


def test_ledger_maps_every_supported_block_prefix(tmp_path):
    prefixes = {
        "def": "definition",
        "prop": "proposition",
        "thm": "theorem",
        "lem": "lemma",
        "cor": "corollary",
        "rem": "remark",
        "ax": "axiom",
        "clm": "claim",
        "ex": "example",
    }
    manuscript = tmp_path / "docs" / "manuscript"
    manuscript.mkdir(parents=True)
    (manuscript / "00_test.md").write_text(
        "\n\n".join(
            f'::: {{.kind #{prefix}:sample_{prefix} title="Sample"}}\nBody.\n:::'
            for prefix in prefixes
        )
        + "\n",
        encoding="utf-8",
    )
    (tmp_path / "data").mkdir()
    build_ledger(project_root=tmp_path)
    ledger_path = tmp_path / "data" / "formalism_claim_ledger.json"
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    by_value = {row["value"]: row["source"] for row in ledger["claims"]}
    for prefix, word in prefixes.items():
        assert by_value[f"{prefix}:sample_{prefix}"] == (
            f"docs/manuscript/00_test.md: {word} block declared with this label"
        )


def test_ledger_check_mode_reports_missing_ledger(tmp_path):
    manuscript = tmp_path / "docs" / "manuscript"
    manuscript.mkdir(parents=True)
    (manuscript / "00_test.md").write_text("", encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="formalism ledger is missing"):
        build_ledger(check=True, project_root=tmp_path)
