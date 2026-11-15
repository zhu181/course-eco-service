from pathlib import Path

path = Path("paper/draft.md")
text = path.read_text(encoding="utf-8")
text = text.replace(
    "NGFS 档位（US）用 FRED GDPDEF",
    "NGFS 档位（US$2010）用 FRED GDPDEF",
)
path.write_text(text, encoding="utf-8")
print([line for line in text.splitlines() if "GDPDEF" in line or "未做 US" in line])
