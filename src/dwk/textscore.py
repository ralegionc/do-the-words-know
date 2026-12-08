"""Near-term section extraction and lexicon scoring for AFDs (rules in PREREGISTRATION.md)."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import yaml

from .common import ROOT

DROP_PREFIXES = ("LONG TERM", "EXTENDED", "AVIATION", "MARINE", "FIRE WEATHER", "HYDROLOGY", "CLIMATE",
                 "PRELIMINARY POINT", "TIDES", "BEACH", "RIP CURRENT", "EQUIPMENT")
_HEADER = re.compile(r"^\.([A-Z][^\n]*)$", re.M)
_WORD = re.compile(r"[A-Za-z][A-Za-z'\-]*")


def body(text: str) -> str:
    """Drop the WMO/AWIPS header block and the trailing $$ signature block."""
    t = text.split("\n$$")[0]
    lines = t.split("\n")
    # header ends after the issuance time line ("355 PM CST WED JAN 10 2024"); keep everything after it
    for i, ln in enumerate(lines[:15]):
        if re.match(r"^\d{3,4} (AM|PM) [A-Z]{3,4} ", ln.strip().upper()):
            return "\n".join(lines[i + 1:])
    return "\n".join(lines[3:])


def sections(text: str) -> list[tuple[str, str]]:
    """Split at lines starting with '.' plus a capital letter. Text before the first header is ('', text)."""
    b = body(text)
    out = []
    marks = list(_HEADER.finditer(b))
    if not marks:
        return [("", b)]
    if b[: marks[0].start()].strip():
        out.append(("", b[: marks[0].start()]))
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(b)
        out.append((m.group(1).strip(), b[m.end():end]))
    return out


def is_dropped(header: str) -> bool:
    h = header.upper().lstrip(". ")
    return h.startswith(DROP_PREFIXES) or "WATCHES/WARNINGS" in h


def near_term(text: str) -> str:
    keep = [s for h, s in sections(text) if not is_dropped(h)]
    return clean(" ".join(keep))


def clean(s: str) -> str:
    s = s.replace("&&", " ")
    s = re.sub(r"-\n", "-", s)
    return re.sub(r"\s+", " ", s).strip()


@lru_cache(maxsize=1)
def lexicon(path: str | None = None) -> dict[str, list[re.Pattern]]:
    p = Path(path) if path else ROOT / "config" / "lexicon.yaml"
    raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    return {k: [re.compile(x, re.I) for x in v] for k, v in raw.items()}


def hits(s: str, kind: str) -> list[str]:
    found = []
    for pat in lexicon()[kind]:
        found.extend(m.group(0) for m in pat.finditer(s))
    return found


def n_words(s: str) -> int:
    return len(_WORD.findall(s))


def score(text: str) -> dict:
    nt = near_term(text)
    w = n_words(nt)
    lo, hi = hits(nt, "low"), hits(nt, "high")
    conf_lo = [h for h in lo if "confiden" in h.lower()]
    conf_hi = [h for h in hi if "confiden" in h.lower()]
    return {
        "words": w,
        "n_low": len(lo),
        "n_high": len(hi),
        "U": 1000 * (len(lo) - len(hi)) / w if w else float("nan"),
        "U_conf": 1000 * (len(conf_lo) - len(conf_hi)) / w if w else float("nan"),
        "n_hind": len(hits(clean(body(text)), "hindsight")),
    }
