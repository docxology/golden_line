# Versioning and releases

`golden_line` uses calendar versioning (`YYYY.MM.DD[.N]`). The version
must agree in `pyproject.toml`, the package `__version__` when present,
`CITATION.cff`, and the latest numbered `CHANGELOG.md` heading.

The planned version is `2026.12.29`.

Before release: regenerate derived docs, run tests, add release notes under
`docs/releases/`, and tag only with maintainer authorization. Never move or
delete tags or minted DOIs.
