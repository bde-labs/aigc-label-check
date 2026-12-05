import json
import re
from typing import Any

from .spec import CONTAINERS, FIELDS


class DuplicateKey(ValueError):
    pass


def strict_json(text: str) -> Any:
    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in items:
            if key in result:
                raise DuplicateKey(key)
            result[key] = value
        return result

    def constant(value: str) -> None:
        raise ValueError("invalid constant")

    if text.startswith("\ufeff"):
        raise ValueError("BOM")
    # Numeric values are only classified by type; float avoids the integer digit limit.
    return json.loads(text, object_pairs_hook=pairs, parse_constant=constant, parse_int=float)


def fmt(value: str) -> str:
    return value if re.fullmatch(r"[A-Za-z0-9._-]+", value) else json.dumps(value, ensure_ascii=True)


def json_type(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    return "object"


def lint(carriers: list[dict[str, str]], first_write: bool = False) -> tuple[str, int]:
    headers: list[str] = []
    findings: list[str] = []
    errors = warnings = 0
    for index, carrier in enumerate(carriers):
        scope = f"carrier[{index}]"
        container, location, value = carrier["container"], carrier["location"], carrier["value"]
        current: list[tuple[str, str]] = []
        def add(level: str, code: str, detail: str) -> None:
            current.append((level, f"{level} {scope} {code} {detail}"))

        guide = CONTAINERS.get(container)
        if guide is None:
            add("ERROR", "unknown-container", fmt(container))
        elif location != guide[0]:
            add("ERROR", "wrong-location", f"expected={json.dumps(guide[0], ensure_ascii=True)} got={json.dumps(location, ensure_ascii=True)}")
        form = "none"
        fields = None
        try:
            parsed = strict_json(value)
        except DuplicateKey as exc:
            add("ERROR", "not-json", f"duplicate-key {fmt(exc.args[0])}")
        except (ValueError, RecursionError):
            add("ERROR", "not-json", "invalid-json")
        else:
            if not isinstance(parsed, dict):
                add("ERROR", "not-object", f"got={json_type(parsed)}")
            elif "AIGC" in parsed:
                if len(parsed) != 1:
                    add("ERROR", "not-object", "wrapper-extra-keys")
                elif not isinstance(parsed["AIGC"], dict):
                    add("ERROR", "not-object", f"wrapper-value-not-object got={json_type(parsed['AIGC'])}")
                else:
                    form, fields = "wrapped", parsed["AIGC"]
            else:
                form, fields = "bare", parsed
        if fields is not None:
            if guide and form != guide[1]:
                add("WARNING", "form-differs-from-guide", f"expected={guide[1]} got={form}")
            for key in sorted(fields.keys() - set(FIELDS)):
                add("WARNING", "unknown-key", fmt(key))
            for key in FIELDS:
                if key not in fields:
                    add("ERROR", "missing-key", key)
            for key in FIELDS:
                if key not in fields:
                    continue
                val = fields[key]
                if not isinstance(val, str):
                    add("ERROR", "not-string", f"{key} got={json_type(val)}")
                elif key == "Label" and val not in ("1", "2", "3"):
                    add("ERROR", "label-value", f'expected="1"|"2"|"3" got={json.dumps(val, ensure_ascii=True)}')
            for key in FIELDS:
                val = fields.get(key)
                if isinstance(val, str):
                    bad = []
                    for ch in val:
                        if not 0x21 <= ord(ch) <= 0x7e or ord(ch) == 0x5c:
                            code = f"U+{ord(ch):04X}"
                            if code not in bad:
                                bad.append(code)
                    if bad:
                        add("WARNING", "charset", f"{key} offending={','.join(bad)}")
            if first_write:
                for left, right in (("ContentPropagator", "ContentProducer"), ("PropagateID", "ProduceID")):
                    if isinstance(fields.get(left), str) and isinstance(fields.get(right), str) and fields[left] != fields[right]:
                        add("ERROR", "first-write-mismatch", f"{left}!={right}")
        headers.append(f"{scope} container={fmt(container)} form={form}")
        for level, line in current:
            findings.append(line)
            if level == "ERROR":
                errors += 1
            else:
                warnings += 1
    if len(carriers) > 1:
        findings.append(f"ERROR file multiple-labels carriers={len(carriers)} (expected at most 1)")
        errors += 1
    status = "FAIL" if errors else "PASS"
    lines = headers + findings + [f"summary status={status} carriers={len(carriers)} errors={errors} warnings={warnings}"]
    return "\n".join(lines) + "\n", 1 if errors else 0
