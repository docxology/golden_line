"""Derivation of ``data/formalism_claim_ledger.json`` from declared manuscript labels.

The external publication engine's evidence registry resolves ``[@def:...]``/
``[@prop:...]`` cross-references only when the project declares them, so this
module re-derives the whole declaration from the manuscript's formalism blocks
and writes ``data/formalism_claim_ledger.json``. Tests re-derive the same set,
so a block added, renamed, or removed without regenerating fails the suite.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from golden_line.paths import PROJECT_ROOT

_LAB = re.compile(
    r"^::: \{[^}]*#((?:def|prop|thm|lem|cor|rem|ax|clm|ex):[a-zA-Z0-9_-]+)",
    re.MULTILINE,
)

_KIND_WORDS = {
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


def build_ledger(*, check: bool = False, project_root: Path = PROJECT_ROOT) -> str:
    """Derive every citation row, write the ledger, and return the summary line."""

    claims = []
    for f in sorted((project_root / "docs" / "manuscript").glob("*.md")):
        for label in _LAB.findall(f.read_text(encoding="utf-8")):
            cid = label.replace(":", "_").replace("-", "_")
            kind_word = _KIND_WORDS[label.split(":", 1)[0]]
            claims.append(
                {
                    "claim_id": cid,
                    "kind": "citation",
                    "value": label,
                    "source": (
                        f"docs/manuscript/{f.name}: {kind_word} block declared "
                        "with this label"
                    ),
                    "source_path": f"docs/manuscript/{f.name}",
                    "source_tier": "manuscript_formalism_block",
                    "freshness": "active",
                }
            )
    doc = {
        "claim_boundary": (
            "Grounds the manuscript's formalism cross-references in the evidence "
            "registry. Every `kind: citation` row re-derives from a formalism "
            "block label declared in docs/manuscript/, re-derived by "
            "tests/test_formalism_claim_ledger.py. These rows support "
            "reproducibility of the code description only; they do not establish "
            "that any proposition is universally valid."
        ),
        "schema_version": "1.0",
        "claims": claims,
    }
    out = project_root / "data" / "formalism_claim_ledger.json"
    text = json.dumps(doc, indent=2) + "\n"
    if check:
        if not out.is_file():
            raise FileNotFoundError(
                f"formalism ledger is missing: {out}; "
                "run scripts/gen_formalism_ledger.py to generate it"
            )
        if out.read_text(encoding="utf-8") != text:
            raise ValueError("formalism ledger differs from source; regenerate it")
        return f"verified {len(claims)} citation rows"
    out.write_text(text, encoding="utf-8")
    return f"wrote {out} with {len(claims)} citation rows"
