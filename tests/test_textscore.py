from datetime import datetime, timezone

from dwk.products import last_per_office, split_products
from dwk.textscore import hits, near_term, score, sections

AFD = """000
FXUS63 KDMX 102355
AFDDMX

Area Forecast Discussion
National Weather Service Des Moines IA
555 PM CST Wed Jan 10 2024

.SYNOPSIS...
A front moves through tonight.

&&

.SHORT TERM /Tonight through Thursday/...
Confidence is low in how far north the snow band sets up. Models
disagree on timing, making this a tricky forecast.

&&

.LONG TERM /Friday through Tuesday/...
Low confidence in the extended with a large spread among ensembles.

&&

.AVIATION /00Z TAFS/...
Low confidence in MVFR ceilings at DSM.

&&

.DMX WATCHES/WARNINGS/ADVISORIES...
None.

&&

$$

SHORT TERM...Smith
"""


def test_sections_and_near_term():
    heads = [h for h, _ in sections(AFD)]
    assert heads[0].startswith("SYNOPSIS")
    assert any(h.startswith("AVIATION") for h in heads)
    nt = near_term(AFD)
    assert "snow band" in nt and "front moves" in nt
    assert "MVFR" not in nt and "extended" not in nt and "None." not in nt
    assert "Smith" not in nt


def test_low_hits_span_wrapped_lines():
    s = score(AFD)
    # "Confidence is low", "Models disagree" (wrapped across a line), "tricky"
    assert s["n_low"] == 3, hits(near_term(AFD), "low")
    assert s["n_high"] == 0
    assert s["U"] > 0


def test_negated_confidence_counts_low_not_high():
    for t in ["we are not confident in this", "not very confident here", "isn't overly confident"]:
        assert hits(t, "low"), t
        assert not hits(t, "high"), t
    for t in ["we are fairly confident in highs", "high confidence in dry weather", "models agree well"]:
        assert hits(t, "high"), t


def test_hindsight():
    got = hits("highs overachieved by 5 degrees and were warmer than forecast", "hindsight")
    assert sorted(got) == ["overachieved", "warmer than forecast"]
    assert not hits("temperatures near normal", "hindsight")


def test_split_and_last_per_office():
    def prod(office, ddhhmm):
        return f"\x01\n123 \nFXUS63 K{office} {ddhhmm}\nAFD{office}\n\nArea Forecast Discussion\n\x03\n"
    raw = (prod("DMX", "101900") + prod("DMX", "102355") + prod("OAX", "101200") + prod("OAX", "102000")).encode()
    assert len(split_products(raw)) == 4
    got = last_per_office(raw, "AFD", datetime(2024, 1, 10, tzinfo=timezone.utc))
    assert got["DMX"]["issued"].hour == 23
    assert got["OAX"]["issued"].hour == 20  # the 12Z product is before the 17Z window


def test_pilot_fixes():
    assert hits("THE MODELS ARE NOT IN GOOD AGREEMENT", "low")
    assert not hits("THE MODELS ARE NOT IN GOOD AGREEMENT", "high")
    assert hits("MODELS IN GOOD AGREEMENT FOR THE NEAR TERM", "high")
    assert not hits("IT WILL BE MORE DIFFICULT TO GENERATE SHOWERS", "low")
    assert hits("MAIN FORECAST CHALLENGE IS THE TEMPERATURE TREND", "low")
    assert not hits("THE GFS OFFERING THE BETTER RUN-TO-RUN CONSISTENCY", "low")
    assert hits("RUN TO RUN CONSISTENCY REMAINS VERY LOW", "low") or hits("POOR RUN TO RUN CONSISTENCY", "low")
