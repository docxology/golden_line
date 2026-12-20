# Maintaining the API guide

The [API index](README.md) follows the exports in
[`src/golden_line/__init__.py`](../../src/golden_line/__init__.py). Verify names,
defaults, input and output types, and exceptions against their owning modules
before documenting a behavior change. Preserve the [claim boundaries](../claim_boundaries.md)
and link to the [evidence protocol](../evidence-protocol.md) for interpretation.

Update the [development guide](../development.md) when the command sequence
changes, and use its pinned recipe to verify publication artifacts.
