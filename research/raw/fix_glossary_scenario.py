from pathlib import Path

p = Path("GLOSSARY.md")
text = p.read_text(encoding="utf-8")

old = "and it does **not** give market beliefs a second route into the valuation, because the platform's own energy-price ladders failed the auditability test."
new = "and it does **not** give market beliefs a second route into the valuation, because the platform's own energy-price ladders did not meet the admission rule (they could only be checked against a public proxy within a basis tolerance, and too few settled bracket ladders exist)."
assert text.count(old) == 1
text = text.replace(old, new)
p.write_text(text, encoding="utf-8")
print("glossary scenario entry updated")
