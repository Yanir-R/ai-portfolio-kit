"""The agent fleet's published size reads the same everywhere.

The site's copy states the fleet's size as a round number ("more than 45
agents"). The frontend takes it from FLEET_CLAIM in
frontend/src/content/fleet.ts; the chat's documents, the CV and the SEO facts
are plain text and cannot import it. This test reads the number from that one
line and fails on any of those texts that still says another number, so
raising the claim is one edit plus whatever this test lists.

Writing pieces (posts and articles) are left out on purpose: they are dated,
and a post from November keeps the number it was published with.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FLEET_TS = ROOT / "frontend" / "src" / "content" / "fleet.ts"

# Every phrasing of the claim the site uses, in both languages.
CLAIM_PATTERNS = [
    re.compile(r"more than\s+(\d+)\s+(?:AI\s+)?agents", re.IGNORECASE),
    re.compile(r"\b(\d+)\+\s*agent", re.IGNORECASE),
    re.compile(r"מעל\s+(\d+)\s+סוכנ"),
    re.compile(r"יותר\s+מ[-־]?(\d+)\s+סוכנ"),
]


def _claim() -> int:
    match = re.search(r"export const FLEET_CLAIM = (\d+);", FLEET_TS.read_text(encoding="utf-8"))
    assert match, f"FLEET_CLAIM not found in {FLEET_TS}"
    return int(match.group(1))


def _texts() -> list[Path]:
    docs = ROOT / "backend" / "docs"
    files = [
        p
        for p in docs.rglob("*.md")
        if "writing" not in p.relative_to(docs).parts and "templates" not in p.parts
    ]
    files += [ROOT / "frontend" / "src" / "copy" / "cv.ts"]
    files += sorted((ROOT / "frontend" / "seo").glob("*.mts"))
    return files


def test_every_text_states_the_current_claim():
    claim = _claim()
    stale = []
    for path in _texts():
        text = path.read_text(encoding="utf-8")
        for pattern in CLAIM_PATTERNS:
            for match in pattern.finditer(text):
                if int(match.group(1)) != claim:
                    stale.append(f"{path.relative_to(ROOT)}: {match.group(0)!r}")
    assert not stale, f"These still state another fleet size than {claim}:\n" + "\n".join(stale)
