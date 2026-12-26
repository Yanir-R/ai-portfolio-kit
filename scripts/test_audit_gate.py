"""Tests for scripts/audit_gate.py. Run: python3 -m unittest discover -s scripts -p 'test_audit_gate.py'"""
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_gate  # noqa: E402

TODAY = dt.date(2026, 12, 25)

PIP = {"dependencies": [{"name": "pypdf", "version": "6.0.0", "vulns": [
    {"id": "PYSEC-2026-1", "aliases": ["GHSA-aaaa-bbbb-cccc"], "fix_versions": ["7.2.0"]}]}]}
NPM = {"auditReportVersion": 2, "vulnerabilities": {
    "lodash": {"name": "lodash", "severity": "high", "via": [
        {"source": 1, "name": "lodash", "title": "Prototype pollution", "severity": "high",
         "url": "https://github.com/advisories/GHSA-1111-2222-3333"}]},
    "app-dep": {"name": "app-dep", "severity": "high", "via": ["lodash"]},
    "minimist": {"name": "minimist", "severity": "moderate", "via": [
        {"source": 2, "name": "minimist", "title": "x", "severity": "moderate",
         "url": "https://github.com/advisories/GHSA-4444-5555-6666"}]}}}
CARGO = {"vulnerabilities": {"found": True, "count": 1, "list": [
    {"advisory": {"id": "RUSTSEC-2026-0001", "aliases": ["CVE-2026-1"], "package": "time",
                  "title": "t"}, "package": {"name": "time", "version": "0.1.0"}}]}}


class GateTest(unittest.TestCase):
    def run_gate(self, fmt, report, exceptions):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "exc.json"
            if exceptions is not None:
                p.write_text(json.dumps({"exceptions": exceptions}))
            return audit_gate.gate(fmt, report, p, TODAY)

    def exc(self, ident, expires, package=None):
        e = {"id": ident, "severity": "high", "reason": "test", "expires": expires}
        if package:
            e["package"] = package
        return e

    def test_unlisted_finding_fails(self):
        self.assertEqual(self.run_gate("pip-audit", PIP, None)[0], 1)
        self.assertEqual(self.run_gate("npm", NPM, [])[0], 1)
        self.assertEqual(self.run_gate("cargo", CARGO, [])[0], 1)

    def test_unexpired_exception_passes(self):
        self.assertEqual(self.run_gate("pip-audit", PIP, [self.exc("PYSEC-2026-1", "2027-01-10")])[0], 0)
        # matched by alias, and on the last day it is valid
        self.assertEqual(self.run_gate("pip-audit", PIP, [self.exc("GHSA-aaaa-bbbb-cccc", "2026-12-25")])[0], 0)
        self.assertEqual(self.run_gate("npm", NPM, [self.exc("GHSA-1111-2222-3333", "2027-01-01", "lodash")])[0], 0)
        self.assertEqual(self.run_gate("cargo", CARGO, [self.exc("CVE-2026-1", "2027-01-01")])[0], 0)

    def test_expired_exception_fails(self):
        code, lines = self.run_gate("pip-audit", PIP, [self.exc("PYSEC-2026-1", "2026-12-24")])
        self.assertEqual(code, 1)
        self.assertTrue(any("expired" in line for line in lines))

    def test_exception_too_far_out_fails(self):
        self.assertEqual(self.run_gate("pip-audit", PIP, [self.exc("PYSEC-2026-1", "2027-06-01")])[0], 1)

    def test_exception_exactly_thirty_days_out_passes(self):
        # 2027-01-24 is 30 days after TODAY: the last date the cap allows
        code, lines = self.run_gate("pip-audit", PIP, [self.exc("PYSEC-2026-1", "2027-01-24")])
        self.assertEqual(code, 0, lines)

    def test_exception_thirty_one_days_out_fails(self):
        code, lines = self.run_gate("pip-audit", PIP, [self.exc("PYSEC-2026-1", "2027-01-25")])
        self.assertEqual(code, 1)
        self.assertTrue(any("more than 30 days" in line for line in lines), lines)

    def test_exception_for_other_package_does_not_cover(self):
        self.assertEqual(self.run_gate("npm", NPM, [self.exc("GHSA-1111-2222-3333", "2027-01-01", "other")])[0], 1)

    def test_npm_moderate_does_not_fail(self):
        report = {"vulnerabilities": {"minimist": NPM["vulnerabilities"]["minimist"]}}
        self.assertEqual(self.run_gate("npm", report, None)[0], 0)

    def test_clean_report_passes(self):
        self.assertEqual(self.run_gate("pip-audit", {"dependencies": [{"name": "x", "vulns": []}]}, None)[0], 0)
        self.assertEqual(self.run_gate("npm", {"vulnerabilities": {}}, None)[0], 0)

    def test_unreadable_report_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "r.json"
            p.write_text(json.dumps({"error": {"code": "ENOTFOUND"}}))
            self.assertEqual(audit_gate.main(["--format", "npm", str(p)]), 2)
            self.assertEqual(audit_gate.main(["--format", "npm", str(Path(d) / "missing.json")]), 2)


if __name__ == "__main__":
    unittest.main()
