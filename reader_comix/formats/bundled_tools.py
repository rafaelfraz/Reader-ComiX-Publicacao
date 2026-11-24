"""Locais de ferramentas auxiliares fornecidas com uma distribuição Windows.

Não faz download, não modifica PATH ou instalações de terceiros. Um EXE
PyInstaller --onedir instala ferramentas opcionais em <app>/tools/.
"""
from __future__ import annotations

from pathlib import Path
import sys


def app_tools_candidates(tool: str, *, root: Path | None = None) -> tuple[Path, ...]:
    """Retorna caminhos propostos, não necessariamente existentes.

    Fora do app congelado, não adivinha um executável pela pasta do Python.
    O parâmetro root é exclusivo para testes e distribuições supervisionadas.
    """
    if root is None:
        runtime = Path(sys.executable).resolve().parent
        if getattr(sys, 'frozen', False):
            root = runtime
        elif runtime.name == 'runtime' and (runtime.parent / 'ReaderComiX.exe').is_file():
            root = runtime.parent
        else:
            return ()
    base = Path(root) / 'tools'
    if tool == 'tesseract':
        return (base / 'Tesseract-OCR' / 'tesseract.exe',)
    if tool == 'sevenzip':
        return (base / '7-Zip' / '7z.exe',)
    raise ValueError(f'Ferramenta desconhecida: {tool}')
