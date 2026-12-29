"""Typed helpers built on top of option_catalog.py's OPTION_CATALOG.

option_catalog.py (generated from aria2-manual.txt / aria2-manual2.txt --
see docs/aria2-feature-matrix.md for the human-readable index) is the single
source of truth for "every option aria2 supports, its type, default, and
where it's legal to set it". Everything that needs to turn a Python value
into something aria2 understands -- the launch command line in process.py,
the global Settings dialog, the per-download Add dialog, the details pane's
Options tab -- goes through the helpers here instead of hand-rolling
``--flag=value`` strings in five different places.

This is the "aria2py heritage" half of the bridge: aria2py's OptionModel
dataclasses (lib-repos/aria2py/aria2py/models/base.py) pioneered exactly
this to_command_options()/to_rpc_options() split; this module generalizes
that idea to *every* documented option (via the catalog) instead of a fixed
set of dataclass fields, since the task calls for exposing all of aria2's
controllable features, not a curated subset.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

from core.aria2 import option_catalog

_BY_NAME: Dict[str, dict] = {entry["name"]: entry for entry in option_catalog.OPTION_CATALOG}


def get_catalog() -> List[dict]:
    return list(option_catalog.OPTION_CATALOG)


def get_entry(name: str) -> Optional[dict]:
    return _BY_NAME.get(name)


def by_category(category: str) -> List[dict]:
    return [e for e in option_catalog.OPTION_CATALOG if e["category"] == category]


def categories() -> List[str]:
    seen: List[str] = []
    for e in option_catalog.OPTION_CATALOG:
        if e["category"] not in seen:
            seen.append(e["category"])
    return seen


def coerce(name: str, raw: Any) -> Any:
    """Turn a value coming from Settings/JSON (string, bool, number) into the
    Python type the catalog says this option should be edited as."""
    entry = get_entry(name)
    if entry is None or raw is None:
        return raw
    t = entry["type"]
    if t == "bool":
        if isinstance(raw, bool):
            return raw
        return str(raw).strip().lower() in ("true", "1", "yes", "on")
    if t == "int":
        try:
            return int(raw)
        except (TypeError, ValueError):
            return raw
    if t == "float":
        try:
            return float(raw)
        except (TypeError, ValueError):
            return raw
    return raw


def to_rpc_string(name: str, value: Any) -> str:
    """aria2's RPC options struct wants every value as a plain string
    (booleans as the literal strings "true"/"false"), regardless of the
    catalog's declared `type` -- this is what changeOption/changeGlobalOption
    and addUri's `options` dict expect."""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def build_rpc_options(values: Dict[str, Any]) -> Dict[str, str]:
    """values: {option-name: python-value} -> {option-name: rpc-string},
    skipping ``None``/empty-string entries (meaning "leave at aria2's
    default / inherited value")."""
    out: Dict[str, str] = {}
    for name, value in values.items():
        if value is None or value == "":
            continue
        out[name] = to_rpc_string(name, value)
    return out


def build_cli_args(values: Dict[str, Any]) -> List[str]:
    """values: {option-name: python-value} -> [\"--name=value\", ...] for
    launching aria2c directly (process.py's extra_args)."""
    args: List[str] = []
    for name, value in values.items():
        if value is None or value == "":
            continue
        args.append(f"--{name}={to_rpc_string(name, value)}")
    return args


def filter_scope(values: Dict[str, Any], scopes: Iterable[str]) -> Dict[str, Any]:
    """Keep only entries whose catalog scope is in `scopes` -- e.g. pass
    the Settings dialog's "Basic"+"Advanced" tab values through
    filter_scope(values, {"global_only", "global_and_download"}) before
    calling changeGlobalOption, so download-only/cmdline-only options never
    get sent somewhere aria2 would reject them."""
    return {
        name: value
        for name, value in values.items()
        if (entry := get_entry(name)) is not None and entry["scope"] in scopes
    }


def default_values(category: Optional[str] = None) -> Dict[str, Any]:
    entries = option_catalog.OPTION_CATALOG if category is None else by_category(category)
    return {e["name"]: coerce(e["name"], e.get("default")) for e in entries if e.get("default") is not None}
