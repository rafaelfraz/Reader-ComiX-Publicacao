"""Remote-book identity and read-only opening without a persistent full copy."""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
from typing import Any

from .drive import DriveEntry, DriveError, safe_drive_id
from .ranges import GoogleDriveRangeSource, RangeReader, MAX_REMOTE_BYTES

REMOTE_EXTENSIONS = frozenset({'.pdf', '.cbz', '.zip'})


def remote_identity(root: Path, item: DriveEntry) -> Path:
    """Stable local *identity marker*, not the actual cloud file or its bytes.

    A tiny .cmxremote marker lets the existing SQLite library attach highlights
    and bookmarks to the same Drive ID across restarts and renames. It is not a
    readable PDF/ZIP and must never be presented as an offline download.
    """
    if item.extension not in REMOTE_EXTENSIONS or not item.supported:
        raise DriveError('Leitura remota experimental disponível apenas para PDF, CBZ e ZIP.')
    return Path(root) / 'google_drive_remote' / safe_drive_id(item.id) / 'documento.cmxremote'


def write_remote_identity(root: Path, item: DriveEntry) -> Path:
    marker = remote_identity(root, item)
    marker.parent.mkdir(parents=True, exist_ok=True)
    payload = {'id': item.id, 'name': item.name, 'extension': item.extension,
               'size': item.size, 'modified_time': item.modified_time,
               'note': 'Referência do Reader.ComiX, não contém o livro.'}
    # Avoid leaving partially written identity markers in case of power loss.
    temporary = marker.with_suffix('.tmp')
    try:
        temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
        os.replace(temporary, marker)
    finally:
        temporary.unlink(missing_ok=True)
    return marker


@dataclass
class RemoteDocument:
    item: DriveEntry
    service: Any = field(repr=False)
    marker: Path
    reader: RangeReader | None = field(default=None, repr=False)

    def open_book(self):
        # Do not close the *current* stream before the Reader has successfully
        # created a replacement. An unsuccessful reopen must not break the book
        # still on screen. Reader.open_book closes the previous book on success.
        new_reader = RangeReader(self.item.size, GoogleDriveRangeSource(
            self.service, self.item.id, self.item.size))
        try:
            from .remote_books import RemotePdfBook, RemoteComicArchive
            if self.item.extension == '.pdf':
                book = RemotePdfBook(new_reader)
            elif self.item.extension in {'.cbz', '.zip'}:
                book = RemoteComicArchive(new_reader)
            else:
                raise DriveError('Este formato precisa de download para leitura offline.')
            self.reader = new_reader
            return book
        except Exception:
            new_reader.close()
            raise

    @property
    def status(self):
        if not self.reader:
            return 'Nenhum bloco transferido.'
        stats = self.reader.stats
        return (f'{stats.transferred / 1048576:.2f} MiB transferidos, '
                f'{stats.requests} blocos; sem arquivo completo no cache.')


def prepare_remote_document(service, item: DriveEntry, app_data_root: Path) -> RemoteDocument:
    """Check server version before opening; never fall back silently to full GET."""
    if item.extension not in REMOTE_EXTENSIONS or not item.supported:
        raise DriveError('Use Baixar para leitura offline para este formato.')
    try:
        response = service.files().get(
            fileId=safe_drive_id(item.id),
            fields='id,name,mimeType,size,modifiedTime,trashed').execute()
    except Exception as error:
        raise DriveError('Não foi possível conferir o arquivo no Google Drive.') from error
    if response.get('trashed') or response.get('id') != item.id:
        raise DriveError('Arquivo remoto indisponível ou removido.')
    try:
        size = int(response.get('size') or 0)
    except (TypeError, ValueError) as error:
        raise DriveError('Tamanho remoto inválido.') from error
    if not 0 < size <= MAX_REMOTE_BYTES:
        raise DriveError('A leitura remota experimental aceita arquivos de até 2 GiB.')
    if item.size and size != item.size:
        raise DriveError('O tamanho mudou no Drive. Atualize a lista e tente novamente.')
    version = str(response.get('modifiedTime') or '')
    if item.modified_time and version != item.modified_time:
        raise DriveError('O arquivo mudou no Drive. Atualize a lista e tente novamente.')
    if str(response.get('mimeType','')).startswith('application/vnd.google-apps.'):
        raise DriveError('Documentos Google nativos não aceitam leitura direta por bytes.')
    refreshed = DriveEntry(item.id, item.name, item.mime_type, version, size)
    return RemoteDocument(refreshed, service, write_remote_identity(app_data_root, refreshed))
