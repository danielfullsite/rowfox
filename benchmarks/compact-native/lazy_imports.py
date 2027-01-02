"""Move format-specific imports to the call sites that require them."""
from pathlib import Path

def rewrite(pkg):
    pkg=Path(pkg)
    cli=pkg/"cli.py";s=cli.read_text()
    for name,where in (("html","def html_report(r):"),("tempfile","def demo():")):
        assert s.count("import "+name+"\n")==1 and s.count(where)==1
        s=s.replace("import "+name+"\n","")
        s=s.replace(where,where+"\n    import "+name)
    cli.write_text(s)
    core=pkg/"core.py";s=core.read_text()
    for line in ("import zipfile\n","from xml.etree import ElementTree as ET\n"):
        assert s.count(line)==1;s=s.replace(line,"")
    anchors=[
        ('    """Recognize a single, dense inline-string grid. Parse its XML envelope too."""','    from xml.etree import ElementTree as ET'),
        ('    """Extract a single inline worksheet and its bounded, uncompressed metadata."""','    import zipfile'),
        ('    """Generate one reference layout in RAM. Never cache input files or user metadata."""','    import zipfile'),
        ('    """Fast path only for one ordinary sheet with default workbook metadata."""','    from xml.etree import ElementTree as ET'),
        ('def _xlsx_delta(a, b, key):','    import zipfile\n    from xml.etree import ElementTree as ET'),
        ('    elif ext == ".xlsx":','        import zipfile\n        from xml.etree import ElementTree as ET')]
    for anchor,lines in anchors:
        assert s.count(anchor)==1,anchor
        s=s.replace(anchor,anchor+"\n"+lines)
    core.write_text(s)

if __name__=="__main__":
    import sys
    rewrite(sys.argv[1])
