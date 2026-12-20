"""Step 4: deterministic HTTP Range checks, no credentials or internet."""
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from reader_comix.cloud.drive import DriveEntry, DriveError
from reader_comix.cloud.ranges import (
    GoogleDriveRangeSource, RangeReader, RangeError, BLOCK_SIZE, MEMORY_LIMIT)
from reader_comix.cloud.remote import (
    REMOTE_EXTENSIONS, prepare_remote_document, remote_identity, write_remote_identity)
from reader_comix.formats.comic import ComicArchive


class FakeResponse(dict):
    def __init__(self, status, **headers):
        super().__init__(headers)
        self.status = status


class FakeHttp:
    def __init__(self, data):
        self.data = data
        self.calls = []
        self.force_status = None
        self.corrupt_range = False
        self.fail_connection = False

    def request(self, uri, method, headers):
        self.calls.append((uri, method, dict(headers)))
        if self.fail_connection:
            raise OSError('Internet desconectada')
        header = headers.get('Range', '')
        import re
        found = re.fullmatch(r'bytes=(\d+)-(\d+)', header)
        if not found:
            raise AssertionError('Range ausente')
        start, end = map(int, found.groups())
        content = self.data[start:end + 1]
        status = self.force_status or 206
        rng = f'bytes {start}-{end}/{len(self.data)}'
        if self.corrupt_range:
            rng = f'bytes 0-{end}/{len(self.data)}'
        return FakeResponse(status, **{'content-range': rng}), content


class FakeGetMedia:
    def __init__(self, http):
        self.http = http
        self.uri = 'https://www.googleapis.com/drive/v3/files/abcdefG123?alt=media'


class FakeExecute:
    def __init__(self, response):
        self.response = response
    def execute(self):
        return self.response


class FakeFiles:
    def __init__(self, http, name, extension):
        self.http = http
        self.name = name
        self.extension = extension
        self.changed = False
        self.calls = []
    def get_media(self, **kwargs):
        self.calls.append(('get_media', kwargs))
        return FakeGetMedia(self.http)
    def get(self, **kwargs):
        self.calls.append(('get', kwargs))
        return FakeExecute({
            'id':'abcdefG123', 'name':self.name,
            'mimeType':'application/pdf' if self.extension == '.pdf' else 'application/zip',
            'size':str(len(self.http.data)),
            'modifiedTime':'v2' if self.changed else 'v1', 'trashed':False})


class FakeService:
    def __init__(self, data, name, extension):
        self.http = FakeHttp(data)
        self.api = FakeFiles(self.http, name, extension)
    def files(self): return self.api


class RemoteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.data = bytes(i % 251 for i in range(1331))
        self.service = FakeService(self.data, 'Volume.pdf', '.pdf')
        self.item = DriveEntry('abcdefG123', 'Volume.pdf','application/pdf','v1',len(self.data))

    def test_exact_partial_response_and_authorized_transport(self):
        remote = GoogleDriveRangeSource(self.service, self.item.id, len(self.data))
        self.assertEqual(remote(200,255),self.data[200:256])
        uri, method, headers = self.service.http.calls[-1]
        self.assertIn('alt=media',uri)
        self.assertEqual(method,'GET')
        self.assertEqual(headers['Range'],'bytes=200-255')
        self.assertEqual(headers['Accept-Encoding'],'identity')
        self.assertFalse(any(op == 'download' for op, _ in self.service.api.calls))

    def test_range_200_or_invalid_content_range_is_rejected(self):
        backend = GoogleDriveRangeSource(self.service, self.item.id, len(self.data))
        self.service.http.force_status = 200
        with self.assertRaisesRegex(RangeError,'206'):
            backend(0,100)
        self.service.http.force_status = None
        self.service.http.corrupt_range = True
        with self.assertRaisesRegex(RangeError,'intervalo'):
            backend(100,200)

    def test_network_error_is_actionable(self):
        self.service.http.fail_connection = True
        with self.assertRaisesRegex(RangeError,'conexão'):
            GoogleDriveRangeSource(self.service,self.item.id,len(self.data))(0,1)

    def test_seek_read_eof_and_random_blocks(self):
        reader=RangeReader(len(self.data),lambda a,b:self.data[a:b+1],block_size=128,memory_limit=384)
        self.assertEqual(reader.read(9),self.data[:9])
        self.assertEqual(reader.seek(12),12)
        self.assertEqual(reader.read(123),self.data[12:135])
        reader.seek(-50,io.SEEK_END)
        self.assertEqual(reader.read(),self.data[-50:])
        self.assertEqual(reader.read(99),b'')
        self.assertEqual(reader.seek(3000),3000)
        self.assertEqual(reader.read(1),b'')
        with self.assertRaises(ValueError):reader.seek(-1)
        reader.close()
        with self.assertRaises(ValueError):reader.read(2)

    def test_small_lru_eviction_and_no_disk_bytes(self):
        calls=[]
        def fetch(a,b):
            calls.append(a)
            return self.data[a:b+1]
        reader=RangeReader(len(self.data),fetch,block_size=128,memory_limit=256)
        reader.read(1)
        reader.seek(500)
        reader.read(1)
        reader.seek(900)
        reader.read(1)
        self.assertLessEqual(reader.stats.resident_bytes,256)
        reader.seek(0)
        reader.read(2)
        self.assertEqual(calls.count(0),2)
        self.assertEqual(list(self.root.iterdir()),[])
        self.assertEqual(reader.stats.requests,4)
        reader.close()

    def test_incomplete_range_is_not_cached(self):
        attempts=[]
        def fetch(a,b):
            attempts.append(a)
            return b'x' * (b-a)  # one byte missing
        reader=RangeReader(1000,fetch,block_size=128,memory_limit=256)
        with self.assertRaisesRegex(RangeError,'incompleto'):
            reader.read(4)
        with self.assertRaisesRegex(RangeError,'incompleto'):
            reader.read(4)
        self.assertEqual(attempts,[0,0])
        self.assertEqual(reader.stats.requests,0)

    def test_reader_rejects_bad_sizes_and_out_of_range(self):
        for size in (0,-1,2**31+1):
            with self.subTest(size=size),self.assertRaises(RangeError):
                RangeReader(size,lambda a,b:b'')
        with self.assertRaises(RangeError):
            GoogleDriveRangeSource(self.service,self.item.id,1331)(-1,7)
        with self.assertRaises(ValueError):
            RangeReader(123,lambda a,b:b'',block_size=256,memory_limit=128)

    def test_real_cbz_reading_uses_only_zip_ranges(self):
        archive_bytes=io.BytesIO()
        # Stored entries make transfer sizes predictable; pages larger than LRU.
        with zipfile.ZipFile(archive_bytes,'w',zipfile.ZIP_STORED) as archive:
            archive.writestr('Volume/001.png',b'\x89PNG\r\n\x1a\n'+b'A'*500000)
            archive.writestr('Volume/002.jpg',b'\xff\xd8'+b'B'*500000)
        data=archive_bytes.getvalue()
        requests=[]
        def fetch(a,b):
            requests.append((a,b))
            return data[a:b+1]
        stream=RangeReader(len(data),fetch,block_size=65536,memory_limit=4*65536)
        comic=ComicArchive(stream)
        self.assertEqual(len(comic.pages),2)
        # ZIP index is at EOF, first page should not require full second page.
        self.assertEqual(comic.read_page_bytes(0)[:8],b'\x89PNG\r\n\x1a\n')
        self.assertTrue(0 < stream.stats.transferred < len(data))
        self.assertEqual(comic.read_page_bytes(1)[:2],b'\xff\xd8')
        self.assertEqual(stream.stats.requests,len(requests))
        self.assertLessEqual(stream.stats.resident_bytes,4*65536)
        comic.close();stream.close()

    def test_stable_marker_is_not_complete_cache_and_contains_no_token(self):
        marker=write_remote_identity(self.root,self.item)
        self.assertEqual(marker,remote_identity(self.root,self.item))
        self.assertTrue(marker.is_file())
        data=json.loads(marker.read_text('utf-8'))
        self.assertEqual(data['id'],self.item.id)
        self.assertLess(marker.stat().st_size,1024)
        self.assertNotIn('token',marker.read_text('utf-8'))
        renamed=DriveEntry(self.item.id,'Outro Nome.pdf',self.item.mime_type,'v2',len(self.data))
        self.assertEqual(write_remote_identity(self.root,renamed),marker)
        self.assertEqual(len(list(self.root.rglob('*.pdf'))),0)
        self.assertEqual(len(list(self.root.rglob('*.cbz'))),0)

    def test_remote_metadata_preflight_and_change_detection(self):
        descriptor=prepare_remote_document(self.service,self.item,self.root)
        self.assertEqual(descriptor.marker,remote_identity(self.root,self.item))
        self.assertEqual(descriptor.item.size,len(self.data))
        self.assertEqual(descriptor.item.id,'abcdefG123')
        self.service.api.changed=True
        with self.assertRaisesRegex(DriveError,'mudou'):
            prepare_remote_document(self.service,self.item,self.root)

    def test_remote_unsupported_types_fail_closed(self):
        for extension in ('.epub','.cbr','.rar','.exe'):
            item=DriveEntry(self.item.id,'Livro'+extension,'application/octet-stream','v1',len(self.data))
            with self.subTest(extension=extension),self.assertRaises(DriveError):
                prepare_remote_document(self.service,item,self.root)
        bad=DriveEntry('../unsafe','Livro.pdf','application/pdf','v1',len(self.data))
        with self.assertRaises(DriveError):remote_identity(self.root,bad)

    def test_step4_is_opt_in_and_retains_offline_fallback(self):
        root=Path(__file__).resolve().parents[1]
        ui=(root/'reader_comix/ui/drive_dialog.py').read_text('utf-8')
        app=(root/'reader_comix/legacy_app.py').read_text('utf-8')
        self.assertIn('Ler na nuvem',ui)
        self.assertIn('Baixar para leitura offline',ui)
        self.assertIn("self._run('download',",ui)
        self.assertIn("self._run('remote',",ui)
        self.assertIn('active_remote.open_book()',app)
        self.assertIn('self.open_book(str(dialog.file_to_open)',app)
        self.assertNotIn('from .cloud.remote_books import',app)


if __name__ == '__main__':unittest.main()
