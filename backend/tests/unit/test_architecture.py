"""Garante a regra da arquitetura hexagonal: dependências apontam para dentro."""

import ast
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "vigiafogo"

FORBIDDEN = {
    "domain": (
        "fastapi",
        "sqlalchemy",
        "pydantic",
        "vigiafogo.application",
        "vigiafogo.adapters",
        "vigiafogo.config",
    ),
    "application": ("fastapi", "sqlalchemy", "vigiafogo.adapters", "vigiafogo.config"),
}


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


@pytest.mark.parametrize("layer", FORBIDDEN)
def test_layer_does_not_import_outer_layers(layer: str) -> None:
    violations = [
        f"{path.relative_to(PACKAGE)} importa {name}"
        for path in (PACKAGE / layer).rglob("*.py")
        for name in _imports(path)
        if name.startswith(FORBIDDEN[layer])
    ]
    assert not violations, "\n".join(violations)
