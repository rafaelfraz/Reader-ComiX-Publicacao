"""Independent PDF-004 benchmark: fresh subprocesses per open, same synthetic fixture."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import math
import os
import platform
from pathlib import Path
import resource
import statistics
import subprocess
import sys
import tempfile
import time


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fixture(path):
    import pymupdf
    from PIL import Image, ImageDraw
    img = Image.new('RGB', (235, 170), (248, 243, 230))
    draw = ImageDraw.Draw(img)
    draw.rectangle((20, 15, 210, 150), outline=(30, 70, 130), width=5)
    draw.ellipse((60, 40, 175, 130), fill=(164, 90, 45))
    out = io.BytesIO()
    img.save(out, format='PNG')
    doc = pymupdf.open()
    records = {}
    for n in range(100):
        page = doc.new_page(width=595, height=842)
        if n % 20 == 19:
            records[n] = {'version': 1, 'words': [
                {'text': 'OCR', 'bbox': [50, 60, 30, 13], 'line': [1, 1, 1]},
                {'text': f'page-{n}', 'bbox': [85, 60, 50, 13], 'line': [1, 1, 1]},
            ]}
            continue
        if n % 20 == 18:
            continue
        page.insert_text((55, 42), f'Chapter number {n+1:03d}', fontsize=16)
        for line in range(12):
            page.insert_text((55, 78+line*18),
                f'{line+1:02d}. A technical book describes data structures, indexes, and reliable storage.',
                fontsize=11)
        if n % 10 == 0:
            page.insert_image(pymupdf.Rect(60, 330, 295, 500), stream=out.getvalue())
        if n % 10 == 1:
            for x in [65, 160, 255]:
                page.draw_line((x, 330), (x, 410), color=(0,0,0))
            for y in [330, 370, 410]:
                page.draw_line((65, y), (255, y), color=(0,0,0))
            for x, y, text in [(80,350,'Label A'),(175,350,'Value A'),(80,390,'Label B'),(175,390,'Value B')]:
                page.insert_text((x,y),text,fontsize=10)
        if n % 20 == 17:
            page.set_rotation(90)
        if n % 20 == 16:
            for j in range(6):
                page.draw_circle((95+j*70,360+j%2*50),25,color=(.2,.2,.6),fill=(.5,.6,.7))
    doc.save(str(path), no_new_id=True, deflate=True)
    doc.close()
    path.with_suffix('.ocr.json').write_text(json.dumps(records, sort_keys=True))


def canonical(obj):
    if isinstance(obj, dict):
        return ['dict', [[str(k), canonical(v)] for k,v in sorted(obj.items())]]
    if isinstance(obj, (list, tuple, range)):
        return [type(obj).__name__, [canonical(v) for v in obj]]
    if isinstance(obj, set):
        return ['set', sorted(obj)]
    if isinstance(obj, bytes):
        return ['bytes', digest(obj), len(obj)]
    return obj


def hash_obj(obj):
    return digest(json.dumps(canonical(obj), ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode())


def probe(path):
    import pymupdf
    import PySide6
    from PySide6.QtWidgets import QApplication
    from reader_comix.formats.pdf import PdfReflowBook
    app = QApplication([])
    ocr_records = {int(k):v for k,v in json.loads(path.with_suffix('.ocr.json').read_text()).items()}
    progress = []
    start_cpu = time.process_time()
    start = time.perf_counter()
    book = PdfReflowBook(path, progress=lambda n,c:progress.append((n,c)), ocr_records=ocr_records)
    elapsed = time.perf_counter() - start
    cpu = time.process_time() - start_cpu
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    try:
        attrs = ['chapters','offsets','total','pages','by_href','source_count','scanned_pages','ocr_reflow_pages',
                 'mixed_pages','visual_fallback_pages','table_pages','vector_fallback_pages']
        values = {a:getattr(book,a) for a in attrs}
        values.update(warnings=book.package.warnings, images=book.package.images, progress=progress)
        hashes = {k:hash_obj(v) for k,v in values.items()}
        counts = {k:len(getattr(book,k)) for k in attrs if k.endswith('_pages')}
        counts.update(pages=book.total, images=len(book.package.images), chapters=len(book.chapters),
                      source_chars=sum(len(ch['source_chars']) for ch in book.chapters))
        assert len(progress) == 100 and book.source_count == 100
        assert counts['ocr_reflow_pages'] == 5 and counts['scanned_pages'] >= 5 and counts['images'] >= 10
        summary = {'open_s': elapsed, 'cpu_s': cpu, 'peak_rss_bytes':rss,'hashes': hashes,'counts':counts,
                   'pymupdf':pymupdf.__version__,'pyside6':PySide6.__version__}
        print('PDF004_METRICS '+json.dumps(summary))
    finally:
        book.close()


def run(root, path, profile, qt):
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen', LOCALAPPDATA=str(profile),
               XDG_CACHE_HOME=str(profile/'xdg-cache'), XDG_DATA_HOME=str(profile/'xdg-data'),
               PYTHONPATH=os.pathsep.join([qt,str(root)]))
    start = time.perf_counter()
    res = subprocess.run([sys.executable,str(Path(__file__).resolve()),'--child',str(path)],
                         env=env,cwd=root,capture_output=True,text=True,timeout=120)
    if res.returncode:
        raise RuntimeError(res.stderr[-5000:]+'\n'+res.stdout[-5000:])
    result = json.loads(next(line.removeprefix('PDF004_METRICS ') for line in res.stdout.splitlines()
                             if line.startswith('PDF004_METRICS ')))
    result['subprocess_s'] = time.perf_counter()-start
    result['profile_bytes'] = sum(p.stat().st_size for p in profile.rglob('*') if p.is_file())
    return result


def stats(runs):
    keys = ['open_s','cpu_s','peak_rss_bytes','subprocess_s','profile_bytes']
    return {key:{'median':statistics.median(v:=sorted(r[key] for r in runs)),
                 'p95':v[math.ceil(.95*len(v))-1], 'min':v[0],'max':v[-1]}
            for key in keys}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--baseline', type=Path)
    p.add_argument('--candidate', type=Path)
    p.add_argument('--out', type=Path, default=Path(__file__).parent/'results'/'PDF-004')
    p.add_argument('--repeat',type=int,default=7)
    p.add_argument('--qt',default='/tmp/pdf004-qt')
    p.add_argument('--child',type=Path)
    args = p.parse_args()
    if args.child:
        probe(args.child)
        return
    out = args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    path = out/'fixture-100.pdf'
    if not path.exists():
        fixture(path)
    baseline_path = out/'baseline.json'
    if args.baseline:
        root = args.baseline.resolve()
        runs = []
        with tempfile.TemporaryDirectory(prefix='pdf004-baseline-') as tmp:
            for i in range(args.repeat):
                row = run(root,path,Path(tmp)/str(i),args.qt)
                runs.append(row)
                print(f'baseline {i+1}/{args.repeat}: {row["open_s"]:.3f} s',flush=True)
        report = {'fixture_sha256': digest(path.read_bytes()),'ocr_sha256':digest(path.with_suffix('.ocr.json').read_bytes()),
                  'environment': {'platform':platform.platform(),'python':sys.version,'cpu_count':os.cpu_count(),
                                  'qt_platform':'offscreen','note':'Linux; not target Windows/i3.'},
                  'baseline':{'root':str(root),'source_sha256':digest((root/'reader_comix/formats/pdf.py').read_bytes()),
                              'runs':runs,'stats':stats(runs)}}
        baseline_path.write_text(json.dumps(report,indent=2))
    if args.candidate:
        report = json.loads(baseline_path.read_text())
        root = args.candidate.resolve()
        cold,warm,paired_baseline=[],[],[]
        baseline_root=Path(report['baseline']['root'])
        with tempfile.TemporaryDirectory(prefix='pdf004-candidate-') as tmp:
            for i in range(args.repeat):
                profile=Path(tmp)/str(i)
                if i % 2 == 0:
                    b=run(baseline_root,path,Path(tmp)/('baseline-'+str(i)),args.qt)
                c=run(root,path,profile,args.qt)
                w=run(root,path,profile,args.qt)
                if i % 2:
                    b=run(baseline_root,path,Path(tmp)/('baseline-'+str(i)),args.qt)
                paired_baseline.append(b)
                cold.append(c); warm.append(w)
                print(f'pair {i+1}/{args.repeat}: baseline {b["open_s"]:.3f} s; candidate cold {c["open_s"]:.3f} s; warm {w["open_s"]:.3f} s',flush=True)
        reference=report['baseline']['runs'][0]['hashes']
        diffs={key:sum(r['hashes'][key]!=value for r in report['baseline']['runs']+paired_baseline+cold+warm)
               for key,value in reference.items()}
        report['paired_baseline']={'runs':paired_baseline,'stats':stats(paired_baseline)}
        report['candidate']={'root':str(root),'source_sha256':digest((root/'reader_comix/formats/pdf.py').read_bytes()),
                             'cache_source_sha256':digest((root/'reader_comix/reading/pdf_structure_cache.py').read_bytes()),
                             'cold':{'runs':cold,'stats':stats(cold)},'warm':{'runs':warm,'stats':stats(warm)}}
        report['parity_differences']=diffs
        (out/'report.json').write_text(json.dumps(report,indent=2))
        b=report['paired_baseline']['stats']; c=stats(cold); w=stats(warm)
        lines=['# PDF-004 — benchmark independente','','Fixture PDF sintético de 100 páginas, com texto, rotação, imagens, tabela, páginas vazias e OCR.','Linux offscreen; não equivale à validação Windows ou i3-9100. Baseline PDF-003 reconstruída a partir de 8baf3d4 e descrição (não o candidato original).','Cada abertura executada em novo subprocesso. Cache de disco de aplicação frio no primeiro acesso; o segundo reutiliza apenas o perfil. O cache do SO não é limpo.','Baseline registrada previamente em baseline.json, depois repetida junto ao candidato em ordem alternada A/B e B/A. A tabela usa a baseline pareada.','| Métrica | Baseline | Cold | Warm | Δ cold | Δ warm |','|---|---:|---:|---:|---:|---:|']
        for key in b:
            for quantile in ['median','p95']:
                a,j,k=[v[key][quantile] for v in (b,c,w)]
                scale=2**20 if key.endswith('_bytes') else 1
                unit=' MiB' if scale>1 else ' s'
                pct=lambda x: f'{(x-a)/a*100:+.1f}%' if a else 'n/d'
                lines.append(f'| {key} ({quantile}) | {a/scale:.3f}{unit} | {j/scale:.3f}{unit} | {k/scale:.3f}{unit} | {pct(j)} | {pct(k)} |')
        lines.extend(['','Paridade exata (hash por campo, tipo de coleção e valores; bytes das imagens): '+('PASS' if not any(diffs.values()) else 'FAIL'),'',str(diffs),'',f'Manifesto da fixture: SHA-256 {report["fixture_sha256"]}.',f'Cache: SHA-256 {report["candidate"]["cache_source_sha256"]}.','Dados brutos e configuração: report.json.'])
        (out/'comparison.md').write_text('\n'.join(lines)+'\n')
        if any(diffs.values()):
            raise SystemExit(2)


if __name__=='__main__':
    main()
