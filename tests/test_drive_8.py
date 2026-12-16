"""Stage 8 Drive checks: fake cloud service, no user account or network required."""
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from reader_comix.cloud.drive import (DriveBrowser, DriveEntry, DriveError,
    FOLDER_MIME, cached_documents, cache_location, cache_metadata_path, clean_label,
    is_cached, parse_entry, safe_drive_id, MAX_FILE_BYTES)


class FakeCall:
    def __init__(self, result): self.result = result
    def execute(self): return self.result


class FakeFiles:
    def __init__(self):
        self.params = []
        self.rows = [{'id': 'abcD1234', 'name': 'Edição.pdf', 'mimeType': 'application/pdf',
                     'size': '4', 'modifiedTime': '2026-11-19T00:00:00Z'},
                     {'id': 'dir12345', 'name': 'Mangás', 'mimeType': FOLDER_MIME},
                     {'id': 'zip12345', 'name': 'Volumes.zip', 'mimeType': 'application/zip'},
                     {'id': 'doc12345', 'name': 'Word', 'mimeType': 'application/vnd.google-apps.document'},
                     {'id': 'jpg12345', 'name': 'Ilustração.jpg', 'mimeType': 'image/jpeg'}]
    def list(self, **params):
        self.params.append(params)
        return FakeCall({'files': self.rows, 'nextPageToken': 'page2'})
    def get_media(self, fileId):
        self.params.append({'media_id': fileId})
        return object()


class FakeService:
    def __init__(self): self._files = FakeFiles()
    def files(self): return self._files


class FakeDownloader:
    payload = b'%PDF'   # four bytes
    def __init__(self, stream, request, chunksize):
        self.stream = stream
        self.done = False
    def next_chunk(self, num_retries=0):
        if not self.done:
            self.stream.write(self.payload)
            self.done = True
        return types.SimpleNamespace(progress=lambda: 1), True


class DriveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.entry = parse_entry({'id':'abcD1234','name':'Um Livro.pdf',
            'mimeType':'application/pdf', 'modifiedTime':'v1','size':'4'})

    def test_rejects_path_traversal_and_unsupported_formats(self):
        for key in ('../bad','bad/hi','..','a b','a\\b'):
            with self.subTest(key=key), self.assertRaises(DriveError):safe_drive_id(key)
        self.assertEqual(clean_label('..\\docs\\Teste.pdf'), 'Teste.pdf')
        with self.assertRaises(DriveError):cache_location(self.root, DriveEntry('abcD1234','bad.exe','exe'))
        self.assertFalse(DriveEntry('docA1234','Fake.pdf','application/vnd.google-apps.document').supported)

    def test_stable_path_preserves_progress_if_remote_renamed(self):
        second = parse_entry({'id':'abcD1234','name':'Renomeado.pdf',
            'mimeType':'application/pdf','modifiedTime':'v2','size':'4'})
        self.assertEqual(cache_location(self.root, self.entry),cache_location(self.root,second))
        self.assertTrue(cache_location(self.root,self.entry).is_relative_to(self.root))

    def test_pagination_and_readonly_list(self):
        service = FakeService()
        rows, token = DriveBrowser(service).list_folder('root')
        self.assertEqual([r.name for r in rows], ['Edição.pdf','Mangás','Volumes.zip'])
        self.assertEqual(token,'page2')
        params=service.files().params[0]
        self.assertEqual(params['q'],"'root' in parents and trashed = false")
        self.assertEqual(params['pageSize'],100)
        self.assertEqual(params['spaces'],'drive')
        self.assertNotIn('download',str(params))
        rows,_=DriveBrowser(service).list_folder('dir12345',page_token='page2')
        self.assertEqual(service.files().params[1]['pageToken'],'page2')
        with self.assertRaises(DriveError):DriveBrowser(service).list_folder("x' or true")

    def fake_downloader(self):
        fake_http=types.ModuleType('googleapiclient.http')
        fake_http.MediaIoBaseDownload=FakeDownloader
        fake_google=types.ModuleType('googleapiclient')
        return patch.dict(sys.modules, {'googleapiclient':fake_google,'googleapiclient.http':fake_http})

    def test_download_uses_atomic_cache_and_offline_list(self):
        service = FakeService()
        changes=[]
        with self.fake_downloader():
            local=DriveBrowser(service).download(self.entry, self.root, changes.append)
            self.assertEqual(local.read_bytes(),b'%PDF')
            self.assertTrue(is_cached(self.root,self.entry))
            self.assertEqual(changes[-1],100)
            self.assertEqual(cached_documents(self.root),[('Um Livro.pdf',local)])
            self.assertEqual(list(self.root.rglob('*.partial')),[])
            original_calls=len(service.files().params)
            self.assertEqual(DriveBrowser(service).download(self.entry,self.root),local)
            self.assertEqual(len(service.files().params),original_calls) # hits cache

    def test_cache_revalidated_after_remote_update(self):
        service=FakeService()
        with self.fake_downloader():
            path=DriveBrowser(service).download(self.entry,self.root)
            updated=DriveEntry(self.entry.id,self.entry.name,self.entry.mime_type,'v2',4)
            self.assertFalse(is_cached(self.root,updated))
            self.assertEqual(DriveBrowser(service).download(updated,self.root),path)
            self.assertTrue(is_cached(self.root,updated))

    def test_no_partial_files_after_cancel_preserves_existing(self):
        service=FakeService()
        with self.fake_downloader():
            path=DriveBrowser(service).download(self.entry,self.root)
            newer=DriveEntry(self.entry.id,self.entry.name,self.entry.mime_type,'v2',4)
            with self.assertRaisesRegex(DriveError,'cancelado'):
                DriveBrowser(service).download(newer,self.root,cancelled=lambda:True)
            self.assertEqual(path.read_bytes(),b'%PDF')
            self.assertTrue(is_cached(self.root,self.entry))
            self.assertEqual(list(self.root.rglob('*.partial')),[])

    def test_size_limit_and_mismatch(self):
        too_large=DriveEntry(self.entry.id,self.entry.name,self.entry.mime_type,'v1',MAX_FILE_BYTES+1)
        with self.assertRaisesRegex(DriveError,'512 MiB'):
            DriveBrowser(FakeService()).download(too_large,self.root)
        wrong=DriveEntry(self.entry.id,self.entry.name,self.entry.mime_type,'v1',100)
        with self.fake_downloader(),self.assertRaisesRegex(DriveError,'incompleto'):
            DriveBrowser(FakeService()).download(wrong,self.root)
        self.assertEqual(list(self.root.rglob('*.partial')),[])
        self.assertEqual(cached_documents(self.root),[])

    def test_offline_sidecar_does_not_allow_external_path(self):
        with self.fake_downloader():
            DriveBrowser(FakeService()).download(self.entry,self.root)
        metadata=cache_metadata_path(self.root,self.entry)
        data=json.loads(metadata.read_text('utf-8'))
        data['path']='../../outside.pdf'
        data['name']='..\\another\\Clean.pdf'
        metadata.write_text(json.dumps(data),'utf-8')
        cached=cached_documents(self.root)
        self.assertEqual(cached[0][0],'Clean.pdf')
        self.assertTrue(cached[0][1].is_relative_to(self.root))

    def test_stage8_ui_import_is_lazy_and_pdf_translation_remains(self):
        root=Path(__file__).resolve().parents[1]
        source=(root/'reader_comix/legacy_app.py').read_text('utf-8')
        home=(root/'reader_comix/ui/home.py').read_text('utf-8')
        self.assertIn('def open_drive(',source)
        self.assertIn('self.open_drive, ["Ctrl+Shift+G"]',source)
        self.assertIn('Abrir do Google Drive',home)
        self.assertIn('def make_translation_menu(',source)
        # OAuth deps loaded only after explicit user click
        cloud=(root/'reader_comix/cloud/drive.py').read_text('utf-8')
        self.assertIn('def connect(self, credentials_path',cloud)
        self.assertIn("import keyring",cloud)
        self.assertNotIn("import googleapiclient",source)

if __name__=='__main__':unittest.main()
