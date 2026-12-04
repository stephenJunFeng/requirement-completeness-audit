#!/usr/bin/env python3
"""Read-only wire contract field extractor for bidirectional schema diffs.

Extracts field definitions, wire aliases, strictness/unknown-property configs,
and optionality from Java DTOs/VOs, Python Pydantic models, and TypeScript
interfaces/types using only the Python standard library.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sys
from pathlib import Path
from typing import Any


def _iter_files(paths: list[str], exts: tuple[str, ...]) -> list[Path]:
    collected: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if not p.exists():
            print(f"[WARN] path not found: {raw}", file=sys.stderr)
            continue
        if p.is_file():
            if p.suffix in exts:
                collected.append(p)
        else:
            for root, dirs, files in os.walk(p):
                dirs[:] = [
                    d
                    for d in sorted(dirs)
                    if d not in {".git", "target", "build", "node_modules", "__pycache__", ".venv"}
                ]
                for fname in sorted(files):
                    if fname.endswith(exts):
                        collected.append(Path(root) / fname)
    return collected


def parse_python_file(path: Path) -> list[dict[str, Any]]:
    """Extract Pydantic / dataclass-like annotated classes via AST."""
    source = path.read_text(encoding="utf-8", errors="ignore")
    tree = ast.parse(source, filename=str(path))
    models: list[dict[str, Any]] = []

    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        bases = [ast.unparse(b) for b in node.bases]
        config_expr = None
        fields: list[dict[str, Any]] = []

        for stmt in node.body:
            if isinstance(stmt, ast.Assign):
                for target in stmt.targets:
                    if isinstance(target, ast.Name) and target.id == "model_config":
                        config_expr = ast.unparse(stmt.value)
            elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                fname = stmt.target.id
                if fname.startswith("_") or fname == "model_config":
                    continue
                ann = ast.unparse(stmt.annotation)
                default_expr = ast.unparse(stmt.value) if stmt.value is not None else "<required>"
                aliases = _extract_python_aliases(default_expr, fname)
                fields.append(
                    {
                        "name": fname,
                        "wire_aliases": aliases,
                        "type": ann,
                        "required": stmt.value is None or "..." in default_expr[:20],
                        "default": default_expr,
                        "line": stmt.lineno,
                    }
                )

        if fields or config_expr:
            models.append(
                {
                    "language": "python",
                    "file": str(path),
                    "class": node.name,
                    "bases": bases,
                    "model_config": config_expr,
                    "fields": fields,
                }
            )
    return models


def _extract_python_aliases(default_expr: str, fallback: str) -> list[str]:
    aliases: list[str] = []
    m_alias = re.search(r"\balias=['\"]([^'\"]+)['\"]", default_expr)
    if m_alias:
        aliases.append(m_alias.group(1))
    m_choices = re.search(r"AliasChoices\(([^)]+)\)", default_expr)
    if m_choices:
        for item in re.findall(r"['\"]([^'\"]+)['\"]", m_choices.group(1)):
            if item not in aliases:
                aliases.append(item)
    return aliases or [fallback]


def parse_java_file(path: Path) -> list[dict[str, Any]]:
    """Extract Java class/nested-class fields, wire names, and ignoreUnknown flags."""
    lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    models: dict[str, dict[str, Any]] = {}
    brace_depth = 0
    class_stack: list[tuple[str, int]] = []
    pending_json_prop: str | None = None
    pending_aliases: list[str] = []
    pending_ignore = False

    for lineno, line in enumerate(lines, 1):
        s = line.strip()
        if not s or s.startswith("//") or s.startswith("/*") or s.startswith("*"):
            brace_depth += line.count("{") - line.count("}")
            while class_stack and brace_depth < class_stack[-1][1]:
                class_stack.pop()
            continue

        if "@JsonIgnoreProperties" in s and "ignoreUnknown" in s and "true" in s:
            pending_ignore = True
        m_jp = re.search(r'@JsonProperty\(\s*(?:value\s*=\s*)?"([^"]+)"', s)
        if m_jp:
            pending_json_prop = m_jp.group(1)
        m_ja = re.search(r"@JsonAlias\(\s*\{?([^)}]+)\}?\s*\)", s)
        if m_ja:
            pending_aliases.extend(re.findall(r'"([^"]+)"', m_ja.group(1)))

        m_cls = re.search(r"\b(?:class|record)\s+(\w+)", s)
        if m_cls:
            cname = m_cls.group(1)
            full_name = ".".join([c for c, _ in class_stack] + [cname])
            models[full_name] = {
                "language": "java",
                "file": str(path),
                "class": full_name,
                "ignore_unknown": pending_ignore,
                "fields": [],
            }
            new_depth = brace_depth + line.count("{") - line.count("}")
            class_stack.append((cname, new_depth))
            pending_ignore = False
            pending_json_prop = None
            pending_aliases = []
            brace_depth = new_depth
            continue

        m_field = re.match(
            r"^(?:private|protected|public)\s+(?!static\s+final\b)(?:final\s+)?"
            r"([\w<>?,\s\[\]\.@]+?)\s+(\w+)\s*(?:=|;)",
            s,
        )
        if m_field and class_stack:
            ftype = " ".join(m_field.group(1).split())
            jname = m_field.group(2)
            wire_primary = pending_json_prop or jname
            wire_all = [wire_primary] + [a for a in pending_aliases if a != wire_primary]
            full_name = ".".join(c for c, _ in class_stack)
            models[full_name]["fields"].append(
                {
                    "name": jname,
                    "wire_aliases": wire_all,
                    "type": ftype,
                    "line": lineno,
                }
            )
            pending_json_prop = None
            pending_aliases = []
        elif not s.startswith("@"):
            pending_json_prop = None
            pending_aliases = []
            pending_ignore = False

        brace_depth += line.count("{") - line.count("}")
        while class_stack and brace_depth < class_stack[-1][1]:
            class_stack.pop()

    return [m for m in models.values() if m["fields"] or m["ignore_unknown"]]


def parse_ts_file(path: Path) -> list[dict[str, Any]]:
    """Extract TypeScript interfaces and object type aliases."""
    lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    models: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    brace_depth = 0

    for lineno, line in enumerate(lines, 1):
        s = line.strip()
        if not s or s.startswith("//") or s.startswith("/*") or s.startswith("*"):
            continue
        if current is None:
            m_decl = re.match(
                r"^(?:export\s+)?(?:interface\s+(\w+)(?:\s+extends\s+[^{]+)?|type\s+(\w+)\s*=)\s*\{",
                s,
            )
            if m_decl:
                name = m_decl.group(1) or m_decl.group(2)
                current = {
                    "language": "typescript",
                    "file": str(path),
                    "class": name,
                    "fields": [],
                }
                brace_depth = line.count("{") - line.count("}")
                if brace_depth <= 0:
                    models.append(current)
                    current = None
            continue

        brace_depth += line.count("{") - line.count("}")
        m_prop = re.match(r"^(?:readonly\s+)?(['\"]?[\w$-]+['\"]?)(\?)?\s*:\s*([^;]+?);?$", s)
        if m_prop and not s.startswith("}"):
            raw_key = m_prop.group(1).strip("'\"")
            optional = m_prop.group(2) == "?"
            ts_type = m_prop.group(3).rstrip(";").strip()
            current["fields"].append(
                {
                    "name": raw_key,
                    "wire_aliases": [raw_key],
                    "type": ts_type,
                    "required": not optional,
                    "line": lineno,
                }
            )
        if brace_depth <= 0:
            models.append(current)
            current = None

    return models


def format_markdown(models: list[dict[str, Any]]) -> str:
    out: list[str] = []
    for m in models:
        lang = m["language"]
        flags: list[str] = []
        if lang == "python" and m.get("model_config"):
            flags.append(m["model_config"])
        elif lang == "java":
            flags.append(f"ignoreUnknown={m.get('ignore_unknown', False)}")
        flag_str = f" [{', '.join(flags)}]" if flags else ""
        out.append(f"### {m['class']} ({lang}){flag_str}")
        out.append(f"Source: `{m['file']}`")
        if not m["fields"]:
            out.append("_No fields_\n")
            continue
        out.append("| Wire Name(s) | Code Name | Type | Req / Line |")
        out.append("|---|---|---|---|")
        for f in m["fields"]:
            wires = ", ".join(f"`{w}`" for w in f["wire_aliases"])
            req = "req" if f.get("required") else ("opt" if "required" in f else "-")
            out.append(f"| {wires} | `{f['name']}` | `{f['type']}` | {req} L{f['line']} |")
        out.append("")
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Extract wire fields from Java, Python Pydantic, and TypeScript models."
    )
    parser.add_argument("--java", nargs="*", default=[], help="Java files or directories")
    parser.add_argument("--python", nargs="*", default=[], help="Python files or directories")
    parser.add_argument("--ts", nargs="*", default=[], help="TypeScript files or directories")
    parser.add_argument(
        "--format", choices=["markdown", "json"], default="markdown", help="Output format"
    )
    args = parser.parse_args()

    if not (args.java or args.python or args.ts):
        parser.print_help()
        return 1

    models: list[dict[str, Any]] = []
    for p in _iter_files(args.python, (".py",)):
        models.extend(parse_python_file(p))
    for p in _iter_files(args.java, (".java",)):
        models.extend(parse_java_file(p))
    for p in _iter_files(args.ts, (".ts", ".tsx")):
        models.extend(parse_ts_file(p))

    if args.format == "json":
        print(json.dumps(models, ensure_ascii=False, indent=2))
    else:
        print(format_markdown(models))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
