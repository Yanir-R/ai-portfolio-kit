#!/usr/bin/env python3
"""Fail CI on known vulnerabilities that nobody has looked at.

Reads one audit report (npm audit --json, pip-audit -f json, or cargo audit
--json) and security-exceptions.json at the repository root, and exits 1 when
any finding that should fail is not covered by an unexpired exception.

What fails:
  - npm: critical and high findings. Moderate and low are printed only.
  - pip-audit and cargo audit: every finding. Their reports carry no severity
    (pip-audit's PyPI service gives none), so a finding is treated as high
    until someone looks at it and fixes it or records an exception.

An exception covers a finding when its "id" equals the finding's id or one of
its aliases (GHSA, CVE, PYSEC, RUSTSEC), and its "package", when given, names
the same package. It applies until the end of its "expires" day (UTC). An
exception that has expired, or that expires more than 30 days from today, does
not apply, so every exception is looked at again within a month.

Usage:
  python3 scripts/audit_gate.py --format npm|pip-audit|cargo REPORT.json \
      [--exceptions security-exceptions.json]

Standard library only, so it runs before any dependency is installed.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

MAX_EXCEPTION_DAYS = 30
FAILING_SEVERITIES = {"critical", "high", "unrated"}


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def findings_npm(report: dict) -> list[dict]:
    if "vulnerabilities" not in report:
        raise ValueError(f"not an npm audit report: {str(report)[:200]}")
    out = {}
    for entry in report["vulnerabilities"].values():
        for via in entry.get("via", []):
            if not isinstance(via, dict):
                continue  # a dependency path; the advisory is listed under its own package
            url = via.get("url") or ""
            ident = url.rstrip("/").rsplit("/", 1)[-1] if url else str(via.get("source"))
            pkg = via.get("name") or entry.get("name", "")
            sev = (via.get("severity") or "unrated").lower()
            out[(ident, pkg)] = {"id": ident, "aliases": [], "package": pkg,
                                 "severity": sev, "title": via.get("title", "")}
    return list(out.values())


def findings_pip_audit(report: dict) -> list[dict]:
    if "dependencies" not in report:
        raise ValueError(f"not a pip-audit report: {str(report)[:200]}")
    out = []
    for dep in report["dependencies"]:
        for vuln in dep.get("vulns", []):
            out.append({"id": vuln["id"], "aliases": vuln.get("aliases", []),
                        "package": dep["name"], "severity": "unrated",
                        "title": f'{dep["name"]} {dep.get("version", "")}, fixed in '
                                 f'{", ".join(vuln.get("fix_versions", [])) or "no release"}'})
    return out


def findings_cargo(report: dict) -> list[dict]:
    if "vulnerabilities" not in report:
        raise ValueError(f"not a cargo audit report: {str(report)[:200]}")
    out = []
    for item in report["vulnerabilities"].get("list", []):
        adv = item["advisory"]
        pkg = item.get("package", {})
        out.append({"id": adv["id"], "aliases": adv.get("aliases", []),
                    "package": pkg.get("name", adv.get("package", "")),
                    "severity": "unrated",
                    "title": f'{pkg.get("name", "")} {pkg.get("version", "")}: {adv.get("title", "")}'})
    return out


PARSERS = {"npm": findings_npm, "pip-audit": findings_pip_audit, "cargo": findings_cargo}


def load_exceptions(path: Path, today: dt.date) -> tuple[list[dict], list[str]]:
    """Return (exceptions that apply today, problems to report)."""
    if not path.exists():
        return [], []
    data = json.loads(path.read_text(encoding="utf-8"))
    active, problems = [], []
    for exc in data.get("exceptions", []):
        label = f'{exc.get("id")} ({exc.get("package", "any package")})'
        missing = [k for k in ("id", "reason", "expires") if not exc.get(k)]
        if missing:
            problems.append(f"exception {label} is missing {', '.join(missing)}")
            continue
        try:
            expires = dt.date.fromisoformat(exc["expires"])
        except ValueError:
            problems.append(f'exception {label} has an invalid expires date: {exc["expires"]}')
            continue
        if expires < today:
            problems.append(f"exception {label} expired on {expires}: fix it or renew it")
            continue
        if (expires - today).days > MAX_EXCEPTION_DAYS:
            problems.append(f"exception {label} expires {expires}, more than "
                            f"{MAX_EXCEPTION_DAYS} days from today: set an earlier date")
            continue
        active.append(exc)
    return active, problems


def covered(finding: dict, exceptions: list[dict]) -> bool:
    ids = {finding["id"], *finding["aliases"]}
    for exc in exceptions:
        if exc["id"] in ids and (not exc.get("package")
                                 or _norm(exc["package"]) == _norm(finding["package"])):
            return True
    return False


def gate(fmt: str, report: dict, exceptions_path: Path, today: dt.date) -> tuple[int, list[str]]:
    lines = []
    findings = PARSERS[fmt](report)
    active, problems = load_exceptions(exceptions_path, today)
    lines += [f"note: {p}" for p in problems]
    failing = 0
    for f in sorted(findings, key=lambda f: (f["package"], f["id"])):
        tag = f'{f["severity"]:>8}  {f["package"]}  {f["id"]}  {f["title"]}'
        if covered(f, active):
            lines.append(f"excepted  {tag}")
        elif f["severity"] in FAILING_SEVERITIES:
            failing += 1
            lines.append(f"FAIL      {tag}")
        else:
            lines.append(f"info      {tag}")
    lines.append(f"{len(findings)} finding(s), {failing} failing the gate.")
    return (1 if failing else 0), lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--format", required=True, choices=sorted(PARSERS))
    ap.add_argument("--exceptions", default="security-exceptions.json")
    ap.add_argument("--today", help="YYYY-MM-DD, for tests; defaults to today in UTC")
    ap.add_argument("report")
    args = ap.parse_args(argv)
    today = (dt.date.fromisoformat(args.today) if args.today
             else dt.datetime.now(dt.timezone.utc).date())
    try:
        report = json.loads(Path(args.report).read_text(encoding="utf-8"))
        code, lines = gate(args.format, report, Path(args.exceptions), today)
    except (OSError, ValueError, KeyError) as err:
        print(f"audit gate: cannot read the audit report: {err}", file=sys.stderr)
        return 2
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
