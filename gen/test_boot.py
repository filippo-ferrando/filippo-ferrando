import datetime
import xml.etree.ElementTree as ET

from boot import build_pods, build_lines, chips, load_avatar, render

day = datetime.date(2026, 12, 11)
gh = {"recent": [("a&b", 'desc with <tags> & "quotes"'), ("nodesc", "")],
      "pods": [("a&b", day.replace(year=2024), day), ("a-very-long-repository-name-here", day.replace(month=1), day.replace(month=1))]}
blog = {"recent": [("Post <1> & more", "2026-10-01")], "first": datetime.date(2023, 1, 1)}
svg = render(build_pods(day, gh, blog), build_lines(day, gh, blog), *load_avatar())
root = ET.fromstring(svg)  # must be valid XML despite &, <, quotes
assert root.tag.endswith("svg")
assert "a&amp;b" in svg and "&lt;tags&gt;" in svg
assert "login:" in svg and "kubectl get pods" in svg and "Completed" in svg and "2y" in svg
# empty feeds still render
ET.fromstring(render(build_pods(day, {}, {}), build_lines(day, {}, {}), *load_avatar()))
for s in chips().values():
    ET.fromstring(s)
print("ok")
