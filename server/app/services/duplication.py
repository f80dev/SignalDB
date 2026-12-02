from __future__ import annotations

import copy
from typing import Any

from app.models import ElementSignaletique
from app.schemas.elements import ElementDuplicateRequest

CLONE_EXCLUDED = {"id", "created_at", "updated_at", "parent_element_id", "code_element"}

MUTABLE_FIELDS = {
    column.name
    for column in ElementSignaletique.__table__.columns
    if column.name not in {"id", "created_at", "updated_at", "parent_element_id"}
}


def set_path(target: dict[str, Any], path: str, value: Any) -> None:
    parts = [part for part in path.split(".") if part]
    if not parts:
        raise ValueError("empty variation path")
    current: dict[str, Any] = target
    for part in parts[:-1]:
        child = current.get(part)
        if not isinstance(child, dict):
            child = {}
            current[part] = child
        current = child
    current[parts[-1]] = value


def get_path(target: dict[str, Any], path: str) -> Any:
    current: Any = target
    for part in path.split("."):
        if not isinstance(current, dict):
            return None
        current = current.get(part)
    return current


def clone_source(source: ElementSignaletique) -> dict[str, Any]:
    clone: dict[str, Any] = {}
    for column in ElementSignaletique.__table__.columns:
        if column.name in CLONE_EXCLUDED:
            continue
        clone[column.name] = copy.deepcopy(getattr(source, column.name))
    clone["parent_element_id"] = source.id
    return clone


def build_duplicates(
    source: ElementSignaletique, payload: ElementDuplicateRequest
) -> list[dict[str, Any]]:
    base = clone_source(source)
    variations = payload.variations or {}
    batch = payload.batch_variations or []

    if batch:
        template = payload.code_template or "{source_code}-{suffixe}"
        variants: list[dict[str, Any]] = []
        for item in batch:
            code = template.format(
                source_code=source.code_element, suffixe=item.suffixe_code
            ).strip()
            clone = copy.deepcopy(base)
            clone["code_element"] = code
            for path, value in variations.items():
                set_path(clone, path, value)
            set_path(clone, item.champ, item.valeur)
            variants.append(clone)
    else:
        new_code = (payload.new_code_element or "").strip()
        if not new_code:
            raise ValueError("new_code_element is required for a simple duplication")
        clone = copy.deepcopy(base)
        clone["code_element"] = new_code
        for path, value in variations.items():
            set_path(clone, path, value)
        variants = [clone]

    codes: list[str] = []
    for clone in variants:
        code = str(clone.get("code_element") or "").strip()
        if not code:
            raise ValueError("generated code_element is empty")
        if len(code) > 60:
            raise ValueError(f"code_element too long: {code}")
        if code in codes:
            raise ValueError(f"duplicate generated code_element: {code}")
        codes.append(code)
        for field in list(clone):
            if field not in MUTABLE_FIELDS and field not in ("code_element", "parent_element_id"):
                clone.pop(field, None)
    return variants
