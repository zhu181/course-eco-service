from pathlib import Path

p = Path("GLOSSARY.md")
text = p.read_text(encoding="utf-8")

old = """
The separation of market belief's two possible routes into a service valuation: the **physical channel** (the implied distribution weights the service flow) and the **price channel** (a scenario-dependent shadow price). Computed by freezing one channel at a time inside the Monte Carlo and reporting each channel's variance share plus the interaction term. In the second phase the physical channel contributes 0.0001%\u20130.005% of the value variance and the price channel more than 99.95%: scenario-dependent pricing makes the **external** price assumption even more dominant, it does not make the market more influential.
"""
assert text.count(old) == 1, text.count(old)
text = text.replace(old, "")
p.write_text(text, encoding="utf-8")
print("duplicate removed")
