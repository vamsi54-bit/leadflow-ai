"""Phase 9 contract test: the human API document and generated OpenAPI agree.

Every operation written as ``**METHOD `/path`**`` in ``docs/API_SPECIFICATION.md``
must exist in the generated schema, and every generated operation must be
documented. Prefixing ``/api/v1`` is applied to documented paths except the
unversioned ``/health`` probes. A new route without a doc entry now fails CI-style
instead of drifting silently.
"""

from __future__ import annotations

import re
from pathlib import Path

from fastapi import FastAPI

DOC = Path(__file__).resolve().parents[2] / "docs" / "API_SPECIFICATION.md"
_API_METHODS = {"get", "post", "patch", "put", "delete"}


def _documented_operations() -> set[tuple[str, str]]:
    text = DOC.read_text(encoding="utf-8")
    operations: set[tuple[str, str]] = set()
    for match in re.finditer(r"\*\*(GET|POST|PATCH|PUT|DELETE) `([^`]+)`\*\*", text):
        method = match.group(1).lower()
        path = match.group(2).split("?")[0].rstrip("/") or "/"
        if not path.startswith("/health"):
            path = f"/api/v1{path}"
        operations.add((method, path))
    return operations


def _implemented_operations(app: FastAPI) -> set[tuple[str, str]]:
    return {
        (method, path)
        for path, operations in app.openapi()["paths"].items()
        for method in operations
        if method in _API_METHODS
    }


def test_every_documented_operation_exists(app: FastAPI) -> None:
    documented = _documented_operations()
    implemented = _implemented_operations(app)

    missing = sorted(documented - implemented)
    assert not missing, f"Documented but missing from OpenAPI: {missing}"


def test_every_implemented_operation_is_documented(app: FastAPI) -> None:
    documented = _documented_operations()
    implemented = _implemented_operations(app)

    undocumented = sorted(implemented - documented)
    assert not undocumented, f"Implemented but missing from docs: {undocumented}"


def test_contract_path_count_is_stable(app: FastAPI) -> None:
    spec = app.openapi()
    assert len(spec["paths"]) == 51
    assert len(_implemented_operations(app)) == 62


def test_every_operation_has_a_unique_id_and_summary(app: FastAPI) -> None:
    spec = app.openapi()
    operation_ids: list[str] = []
    missing: list[str] = []
    for path, operations in spec["paths"].items():
        for method, operation in operations.items():
            if method not in _API_METHODS:
                continue
            operation_ids.append(operation["operationId"])
            if not operation.get("summary"):
                missing.append(f"{method.upper()} {path}")
    assert not missing, f"Operations without a summary: {missing}"
    assert len(operation_ids) == len(set(operation_ids))


def test_openapi_has_no_unexpected_duplicate_parameters(app: FastAPI) -> None:
    """FastAPI should not emit the same parameter twice on any operation."""
    for path, operations in app.openapi()["paths"].items():
        for method, operation in operations.items():
            if method not in _API_METHODS:
                continue
            identities = [
                (parameter["in"], parameter["name"])
                for parameter in operation.get("parameters", [])
            ]
            assert len(identities) == len(set(identities)), f"{method.upper()} {path}"


def test_app_fixture_uses_the_isolated_database(app: FastAPI) -> None:
    """The contract test must never inspect the developer database."""
    assert "app.db" in str(app.state.settings.database_url)
