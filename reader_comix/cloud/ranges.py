"""Bounded, seekable Google Drive byte-range reads.

No content is written to disk. Each ``RangeReader`` keeps an LRU of small
blocks in RAM. Only HTTP 206 with an exact Content-Range is accepted: a server
which silently ignores Range is *not* treated as streaming. The backend is
injected so tests need neither Google credentials nor Qt.
"""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
import io
import re
import threading
from typing import Callable

BLOCK_SIZE = 256 * 1024
MEMORY_LIMIT = 12 * 1024 * 1024
MAX_REMOTE_BYTES = 2 * 1024 * 1024 * 1024
_CONTENT_RANGE = re.compile(r'^bytes (\d+)-(\d+)/(\d+)$', re.IGNORECASE)


class RangeError(IOError):
    """Recoverable remote-reading failure (including unsupported HTTP Range)."""


@dataclass(frozen=True)
class RangeStats:
    transferred: int
    requests: int
    resident_bytes: int


class GoogleDriveRangeSource:
    """Per-file HTTP backend using the existing Google authorized HTTP transport.

    ``service`` is the DriveBrowser's already authenticated Drive v3 service.
    No credentials, OAuth tokens or raw access URLs are written to disk.
    """
    def __init__(self, service, file_id: str, file_size: int):
        from .drive import safe_drive_id
        self.file_id = safe_drive_id(file_id)
        self.file_size = int(file_size)
        if not 0 < self.file_size <= MAX_REMOTE_BYTES:
            raise RangeError('O tamanho deste arquivo não permite leitura remota segura.')
        self.service = service

    def __call__(self, start: int, end: int) -> bytes:
        if start < 0 or end < start or end >= self.file_size:
            raise RangeError('Intervalo solicitado fora do arquivo.')
        request = self.service.files().get_media(fileId=self.file_id)
        try:
            response, payload = request.http.request(
                request.uri, method='GET',
                headers={'Range': f'bytes={start}-{end}', 'Accept-Encoding': 'identity'})
        except Exception as error:
            raise RangeError('A leitura na nuvem foi interrompida. Confira sua conexão.') from error
        status = int(getattr(response, 'status', 0) or response.get('status', 0))
        if status != 206:
            raise RangeError('O Google Drive não retornou um intervalo parcial (HTTP 206). '
                             'Use Baixar para leitura offline para este arquivo.')
        value = response.get('content-range', response.get('Content-Range', ''))
        match = _CONTENT_RANGE.fullmatch(str(value).strip())
        if not match or tuple(map(int, match.groups())) != (start, end, self.file_size):
            raise RangeError('O intervalo devolvido não corresponde ao arquivo. '
                             'Ele pode ter sido modificado na nuvem.')
        if not isinstance(payload, bytes) or len(payload) != end - start + 1:
            raise RangeError('Bloco remoto incompleto ou inválido.')
        return payload


class RangeReader(io.RawIOBase):
    """Random-access file-like reader for zipfile or an adapted Qt QIODevice.

    Uses 256 KiB blocks and at most 12 MiB of memory by default. It never
    silently materializes the entire source on disk and never retries a bad
    200/full response as a successful partial request.
    """
    def __init__(self, size: int, fetch: Callable[[int, int], bytes], *,
                 block_size: int = BLOCK_SIZE, memory_limit: int = MEMORY_LIMIT):
        super().__init__()
        self._lock = threading.RLock()
        self._blocks: OrderedDict[int, bytes] = OrderedDict()
        self._resident = 0
        if not 0 < int(size) <= MAX_REMOTE_BYTES:
            raise RangeError('Arquivo remoto sem tamanho válido ou acima de 2 GiB.')
        if not 0 < block_size <= memory_limit <= 64 * 1024 * 1024:
            raise ValueError('Parâmetros de cache em memória inválidos.')
        self.size_bytes = int(size)
        self._fetch = fetch
        self.block_size = int(block_size)
        self.memory_limit = int(memory_limit)
        self._position = 0
        self._requests = 0
        self._transferred = 0

    def readable(self): return True
    def writable(self): return False
    def seekable(self): return True

    def tell(self):
        with self._lock:
            self._checkClosed()
            return self._position

    def seek(self, offset, whence=io.SEEK_SET):
        with self._lock:
            self._checkClosed()
            if whence == io.SEEK_SET:
                destination = int(offset)
            elif whence == io.SEEK_CUR:
                destination = self._position + int(offset)
            elif whence == io.SEEK_END:
                destination = self.size_bytes + int(offset)
            else:
                raise ValueError('Origem de busca inválida.')
            if destination < 0:
                raise ValueError('Deslocamento negativo.')
            self._position = destination
            return destination

    def _block(self, index: int) -> bytes:
        found = self._blocks.get(index)
        if found is not None:
            self._blocks.move_to_end(index)
            return found
        start = index * self.block_size
        end = min(start + self.block_size, self.size_bytes) - 1
        try:
            data = self._fetch(start, end)
        except RangeError:
            raise
        except Exception as error:
            raise RangeError('Falha ao solicitar um bloco do arquivo remoto.') from error
        if not isinstance(data, bytes) or len(data) != end - start + 1:
            raise RangeError('O servidor devolveu um bloco incompleto.')
        self._blocks[index] = data
        self._resident += len(data)
        self._transferred += len(data)
        self._requests += 1
        while self._resident > self.memory_limit:
            _, removed = self._blocks.popitem(last=False)
            self._resident -= len(removed)
        return data

    def read(self, size=-1):
        with self._lock:
            self._checkClosed()
            remaining = max(0, self.size_bytes - self._position)
            requested = remaining if size is None or int(size) < 0 else min(remaining, int(size))
            if not requested:
                return b''
            result = bytearray()
            while requested:
                index = self._position // self.block_size
                chunk = self._block(index)
                offset = self._position % self.block_size
                count = min(requested, len(chunk) - offset)
                if count <= 0:
                    raise RangeError('Erro ao calcular a posição de leitura remota.')
                result.extend(chunk[offset:offset + count])
                self._position += count
                requested -= count
            return bytes(result)

    def readinto(self, buffer):
        data = self.read(len(buffer))
        buffer[:len(data)] = data
        return len(data)

    @property
    def stats(self) -> RangeStats:
        # A paint/status update must NOT wait for an in-flight HTTP request:
        # _block() holds the seek/read lock while downloading a remote block.
        # These integer counters are diagnostic; a slightly stale snapshot is
        # preferable to freezing the GUI for the duration of network I/O.
        return RangeStats(self._transferred, self._requests, self._resident)

    def close(self):
        with self._lock:
            self._blocks.clear()
            self._resident = 0
            super().close()
