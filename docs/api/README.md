# Golden Line interfaces

The [claim boundaries](../claim_boundaries.md) describe how to interpret a
Golden Line reading. Start with the [evidence protocol](../evidence-protocol.md)
for admitted observations, directional statuses and temporal review.

## Public Python API

Import these names from `golden_line`. The
[package export list](../../src/golden_line/__init__.py) defines the shared
surface. The generated [API index](index.md) links every module reference
page. Follow the module reference links for generated signatures, fields,
and docstrings.

| Module | Public exports | Role |
| --- | --- | --- |
| [`analysis`](analysis.md) | `HORIZON_BANDS`, `HorizonBand`, `ReportOverview`, `SignalCount`, `SignalInventory`, `SweepPoint`, `horizon_distribution`, `report_overview`, `signal_inventory`, `temporal_currentness_sweep` | Descriptive summaries of the registry and read-only comparisons across review windows. |
| [`archive`](archive.md) | `ARCHIVE_SCHEMA`, `canonical_archive`, `decode_archive`, `intake_digest` | Normalize and decode journal archives and identify their recorded input. |
| [`envelope`](envelope.md) | `ENVELOPE_SCHEMA`, `GOLDEN_LINE_ID`, `SCOPE_AND_NONCLAIMS`, `ReportEnvelope`, `canonical_envelope`, `envelope_matches_report`, `report_envelope`, `validate_instrument_envelope` | Construct and validate the Line Set report-envelope contract. |
| [`evidence_records`](evidence_records.md) | `AspirationConflict`, `ObservationProvenance`, `canonical_evidence_records`, `worked_evidence_records` | Represent observation provenance and retain conflicting declared readings. |
| [`invariants`](invariants.md) | `SoundnessResult`, `all_invariants`, `check_digest_stability`, `check_distinct_aspiration_ids`, `check_fields_populated`, `check_reachable_statuses`, `check_signal_disjointness`, `check_signal_text`, `check_signal_uniqueness`, `registry_sound` | Check the declared aspiration registry for defined structural properties. |
| [`models`](models.md) | `Aspiration`, `HorizonEntry`, `HorizonFinding`, `HorizonReport`, `HorizonStatus`, `IntakeDisposition` | Typed records for aspirations, observations, findings and overall reports. |
| [`progress`](progress.md) | `EVALUATOR_STAGES`, `IntakeClassification`, `IntakeSetAsideReason`, `classify_intake_entries`, `progress_report` | Classify incoming declarations and evaluate their recorded direction. |
| [`registry`](registry.md) | `FOUNDING_IDS`, `GOLDEN_ASPIRATIONS`, `aspiration_ids`, `find_aspiration`, `founding_aspirations`, `further_aspirations` | The Golden Line aspiration catalog, lookups and founding entries. |
| [`serialization`](serialization.md) | `canonical_registry`, `canonical_report`, `registry_digest`, `report_digest` | Stable JSON-compatible projections and recorded registry/report identifiers. |
| [`validation`](validation.md) | `RegistryValidationError`, `ValidationIssue`, `validate_registry` | Admit or refuse a supplied registry and report validation issues. |
| [`version`](version.md) | `REGISTRY_VERSION`, `__version__` | Package and registry versions. |

The runnable evidence entry point is documented in
[`release_evidence`](release_evidence.md) (`python -m golden_line.release_evidence`).

## Local build and verification

- [Registry checks](../../scripts/check_registry.py) run the invariant battery.
- [Figure build](../../scripts/build_figures.py) generates the SVG and PNG
  files, registry snapshot and figure metadata under `output/figures/`.
- [Artifact checks](../../scripts/check_artifacts.py) verify the generated
  figures and their embeds and cross-references in the manuscript source.
- [Formalism ledger](../../scripts/gen_formalism_ledger.py) writes the generated
  ledger or validates the existing file with `--check`.
- [API reference build](../../scripts/gen_api_docs.py) regenerates these module
  pages from the package source or validates them with `--check`.
- [Release evidence](../../src/golden_line/release_evidence.py) runs the local
  release checks and records exact source, environment and artifact evidence.

Use the [development guide](../development.md) for the full local command set
and pinned PDF, HTML and EPUB rendering sequence. The
[architecture guide](../architecture.md) follows the runtime data flow.
