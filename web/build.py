from pathlib import Path
p=Path(__file__).resolve().parent
template=(p/"template.html").read_text()
out=template.replace("/* ENGINE */",(p/"engine.js").read_text()).replace("/* UI */",(p/"ui.js").read_text())
(p.parent/"docs"/"playground.html").write_text(out,encoding="utf-8")
