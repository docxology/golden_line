"""Artifact-chain checks cover both success and fail-closed branches."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from golden_line.artifacts import _scan_markdown, check_artifacts
from golden_line.figures import (
    BUILD_PROVENANCE,
    FIGURE_REGISTRY_SCHEMA,
    FIGURES,
    GOLDEN_REGISTRY_SCHEMA,
    build_figures,
)


def _artifact_root(tmp_path: Path) -> Path:
    build_figures(tmp_path)
    manuscript_dir = tmp_path / "manuscript"
    manuscript_dir.mkdir()
    (manuscript_dir / "00_test.md").write_text(_stand_in_manuscript(), encoding="utf-8")
    return tmp_path


def _stand_in_manuscript() -> str:
    """A manuscript that satisfies both the embed and the cross-reference rule."""
    return " ".join(
        f"![caption](../output/figures/{name}.png){{#{label} width=95%}} see [@{label}]"
        for name, label, *_ in FIGURES
    )


def _figure_registry_path(root: Path) -> Path:
    return root / "output" / "figures" / "figure_registry.json"


def _golden_registry_path(root: Path) -> Path:
    return root / "output" / "figures" / "golden_registry.json"


def _load_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: dict[str, object]) -> None:
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def test_missing_figure_registry_is_reported(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    _figure_registry_path(root).unlink()
    assert check_artifacts(root) == [
        f"missing {root / 'output' / 'figures' / 'figure_registry.json'}"
    ]


def test_missing_golden_registry_is_reported(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    _golden_registry_path(root).unlink()
    assert check_artifacts(root) == [
        f"missing {root / 'output' / 'figures' / 'golden_registry.json'}"
    ]


def test_corrupt_generated_registry_is_reported(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    _figure_registry_path(root).write_bytes(b"{not valid json\n")
    issues = check_artifacts(root)
    assert len(issues) == 1
    assert issues[0].startswith("generated registry is unreadable: ")


def test_golden_registry_mismatches_are_reported(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    payload = _load_json(_golden_registry_path(root))
    payload["registry_version"] = "broken"
    payload["digest"] = "not-the-real-digest"
    payload["aspirations"] = []
    _write_json(_golden_registry_path(root), payload)
    assert check_artifacts(root) == [
        "golden registry version does not match source",
        "golden registry digest does not match source",
        "golden registry payload does not match source",
    ]


def test_figure_registry_header_mismatches_are_reported(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    payload = _load_json(_figure_registry_path(root))
    payload["schema_version"] = "0.0"
    payload["registry_version"] = "broken"
    payload["registry_digest"] = "not-the-real-digest"
    payload["status_values"] = ["BROKEN"]
    _write_json(_figure_registry_path(root), payload)
    assert check_artifacts(root) == [
        f"figure registry schema is not {FIGURE_REGISTRY_SCHEMA}",
        "figure registry version does not match source",
        "figure registry digest does not match source",
        "figure registry status values do not match source",
    ]


def test_figure_registry_figures_field_must_be_a_list(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    payload = _load_json(_figure_registry_path(root))
    payload["figures"] = {"not": "a list"}
    _write_json(_figure_registry_path(root), payload)
    assert check_artifacts(root) == ["figure registry figures field is not a list"]


def test_figure_registry_filename_and_label_sets_must_match_builders(
    tmp_path: Path,
) -> None:
    root = _artifact_root(tmp_path)
    payload = _load_json(_figure_registry_path(root))
    records = payload["figures"]
    assert isinstance(records, list)
    records[0]["filename"] = "wrong.png"
    records[1]["label"] = "fig:not-the-real-label"
    _write_json(_figure_registry_path(root), payload)
    assert check_artifacts(root) == [
        "figure registry filenames do not match the figure builders",
        "figure registry labels do not match the figure builders",
        "figure filename/label pair does not match source: 'wrong.png', 'fig:golden_horizon_thread'",
        f"figure filename/label pair does not match source: '{FIGURES[1][0]}.png', 'fig:not-the-real-label'",
    ]


def test_missing_png_is_reported(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    (root / "output" / "figures" / "golden_horizon_thread.png").unlink()
    assert check_artifacts(root) == [
        "missing generated PNG: golden_horizon_thread.png",
        (
            f"figure embed target is missing: {FIGURES[0][1]} -> "
            f"../output/figures/{FIGURES[0][0]}.png"
        ),
        "output/figures contains stale or unexpected PNG files",
    ]


def test_missing_svg_is_reported(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    (root / "output" / "figures" / "golden_horizon_thread.svg").unlink()
    assert check_artifacts(root) == [
        "missing generated SVG: golden_horizon_thread.svg",
        "output/figures contains stale or unexpected SVG files",
    ]


def test_uncited_label_is_reported(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    (root / "manuscript" / "00_test.md").write_text("", encoding="utf-8")
    issues = check_artifacts(root)
    assert len(issues) == 2 * len(FIGURES)
    assert (
        "figure label is not embedded by the manuscript: fig:golden_horizon_thread"
        in issues
    )
    assert (
        "figure label has no prose cross-reference: fig:batch_reading_overview"
        in issues
    )


def test_anchor_without_a_prose_cross_reference_is_reported(tmp_path: Path) -> None:
    """A numbered float the text never points at is a real omission, not a pass.

    The gate used to accept any occurrence of the label, which the figure's own
    ``{#fig:...}`` anchor always satisfies — so an uncited float could never be
    detected. Embedding every figure but dropping one prose reference must now
    be reported, and only for that figure.
    """
    root = _artifact_root(tmp_path)
    dropped = FIGURES[0][1]
    body = " ".join(
        f"![caption](../output/figures/{name}.png){{#{label} width=95%}}"
        + ("" if label == dropped else f" see [@{label}]")
        for name, label, *_ in FIGURES
    )
    (root / "manuscript" / "00_test.md").write_text(body, encoding="utf-8")
    assert check_artifacts(root) == [
        f"figure label has no prose cross-reference: {dropped}"
    ]


def test_golden_registry_schema_mismatch_is_reported(tmp_path: Path) -> None:
    """The source-derived registry snapshot's schema marker is checked too."""
    root = _artifact_root(tmp_path)
    payload = _load_json(_golden_registry_path(root))
    payload["schema_version"] = "0.9"
    _write_json(_golden_registry_path(root), payload)
    assert check_artifacts(root) == [
        f"golden registry schema is not {GOLDEN_REGISTRY_SCHEMA}"
    ]


def test_correct_figure_bindings_pass(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    assert check_artifacts(root) == []


def test_swapped_figure_images_are_reported(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    names = [name for name, *_ in FIGURES]
    body = " ".join(
        f"![caption](../output/figures/{names[(i + 1) % len(names)]}.png)"
        f"{{#{label} width=95%}} see [@{label}]"
        for i, (_name, label, *_rest) in enumerate(FIGURES)
    )
    (root / "manuscript" / "00_test.md").write_text(body, encoding="utf-8")
    issues = check_artifacts(root)
    assert len(issues) == len(FIGURES)
    for i, (_name, label, *_rest) in enumerate(FIGURES):
        swapped = names[(i + 1) % len(names)]
        assert (
            f"figure label is bound to a different image: "
            f"{label} -> ../output/figures/{swapped}.png"
        ) in issues


def test_same_stem_embed_outside_output_figures_is_reported(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    body = " ".join(
        f"![caption](../docs/assets/{name}.png){{#{label} width=95%}} see [@{label}]"
        for name, label, *_ in FIGURES
    )
    (root / "manuscript" / "00_test.md").write_text(body, encoding="utf-8")
    issues = check_artifacts(root)
    assert len(issues) == len(FIGURES)
    for name, label, *_ in FIGURES:
        assert (
            f"figure embed target is not a generated figure: "
            f"{label} -> ../docs/assets/{name}.png"
        ) in issues


def test_url_embed_target_is_reported(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    name, label, *_ = FIGURES[0]
    body = "\n".join(
        f"![caption](https://example.invalid/{name}.png){{#{label} width=95%}}"
        if other == label
        else f"![caption](../output/figures/{other_name}.png){{#{other} width=95%}}"
        for other_name, other, *_ in FIGURES
    )
    (root / "manuscript" / "00_test.md").write_text(body, encoding="utf-8")
    issues = check_artifacts(root)
    assert (
        f"figure embed target is not a generated figure: "
        f"{label} -> https://example.invalid/{name}.png"
    ) in issues


def test_missing_embed_target_inside_output_figures_is_reported(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    name, label, *_ = FIGURES[0]
    (root / "output" / "figures" / f"{name}.png").unlink()
    issues = check_artifacts(root)
    assert (
        f"figure embed target is missing: {label} -> ../output/figures/{name}.png"
    ) in issues


def test_unexpected_generated_by_is_reported(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    payload = _load_json(_figure_registry_path(root))
    records = payload["figures"]
    assert isinstance(records, list)
    records[0]["generated_by"] = "not-" + BUILD_PROVENANCE
    _write_json(_figure_registry_path(root), payload)
    assert check_artifacts(root) == [
        "figure record has unexpected generator: fig:golden_horizon_thread"
    ]


def test_stale_extra_png_is_reported(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    (root / "output" / "figures" / "stale.png").write_bytes(b"\x89PNG\r\n\x1a\nstale")
    assert check_artifacts(root) == [
        "output/figures contains stale or unexpected PNG files"
    ]


def test_stale_extra_svg_is_reported(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    (root / "output" / "figures" / "stale.svg").write_bytes(b"<svg/>")
    assert check_artifacts(root) == [
        "output/figures contains stale or unexpected SVG files"
    ]


def test_figure_path_escaping_output_directory_is_reported(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    payload = _load_json(_figure_registry_path(root))
    records = payload["figures"]
    assert isinstance(records, list)
    escaped = "../" + str(records[0]["filename"])
    records[0]["filename"] = escaped
    _write_json(_figure_registry_path(root), payload)
    issues = check_artifacts(root)
    assert f"figure path escapes output directory: {escaped}" in issues
    assert not any(
        "filename/label pair" in issue and escaped in issue for issue in issues
    )


def test_unexpected_manuscript_figure_embed_is_reported(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    path = root / "manuscript" / "00_test.md"
    path.write_text(
        path.read_text(encoding="utf-8")
        + "\n![extra](../output/figures/extra.png){#fig:extra}\n",
        encoding="utf-8",
    )
    assert check_artifacts(root) == [
        "unexpected figure embed: fig:extra -> ../output/figures/extra.png"
    ]


def test_unlabeled_manuscript_embed_is_reported(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    path = root / "manuscript" / "00_test.md"
    path.write_text(
        path.read_text(encoding="utf-8") + "\n![extra](../output/figures/extra.png)\n",
        encoding="utf-8",
    )
    assert check_artifacts(root) == [
        "unexpected figure embed without a label: ../output/figures/extra.png"
    ]


def test_embed_in_fenced_code_does_not_satisfy_label(tmp_path: Path) -> None:
    root = _artifact_root(tmp_path)
    _name, dropped, *_ = FIGURES[0]
    body_parts = []
    for other_name, label, *_ in FIGURES:
        embed = f"![caption](../output/figures/{other_name}.png){{#{label} width=95%}}"
        if label == dropped:
            body_parts.append(f"```\n{embed}\n```\nsee [@{label}]")
        else:
            body_parts.append(f"{embed} see [@{label}]")
    (root / "manuscript" / "00_test.md").write_text(
        "\n".join(body_parts), encoding="utf-8"
    )
    assert check_artifacts(root) == [
        f"figure label is not embedded by the manuscript: {dropped}"
    ]


@pytest.mark.parametrize("indent", ["", " ", "  ", "   "])
def test_cross_reference_in_fenced_code_does_not_satisfy_label(
    tmp_path: Path, indent: str
) -> None:
    root = _artifact_root(tmp_path)
    dropped = FIGURES[0][1]
    body = " ".join(
        f"![caption](../output/figures/{name}.png){{#{label} width=95%}}"
        + ("" if label == dropped else f" see [@{label}]")
        for name, label, *_ in FIGURES
    )
    body += f"\n\n{indent}```\nsee [@{dropped}]\n{indent}```\n"
    (root / "manuscript" / "00_test.md").write_text(body, encoding="utf-8")
    assert check_artifacts(root) == [
        f"figure label has no prose cross-reference: {dropped}"
    ]


@pytest.mark.parametrize(
    "example",
    [
        pytest.param("Example: `[@{hidden}]`", id="inline-code"),
        pytest.param("    see [@{hidden}]", id="indented-code"),
        pytest.param("Example <!-- [@{hidden}] --> in prose.", id="inline-comment"),
        pytest.param("  ```\n  see [@{hidden}]\n  ```", id="indented-fence"),
        pytest.param(
            "- Example:\n\n  ```\n  see [@{hidden}]\n  ```", id="closed-list-fence"
        ),
        pytest.param(
            "- Example:\n\n  ```\n  see [@{hidden}]", id="unclosed-list-fence"
        ),
        pytest.param("> ```\n> see [@{hidden}]", id="unclosed-blockquote-fence"),
        pytest.param("<!--\n   ```\nsee [@{hidden}]\n-->", id="comment-with-fence"),
        pytest.param(
            "```\n  ```example\nsee [@{hidden}]\n```", id="closer-with-trailing-text"
        ),
        pytest.param(
            "~~~~\n~~~\nsee [@{hidden}]\n~~~~~", id="shorter-marker-in-long-fence"
        ),
        pytest.param("~~~\n```\nsee [@{hidden}]\n~~~", id="wrong-closer-marker"),
    ],
)
def test_examples_do_not_supply_references_or_hide_surrounding_prose(
    tmp_path: Path, example: str
) -> None:
    root = _artifact_root(tmp_path)
    hidden, visible = (figure[1] for figure in FIGURES[:2])
    body = " ".join(
        f"![caption](../output/figures/{name}.png){{#{label} width=95%}}"
        + ("" if label in (hidden, visible) else f" see [@{label}]")
        for name, label, *_ in FIGURES
    )
    body += (
        f"\n\n{example.format(hidden=hidden)}\n\n"
        f"See **[@{visible}]** in prose after the example.\n\n"
        "```\nAnother example with its own fence.\n```\n"
    )
    (root / "manuscript" / "00_test.md").write_text(body, encoding="utf-8")
    assert check_artifacts(root) == [
        f"figure label has no prose cross-reference: {hidden}"
    ]


def test_figure_attributes_do_not_supply_a_prose_cross_reference(
    tmp_path: Path,
) -> None:
    root = _artifact_root(tmp_path)
    hidden, visible = (figure[1] for figure in FIGURES[:2])
    paragraphs = []
    for name, label, *_ in FIGURES:
        attributes = f"{{#{label} width=95%}}"
        reference = f" See [@{label}] in prose."
        if label == hidden:
            attributes = (
                f'{{#{label}\n  width=95% title="Brace }} and **[@{hidden}]**"}}'
            )
            reference = rf" \{{#literal See [@{visible}] in surrounding prose.}}"
        elif label == visible:
            reference = ""
        paragraphs.append(
            f"![caption](../output/figures/{name}.png){attributes}{reference}"
        )

    (root / "manuscript" / "00_test.md").write_text(
        "\n\n".join(paragraphs), encoding="utf-8"
    )
    assert check_artifacts(root) == [
        f"figure label has no prose cross-reference: {hidden}"
    ]


@pytest.mark.parametrize(
    "suffix",
    [
        ' {#fig:sample title="[@fig:sample]"}',
        "{#fig:sample See [@fig:sample] in prose}",
    ],
)
def test_figure_attribute_syntax_does_not_hide_brace_prose(suffix: str) -> None:
    _, prose = _scan_markdown("![sample](sample.png)" + suffix)
    assert "@fig:sample" in prose


def test_label_prefix_does_not_satisfy_prose_cross_reference(
    tmp_path: Path,
) -> None:
    root = _artifact_root(tmp_path)
    dropped = FIGURES[0][1]
    body = " ".join(
        f"![caption](../output/figures/{name}.png){{#{label} width=95%}}"
        + ("" if label == dropped else f" see [@{label}]")
        for name, label, *_ in FIGURES
    )
    body += f" see [@{dropped}_extension]"
    (root / "manuscript" / "00_test.md").write_text(body, encoding="utf-8")
    assert check_artifacts(root) == [
        f"figure label has no prose cross-reference: {dropped}"
    ]
