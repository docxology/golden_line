"""Generate and drift-check the API reference pages under ``docs/api/``.

Each page is derived deterministically from one public module's AST: its
docstring, signatures, class fields, and public definitions. No timestamps,
line numbers, or absolute paths are written, so regenerating from another
checkout produces identical bytes.
"""

from __future__ import annotations

import ast
from pathlib import Path

from .paths import PROJECT_ROOT

PUBLIC_MODULES = (
    "analysis",
    "archive",
    "envelope",
    "evidence_records",
    "invariants",
    "models",
    "progress",
    "registry",
    "serialization",
    "validation",
    "version",
)
ENTRYPOINT_MODULES = ("release_evidence",)
GENERATED_MODULES = PUBLIC_MODULES + ENTRYPOINT_MODULES

_README_EXEMPT = frozenset({"README", "AGENTS"})


def _package_dir(root: Path) -> Path:
    return root / "src" / "golden_line"


def public_exports(root: Path | None = None) -> dict[str, tuple[str, ...]]:
    """Map each module to the names re-exported from ``golden_line.__init__``.

    Only names listed in ``__all__`` count as package exports, so a private
    import helper added to ``__init__`` does not leak into the reference.
    """
    project_root = root or PROJECT_ROOT
    init_path = _package_dir(project_root) / "__init__.py"
    tree = ast.parse(init_path.read_text(encoding="utf-8"), filename="__init__.py")
    admitted: set[str] | None = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "__all__"
            for target in node.targets
        ):
            raw = ast.literal_eval(node.value)
            if isinstance(raw, list):
                admitted = {item for item in raw if isinstance(item, str)}
    exports: dict[str, list[str]] = {}
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.level == 1 and node.module:
            for alias in node.names:
                name = alias.asname or alias.name
                if admitted is not None and name not in admitted:
                    continue
                exports.setdefault(node.module, []).append(name)
    return {module: tuple(names) for module, names in exports.items()}


def _is_public(name: str, exported: set[str]) -> bool:
    return not name.startswith("_") or name in exported


def _format_argument(argument: ast.arg, default: ast.expr | None) -> str:
    text = argument.arg
    if argument.annotation is not None:
        text += f": {ast.unparse(argument.annotation)}"
    if default is not None:
        text += f" = {ast.unparse(default)}"
    return text


def _format_arguments(arguments: ast.arguments) -> str:
    positional = [*arguments.posonlyargs, *arguments.args]
    defaults: list[ast.expr | None] = [None] * (
        len(positional) - len(arguments.defaults)
    ) + list(arguments.defaults)
    parts: list[str] = []
    posonly_count = len(arguments.posonlyargs)
    for index, (argument, default) in enumerate(zip(positional, defaults, strict=True)):
        parts.append(_format_argument(argument, default))
        if posonly_count and index == posonly_count - 1:
            parts.append("/")
    if arguments.vararg is not None:
        parts.append("*" + _format_argument(arguments.vararg, None))
    elif arguments.kwonlyargs:
        parts.append("*")
    for argument, default in zip(
        arguments.kwonlyargs, arguments.kw_defaults, strict=True
    ):
        parts.append(_format_argument(argument, default))
    if arguments.kwarg is not None:
        parts.append("**" + _format_argument(arguments.kwarg, None))
    return ", ".join(parts)


def _function_signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
    returns = f" -> {ast.unparse(node.returns)}" if node.returns is not None else ""
    arguments = _format_arguments(node.args)
    return f"{prefix} {node.name}({arguments}){returns}"


def _class_signature(node: ast.ClassDef) -> str:
    header = f"class {node.name}"
    bases = [ast.unparse(base) for base in node.bases]
    keywords = [
        f"{keyword.arg}={ast.unparse(keyword.value)}"
        if keyword.arg is not None
        else f"**{ast.unparse(keyword.value)}"
        for keyword in node.keywords
    ]
    arguments = [*bases, *keywords]
    if arguments:
        header += f"({', '.join(arguments)})"
    return header


def _decorator_lines(node: ast.AST) -> list[str]:
    decorators = getattr(node, "decorator_list", ())
    return [f"@{ast.unparse(decorator)}" for decorator in decorators]


def _value_kind(value: ast.expr | None) -> str:
    mapping: dict[type[ast.AST], str] = {
        ast.Tuple: "tuple",
        ast.List: "list",
        ast.Dict: "dict",
        ast.Set: "set",
        ast.JoinedStr: "str",
    }
    if value is None:
        return "object"
    if isinstance(value, ast.Constant):
        return type(value.value).__name__
    if isinstance(value, ast.Call):
        return ast.unparse(value.func)
    return mapping.get(type(value), "object")


def _constant_signature(name: str, node: ast.Assign | ast.AnnAssign) -> str:
    annotation = (
        ast.unparse(node.annotation)
        if isinstance(node, ast.AnnAssign) and node.annotation is not None
        else None
    )
    value = node.value
    if value is not None:
        rendered = ast.unparse(value)
        if "\n" not in rendered and len(rendered) <= 88:
            if annotation is not None:
                return f"{name}: {annotation} = {rendered}"
            return f"{name} = {rendered}"
    if annotation is not None:
        return f"{name}: {annotation}"
    return f"{name}: {_value_kind(value)}"


def _class_parts(
    node: ast.ClassDef, exported: set[str]
) -> tuple[list[str], list[str], list[ast.FunctionDef | ast.AsyncFunctionDef]]:
    fields: list[str] = []
    members: list[str] = []
    methods: list[ast.FunctionDef | ast.AsyncFunctionDef] = []
    for child in node.body:
        if isinstance(child, ast.AnnAssign) and isinstance(child.target, ast.Name):
            name = child.target.id
            if not _is_public(name, exported):
                continue
            text = f"{name}: {ast.unparse(child.annotation)}"
            if child.value is not None:
                rendered = ast.unparse(child.value)
                if "\n" not in rendered and len(rendered) <= 60:
                    text += f" = {rendered}"
            fields.append(text)
        elif isinstance(child, ast.Assign):
            names = [
                target.id
                for target in child.targets
                if isinstance(target, ast.Name) and _is_public(target.id, exported)
            ]
            if names:
                rendered = ast.unparse(child.value)
                for name in names:
                    members.append(f"{name} = {rendered}")
        elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if _is_public(child.name, exported):
                methods.append(child)
    fields.sort()
    members.sort()
    methods.sort(key=lambda method: method.name)
    return fields, members, methods


def _render_class(node: ast.ClassDef, exported: set[str]) -> list[str]:
    lines = [f"### `{node.name}`", "", "```python"]
    lines.extend(_decorator_lines(node))
    lines.append(f"{_class_signature(node)}:")
    lines.extend(["```", ""])
    docstring = ast.get_docstring(node, clean=True)
    if docstring:
        lines.extend([docstring.strip(), ""])
    fields, members, methods = _class_parts(node, exported)
    if fields:
        lines.extend(["#### Fields", ""])
        lines.extend(f"- `{field}`" for field in fields)
        lines.append("")
    if members:
        lines.extend(["#### Members", ""])
        lines.extend(f"- `{member}`" for member in members)
        lines.append("")
    if methods:
        lines.extend(["#### Methods", ""])
        for method in methods:
            lines.extend([f"##### `{method.name}`", "", "```python"])
            lines.extend(_decorator_lines(method))
            lines.append(f"{_function_signature(method)}:")
            lines.extend(["```", ""])
            method_doc = ast.get_docstring(method, clean=True)
            if method_doc:
                lines.extend([method_doc.strip(), ""])
    return lines


def _render_function(node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    lines = [f"### `{node.name}`", "", "```python"]
    lines.extend(_decorator_lines(node))
    lines.append(f"{_function_signature(node)}:")
    lines.extend(["```", ""])
    docstring = ast.get_docstring(node, clean=True)
    if docstring:
        lines.extend([docstring.strip(), ""])
    return lines


def _is_runnable(tree: ast.Module) -> bool:
    for node in tree.body:
        if isinstance(node, ast.If) and "__main__" in ast.unparse(node.test):
            return True
    return False


def _definitions(
    tree: ast.Module, exported: set[str]
) -> tuple[
    list[ast.ClassDef],
    list[ast.FunctionDef | ast.AsyncFunctionDef],
    list[tuple[str, ast.Assign | ast.AnnAssign]],
]:
    classes: list[ast.ClassDef] = []
    functions: list[ast.FunctionDef | ast.AsyncFunctionDef] = []
    constants: list[tuple[str, ast.Assign | ast.AnnAssign]] = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and _is_public(node.name, exported):
            classes.append(node)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and _is_public(
            node.name, exported
        ):
            functions.append(node)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if _is_public(node.target.id, exported):
                constants.append((node.target.id, node))
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and _is_public(target.id, exported):
                    constants.append((target.id, node))
    classes.sort(key=lambda node: node.name)
    functions.sort(key=lambda node: node.name)
    constants.sort(key=lambda pair: pair[0])
    return classes, functions, constants


def render_module_page(module: str, root: Path | None = None) -> str:
    """Render one deterministic Markdown reference page for ``module``."""
    project_root = root or PROJECT_ROOT
    source_rel = f"src/golden_line/{module}.py"
    source_path = project_root / source_rel
    tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=source_rel)
    exports = public_exports(project_root).get(module, ())
    exported = set(exports)
    lines = [
        (
            f"<!-- Generated by scripts/gen_api_docs.py from {source_rel}. "
            "Do not edit by hand. -->"
        ),
        "",
        f"# `golden_line.{module}`",
        "",
    ]
    docstring = ast.get_docstring(tree, clean=True)
    if docstring:
        lines.extend([docstring.strip(), ""])
    lines.extend([f"Source: [`{source_rel}`](../../{source_rel})", ""])
    if _is_runnable(tree):
        lines.extend([f"Runnable entry point: `python -m golden_line.{module}`.", ""])
    lines.extend(["## Package exports", ""])
    if exports:
        rendered_exports = ", ".join(f"`{name}`" for name in sorted(exports))
        lines.extend([f"Exported from `golden_line`: {rendered_exports}.", ""])
    else:
        lines.extend(
            [
                (
                    "None in `golden_line.__all__`; this module is a runnable "
                    "entry point rather than a package export module."
                ),
                "",
            ]
        )
    classes, functions, constants = _definitions(tree, exported)
    if classes:
        lines.extend(["## Classes", ""])
        for class_node in classes:
            lines.extend(_render_class(class_node, exported))
    if functions:
        lines.extend(["## Functions", ""])
        for function_node in functions:
            lines.extend(_render_function(function_node))
    if constants:
        lines.extend(["## Constants", ""])
        for constant_name, constant_node in constants:
            lines.extend(
                [
                    f"### `{constant_name}`",
                    "",
                    "```python",
                    _constant_signature(constant_name, constant_node),
                    "```",
                    "",
                ]
            )
    return "\n".join(lines).rstrip() + "\n"


def _module_summary(module: str, root: Path) -> str:
    source_rel = f"src/golden_line/{module}.py"
    source = root / source_rel
    try:
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=source_rel)
    except (OSError, SyntaxError):
        return ""
    docstring = ast.get_docstring(tree, clean=True) or ""
    for line in docstring.splitlines():
        if line.strip():
            return line.strip()
    return ""


def render_index_page(root: Path | None = None) -> str:
    """Render the deterministic API index linking every generated module page."""
    project_root = root or PROJECT_ROOT
    lines = [
        (
            "<!-- Generated by scripts/gen_api_docs.py from src/golden_line. "
            "Do not edit by hand. -->"
        ),
        "",
        "# `golden_line` API index",
        "",
        (
            "This generated index links every public module reference page. Start "
            "with the [API overview](README.md), the [claim boundaries]"
            "(../claim_boundaries.md), and the [evidence protocol]"
            "(../evidence-protocol.md)."
        ),
        "",
        "## Public modules",
        "",
    ]
    for module in PUBLIC_MODULES:
        summary = _module_summary(module, project_root)
        lines.append(
            f"- [`{module}`]({module}.md) — {summary}"
            if summary
            else f"- [`{module}`]({module}.md)"
        )
    lines.extend(["", "## Runnable entry points", ""])
    for module in ENTRYPOINT_MODULES:
        summary = _module_summary(module, project_root)
        lines.append(
            f"- [`{module}`]({module}.md) — {summary}"
            if summary
            else f"- [`{module}`]({module}.md)"
        )
    lines.extend(["", "## Local build and verification", ""])
    lines.extend(
        [
            "- [`scripts/gen_api_docs.py`](../../scripts/gen_api_docs.py) regenerates these pages or validates them with `--check`.",
            "- [`scripts/check_registry.py`](../../scripts/check_registry.py) runs the invariant battery.",
            "- [`scripts/check_artifacts.py`](../../scripts/check_artifacts.py) verifies generated figures and manuscript references.",
            "",
        ]
    )
    return "\n".join(lines).rstrip() + "\n"


def generated_pages(root: Path | None = None) -> dict[str, str]:
    """Return the expected API pages as repo-relative path to content."""
    project_root = root or PROJECT_ROOT
    pages = {
        f"docs/api/{module}.md": render_module_page(module, project_root)
        for module in GENERATED_MODULES
    }
    pages["docs/api/index.md"] = render_index_page(project_root)
    return pages


def check_api_docs(root: Path | None = None) -> list[str]:
    """Return drift problems for committed ``docs/api`` pages and index links."""
    project_root = root or PROJECT_ROOT
    docs_dir = project_root / "docs" / "api"
    problems: list[str] = []
    for relative, content in generated_pages(project_root).items():
        path = project_root / relative
        if not path.is_file():
            problems.append(f"missing generated API page: {relative}")
        elif path.read_text(encoding="utf-8") != content:
            problems.append(f"stale generated API page: {relative}")
    readme_path = docs_dir / "README.md"
    if not readme_path.is_file():
        problems.append("missing API index: docs/api/README.md")
    else:
        readme = readme_path.read_text(encoding="utf-8")
        for module in GENERATED_MODULES:
            if f"]({module}.md)" not in readme:
                problems.append(f"docs/api/README.md does not link to {module}.md")
        if "](index.md)" not in readme:
            problems.append("docs/api/README.md does not link to index.md")
    expected = {f"{module}.md" for module in GENERATED_MODULES} | {"index.md"}
    for path in sorted(docs_dir.glob("*.md")):
        if path.name not in expected and path.stem not in _README_EXEMPT:
            problems.append(f"unexpected API page: docs/api/{path.name}")
    return problems


def write_api_docs(root: Path | None = None) -> list[Path]:
    """Write every generated API page and return the written paths."""
    project_root = root or PROJECT_ROOT
    written: list[Path] = []
    for relative, content in generated_pages(project_root).items():
        path = project_root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        written.append(path)
    return written
