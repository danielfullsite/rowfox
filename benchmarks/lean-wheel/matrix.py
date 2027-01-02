"""Download/build no published artifacts; verify the installed wheel on this OS."""
import json
import subprocess
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent

def execute(args):
    subprocess.run([str(v) for v in args],check=True)

def main():
    work=Path(sys.argv[1]).resolve()
    work.mkdir(parents=True,exist_ok=False)
    original=work/"original";candidate=work/"candidate";fixtures=work/"fixtures"
    execute([sys.executable,"-m","pip","download","--only-binary=:all:","--no-deps","--dest",original,"rowfox==0.7.8"])
    wheels=list(original.glob("*.whl"))
    if len(wheels)!=1:
        raise SystemExit("Expected one native wheel")
    execute([sys.executable,HERE/"lean_wheel.py",wheels[0],candidate])
    sys.path.insert(0,str(HERE.parent/"adoption-challenge"))
    from fixtures import create
    create(fixtures)
    execute([sys.executable,HERE/"verify.py",wheels[0],candidate/wheels[0].name,fixtures,work/"results.json"])
    data=json.loads((work/"results.json").read_text())
    if data["identical_case_reports"]!=22:
        raise SystemExit("Missing case results")
    print("VERIFIED: 22 byte-identical reports and exit codes; doctor and demo passed.")
    print("Wheel bytes:",data["wheels"][0]["bytes"],"->",data["wheels"][1]["bytes"])
    print("Size reduced:",data["size_reduced"])
if __name__=="__main__":
    main()
