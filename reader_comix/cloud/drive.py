"""Read-only Google Drive browsing and safe local download/cache, with no Qt dependency.

All network access is an explicit user action, invoked by the cloud dialog worker.
OAuth refresh tokens are stored in the OS credential vault, never in the app folder.
No files are uploaded or changed on Google Drive.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import json
import os
import re
from typing import Callable

FOLDER_MIME = 'application/vnd.google-apps.folder'
SCOPE = 'https://www.googleapis.com/auth/drive.readonly'
SUPPORTED = frozenset({'.pdf', '.epub', '.cbz', '.cbr', '.zip', '.rar'})
MAX_FILE_BYTES = 512 * 1024 * 1024  # user-facing safety bound, not a Drive API limit
TOKEN_SERVICE = 'Reader.ComiX.GoogleDrive'
_ID = re.compile(r'^[A-Za-z0-9_-]{4,256}$')


class DriveError(RuntimeError):
    """A recoverable, user-facing Drive error."""


class DownloadCancelled(DriveError):
    """An explicit user cancellation, distinct from a failed download."""


@dataclass(frozen=True)
class DriveEntry:
    id: str
    name: str
    mime_type: str
    modified_time: str = ''
    size: int = 0

    @property
    def is_folder(self) -> bool:
        return self.mime_type == FOLDER_MIME

    @property
    def extension(self) -> str:
        return Path(self.name).suffix.lower()

    @property
    def supported(self) -> bool:
        return (not self.is_folder and not self.mime_type.startswith('application/vnd.google-apps.')
                and self.extension in SUPPORTED)


def safe_drive_id(value: str) -> str:
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise DriveError('Identificador do Drive inválido.')
    return value


def clean_label(name: str) -> str:
    """Only for display; no untrusted Google filename participates in a filesystem path."""
    return ''.join(c if c.isprintable() else ' ' for c in
                   str(name).replace('\\', '/').split('/')[-1]).strip()[:240] or 'Arquivo sem nome'


def parse_entry(data: dict) -> DriveEntry:
    return DriveEntry(id=safe_drive_id(data['id']),
                      name=clean_label(data.get('name', 'Arquivo sem nome')),
                      mime_type=str(data.get('mimeType', '')),
                      modified_time=str(data.get('modifiedTime') or ''),
                      size=max(0, int(data.get('size') or 0)))


def cache_location(root: Path, item: DriveEntry) -> Path:
    """Stable path per Drive id + file type: renames preserve Reader progress/marks."""
    if not item.supported:
        raise DriveError('Este formato não pode ser aberto no Reader.')
    return Path(root) / safe_drive_id(item.id) / ('documento' + item.extension)


def cache_metadata_path(root: Path, item: DriveEntry) -> Path:
    return Path(root) / safe_drive_id(item.id) / 'metadata.json'


def is_cached(root: Path, item: DriveEntry) -> bool:
    path = cache_location(root, item)
    try:
        with cache_metadata_path(root, item).open('r', encoding='utf-8') as stream:
            data = json.load(stream)
        return path.is_file() and path.stat().st_size > 0 and data.get('id') == item.id \
            and data.get('modified_time') == item.modified_time \
            and (item.size == 0 or path.stat().st_size == item.size)
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return False


def cached_documents(root: Path) -> list[tuple[str, Path]]:
    """Offline list; do not accept paths supplied by the JSON sidecar."""
    result = []
    if not Path(root).is_dir():
        return result
    for metadata in Path(root).glob('*/metadata.json'):
        try:
            data = json.loads(metadata.read_text(encoding='utf-8'))
            item = parse_entry({'id': metadata.parent.name, 'name': data['name'],
                                'mimeType': data.get('mime_type', ''),
                                'modifiedTime': data.get('modified_time', ''),
                                'size': data.get('size', 0)})
            path = cache_location(root, item)
            if path.is_file() and path.stat().st_size > 0:
                result.append((item.name, path))
        except (OSError, ValueError, TypeError, KeyError, DriveError):
            continue
    return sorted(result, key=lambda x: x[0].casefold())


class DriveBrowser:
    """Thin Drive v3 adapter. Accepts a fake service in tests; never uploads."""

    def __init__(self, service):
        self.service = service

    def list_folder(self, folder_id: str = 'root', *, page_token: str | None = None):
        if folder_id != 'root':
            safe_drive_id(folder_id)
        if page_token and len(page_token) > 2048:
            raise DriveError('Página inválida.')
        # IDs are validated rather than interpolating raw untrusted strings.
        response = self.service.files().list(
            q=f"'{folder_id}' in parents and trashed = false",
            fields='nextPageToken,files(id,name,mimeType,size,modifiedTime)',
            pageSize=100, pageToken=page_token or None,
            orderBy='folder,name', spaces='drive').execute()
        entries = []
        for data in response.get('files', []):
            try:
                item = parse_entry(data)
                if item.is_folder or item.supported:
                    entries.append(item)
            except (KeyError, DriveError, ValueError, TypeError):
                continue
        return entries, response.get('nextPageToken')

    def download(self, item: DriveEntry, root: Path,
                 progress: Callable[[int], None] | None = None,
                 cancelled: Callable[[], bool] | None = None) -> Path:
        if not item.supported:
            raise DriveError('Arquivo não compatível com o Reader.')
        if item.size > MAX_FILE_BYTES:
            raise DriveError('Arquivo muito grande para a transferência de teste (limite: 512 MiB).')
        if is_cached(root, item):
            if progress:
                progress(100)
            return cache_location(root, item)
        final = cache_location(root, item)
        metadata = cache_metadata_path(root, item)
        final.parent.mkdir(parents=True, exist_ok=True)
        partial = final.with_name(final.name + '.partial')
        metadata_partial = metadata.with_name(metadata.name + '.partial')
        # Import only when the user downloads: core PDF/EPUB always work offline.
        try:
            from googleapiclient.http import MediaIoBaseDownload
        except ImportError as error:
            raise DriveError('Instale as dependências de requirements-cloud.txt.') from error
        try:
            with partial.open('wb') as stream:
                request = self.service.files().get_media(fileId=safe_drive_id(item.id))
                downloader = MediaIoBaseDownload(stream, request, chunksize=2 * 1024 * 1024)
                done = False
                while not done:
                    if cancelled and cancelled():
                        raise DownloadCancelled('Download cancelado.')
                    status, done = downloader.next_chunk(num_retries=2)
                    if stream.tell() > MAX_FILE_BYTES:
                        raise DriveError('O arquivo excede o limite de 512 MiB.')
                    if progress and status:
                        progress(min(100, round(status.progress() * 100)))
                stream.flush()
                os.fsync(stream.fileno())
            if partial.stat().st_size == 0 or (item.size and partial.stat().st_size != item.size):
                raise DriveError('O download está incompleto. Tente novamente.')
            os.replace(partial, final)
            # Metadata is written only after the content is fully downloaded.
            payload = {'id': item.id, 'name': item.name, 'mime_type': item.mime_type,
                       'modified_time': item.modified_time, 'size': item.size,
                       'cached_at': datetime.now().isoformat(timespec='seconds')}
            metadata_partial.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
            os.replace(metadata_partial, metadata)
            if progress:
                progress(100)
            return final
        finally:
            partial.unlink(missing_ok=True)
            metadata_partial.unlink(missing_ok=True)


class DriveSession:
    """OAuth desktop session. Secrets are stored in OS vault via keyring, not JSON files.

    The application owner supplies OAuth Desktop credentials for this beta.
    The drive.readonly scope requires Google's restricted-scope review for public use.
    """

    def __init__(self):
        self.browser: DriveBrowser | None = None
        self._client_id: str | None = None

    def connect(self, credentials_path: str | Path) -> None:
        try:
            import keyring
            from google.oauth2.credentials import Credentials
            from google.auth.transport.requests import Request
            from google_auth_oauthlib.flow import InstalledAppFlow
            from googleapiclient.discovery import build
        except ImportError as error:
            raise DriveError('Instale as dependências de requirements-cloud.txt antes de conectar.') from error
        path = Path(credentials_path)
        try:
            config = json.loads(path.read_text(encoding='utf-8'))
            client_id = config['installed']['client_id']
            if not isinstance(client_id, str) or not client_id.endswith('.apps.googleusercontent.com'):
                raise ValueError('client_id inválido')
        except (OSError, json.JSONDecodeError, ValueError, KeyError, TypeError) as error:
            raise DriveError('Selecione um JSON OAuth do tipo Aplicativo para computador, gerado no Google Cloud.') from error
        key = 'oauth:' + client_id
        try:
            saved = keyring.get_password(TOKEN_SERVICE, key)
        except Exception as error:
            raise DriveError('O cofre de credenciais do Windows não está disponível.') from error
        creds = None
        if saved:
            try:
                creds = Credentials.from_authorized_user_info(json.loads(saved), scopes=[SCOPE])
                if creds and creds.expired and creds.refresh_token:
                    creds.refresh(Request())
            except Exception:
                creds = None
        if not creds or not creds.valid:
            try:
                flow = InstalledAppFlow.from_client_secrets_file(str(path), scopes=[SCOPE])
                creds = flow.run_local_server(host='localhost', port=0,
                                              authorization_prompt_message='Abrindo autenticação no navegador…',
                                              success_message='Autorização concluída. Volte ao Reader.ComiX.',
                                              open_browser=True, timeout_seconds=120)
            except Exception as error:
                raise DriveError('Não foi possível concluir o login no Google Drive. '
                                 'Verifique as credenciais, o navegador e os usuários de teste.') from error
        try:
            keyring.set_password(TOKEN_SERVICE, key, creds.to_json())
        except Exception as error:
            raise DriveError('Não foi possível proteger a sessão no cofre de credenciais.') from error
        self.browser = DriveBrowser(build('drive', 'v3', credentials=creds, cache_discovery=False))
        self._client_id = client_id

    def disconnect(self) -> None:
        """Remove the local saved token; access may also be revoked in Google Account."""
        if self._client_id:
            try:
                import keyring
                keyring.delete_password(TOKEN_SERVICE, 'oauth:' + self._client_id)
            except Exception as error:
                # Stop using this session even when the OS vault refuses deletion.
                self.browser = None
                raise DriveError('Não foi possível apagar a sessão salva.') from error
        self.browser = None
        self._client_id = None
