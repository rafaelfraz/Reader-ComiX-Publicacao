"""Legacy-compatible SQLite storage for Reader.ComiX.

Stage 1 extraction: SQL schema and methods preserved from Release 1.
The StorageRuntime adapter supplies the small set of UI/document constants
used by this layer, without importing PySide6.
"""
from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping, Collection
import json
import os
import sqlite3
from uuid import uuid4


@dataclass(frozen=True)
class StorageRuntime:
    document_fingerprint: Callable[[str], str]
    validate_configuration: Callable[[dict], dict]
    pdf_reflow_type: type
    reading_fonts: Collection[str]
    reading_sizes: Collection[int]
    reading_themes: Mapping[str, Any]
    reading_margins: Mapping[str, Any]
    reading_alignments: Mapping[str, Any]
    filters: Mapping[str, Any]


class Library:
    """Metadados locais; os arquivos CBZ continuam no local original."""

    def __init__(self, db_path=None, *, runtime: StorageRuntime):
        self.runtime = runtime
        if db_path is None:
            base = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / ".local" / "share")))
            db_path = base / "CMX" / "biblioteca_v08_7.sqlite3"
            legacy_path = base / "CMX" / "biblioteca_v08_6.sqlite3"
            if not legacy_path.is_file():
                legacy_path = base / "CMX" / "biblioteca_v08_5.sqlite3"
            if not legacy_path.is_file():
                legacy_path = base / "CMX" / "biblioteca_v08_4.sqlite3"
            if not legacy_path.is_file():
                legacy_path = base / "CMX" / "biblioteca_v08_3.sqlite3"
            if not legacy_path.is_file():
                legacy_path = base / "CMX" / "biblioteca_v08_2.sqlite3"
            if not legacy_path.is_file():
                legacy_path = base / "CMX" / "biblioteca_v08.sqlite3"
            if not legacy_path.is_file():
                legacy_path = base / "CMX" / "biblioteca.sqlite3"
            if not db_path.exists() and legacy_path.is_file():
                db_path.parent.mkdir(parents=True, exist_ok=True)
                temporary = db_path.with_suffix('.importing')
                try:
                    with closing(sqlite3.connect(legacy_path)) as source, closing(sqlite3.connect(temporary)) as target:
                        source.backup(target)
                    temporary.replace(db_path)
                except Exception:
                    temporary.unlink(missing_ok=True)
                    raise
        self.path = Path(db_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # One-time, consistent pre-upgrade backup. Also covers legacy DB copies.
        # Never overwrite an earlier snapshot in subsequent launches.
        snapshot = self.path.with_name(self.path.stem + '_antes_etapa4.sqlite3')
        if self.path.is_file() and not snapshot.exists():
            temporary = snapshot.with_suffix('.incompleto')
            try:
                with closing(sqlite3.connect(self.path)) as source, closing(sqlite3.connect(temporary)) as target:
                    source.backup(target)
                temporary.replace(snapshot)
            except Exception:
                temporary.unlink(missing_ok=True)
                raise
        # One-time snapshot before the additive Stage 7 translation table.
        stage7_snapshot = self.path.with_name(self.path.stem + '_antes_etapa7.sqlite3')
        if self.path.is_file() and not stage7_snapshot.exists():
            temporary = stage7_snapshot.with_suffix('.incompleto')
            try:
                with closing(sqlite3.connect(self.path)) as source, closing(sqlite3.connect(temporary)) as target:
                    source.backup(target)
                temporary.replace(stage7_snapshot)
            except Exception:
                temporary.unlink(missing_ok=True)
                raise
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.create_function("cmx_casefold", 1, str.casefold, deterministic=True)
        self.db.executescript("""
            PRAGMA foreign_keys = ON;
            CREATE TABLE IF NOT EXISTS books (
                path TEXT PRIMARY KEY, title TEXT NOT NULL, page INTEGER NOT NULL DEFAULT 0,
                total INTEGER NOT NULL, collection TEXT NOT NULL DEFAULT 'Geral',
                fit INTEGER NOT NULL DEFAULT 1, scale REAL NOT NULL DEFAULT 1,
                updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS bookmarks (
                path TEXT NOT NULL REFERENCES books(path) ON DELETE CASCADE,
                page INTEGER NOT NULL, PRIMARY KEY(path, page)
            );
            CREATE TABLE IF NOT EXISTS reading_options (
                path TEXT PRIMARY KEY REFERENCES books(path) ON DELETE CASCADE,
                double_page INTEGER NOT NULL DEFAULT 0,
                rtl INTEGER NOT NULL DEFAULT 0,
                cover_alone INTEGER NOT NULL DEFAULT 1,
                width_fit INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS continuous_position (
                path TEXT PRIMARY KEY REFERENCES books(path) ON DELETE CASCADE,
                enabled INTEGER NOT NULL DEFAULT 0,
                fraction REAL NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS image_preferences (
                path TEXT PRIMARY KEY REFERENCES books(path) ON DELETE CASCADE,
                mode TEXT NOT NULL DEFAULT 'original', strength INTEGER NOT NULL DEFAULT 100
            );
        """)
        # Migração aditiva: preserva biblioteca e marcadores das versões anteriores.
        columns = {row[1] for row in self.db.execute('PRAGMA table_info(bookmarks)')}
        if 'name' not in columns:
            self.db.execute("ALTER TABLE bookmarks ADD COLUMN name TEXT NOT NULL DEFAULT ''")
        self.db.execute('''CREATE TABLE IF NOT EXISTS highlights (
            id INTEGER PRIMARY KEY, path TEXT NOT NULL REFERENCES books(path) ON DELETE CASCADE,
            page INTEGER NOT NULL, text TEXT NOT NULL, rectangles TEXT NOT NULL)''')
        for column, default in [('marker_name', "''"), ('color', "'#ffd328'"), ('comment', "''"), ('kind', "'highlight'")]:
            present = {row[1] for row in self.db.execute('PRAGMA table_info(highlights)')}
            if column not in present:
                self.db.execute(f'ALTER TABLE highlights ADD COLUMN {column} TEXT NOT NULL DEFAULT {default}')
        for column, default in [('rectangles', "'[]'"), ('excerpt', "''")]:
            if column not in {row[1] for row in self.db.execute('PRAGMA table_info(bookmarks)')}:
                self.db.execute(f'ALTER TABLE bookmarks ADD COLUMN {column} TEXT NOT NULL DEFAULT {default}')
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS epub_locations (
                path TEXT PRIMARY KEY REFERENCES books(path) ON DELETE CASCADE,
                location TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS epub_legacy (
                path TEXT PRIMARY KEY REFERENCES books(path) ON DELETE CASCADE,
                snapshot TEXT NOT NULL, unresolved INTEGER NOT NULL DEFAULT 0
            );
        """)
        if 'id' not in {r[1] for r in self.db.execute('PRAGMA table_info(bookmarks)')}:
            self.db.executescript("""
                BEGIN;
                ALTER TABLE bookmarks RENAME TO old_bookmarks;
                CREATE TABLE bookmarks (
                    id INTEGER PRIMARY KEY, path TEXT NOT NULL REFERENCES books(path) ON DELETE CASCADE,
                    page INTEGER NOT NULL, name TEXT NOT NULL DEFAULT '',
                    rectangles TEXT NOT NULL DEFAULT '[]', excerpt TEXT NOT NULL DEFAULT '',
                    anchor TEXT);
                INSERT INTO bookmarks(path,page,name,rectangles,excerpt)
                    SELECT path,page,name,rectangles,excerpt FROM old_bookmarks;
                DROP TABLE old_bookmarks;
                COMMIT;
            """)
        if 'anchor' not in {r[1] for r in self.db.execute('PRAGMA table_info(highlights)')}:
            self.db.execute('ALTER TABLE highlights ADD COLUMN anchor TEXT')
        self.db.execute("""CREATE TABLE IF NOT EXISTS typography (
            path TEXT PRIMARY KEY REFERENCES books(path) ON DELETE CASCADE,
            family TEXT NOT NULL, size INTEGER NOT NULL)""")
        self.db.execute('''CREATE TABLE IF NOT EXISTS appearance (
            path TEXT PRIMARY KEY REFERENCES books(path) ON DELETE CASCADE,
            theme TEXT NOT NULL, margin TEXT NOT NULL)''')
        if 'alignment' not in {r[1] for r in self.db.execute('PRAGMA table_info(appearance)')}:
            self.db.execute("ALTER TABLE appearance ADD COLUMN alignment TEXT NOT NULL DEFAULT 'original'")
        self.db.execute('''CREATE TABLE IF NOT EXISTS reading_presets (
            name TEXT PRIMARY KEY COLLATE NOCASE, configuration TEXT NOT NULL)''')
        self.db.execute('''CREATE TABLE IF NOT EXISTS pdf_modes (
            path TEXT PRIMARY KEY REFERENCES books(path) ON DELETE CASCADE,
            adaptive INTEGER NOT NULL DEFAULT 0, original_page INTEGER NOT NULL DEFAULT 0)''')
        self.db.execute('''CREATE TABLE IF NOT EXISTS ocr_pages (
            path TEXT NOT NULL REFERENCES books(path) ON DELETE CASCADE,
            page INTEGER NOT NULL, fingerprint TEXT NOT NULL, data TEXT NOT NULL,
            PRIMARY KEY(path,page))''')
        # Stable identity is additive: legacy tables keep their path-based API.
        # This ID survives a rename/move and supports future migrations.
        self.db.execute('''CREATE TABLE IF NOT EXISTS cover_cache (
            path TEXT PRIMARY KEY, stamp TEXT, cover TEXT, error TEXT)''')
        # A registered path may remain in SQLite after its physical file was
        # moved outside Reader. A fresh book moved to that empty physical path
        # must not silently destroy the older book's notes and bookmarks.
        self.db.execute('''CREATE TABLE IF NOT EXISTS orphaned_book_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            original_path TEXT NOT NULL,
            archived_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            snapshot TEXT NOT NULL)''')
        if 'book_id' not in {r[1] for r in self.db.execute('PRAGMA table_info(books)')}:
            self.db.execute('ALTER TABLE books ADD COLUMN book_id TEXT')
        with self.db:
            for row in self.db.execute('SELECT path FROM books WHERE book_id IS NULL OR book_id = ""').fetchall():
                self.db.execute('UPDATE books SET book_id=? WHERE path=?', (uuid4().hex, row['path']))
            self.db.execute('CREATE UNIQUE INDEX IF NOT EXISTS ux_books_book_id ON books(book_id)')
        # Passo 5B: indexes are additive, created after legacy migrations.
        # Use a single transaction, without executescript() implicit commits.
        with self.db:
            self.db.execute(
                'CREATE INDEX IF NOT EXISTS idx_bookmarks_path_page '
                'ON bookmarks(path, page)'
            )
            self.db.execute(
                'CREATE INDEX IF NOT EXISTS idx_highlights_path_page_id '
                'ON highlights(path, page, id)'
            )
            self.db.execute(
                'CREATE INDEX IF NOT EXISTS idx_books_recent '
                'ON books(updated DESC, title COLLATE NOCASE)'
            )
        self.db.commit()

    def ocr_records(self,path):
        rows=self.db.execute('SELECT page,fingerprint,data FROM ocr_pages WHERE path=?',(self.key(path),)).fetchall()
        if not rows:return {}
        fingerprint=self.runtime.document_fingerprint(path);records={}
        for row in rows:
            if row['fingerprint']!=fingerprint:continue
            try:
                data=json.loads(row['data'])
                if data.get('version')==1 and data.get('words'):records[row['page']]=data
            except (ValueError,TypeError,AttributeError):continue
        return records

    def save_ocr_page(self,path,fingerprint,page,record):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO ocr_pages VALUES(?,?,?,?)',
                (self.key(path),page,fingerprint,json.dumps(record,ensure_ascii=False)))

    def pdf_mode(self,path):
        row=self.db.execute('SELECT adaptive,original_page FROM pdf_modes WHERE path=?',(self.key(path),)).fetchone()
        return (bool(row[0]),row[1]) if row else (False,None)

    def save_pdf_mode(self,path,adaptive,original_page):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO pdf_modes VALUES(?,?,?)',
                (self.key(path),int(adaptive),original_page))

    def typography(self, path):
        row = self.db.execute('SELECT family,size FROM typography WHERE path=?', (self.key(path),)).fetchone()
        return (row[0], row[1]) if row and row[0] in self.runtime.reading_fonts and row[1] in self.runtime.reading_sizes else None

    def appearance(self, path):
        row = self.db.execute('SELECT theme,margin FROM appearance WHERE path=?', (self.key(path),)).fetchone()
        if row:
            return (row[0] if row[0] in self.runtime.reading_themes else 'auto',
                    row[1] if row[1] in self.runtime.reading_margins else 'medium')
        # Carry forward existing color filters on upgrade, without double inversion.
        mode, strength = self.visual(path)
        return ({'dark': 'black', 'sepia': 'sepia'}.get(mode, 'auto'), 'medium')

    def save_appearance(self, path, theme, margin, alignment=None):
        alignment = self.alignment(path) if alignment is None else alignment
        self.db.execute('INSERT OR REPLACE INTO appearance(path,theme,margin,alignment) VALUES(?,?,?,?)',
                        (self.key(path), theme, margin, alignment))

    def alignment(self, path):
        row = self.db.execute('SELECT alignment FROM appearance WHERE path=?', (self.key(path),)).fetchone()
        return row[0] if row and row[0] in self.runtime.reading_alignments else 'original'

    def presets(self):
        return self.db.execute('SELECT name FROM reading_presets ORDER BY name COLLATE NOCASE').fetchall()

    def preset(self, name):
        row = self.db.execute('SELECT configuration FROM reading_presets WHERE name=?', (name,)).fetchone()
        if not row:
            raise ValueError('Configuração salva não encontrada.')
        return self.runtime.validate_configuration(json.loads(row[0]))

    def save_preset(self, name, configuration):
        name = name.strip()
        if not name or len(name) > 80:
            raise ValueError('Use um nome entre 1 e 80 caracteres.')
        configuration = self.runtime.validate_configuration(configuration)
        with self.db:
            self.db.execute('INSERT INTO reading_presets VALUES(?,?) ON CONFLICT(name) DO UPDATE SET configuration=excluded.configuration',
                            (name, json.dumps(configuration, ensure_ascii=False)))

    def save_typography(self, path, typography):
        if typography is None:
            self.db.execute('DELETE FROM typography WHERE path=?', (self.key(path),))
        else:
            self.db.execute('INSERT OR REPLACE INTO typography VALUES(?,?,?)', (self.key(path), *typography))

    def capture_anchors(self, path, book):
        with self.db:
            for table, text_column in [('bookmarks', 'excerpt'), ('highlights', 'text')]:
                for row in self.db.execute(f'SELECT * FROM {table} WHERE path=? AND anchor IS NULL', (self.key(path),)).fetchall():
                    anchor = book.old_range_anchor(row['page'], row[text_column], json.loads(row['rectangles']))
                    self.db.execute(f'UPDATE {table} SET anchor=? WHERE id=?', (json.dumps(anchor), row['id']))

    def reflow_records(self, path, book):
        # PDF annotations retain original source coordinates in both modes.
        if isinstance(book,self.runtime.pdf_reflow_type):
            self.db.execute('UPDATE books SET total=? WHERE path=?',(len(book.pages),self.key(path)))
            return
        # Called in the same transaction as preference/progress updates.
        for table in ('bookmarks', 'highlights'):
            for row in self.db.execute(f'SELECT * FROM {table} WHERE path=? AND anchor IS NOT NULL', (self.key(path),)).fetchall():
                anchor = json.loads(row['anchor'])
                resolved = book.resolve_anchor(anchor) if anchor else None
                if resolved:
                    anchor = book.range_anchor(*resolved)
                    self.db.execute(f'UPDATE {table} SET anchor=? WHERE id=?', (json.dumps(anchor,ensure_ascii=False),row['id']))
                boxes = book.anchor_boxes(anchor) if anchor else {}
                page = min(boxes) if boxes else -1
                self.db.execute(f'UPDATE {table} SET page=?,rectangles=? WHERE id=?',
                                (page, json.dumps(boxes.get(page, [])), row['id']))
        self.db.execute('UPDATE books SET total=? WHERE path=?', (len(book.pages), self.key(path)))

    def epub_location(self, path):
        row = self.db.execute('SELECT location FROM epub_locations WHERE path=?', (self.key(path),)).fetchone()
        try:
            return json.loads(row[0]) if row else None
        except (ValueError, TypeError):
            return None

    def save_epub_location(self, path, location):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO epub_locations VALUES(?,?)',
                            (self.key(path), json.dumps(location, ensure_ascii=False)))

    def prepare_epub(self, path, book, saved):
        location = self.epub_location(path)
        if location:
            return book.resolve_location(location), None
        key = self.key(path)
        if self.db.execute('SELECT 1 FROM epub_legacy WHERE path=?', (key,)).fetchone():
            return None, None
        marks = [dict(row) for row in self.named_marks(path)]
        annotations = [dict(row) for row in self.highlights(path)]
        snapshot = {'book': dict(saved) if saved else None, 'bookmarks': marks, 'highlights': annotations}
        # A base v07 permanece intacta. A cópia preserva também os registros não
        # associados, em vez de desenhar retângulos antigos sobre páginas novas.
        legacy_document = None
        def old_page_quote(page):
            nonlocal legacy_document
            try:
                if legacy_document is None:
                    import pymupdf
                    legacy_document = pymupdf.open(str(path))
                    legacy_document.layout(width=595, height=842, fontsize=12)
                if page < legacy_document.page_count:
                    text = legacy_document.load_page(page).get_text()
                    words = text.split()
                    return ' '.join(words[:18]) if len(words) >= 4 else ''
            except Exception:
                return ''
            return ''
        def resolve(text):
            return book.locate_quote(text) if text.strip() else None
        target = None
        unresolved = 0
        mapped_marks, mapped_annotations = [], []
        try:
            if saved and saved['page']:
                found = resolve(old_page_quote(saved['page']))
                if found:
                    target = book.page_for_position(found[0], found[1])
                else:
                    unresolved += 1
            for row in marks:
                found = resolve(row['excerpt'] or old_page_quote(row['page']))
                if found:
                    chapter, start, end = found
                    page = book.page_for_position(chapter, start)
                    rects = book.rectangles(chapter, start, end, page-book.offsets[chapter]) if row['excerpt'] else []
                    mapped_marks.append((page, row['name'], row['excerpt'], [[r.x(),r.y(),r.width(),r.height()] for r in rects]))
                else:
                    unresolved += 1
            for row in annotations:
                found = resolve(row['text'])
                if found:
                    chapter, start, end = found
                    page = book.page_for_position(chapter, start)
                    last_page = book.page_for_position(chapter, max(start,end-1))
                    for part_page in range(page,last_page+1):
                        rects = book.rectangles(chapter,start,end,part_page-book.offsets[chapter])
                        mapped_annotations.append((part_page,row,[[r.x(),r.y(),r.width(),r.height()] for r in rects]))
                else:
                    unresolved += 1
            with self.db:
                self.db.execute('INSERT INTO epub_legacy VALUES(?,?,?)',
                                (key,json.dumps(snapshot,ensure_ascii=False),unresolved))
                self.db.execute('DELETE FROM bookmarks WHERE path=?',(key,))
                self.db.execute('DELETE FROM highlights WHERE path=?',(key,))
                for page,name,excerpt,rects in mapped_marks:
                    self.db.execute('INSERT OR REPLACE INTO bookmarks(path,page,name,excerpt,rectangles) VALUES(?,?,?,?,?)',
                                    (key,page,name,excerpt,json.dumps(rects)))
                for page,row,rects in mapped_annotations:
                    self.db.execute('INSERT INTO highlights(path,page,text,rectangles,color,comment,kind) VALUES(?,?,?,?,?,?,?)',
                                    (key,page,row['text'],json.dumps(rects),row['color'],row['comment'],row['kind']))
        finally:
            if legacy_document is not None:
                legacy_document.close()
        note = ('A paginação foi atualizada. Algumas posições ou marcações antigas não puderam ser '
                'associadas com segurança; os dados originais continuam disponíveis na v07.') if unresolved else None
        return target, note

    @staticmethod
    def key(path):
        return os.path.normcase(str(Path(path).resolve()))

    def get(self, path):
        return self.db.execute("SELECT * FROM books WHERE path=?", (self.key(path),)).fetchone()

    def add(self, path, total):
        self.add_many([(path, total)])

    def add_many(self, entries):
        """Upsert a batch atomically, keeping progress and stable IDs."""
        with self.db:
            self.db.executemany("""INSERT INTO books(path,title,total,book_id) VALUES(?,?,?,?)
                ON CONFLICT(path) DO UPDATE SET total=excluded.total""",
                ((self.key(path), Path(path).stem, total, uuid4().hex)
                 for path, total in entries))

    def save(self, path, page, fit, scale, options=None, continuous=None):
        key = self.key(path)
        with self.db:
            self.db.execute("""UPDATE books SET page=?, fit=?, scale=?,
                updated=strftime('%Y-%m-%d %H:%M:%f','now') WHERE path=?""",
                (page, int(fit), scale, key))
            if options is not None:
                self.db.execute("""INSERT INTO reading_options VALUES(?,?,?,?,?)
                    ON CONFLICT(path) DO UPDATE SET double_page=excluded.double_page,
                    rtl=excluded.rtl, cover_alone=excluded.cover_alone,
                    width_fit=excluded.width_fit""", (key, *map(int, options)))
            if continuous is not None:
                self.db.execute("""INSERT INTO continuous_position VALUES(?,?,?)
                    ON CONFLICT(path) DO UPDATE SET enabled=excluded.enabled,
                    fraction=excluded.fraction""", (key, int(continuous[0]), continuous[1]))

    def scroll_position(self, path):
        row = self.db.execute("SELECT enabled,fraction FROM continuous_position WHERE path=?",
                              (self.key(path),)).fetchone()
        return (bool(row[0]), max(0.0, min(0.999, row[1]))) if row else (False, 0.0)

    def visual(self, path):
        row = self.db.execute('SELECT mode,strength FROM image_preferences WHERE path=?',
                              (self.key(path),)).fetchone()
        if row is None:
            return 'original', 100
        return (row[0] if row[0] in self.runtime.filters else 'original', max(0, min(100, row[1])))

    def save_visual(self, path, mode, strength):
        with self.db:
            self.db.execute('''INSERT INTO image_preferences VALUES(?,?,?)
                ON CONFLICT(path) DO UPDATE SET mode=excluded.mode,strength=excluded.strength''',
                (self.key(path), mode, strength))

    def options(self, path):
        row = self.db.execute("SELECT * FROM reading_options WHERE path=?", (self.key(path),)).fetchone()
        return tuple(bool(row[key]) for key in ('double_page','rtl','cover_alone','width_fit')) if row else (False, False, True, False)

    def books(self):
        return self.db.execute("SELECT * FROM books ORDER BY updated DESC, title COLLATE NOCASE").fetchall()

    def books_page(self, limit=100, after=None, query=''):
        """Continue in idx_books_recent order, including its implicit rowid tie-break."""
        if not 1 <= limit <= 500:
            raise ValueError('Limite de página inválido')
        sql = """SELECT path,title,collection,page,total,updated,rowid AS cursor_id
                 FROM books WHERE 1"""
        params = []
        if after is not None:
            sql += """ AND updated <= ? AND (updated < ? OR
                       (title COLLATE NOCASE, rowid) > (?, ?))"""
            params.extend((after['updated'], after['updated'], after['title'], after['cursor_id']))
        if query.strip():
            sql += " AND instr(cmx_casefold(title || ' ' || collection), ?) > 0"
            params.append(query.strip().casefold())
        sql += " ORDER BY updated DESC, title COLLATE NOCASE, rowid LIMIT ?"
        return self.db.execute(sql, [*params, limit]).fetchall()

    def folder_metadata(self, folder):
        if not folder:
            return {}, {}
        # The separator bounds exclude similarly named sibling directories.
        prefix = os.path.join(self.key(folder), '')
        bounds = (prefix, prefix[:-1] + chr(ord(os.sep) + 1))
        where = ' WHERE path >= ? AND path < ?'
        covers = self.db.execute('SELECT path,stamp,cover,error FROM cover_cache' + where, bounds)
        books = self.db.execute('SELECT path,page,total FROM books' + where, bounds)
        return ({r['path']: r for r in covers}, {r['path']: r for r in books})

    def marks(self, path):
        return [row[0] for row in self.db.execute(
            "SELECT page FROM bookmarks WHERE path=? ORDER BY page", (self.key(path),))]

    def toggle_mark(self, path, page):
        key = self.key(path)
        with self.db:
            if self.db.execute("SELECT 1 FROM bookmarks WHERE path=? AND page=? AND excerpt=''", (key,page)).fetchone():
                self.db.execute("DELETE FROM bookmarks WHERE path=? AND page=? AND excerpt=''", (key,page))
            else:
                self.db.execute("INSERT INTO bookmarks(path,page) VALUES(?,?)", (key, page))

    def named_marks(self, path):
        return self.db.execute('SELECT * FROM bookmarks WHERE path=? ORDER BY page',
                               (self.key(path),)).fetchall()

    def rename_mark(self, path, page, name, mark_id=None):
        with self.db:
            self.db.execute('UPDATE bookmarks SET name=? WHERE path=? AND ' + ('id=?' if mark_id is not None else 'page=?'),
                            (name.strip(), self.key(path), mark_id if mark_id is not None else page))

    def rename_highlight(self, path, highlight_id, name, paired_id=None):
        with self.db:
            self.db.execute("UPDATE highlights SET marker_name=? WHERE path=? AND id=? AND kind='highlight'",
                            (name.strip(), self.key(path), highlight_id))

            if paired_id is not None:
                self.db.execute('UPDATE bookmarks SET name=? WHERE path=? AND id=?',
                                (name.strip(), self.key(path), paired_id))

    def delete_paired_marker(self, path, mark_id, highlight_id):
        with self.db:
            self.db.execute('DELETE FROM bookmarks WHERE path=? AND id=?', (self.key(path), mark_id))
            self._clear_highlight(path, highlight_id)

    def highlights(self, path):
        return self.db.execute('SELECT * FROM highlights WHERE path=? ORDER BY page,id',
                               (self.key(path),)).fetchall()

    def add_highlight(self, path, page, text, rectangles, color='#ffd328', comment='', kind='highlight', anchor=None):
        with self.db:
            self.db.execute('''INSERT INTO highlights(path,page,text,rectangles,color,comment,kind,anchor)
                VALUES(?,?,?,?,?,?,?,?)''', (self.key(path), page, text, json.dumps(rectangles), color, comment, kind,
                                          json.dumps(anchor,ensure_ascii=False) if anchor else None))

    def update_annotation(self, key, comment=None, color=None):
        with self.db:
            if comment is not None:
                self.db.execute('UPDATE highlights SET comment=? WHERE id=?', (comment, key))
            if color is not None:
                self.db.execute('UPDATE highlights SET color=? WHERE id=?', (color, key))

    def set_text_mark(self, path, page, name, excerpt, rectangles, anchor=None):
        with self.db:
            old = None
            if anchor:
                for row in self.named_marks(path):
                    saved = json.loads(row['anchor']) if row['anchor'] else {}
                    if row['excerpt'] and all(saved.get(k)==anchor.get(k) for k in ('href','position','end')):
                        old = row['id']
                        break
            else:
                row = self.db.execute('SELECT id FROM bookmarks WHERE path=? AND page=? AND excerpt=? AND rectangles=?',
                    (self.key(path), page, excerpt, json.dumps(rectangles))).fetchone()
                old = row[0] if row else None
            values = (name,excerpt,json.dumps(rectangles),json.dumps(anchor,ensure_ascii=False) if anchor else None)
            if old is not None:
                self.db.execute('UPDATE bookmarks SET name=?,excerpt=?,rectangles=?,anchor=? WHERE id=?', (*values,old))
            else:
                self.db.execute('INSERT INTO bookmarks(path,page,name,excerpt,rectangles,anchor) VALUES(?,?,?,?,?,?)',
                                (self.key(path),page,*values))

    def remove_mark(self, path, mark_id):
        with self.db:
            self.db.execute('DELETE FROM bookmarks WHERE path=? AND id=?', (self.key(path),mark_id))

    def remove_highlight(self, highlight_id):
        with self.db:
            self.db.execute('DELETE FROM highlights WHERE id=?', (highlight_id,))

    def clear_highlight(self, path, highlight_id):
        with self.db:
            return self._clear_highlight(path, highlight_id)

    def _clear_highlight(self, path, highlight_id):
        # Remove highlighting by id; old records without anchors work too.
        # Keep a non-empty comment as a separate note.
        key = self.key(path)
        row = self.db.execute('SELECT comment,kind FROM highlights WHERE path=? AND id=?',
                              (key, highlight_id)).fetchone()
        if not row or row['kind'] != 'highlight':
            return False
        if row['comment']:
            self.db.execute("UPDATE highlights SET kind='comment',color='#65b4ff' "
                            'WHERE path=? AND id=?', (key, highlight_id))
        else:
            self.db.execute('DELETE FROM highlights WHERE path=? AND id=?', (key, highlight_id))
        return True

    def collection(self, path, name):
        with self.db:
            self.db.execute("UPDATE books SET collection=? WHERE path=?", (name, self.key(path)))

    def remove(self, path):
        with self.db:
            self.db.execute("DELETE FROM books WHERE path=?", (self.key(path),))

    def relocate_paths(self, changes):
        """Atomically re-key existing document metadata after a filesystem move.

        All path-based tables (including bookmarks, highlights, OCR, EPUB, PDF
        and reading options) migrate together. A stable book_id is retained.
        Cover cache records are invalidated: their image filenames depend on path.
        changes may also contain files not yet registered in books.
        """
        moves = [(self.key(old), self.key(new)) for old, new in changes if self.key(old) != self.key(new)]
        if not moves:
            return
        origins = [old for old, _ in moves]
        targets = [new for _, new in moves]
        if len(set(origins)) != len(origins) or len(set(targets)) != len(targets):
            raise ValueError('Operação duplicada de movimentação de arquivos.')
        children = ('bookmarks', 'highlights', 'reading_options',
                    'continuous_position', 'image_preferences', 'epub_locations',
                    'epub_legacy', 'typography', 'appearance', 'pdf_modes', 'ocr_pages')
        # Detect obsolete registrations. FolderManager guarantees the target
        # path was physically empty before the move; this detects only DB
        # metadata, not an existing on-disk file. Both old and new metadata
        # are retained: the active book keeps its identity, and the stale
        # destination is archived as JSON for recovery if needed.
        collisions = [new for new in targets if new not in origins and
            self.db.execute('SELECT 1 FROM books WHERE path=?', (new,)).fetchone()]
        # defer_foreign_keys avoids transient parent/child mismatch while the
        # path-based legacy schema is updated; FK consistency is checked at COMMIT.
        with self.db:
            # BEGIN before setting defer_foreign_keys. The orphan archive
            # performs the first INSERT and would otherwise reset deferral.
            if not self.db.in_transaction:
                self.db.execute('BEGIN')
            self.db.execute('PRAGMA defer_foreign_keys = ON')
            for path in collisions:
                snapshot = {}
                for table in ('books', *children, 'cover_cache'):
                    rows = self.db.execute(f'SELECT * FROM {table} WHERE path=?', (path,)).fetchall()
                    snapshot[table] = [dict(row) for row in rows]
                self.db.execute(
                    'INSERT INTO orphaned_book_records(original_path,snapshot) VALUES(?,?)',
                    (path, json.dumps(snapshot, ensure_ascii=False)))
                # ON DELETE CASCADE covers all child metadata; the snapshot
                # above means nothing is lost when the stale path is reused.
                self.db.execute('DELETE FROM books WHERE path=?', (path,))
            for old, new in moves:
                self.db.execute('UPDATE books SET path=? WHERE path=?', (new, old))
                for table in children:
                    self.db.execute(f'UPDATE {table} SET path=? WHERE path=?', (new, old))
                self.db.execute('DELETE FROM cover_cache WHERE path IN (?,?)', (old, new))
            errors = self.db.execute('PRAGMA foreign_key_check').fetchall()
            if errors:
                raise sqlite3.IntegrityError('A migração do histórico violaria as relações do banco.')
