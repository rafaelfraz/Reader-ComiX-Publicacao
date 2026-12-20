"""Compare two Reader.ComiX revisions on the same machine. Requires psutil."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from zipfile import ZipFile
import psutil

HERE = Path(__file__).resolve().parent
EXCLUDED = {'.git', '.venv', 'venv', '__pycache__', 'target', 'build', 'dist',
            'release', 'benchmarks', '.pytest_cache'}


def source_size(root):
    files = [p for p in root.rglob('*') if p.is_file() and not p.is_symlink()
             and not EXCLUDED.intersection(p.relative_to(root).parts)
             and p.relative_to(root).parts[0] not in {'tests', 'samples'} 
             and p.suffix in {'.py', '.rs', '.c', '.h'}]
    return {'bytes': sum(p.stat().st_size for p in files),
            'lines': sum(len(p.read_text('utf-8').splitlines()) for p in files),
            'files': len(files)}


def artifact_size(path):
    if path is None:
        return None
    path = Path(path)
    if not path.exists():
        raise ValueError(f'Artifact not found: {path}')
    if path.is_dir():
        files = [p for p in path.rglob('*') if p.is_file() and not p.is_symlink()]
        return {'kind': 'directory', 'bytes': sum(p.stat().st_size for p in files),
                'files': len(files)}
    result = {'kind': path.suffix.lower(), 'bytes': path.stat().st_size}
    if path.suffix.lower() == '.zip':
        with ZipFile(path) as z:
            entries = [x for x in z.infolist() if not x.is_dir()]
            result.update(uncompressed_bytes=sum(x.file_size for x in entries), files=len(entries))
            groups = {}
            for e in entries:
                group = '/'.join(e.filename.split('/')[:2])
                groups[group] = groups.get(group, 0) + e.compress_size
            result['largest_groups_compressed'] = sorted(groups.items(), key=lambda x: -x[1])[:15]
    return result


def run_command(argv, cwd, timeout, sample_interval, env):
    start = time.perf_counter()
    peak_rss = 0
    cpu_seen = {}
    samples = 0
    timed_out = False
    # Disk files prevent pipe deadlocks and avoid including runner buffers in child RSS.
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                stdout=out, stderr=err)
        root = psutil.Process(proc.pid)
        while True:
            try:
                procs = [root, *root.children(recursive=True)]
            except psutil.Error:
                procs = [root]
            rss = 0
            for p in procs:
                try:
                    key = (p.pid, p.create_time())
                    rss += p.memory_info().rss
                    cpu = p.cpu_times()
                    cpu_seen[key] = max(cpu_seen.get(key, 0), cpu.user + cpu.system)
                except psutil.Error:
                    pass
            peak_rss = max(peak_rss, rss)
            samples += 1
            if proc.poll() is not None:
                break
            if time.perf_counter() - start > timeout:
                timed_out = True
                for p in reversed(procs):
                    try:
                        p.kill()
                    except psutil.Error:
                        pass
                proc.wait()
                psutil.wait_procs(procs, timeout=2)
                break
            time.sleep(sample_interval)
        elapsed = time.perf_counter() - start
        def read_tail(f):
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 12000))
            return f.read().decode('utf-8', errors='replace')
        stdout, stderr = read_tail(out), read_tail(err)
    metrics = {}
    for line in stdout.splitlines():
        if line.startswith('BENCH_METRICS '):
            data = json.loads(line.removeprefix('BENCH_METRICS '))
            for k, v in data.items():
                if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0:
                    metrics[k] = v
    return {'elapsed_s': elapsed, 'peak_tree_rss_bytes_sampled': peak_rss,
            'tree_cpu_s_sampled_lower_bound': sum(cpu_seen.values()),
            'samples': samples, 'returncode': proc.returncode,
            'timed_out': timed_out, 'stdout_tail': stdout, 'stderr_tail': stderr,
            'metrics': metrics}


def stats(runs):
    good = [r for r in runs if r['returncode'] == 0 and not r['timed_out']]
    values = {}
    if len(good) != len(runs) or not good:
        return values
    keys = ['elapsed_s', 'peak_tree_rss_bytes_sampled', 'tree_cpu_s_sampled_lower_bound']
    for k in keys:
        seq = sorted(r[k] for r in good)
        values[k] = {'median': statistics.median(seq), 'p95': seq[math.ceil(.95*len(seq))-1],
                     'min': seq[0], 'max': seq[-1]}
    metric_keys = set.intersection(*(set(r['metrics']) for r in good))
    for k in sorted(metric_keys):
        seq = sorted(r['metrics'][k] for r in good)
        values[k] = {'median': statistics.median(seq), 'p95': seq[math.ceil(.95*len(seq))-1],
                     'min': seq[0], 'max': seq[-1]}
    return values


def environment():
    return {'system': platform.platform(), 'machine': platform.machine(),
            'processor': platform.processor(), 'logical_cores': psutil.cpu_count(),
            'physical_cores': psutil.cpu_count(logical=False), 'ram_bytes': psutil.virtual_memory().total,
            'affinity': getattr(psutil.Process(), 'cpu_affinity', lambda: None)(),
            'runner_python': sys.version, 'psutil': psutil.__version__}


def git_ref(root):
    try:
        return subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'],
                                       stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def ratio(a, b):
    return 'n/d' if a == 0 else f'{(b-a)/a*100:+.1f}%'


def markdown(report):
    b, c = report['versions']['baseline'], report['versions']['candidate']
    out = ['# Reader ComiX — benchmark A/B', '', f"Baseline: {b['ref'] or b['root']}",
           f"Candidate: {c['ref'] or c['root']}", '',
           f"Environment: {report['environment']['system']}; {report['environment']['logical_cores']} logical cores; "
           f"{report['environment']['ram_bytes']/2**30:.1f} GiB RAM.", '',
           f"Repeats: {report['repeats']}. Negative delta means lower, not necessarily better.", '',
           '| Scope | Metric | Baseline | Candidate | Delta |', '|---|---|---:|---:|---:|']
    def row(scope, metric, a, v):
        out.append(f'| {scope} | {metric} | {a:,.3f} | {v:,.3f} | {ratio(a,v)} |')
    for k in b['source']:
        row('Source', k, b['source'][k], c['source'][k])
    if b['artifact'] and c['artifact']:
        if b['artifact']['kind'] != c['artifact']['kind']:
            out.append('| Artifact | different kinds; incomparable | — | — | — |')
        else:
            for k in ['bytes', 'files', 'uncompressed_bytes']:
                if k in b['artifact'] and k in c['artifact']:
                    row('Artifact', k, b['artifact'][k], c['artifact'][k])
    else:
        out.append('| Artifact | not measured (both paths required) | — | — | — |')
    for name, pair in report['scenarios'].items():
        aa, cc = pair['baseline']['stats'], pair['candidate']['stats']
        if not aa or not cc or pair['baseline']['warmup_failed'] or pair['candidate']['warmup_failed']:
            out.append(f'| {name} | FAILED / not comparable | — | — | — |')
            continue
        for k in sorted(aa.keys() & cc.keys()):
            row(name, k+' median', aa[k]['median'], cc[k]['median'])
            row(name, k+' p95', aa[k]['p95'], cc[k]['p95'])
    out += ['', '**Limitations:** RAM is the sum of sampled tree RSS (shared pages may count twice); CPU is a lower bound '
            'from observed process samples. Short-lived subprocesses and transient peaks can be missed. '
            'Process elapsed time includes startup and shutdown. p95 with small samples is descriptive, not a statistical guarantee.',
            '', 'The report does not certify target hardware or automatically approve a change. Inspect test output (including skips), '
            'feature parity, distribution contents and scenario-specific targets before approving.', '']
    return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for n in ['baseline', 'candidate']:
        ap.add_argument('--'+n, required=True, type=Path)
        ap.add_argument('--'+n+'-python', default=sys.executable)
        ap.add_argument('--'+n+'-artifact', type=Path)
    ap.add_argument('--config', type=Path, default=HERE/'scenarios.json')
    ap.add_argument('--fixture', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--repeats', type=int, default=7)
    ap.add_argument('--warmups', type=int, default=1)
    ap.add_argument('--sample-ms', type=float, default=20)
    args = ap.parse_args()
    if args.repeats < 1 or args.warmups < 0 or args.sample_ms <= 0:
        ap.error('Invalid repeats, warmups or sampling interval')
    config = json.loads(args.config.read_text('utf-8'))
    fixture = args.fixture.resolve(strict=True)
    with fixture.open('rb') as stream:
        fixture_hash = hashlib.file_digest(stream, 'sha256').hexdigest()
    report = {'environment': environment(), 'fixture_sha256': fixture_hash, 'repeats': args.repeats, 'warmups': args.warmups,
              'sample_ms': args.sample_ms, 'fixture': str(fixture), 'versions': {}, 'scenarios': {}}
    versions = ['baseline', 'candidate']
    for v in versions:
        root = getattr(args, v).resolve(strict=True)
        python = os.path.abspath(getattr(args, v+'_python'))
        report['versions'][v] = {'root': str(root), 'ref': git_ref(root), 'python': python,
                                 'source': source_size(root),
                                 'artifact': artifact_size(getattr(args, v+'_artifact'))}
    for scenario in config['scenarios']:
        name = scenario['name']
        if name in report['scenarios']:
            ap.error(f'Duplicate scenario: {name}')
        pair = {v: {'runs': [], 'warmup_failed': False} for v in versions}
        report['scenarios'][name] = pair
        warmups = args.warmups if scenario.get('repeat', True) else 0
        repeats = args.repeats if scenario.get('repeat', True) else 1
        for step in range(warmups + repeats):
            order = versions if step % 2 == 0 else versions[::-1]
            for v in order:
                meta = report['versions'][v]
                with tempfile.TemporaryDirectory(prefix='comix-bench-') as td:
                    isolated = Path(td)
                    env = dict(os.environ, QT_QPA_PLATFORM=scenario.get('qt_platform', 'offscreen'),
                               LOCALAPPDATA=str(isolated/'local'), APPDATA=str(isolated/'roaming'),
                               HOME=str(isolated), USERPROFILE=str(isolated),
                               XDG_CONFIG_HOME=str(isolated/'config'), XDG_DATA_HOME=str(isolated/'data'),
                               PYTHONHASHSEED='0', PYTHONDONTWRITEBYTECODE='1')
                    mapping = dict(python=meta['python'], root=meta['root'], fixture=str(fixture),
                                   harness=str(HERE), temp=td)
                    argv = [part.format_map(mapping) for part in scenario['command']]
                    result = run_command(argv, meta['root'], scenario.get('timeout_s', 120),
                                         args.sample_ms/1000, env)
                if step < warmups:
                    pair[v]['warmup_failed'] |= result['returncode'] != 0 or result['timed_out']
                else:
                    pair[v]['runs'].append(result)
        for v in versions:
            pair[v]['stats'] = stats(pair[v]['runs'])
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out/'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf-8')
    (args.out/'comparison.md').write_text(markdown(report), 'utf-8')
    print(args.out/'comparison.md')
    return int(any(not p[v]['stats'] or p[v]['warmup_failed']
                   for p in report['scenarios'].values() for v in versions))


if __name__ == '__main__':
    raise SystemExit(main())
