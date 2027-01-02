# Verification — golden_line

Run these checks from a clean checkout:

```bash
python -m pytest -q
python scripts/gen_api_docs.py --check
```

| Surface | Verified by |
| --- | --- |
| Tests | `python -m pytest -q` |
| Manuscript sources | files listed in `docs/manuscript/config.yaml` exist, are non-empty, and contain no unresolved placeholders |
| Documentation | `docs/` pages and local links resolve |
| Versioning | version `2026.12.29` is consistent across metadata files |
| API index | `python scripts/gen_api_docs.py --check` confirms `docs/api/index.md` and module pages are current |

## Expected results

Tests pass and the repository satisfies the required checks of
`docs/repository-standard.md`. Record exact command output when changing
results, figures, or manuscript claims.

The artifact gate checks figure embeds separately from prose references. A
reference in a code span, a code block or an HTML comment does not satisfy
the prose check.
