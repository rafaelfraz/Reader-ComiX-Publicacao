"""Entrada do Reader.ComiX e diagnóstico do pacote instalado."""
import sys
import os
from pathlib import Path

def run():
    if sys.argv[1:] == ['--version']:
        from reader_comix.__version__ import __version__
        print(__version__)
        return 0
    if sys.argv[1:2] == ['--diagnose']:
        if len(sys.argv) != 3:
            print('Uso: main.py --diagnose caminho.zip', file=sys.stderr)
            return 2
        from reader_comix.runtime_log import export_diagnostics
        print(export_diagnostics(sys.argv[2]))
        return 0
    if (Path(__file__).resolve().parent / '_cmx_sessions.pyd').is_file():
        os.environ.setdefault('CMX_SESSION_BACKEND', 'rust')
    if sys.argv[1:] == ['--verify-bundle']:
        from reader_comix.release_checks import verify_bundle
        return verify_bundle()
    from reader_comix.runtime_log import configure_logging
    configure_logging()
    from reader_comix.legacy_app import main
    main()

if __name__ == '__main__':
    try:
        raise SystemExit(run())
    except Exception:
        # pythonw has no console. Retain a local traceback for installation tests.
        import os
        import traceback
        if sys.platform != 'win32' or Path(sys.executable).name.lower() != 'pythonw.exe':
            raise
        report = Path(os.environ['LOCALAPPDATA']) / 'CMX' / 'erro-inicializacao.txt'
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(traceback.format_exc(), encoding='utf-8')
        if sys.argv[1:] != ['--verify-bundle']:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, f'Não foi possível abrir o Reader. Detalhes em {report}',
                                             'Reader.ComiX', 0x10)
        raise SystemExit(1)
