"""Strict, version-independent rules for one comparison."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from decimal import Decimal, localcontext
from pathlib import Path

from rowvista.files import Problem, check_names

METRICS = ("added", "removed", "changed", "schema")
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")


def no_duplicates(pairs):
    data = {}
    for k, v in pairs:
        if k in data:
            raise Problem("duplicate setting in policy")
        data[k] = v
    return data


def number(value: str) -> Decimal | None:
    if isinstance(value, str) and len(value) <= 128 and NUMBER.fullmatch(value):
        return Decimal(value)
    return None


@dataclass(frozen=True)
class Policy:
    keys: list[str]
    ignore: set[str]
    mask: set[str]
    tolerance: dict[str, Decimal]
    limits: dict[str, int]

    @classmethod
    def load(cls, path: Path | None, *, keys=(), ignore=(), mask=(), tolerances=(), strict=False):
        data = {}
        if path:
            data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=no_duplicates)
        if not isinstance(data, dict) or set(data) - {"key", "ignore", "mask", "tolerance", "max"}:
            raise Problem("policy accepts key, ignore, mask, tolerance and max only")
        for name in ("key", "ignore", "mask"):
            check_names(data.get(name, []), name)
        chosen = data.get("key", [])
        if keys and chosen and list(keys) != chosen:
            raise Problem("command and policy specify different keys")
        selected = list(keys) or chosen
        excluded = set(data.get("ignore", [])) | set(ignore)
        masked = set(data.get("mask", [])) | set(mask)
        check_names(selected, "key")
        check_names(list(excluded), "ignore")
        check_names(list(masked), "mask")
        boundary = data.get("max", {})
        if (
            not isinstance(boundary, dict)
            or set(boundary) - set(METRICS)
            or any(type(v) is not int or v < 0 for v in boundary.values())
        ):
            raise Problem(
                "max requires nonnegative integer thresholds for added, removed, changed or schema"
            )
        if strict:
            boundary = dict.fromkeys(METRICS, 0)
        specs = data.get("tolerance", {})
        if not isinstance(specs, dict):
            raise Problem("tolerance requires an object mapping columns to decimal strings")
        for item in tolerances:
            field, sep, value = item.rpartition("=")
            if not sep or field in specs:
                raise Problem("use a unique --tolerance COLUMN=DECIMAL")
            specs[field] = value
        check_names(list(specs), "tolerance")
        rules = {}
        for field, value in specs.items():
            tolerance = number(value)
            if tolerance is None or tolerance < 0:
                raise Problem("tolerances must be nonnegative decimal strings")
            rules[field] = tolerance
        return cls(selected, excluded, masked, rules, boundary)

    def validate(self, before: list[str], after: list[str]):
        available = set(before) | set(after)
        if not self.keys or not set(self.keys) <= set(before) & set(after):
            raise Problem("key must exist on both sides")
        if (self.ignore | self.mask | set(self.tolerance)) - available:
            raise Problem("a policy column is absent from both inputs")
        if (self.ignore | set(self.tolerance)) & set(self.keys):
            raise Problem("key columns require exact comparisons")
        if self.ignore & set(self.tolerance):
            raise Problem("a column cannot be both ignored and numeric")

    def differs(self, column: str, a: str, b: str) -> bool:
        if a == b:
            return False
        if column not in self.tolerance:
            return True
        x, y = number(a), number(b)
        if x is None or y is None:
            return True
        with localcontext() as context:
            context.prec = 260
            return abs(x - y) > self.tolerance[column]

    def show(self, column: str, value: str) -> str:
        return "[masked]" if column in self.mask else value

    def public(self):
        return {
            "key": self.keys,
            "ignore": sorted(self.ignore),
            "mask": sorted(self.mask),
            "tolerance": {k: str(v) for k, v in self.tolerance.items()},
            "max": self.limits,
        }
