"""Reproduce the ten controlled public-data delivery cases and replay test."""
from pathlib import Path
from decimal import Decimal
from collections import defaultdict
import csv, hashlib, json, shutil, subprocess, sys, tempfile
R = Path(__file__).resolve().parent
SOURCE = R.parent.parent / 'lab' / 'data' / 'seattle-weather.csv'
SOURCE_SHA256 = '0845078a290b48e3149ab8639966824110a251db4e06fc144c06ebb534af23be'

def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + '\n', encoding='utf8')

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read(path):
    with path.open(newline='', encoding='utf8') as f:
        return list(csv.DictReader(f))

def csvout(path, rows):
    with path.open('w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def make_contract(approved):
    # Freeze the source and spec digests before the candidate is produced.
    s = sha(approved / 'source.csv')
    spec = [{'label': 'Rainfall mm', 'op': 'sum', 'column': 'precipitation'}, {'label': 'Days', 'op': 'count'}]
    dump(approved / 'claims.json', spec)
    base = {'source': 'source.csv', 'source_sha256': s}
    dump(approved / 'contract.json', {'version': 1, 'checks': [{**base, 'id': 'rows', 'kind': 'compare', 'candidate': 'export.json', 'key': 'date', 'numeric': ['precipitation', 'temp_max', 'temp_min', 'wind']}, {**base, 'id': 'by-weather', 'kind': 'group', 'candidate': 'groups.csv', 'by': ['weather'], 'amount': 'precipitation', 'total': 'total', 'count': 'days'}, {**base, 'id': 'report-claims', 'kind': 'claims', 'report': 'report.md', 'spec': 'claims.json', 'spec_sha256': sha(approved / 'claims.json')}, {'id': 'metadata', 'kind': 'json', 'candidate': 'delivery.json', 'assertions': [{'pointer': '/review/status', 'op': 'equals', 'value': 'ready'}, {'pointer': '/source_sha256', 'op': 'equals', 'value': s}, {'pointer': '/draft', 'op': 'absent'}]}, {'id': 'report-ready', 'kind': 'artifact', 'candidate': 'report.md', 'rules': {'contains': ['# Seattle observations'], 'not_contains': ['TODO'], 'min_bytes': 40}}]})
    return sha(approved / 'contract.json')

def generate(dest, source, rows=None):
    if rows is None:
        rows = read(source)
    dump(dest / 'export.json', list(reversed(rows)))
    g = defaultdict(lambda: [Decimal(0), 0])
    for x in rows:
        g[x['weather']][0] += Decimal(x['precipitation'])
        g[x['weather']][1] += 1
    csvout(dest / 'groups.csv', [{'weather': k, 'total': str(v[0]), 'days': v[1]} for k, v in sorted(g.items())])
    total = sum((Decimal(x['precipitation']) for x in rows), Decimal(0))
    (dest / 'report.md').write_text(f'# Seattle observations\nRainfall mm: {total}\nDays: {len(rows)}\n', encoding='utf8')
    dump(dest / 'delivery.json', {'review': {'status': 'ready'}, 'source_sha256': sha(source)})

def invoke(*args):
    return subprocess.run([sys.executable, '-I', '-m', 'rowfox', *map(str, args)], capture_output=True, text=True)

def status(p):
    try:
        return json.loads(p.read_text()).get('status')
    except ValueError:
        return None

def run(out):
    assert sha(SOURCE) == SOURCE_SHA256, 'Public fixture changed'
    assert invoke('--version').stdout.strip() == '0.7.8', 'Use Rowfox 0.7.8 in an isolated environment for this recorded test'
    out.mkdir()
    approved = out / 'approved'
    approved.mkdir()
    shutil.copyfile(SOURCE, approved / 'source.csv')
    pin = make_contract(approved)
    (approved / 'contract.sha256').write_text(pin + '\n')
    rows = read(approved / 'source.csv')
    results = []
    for scenario, expected in [('valid', 0), ('valid_decimal_spelling', 0), ('valid_group_reorder', 0), ('same_total_swap', 1), ('wrong_breakdown', 1), ('false_claim', 1), ('draft_metadata', 1), ('unfinished_report', 1), ('missing_report', 2), ('self_reapproved_source', 1)]:
        candidate = out / scenario
        candidate.mkdir()
        generate(candidate, approved / 'source.csv')
        direct = None
        if scenario == 'valid_decimal_spelling':
            data = json.loads((candidate / 'export.json').read_text())
            data[0]['precipitation'] = str(Decimal(data[0]['precipitation']).quantize(Decimal('0.00')))
            dump(candidate / 'export.json', data)
        elif scenario == 'valid_group_reorder':
            csvout(candidate / 'groups.csv', list(reversed(read(candidate / 'groups.csv'))))
        elif scenario == 'same_total_swap':
            data = json.loads((candidate / 'export.json').read_text())
            data[-2]['precipitation'] = str(Decimal(data[-2]['precipitation']) - 1)
            data[-3]['precipitation'] = str(Decimal(data[-3]['precipitation']) + 1)
            dump(candidate / 'export.json', data)
        elif scenario == 'wrong_breakdown':
            g = read(candidate / 'groups.csv')
            g[1]['total'] = str(Decimal(g[1]['total']) + 1)
            g[2]['total'] = str(Decimal(g[2]['total']) - 1)
            csvout(candidate / 'groups.csv', g)
        elif scenario == 'false_claim':
            p = candidate / 'report.md'
            p.write_text(p.read_text().replace('Days: 1461', 'Days: 1460'))
        elif scenario == 'draft_metadata':
            p = candidate / 'delivery.json'
            data = json.loads(p.read_text())
            data['review']['status'] = 'draft'
            dump(p, data)
        elif scenario == 'unfinished_report':
            p = candidate / 'report.md'
            p.write_text(p.read_text() + 'TODO\n')
        elif scenario == 'missing_report':
            (candidate / 'report.md').unlink()
        elif scenario == 'self_reapproved_source':
            # Compare the intentionally self-approved candidate against the separate lab pin.
            altered = [dict(r) for r in rows]
            altered[1]['precipitation'] = '9.9'
            altered[2]['precipitation'] = '1.8'
            csvout(candidate / 'source.csv', altered)
            candidate_pin = make_contract(candidate)
            generate(candidate, candidate / 'source.csv', altered)
            direct = invoke('check', candidate / 'contract.json', '--contract-sha256', candidate_pin, '--json').returncode
            assert direct == 0, direct
        row = invoke('compare', approved / 'source.csv', candidate / 'export.json', '--key', 'date', *[item for name in ['precipitation', 'temp_max', 'temp_min', 'wind'] for item in ('--numeric', name)], '--json')
        resultdir = out / (scenario + '-evidence')
        s = subprocess.run([sys.executable, str(R / 'verify_delivery.py'), '--approved', str(approved), '--candidate', str(candidate), '--pin', pin, '--output', str(resultdir)], capture_output=True, text=True)
        result = {'scenario': scenario, 'expected_exit': expected, 'gate_exit': s.returncode, 'row_compare_exit': row.returncode, 'self_pin_exit': direct, 'gate_status': status(resultdir / 'result.json')}
        results.append(result)
        print(result, flush=True)
        if s.returncode != expected or result['gate_status'] != {0: 'PASS', 1: 'FAIL', 2: 'INVALID'}[expected]:
            raise AssertionError((scenario, expected, s.returncode, s.stderr, (resultdir / 'result.json').read_text()[:1500]))
    valid = out / 'valid'
    receipt = out / 'valid-evidence' / 'receipt.json'
    with tempfile.TemporaryDirectory() as t:
        # Reconstruct the exact staging files, then change only the delivered bytes.
        stage = Path(t)
        for n in ('source.csv', 'claims.json', 'contract.json'):
            shutil.copyfile(approved / n, stage / n)
        for n in ('export.json', 'groups.csv', 'report.md', 'delivery.json'):
            shutil.copyfile(valid / n, stage / n)
        before = invoke('replay', stage / 'contract.json', receipt, '--contract-sha256', pin, '--json').returncode
        p = stage / 'export.json'
        p.write_text(p.read_text() + '\n')
        after = invoke('replay', stage / 'contract.json', receipt, '--contract-sha256', pin, '--json').returncode
        assert (before, after) == (0, 2), (before, after)
    report = {'version': invoke('--version').stdout.strip(), 'dataset_rows': len(rows), 'source_sha256': sha(approved / 'source.csv'), 'independent_lab_pin': pin, 'cases': results, 'after_delivery_byte_change_replay_exit': after, 'unchanged_replay_exit': before, 'gate_correct': sum((x['expected_exit'] == x['gate_exit'] for x in results)), 'row_only_correct': sum(((x['expected_exit'] == 0) == (x['row_compare_exit'] == 0) for x in results)), 'scope': 'Public historical dataset, deliberate synthetic candidate mistakes, independent lab pin, not human approval or native client certification.'}
    dump(out / 'results.json', report)
    print(report, flush=True)
if __name__ == '__main__':
    run(Path(sys.argv[1]).resolve())
