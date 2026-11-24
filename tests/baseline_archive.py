"""Historical test-only snapshots copied byte for byte from validated releases.

The earlier releases embedded >70MB of ZIPs in every distribution. This
compact collection stores only the original bytes required by historical
assertions and can return minimal stage ZIP views to unchanged tests.
The full previous release remains in separate user-delivered ZIP archives.
"""
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO

CURRENT=Path(__file__).resolve().parents[1]/'BASELINE_TESTES_LEGADOS.zip'


def prior_archive(stage):
    if stage not in ('4','5B'):
        raise ValueError('Only historical stages 4 and 5B are used in this compact test bundle.')
    with ZipFile(CURRENT) as stored:
        if stage=='4':
            label='Reader_ComiX_Release2_Etapa4/reader_comix/legacy_app.py'
            data=stored.read('stage4/reader_comix/legacy_app.py')
        else:
            label='Reader_ComiX_Release2_Etapa5B/reader_comix/formats/pdf.py'
            data=stored.read('stage5B/reader_comix/formats/pdf.py')
    memory=BytesIO()
    with ZipFile(memory,'w') as archive:
        archive.writestr(label,data)
    return memory.getvalue()


def baseline(relative):
    with ZipFile(CURRENT) as stored:
        return stored.read(relative)
