"""PDF translation notes, keyed by book_id. Legacy comic-region rows remain preserved."""
from __future__ import annotations

import json
import sqlite3

MAX_ENTRIES_PER_BOOK = 3000


class TranslationStore:
    def __init__(self, connection: sqlite3.Connection):
        self.db = connection
        with self.db:
            self.db.execute('''CREATE TABLE IF NOT EXISTS translations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id TEXT NOT NULL,
                page INTEGER NOT NULL,
                kind TEXT NOT NULL,
                source TEXT NOT NULL,
                translated TEXT NOT NULL DEFAULT '',
                source_lang TEXT NOT NULL DEFAULT 'auto',
                target_lang TEXT NOT NULL DEFAULT 'pt',
                model TEXT NOT NULL DEFAULT '',
                box_json TEXT NOT NULL DEFAULT 'null',
                updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )''')
            self.db.execute('CREATE INDEX IF NOT EXISTS ix_translations_book_page ON translations(book_id, page)')

    def list(self, book_id: str, page: int | None = None):
        if page is None:
            return self.db.execute('SELECT * FROM translations WHERE book_id=? ORDER BY page,id',
                                   (book_id,)).fetchall()
        return self.db.execute('SELECT * FROM translations WHERE book_id=? AND page=? ORDER BY id',
                               (book_id, page)).fetchall()

    def insert(self, book_id, page, kind, source, translated='', source_lang='auto',
               target_lang='pt', model='', box=None):
        if not book_id or kind not in ('pdf_selection', 'pdf_page'):
            raise ValueError('Registro de tradução inválido.')
        if not isinstance(page, int) or page < 0:
            raise ValueError('A página de tradução é inválida.')
        if not isinstance(source, str) or not source.strip() or len(source) > 20_000:
            raise ValueError('Trecho original inválido.')
        if not isinstance(translated, str) or len(translated) > 30_000:
            raise ValueError('Trecho traduzido inválido.')
        if box is not None:
            if (not isinstance(box, (tuple, list)) or len(box) != 4
                or any(not isinstance(v, (float, int)) or not 0 <= v <= 1 for v in box)
                or box[0] >= box[2] or box[1] >= box[3]):
                raise ValueError('Coordenadas de balão inválidas.')
        count = self.db.execute('SELECT COUNT(*) FROM translations WHERE book_id=?', (book_id,)).fetchone()[0]
        if count >= MAX_ENTRIES_PER_BOOK:
            raise ValueError('Limite de 3.000 traduções por livro atingido.')
        with self.db:
            cur = self.db.execute('''INSERT INTO translations(
                book_id,page,kind,source,translated,source_lang,target_lang,model,box_json)
                VALUES(?,?,?,?,?,?,?,?,?)''',
                (book_id,page,kind,source,translated,source_lang,target_lang,model,
                 json.dumps(box, ensure_ascii=False)))
            return cur.lastrowid

    def update(self, entry_id: int, book_id: str, *, source: str, translated: str):
        if not isinstance(source, str) or not source.strip() or len(source) > 20_000:
            raise ValueError('Texto original inválido.')
        if not isinstance(translated, str) or len(translated) > 30_000:
            raise ValueError('Tradução inválida.')
        with self.db:
            cur = self.db.execute('''UPDATE translations SET source=?,translated=?,
                updated=CURRENT_TIMESTAMP WHERE id=? AND book_id=?''',
                (source,translated,entry_id,book_id))
        return bool(cur.rowcount)

    def remove(self, entry_id: int, book_id: str):
        with self.db:
            cur = self.db.execute('DELETE FROM translations WHERE id=? AND book_id=?',
                                  (entry_id,book_id))
        return bool(cur.rowcount)

    def get(self, entry_id: int, book_id: str):
        return self.db.execute('SELECT * FROM translations WHERE id=? AND book_id=?',
                               (entry_id,book_id)).fetchone()
