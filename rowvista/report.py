"""Portable, offline outputs. Never interpolate a cell into HTML markup."""

from __future__ import annotations

import json
from importlib.resources import files

from rowvista.files import pack


def render(report: dict, *, demo: bool = False) -> str:
    assets = files("rowvista").joinpath("web")
    template = assets.joinpath("index.html").read_text(encoding="utf-8")
    css = assets.joinpath("style.css").read_text(encoding="utf-8")
    code = "\n".join(
        assets.joinpath(name).read_text(encoding="utf-8") for name in ("validate.js", "app.js")
    )
    payload = pack(report).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return (
        template.replace("{{STYLE}}", css)
        .replace("{{APP}}", code)
        .replace("{{MODE}}", "demo" if demo else "report")
        .replace("{{DATA}}", payload)
    )


def summary(data: dict) -> str:
    state = (
        "LIMIT EXCEEDED" if data["exceeded"] else ("PASS" if data["policy"]["max"] else "REVIEW")
    )
    c = data["counts"]
    result = (
        f"{state}  {data['before']['rows']} -> {data['after']['rows']} rows"
        f"  +{c['added']}  -{c['removed']}  ~{c['changed']}  schema {c['schema']}"
    )
    if data["exceeded"]:
        result += "\nExceeded: " + ", ".join(data["exceeded"])
    return result


def markdown(data: dict) -> str:
    c = data["counts"]
    return (
        "### RowVista\n\n" + summary(data).split("  ")[0] + "\n\n"
        "| Before | After | Added | Removed | Changed | Schema |\n"
        "| ---: | ---: | ---: | ---: | ---: | ---: |\n"
        f"| {data['before']['rows']} | {data['after']['rows']} | {c['added']} | {c['removed']} | {c['changed']} | {c['schema']} |\n"
    )


def json_report(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
