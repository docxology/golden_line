# Legacy manuscript figure assets

`02a_formalism.md` is a byte-preserved historical snapshot from the former
`manuscript/` layout. Its four figure links use the old relative path
`../output/figures/...`, which does not resolve from this directory. The
snapshot is not byte-edited to repair those links; this page records the
documented mapping from each archived reference to the current generated figure
under the repository root.

The current files are produced by
[`scripts/build_figures.py`](../../../scripts/build_figures.py) and are not
tracked. Run the builder from the repository root before inspecting them.

| Legacy reference in `02a_formalism.md` | Current generated figure | Figure label |
| --- | --- | --- |
| `../output/figures/horizon_decision_path.png` | `output/figures/horizon_decision_path.png` | `fig:horizon_decision_path` |
| `../output/figures/marker_completeness.png` | `output/figures/marker_completeness.png` | `fig:marker_completeness` |
| `../output/figures/temporal_currentness_sweep.png` | `output/figures/temporal_currentness_sweep.png` | `fig:temporal_currentness_sweep` |
| `../output/figures/currentness_lattice.png` | `output/figures/currentness_lattice.png` | `fig:currentness_lattice` |

The [maintained manuscript](../../manuscript/README.md) uses the current
`../../output/figures/<name>.png` embeds checked by the artifact gate. The
repository link-integrity check in
[`tests/test_standalone_contract.py`](../../../tests/test_standalone_contract.py)
treats only the references documented in the table above as archival
exceptions, and it verifies each documented current figure exists.
