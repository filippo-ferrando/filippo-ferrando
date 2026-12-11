import datetime
import xml.etree.ElementTree as ET

from boot import build_info, build_lines, chips, load_avatar, render

day = datetime.date(2026, 12, 11)
gh = {"recent": [("a&b", 'desc with <tags> & "quotes"'), ("nodesc", "")],
      "repos": 2, "stars": 1, "langs": ["Go", "C"]}
blog = {"recent": [("Post <1> & more", "2026-10-01")], "count": 1}
svg = render(build_info(day, gh, blog), build_lines(day, gh, blog), *load_avatar())
root = ET.fromstring(svg)  # must be valid XML despite &, <, quotes
assert root.tag.endswith("svg")
assert "a&amp;b" in svg and "&lt;tags&gt;" in svg
assert "login:" in svg and "7 years, 3 months" in svg
# empty feeds still render
ET.fromstring(render(build_info(day, {}, {}), build_lines(day, {}, {}), *load_avatar()))
for s in chips().values():
    ET.fromstring(s)
print("ok")
