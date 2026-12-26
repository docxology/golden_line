# Golden Line documentation

Golden Line is a small, inspectable directional instrument. The registry is in
`src/golden_line/registry.py`; the staged progress logic is in
`src/golden_line/progress.py`; the structural check battery is in
`src/golden_line/invariants.py`; the pure descriptive-analysis helpers are in
`src/golden_line/analysis.py`; and the reproducible figure builders are in the
`src/golden_line/figures/` package (invoked through `scripts/build_figures.py`).

- [Standalone guide](standalone.md) for a fresh checkout and its boundaries.
- [API index](api/README.md) for public Python exports, generated module reference pages, and local verification entry points.
- [Manuscript source](manuscript/README.md) and [pinned render recipe](development.md#rendering-the-manuscript-external-toolchain).
- [Claim boundaries](claim_boundaries.md) and [optional evidence records](evidence-records.md).
- [Open work](TODO.md), [release index](releases/README.md), and the [changelog](../CHANGELOG.md).

- [architecture.md](architecture.md) — module map, the staged reporting flow,
  the descriptive-analysis layer, and digest semantics.
- [Documentation assets](assets/README.md) — the repository's cover illustration and record-flow diagram.
- [invariants.md](invariants.md) — the seven structural checks and their
  proof-of-detection tests.
- [development.md](development.md) — commands for tests, registry check, and
  figures.
- [evidence-protocol.md](evidence-protocol.md) — the first-principles evidence
  contract, status semantics, and publication artifact gate.
- [correspondence.md](correspondence.md) — design reviews received and what
  this repository adopted, deferred, or declined in response.
- [Dated review records](reviews/README.md) — the October disposition and its release evidence.
- [publication.md](publication.md) — citation instructions, DOI policy, and
  pre-publication checklist.

The founding four describe the origin; current membership belongs to the
[Line Set declaration](https://github.com/docxology/line_set). Copper's dimensioned
resource accounting and Iron's scenario-bound recorded recovery comparisons are
not aspiration priorities or promises of recovery. The companion repositories
are public: [`docxology/violet_line`](https://github.com/docxology/violet_line),
[`docxology/copper_line`](https://github.com/docxology/copper_line), and
[`docxology/iron_line`](https://github.com/docxology/iron_line). The original companions
are [`docxology/red_line`](https://github.com/docxology/red_line),
[`docxology/black_line`](https://github.com/docxology/black_line), and
[`docxology/white_line`](https://github.com/docxology/white_line). Each is a
separate repository, and none of them is required to run anything here.

See [AGENTS.md](AGENTS.md) for the working contract.
