"""Isolated Reader restart probe for RC-010; also accepts the v2.1.1 source tree."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
from contextlib import closing
from unittest.mock import patch


def main():
    source, phase, filename, database, state = sys.argv[1:]
    source, filename, database, state = map(Path, (source, filename, database, state))
    source = source.resolve()
    sys.path.insert(0, str(source))
    from PySide6.QtWidgets import QApplication, QMessageBox
    from PySide6.QtCore import qVersion
    from PySide6.QtGui import QFontDatabase
    from PySide6.QtTest import QTest
    from reader_comix.legacy_app import Reader
    import reader_comix.legacy_app as impl

    assert Path(impl.__file__).resolve().is_relative_to(source)
    app = QApplication([])
    assert app.platformName() == os.environ["QT_QPA_PLATFORM"]
    reader = Reader(database)
    assert reader._backend == os.environ["CMX_SESSION_BACKEND"]
    reader.resize(1100, 800)
    original_hash = hashlib.sha256(filename.read_bytes()).hexdigest()
    try:
        with patch.object(QMessageBox, "warning", side_effect=AssertionError("Unexpected modal warning")), \
                patch.object(QMessageBox, "information", side_effect=AssertionError("Unexpected modal information")):
            reader.show()
            QTest.qWait(30)
            assert reader.open_book(str(filename))
            QTest.qWait(50)
            assert len(reader.book.pages) >= 2
            if phase == "write":
                assert reader.index == 0
                reader.move(1)
                assert reader.index == 1
                reader.set_zoom(1.25)
                reader.library.toggle_mark(filename, reader.index)
                reader.library.rename_mark(filename, reader.index, "QA RC-010")
                reader.capture_new_anchors()
                QTest.qWait(50)
                reader.save_progress()
            assert not reader.book.pixmap(reader.index).isNull()
            row = reader.library.get(filename)
            location = reader.library.epub_location(filename)
            marks = reader.library.named_marks(filename)
            def mark_target(mark):
                if filename.suffix != ".epub":
                    return mark["anchor"]
                anchor = json.loads(mark["anchor"])
                resolved = reader.book.resolve_anchor(anchor)
                assert resolved is not None and reader.index in reader.book.anchor_boxes(anchor)
                # Reopening legitimately upgrades the serialized legacy anchor.
                # Compare its resolved chapter and text range, not JSON bytes.
                return [anchor["href"], *resolved]
            snapshot = {
                "page": reader.index, "saved_page": row["page"], "total": row["total"],
                "book_id": row["book_id"], "fit": reader.fit, "scale": reader.scale,
                "marks": [{"id": m["id"], "page": m["page"], "name": m["name"], "target": mark_target(m)} for m in marks],
                "pdf_mode": list(reader.library.pdf_mode(filename)),
                "location": location, "sha256": original_hash,
            }
            assert snapshot["page"] == snapshot["saved_page"] == 1
            assert snapshot["book_id"] and snapshot["fit"] is False and snapshot["scale"] == 1.25
            assert len(marks) == 1 and marks[0]["page"] == 1 and marks[0]["name"] == "QA RC-010"
            if filename.suffix == ".epub":
                assert location and reader.book.resolve_location(location) == reader.index
                assert marks[0]["anchor"]
            if filename.suffix == ".pdf":
                assert snapshot["pdf_mode"] == [False, 1]
            if phase == "write":
                state.write_text(json.dumps(snapshot, ensure_ascii=False), encoding="utf-8")
            else:
                expected = json.loads(state.read_text(encoding="utf-8"))
                assert snapshot == expected, (snapshot, expected)
    finally:
        assert reader.close()
        QTest.qWait(30)
    assert hashlib.sha256(filename.read_bytes()).hexdigest() == original_hash
    with closing(sqlite3.connect(database)) as db:
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    print(json.dumps({"phase": phase, "format": filename.suffix, "backend": reader._backend,
                      "qt": qVersion(), "qpa": app.platformName(), "fonts": len(QFontDatabase.families()),
                      "page": snapshot["page"], "total": snapshot["total"], "status": "pass"}))


if __name__ == "__main__":
    main()
