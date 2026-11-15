"""Rewrite the two GLOSSARY paragraphs touched by the 2026-11-15 re-check."""

from pathlib import Path

LEG = """A ladder whose underlying quantity is a traded commodity price rather than a physical climate variable. The platform's oil family contains two structurally different things: **settlement-price bracket ladders** (mutually exclusive partitions of the price space, resolved on the CME active-month settlement) and **"touch" ladders** (independent strike events, not a partition). Only the first satisfies the "Bracket ladder" requirement; three of them have settled (2026-02, 2026-03, 2026-06), fewer than the six the admission rule requires. Two auditability facts frame the verdict: the family's headline median spread of 0.001 is an artefact of settled legs' residual bookkeeping (on live/open legs the median is 0.040, with 42 of 74 above 0.03), and the only free first-party front-month settlement series (EIA RCLC1) **stops at 2024-04-05**, so the 2025-2026 settlement prices have no free first-party counterpart - the daily proxy FRED DCOILWTICO (to 2026-11-11) can only check them within a basis tolerance. The 2026-11-15 re-check against that proxy found **0 inconsistencies across 16 settled monthly ladders** (one bracket differs by 0.56 USD, i.e. within basis), so the leg's own verdicts are largely reproducible; the leg is nevertheless used in this project as an **internal-consistency check only**, never as an audited truth source or as a market weight."""

TWO = """The separation of market belief's two possible routes into a service valuation: the **physical channel** (the implied distribution weights the service flow) and the **price channel** (a scenario-dependent shadow price). Computed by freezing one channel at a time inside the Monte Carlo and reporting each channel's variance share plus the interaction term. In the second phase the physical channel contributes 0.0001%-0.005% of the value variance and the price channel more than 99.95%: making the price assumption scenario-dependent makes the **external** price assumption even more dominant, it does not make the market more influential."""

p = Path("GLOSSARY.md")
text = p.read_text(encoding="utf-8")

i = text.index("## Energy-price leg")
j = text.index("## Two-channel decomposition", i)
text = text[:i] + "## Energy-price leg\n\n" + LEG + "\n\n" + text[j:]

i = text.index("## Two-channel decomposition")
j = text.index("\n", i)
text = text[:i] + "## Two-channel decomposition\n\n" + TWO + "\n" + text[j + 1:]

p.write_text(text, encoding="utf-8")
print("glossary updated")
