"""Entrada do Reader Comix. Validar a linha de comando antes de carregar Qt."""
import os
from pathlib import Path
import sys

HELP = """Reader Comix
Uso: python main.py [ação]

Sem argumentos                     Abrir o leitor
-h, --help                         Mostrar esta ajuda
--version                          Exibir a versão
--diagnose CAMINHO.zip             Criar diagnóstico sem substituir arquivos
--verify-bundle [--headless]       Verificar o pacote instalado
--selftest [--headless]            Executar verificações locais sem abrir janelas
--headless                         Com --verify-bundle ou --selftest, usa Qt offscreen

Saída: 0 sucesso, 1 falha de operação ou validação, 2 uso inválido."""


def parse_cli(args):
    """Exact grammar, without abbreviations or implicit positional arguments."""
    if not args:
        return 'gui', None
    if args in (['-h'], ['--help']):
        return 'help', None
    if args == ['--version']:
        return 'version', None
    if args in (['--selftest'], ['--headless', '--selftest'], ['--selftest', '--headless']):
        return 'selftest', True
    if args == ['--verify-bundle']:
        return 'verify', False
    if args in (['--headless', '--verify-bundle'], ['--verify-bundle', '--headless']):
        return 'verify', True
    if len(args) == 2 and args[0] == '--diagnose':
        path = args[1]
        if path.strip() and not path.startswith('-') and path.isprintable():
            return 'diagnose', path
    return 'invalid', None


def emit(stream, text):
    if stream is not None:
        try:
            print(text, file=stream)
        except UnicodeEncodeError:
            print(text.encode('ascii', 'backslashreplace').decode('ascii'), file=stream)


def run():
    action, value = parse_cli(sys.argv[1:])
    if action == 'invalid':
        if sys.stderr is None:
            from reader_comix.runtime_log import report_error
            report_error('CMX-STARTUP-001', ValueError())
        else:
            emit(sys.stderr, 'Argumentos inválidos. Consulte --help.')
        return 2
    if action == 'help':
        emit(sys.stdout, HELP)
        return 0
    if action == 'version':
        from reader_comix.__version__ import __version__
        emit(sys.stdout, __version__)
        return 0
    if action == 'diagnose':
        from reader_comix.runtime_log import export_diagnostics
        export_diagnostics(value)
        emit(sys.stdout, value)
        return 0
    if action == 'selftest':
        from reader_comix.selftest import run_selftest
        return run_selftest()
    if action == 'verify' and value:
        os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    if (Path(__file__).resolve().parent / '_cmx_sessions.pyd').is_file():
        os.environ.setdefault('CMX_SESSION_BACKEND', 'rust')
    if action == 'verify':
        from reader_comix.release_checks import verify_bundle
        if verify_bundle() != 0:
            raise RuntimeError('Bundle verification failed')
        return 0
    from reader_comix.runtime_log import configure_logging
    configure_logging()
    from reader_comix.legacy_app import main
    main()
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(run())
    except Exception as error:
        from reader_comix.runtime_log import failure
        code = 'CMX-STORAGE-001' if sys.argv[1:2] == ['--diagnose'] else 'CMX-STARTUP-001'
        message = failure(code, error)
        if sys.stderr is not None:
            emit(sys.stderr, message)
        elif not sys.argv[1:] and sys.platform == 'win32':
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, message, 'Reader.ComiX', 0x10)
        raise SystemExit(1)
