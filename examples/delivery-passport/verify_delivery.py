"""Example gate: run the reviewed verifier, not candidate code, with Rowfox 0.7.8."""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TRUSTED = ('source.csv', 'claims.json', 'contract.json')
DELIVERED = ('export.json', 'groups.csv', 'report.md', 'delivery.json')
LIMIT = 16 * 1024 * 1024


def stage_file(root, name, dst, *, required=True):
    path = root / name
    if path.is_symlink() or (path.exists() and (not path.is_file() or path.stat().st_size > LIMIT)):
        raise ValueError(f'unacceptable input: {name}')
    if path.is_file():
        shutil.copyfile(path, dst / name)
    elif required:
        raise ValueError(f'missing approved input: {name}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--approved', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--pin', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        # Explicit separate directories; no candidate-defined filenames or executable policy.
        for root in (args.approved, args.candidate):
            if root.is_symlink() or not root.is_dir():
                raise ValueError('approved and candidate must be real directories')
        if args.approved.resolve() == args.candidate.resolve():
            raise ValueError('approved and candidate directories must be separate')
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp)
            for name in TRUSTED:
                stage_file(args.approved, name, dst)
            for name in DELIVERED:
                stage_file(args.candidate, name, dst, required=False)
            receipt = args.output.resolve() / 'receipt.json'
            result = subprocess.run([
                sys.executable, '-I', '-m', 'rowfox', 'check', str(dst / 'contract.json'),
                '--contract-sha256', args.pin, '--receipt', str(receipt), '--json', '--redact',
            ], capture_output=True, text=True)
            (args.output / 'result.json').write_text(result.stdout, encoding='utf8')
            if result.stderr:
                (args.output / 'stderr.txt').write_text(result.stderr, encoding='utf8')
            if result.returncode == 0:
                replay = subprocess.run([
                    sys.executable, '-I', '-m', 'rowfox', 'replay', str(dst / 'contract.json'),
                    str(receipt), '--contract-sha256', args.pin, '--json',
                ], capture_output=True, text=True)
                # The replay output may contain values. Preserve only the exit code.
                (args.output / 'replay-status.json').write_text(json.dumps({
                    'exit': replay.returncode, 'reproduced': replay.returncode == 0,
                }) + '\n')
                if replay.returncode != 0:
                    return 2
            return result.returncode if result.returncode in (0, 1, 2) else 2
    except (OSError, ValueError) as exc:
        (args.output / 'result.json').write_text(json.dumps({
            'status': 'INVALID', 'reason': str(exc),
        }) + '\n', encoding='utf8')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
