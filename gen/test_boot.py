import datetime
import xml.etree.ElementTree as ET

from boot import build_lines, load_avatar, render

lines = build_lines(datetime.date(2026, 12, 11),
                    [("a&b", 'desc with <tags> & "quotes"'), ("nodesc", "")],
                    [("Post <1> & more", "2026-10-01")])
svg = render(lines, *load_avatar())
root = ET.fromstring(svg)  # must be valid XML despite &, <, quotes
assert root.tag.endswith("svg")
assert "a&amp;b" in svg and "&lt;tags&gt;" in svg
assert "login:" in svg
# empty feeds still render
ET.fromstring(render(build_lines(datetime.date(2026, 1, 1), [], []), *load_avatar()))
print("ok")
