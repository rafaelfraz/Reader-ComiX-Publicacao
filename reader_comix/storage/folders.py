"""Safe, physical folder operations for the Reader.ComiX library.

The library root is user-selected; this module never edits source files outside
that root. Files are *moved*, not duplicated, and existing destinations never
get overwritten. A filesystem rename is rolled back if metadata migration fails.
"""
import os
from pathlib import Path


def visible_entries(root, current_directory, folders, files, search=''):
    """Pure Home visibility logic, independent from Qt.

    In normal navigation, show only direct children. A non-empty search
    deliberately searches the entire root, including books in subfolders.
    """
    root = Path(root)
    current_directory = Path(current_directory)
    query = search.strip().casefold()
    if query:
        shown_folders = [p for p in folders
            if query in str(Path(p).relative_to(root)).casefold()]
        shown_books = [p for p in files
            if query in (Path(p).stem + ' ' + str(Path(p).parent.relative_to(root))).casefold()]
    else:
        shown_folders = [p for p in folders if Path(p).parent == current_directory]
        parent = os.path.normcase(str(current_directory))
        shown_books = [p for p in files if os.path.normcase(os.path.dirname(p)) == parent]
    return shown_folders, shown_books


class FolderError(ValueError):
    """A safe, user-correctable folder operation error."""


class FolderManager:
    def __init__(self, library, root):
        self.library = library
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir():
            raise FolderError('A pasta principal da biblioteca não está disponível.')

    @staticmethod
    def valid_name(name):
        raw_name = str(name)
        name = raw_name.strip()
        if (raw_name != name or not name or name in ('.', '..') or len(name) > 120
                or name[-1] in ('.', ' ') or any(c in name for c in '/\\<>:"|?*')
                or any(ord(c) < 32 for c in name)
                or name.upper().split('.')[0] in {'CON', 'PRN', 'AUX', 'NUL',
                    *(f'COM{i}' for i in range(1, 10)), *(f'LPT{i}' for i in range(1, 10))}):
            raise FolderError('Use um nome de pasta válido, sem barras nem caracteres especiais do Windows.')
        return name

    def _inside(self, location, *, allow_root=True):
        requested = Path(location)
        if requested.is_symlink():
            raise FolderError('Atalhos e links simbólicos não podem ser administrados.')
        path = requested.resolve(strict=False)
        if not path.is_relative_to(self.root) or (not allow_root and path == self.root):
            raise FolderError('A operação deve permanecer dentro da biblioteca.')
        return path

    def folders(self):
        """Return all real subfolders, including empty ones, sorted by relative path."""
        found = []
        for directory, subdirs, _ in os.walk(self.root, followlinks=False):
            subdirs[:] = [name for name in subdirs
                          if not (Path(directory) / name).is_symlink()]
            for name in subdirs:
                found.append(Path(directory) / name)
        return sorted(found, key=lambda item: str(item.relative_to(self.root)).casefold())

    def create(self, parent, name):
        parent = self._inside(parent)
        if not parent.is_dir():
            raise FolderError('A pasta de destino não existe.')
        target = self._inside(parent / self.valid_name(name), allow_root=False)
        if target.exists():
            raise FolderError('Já existe uma pasta ou arquivo com esse nome.')
        target.mkdir(exist_ok=False)
        return target

    def delete_empty(self, directory):
        directory = self._inside(directory, allow_root=False)
        if not directory.is_dir():
            raise FolderError('A pasta não existe.')
        # rmdir never deletes contents. In particular, it will not erase books.
        try:
            directory.rmdir()
        except OSError as exc:
            raise FolderError('Só é possível excluir pastas vazias. Mova os arquivos antes.') from exc
        return True

    def _migrate_and_undo_on_error(self, source, destination, changes):
        os.rename(source, destination)
        try:
            self.library.relocate_paths(changes)
        except Exception as error:
            try:
                os.rename(destination, source)
            except OSError as recovery_error:
                raise RuntimeError('Falha no banco e na reversão do arquivo. '
                    'Não faça novas movimentações antes de recuperar o backup. '
                    f'Detalhes: {recovery_error}') from error
            raise

    def rename(self, directory, name):
        source = self._inside(directory, allow_root=False)
        if not source.is_dir():
            raise FolderError('A pasta não existe.')
        destination = self._inside(source.parent / self.valid_name(name), allow_root=False)
        if source == destination:
            return source
        if destination.exists():
            raise FolderError('Já existe uma pasta ou arquivo com esse nome.')
        changes = []
        for directory_path, dirs, filenames in os.walk(source, followlinks=False):
            dirs[:] = [name for name in dirs if not (Path(directory_path) / name).is_symlink()]
            for filename in filenames:
                old = Path(directory_path) / filename
                if old.is_symlink():
                    continue
                new = destination / old.relative_to(source)
                changes.append((old, new))
        self._migrate_and_undo_on_error(source, destination, changes)
        return destination

    def move_book(self, book_path, destination_folder):
        source = self._inside(book_path, allow_root=False)
        destination_folder = self._inside(destination_folder)
        if not source.is_file() or source.is_symlink():
            raise FolderError('O livro não foi encontrado.')
        if not destination_folder.is_dir():
            raise FolderError('A pasta de destino não existe.')
        target = self._inside(destination_folder / source.name, allow_root=False)
        if source == target:
            return source
        if target.exists():
            raise FolderError('Já existe um arquivo com esse nome no destino. Nada foi substituído.')
        self._migrate_and_undo_on_error(source, target, [(source, target)])
        return target
