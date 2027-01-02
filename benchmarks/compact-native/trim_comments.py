"""Remove non-directive comment text in binary wheel Python modules.

Preserve line numbers, executable AST, docstrings, encoding and legal notices.
The complete unmodified sources remain in the original release and repo.
"""
import ast,io,re,tokenize
from pathlib import Path
KEEP=re.compile(r"coding[:=]|copyright|licen[cs]e|spdx|type:\s*ignore|noqa|pylint|pyright|ruff|fmt:|pragma:|^#!",re.I)
def trim(root):
    for path in Path(root).rglob("*.py"):
        raw=path.read_bytes()
        encoding,_=tokenize.detect_encoding(io.BytesIO(raw).readline)
        text=raw.decode(encoding)
        lines=text.splitlines(keepends=True)
        old=ast.dump(ast.parse(text,type_comments=True),include_attributes=False)
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type!=tokenize.COMMENT or KEEP.search(token.string):
                continue
            row,col=token.start
            if row!=token.end[0]:raise ValueError("Unexpected multiline comment")
            lines[row-1]=lines[row-1][:col].rstrip(" \t")+lines[row-1][token.end[1]:]
        new="".join(lines)
        assert len(new.splitlines())==len(text.splitlines())
        assert ast.dump(ast.parse(new,type_comments=True),include_attributes=False)==old,path
        path.write_bytes(new.encode(encoding))
if __name__=="__main__":
    import sys
    trim(Path(sys.argv[1]))
