"""Verificação segura do candidato de instalador sem requerer PySide6 no Linux."""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from reader_comix.formats.bundled_tools import app_tools_candidates


class BundledToolPathsTests(unittest.TestCase):
    def test_tesseract_and_sevenzip_are_under_distribution_root(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            tesseract, = app_tools_candidates('tesseract', root=root)
            sevenzip, = app_tools_candidates('sevenzip', root=root)
            self.assertEqual(tesseract, root / 'tools' / 'Tesseract-OCR' / 'tesseract.exe')
            self.assertEqual(sevenzip, root / 'tools' / '7-Zip' / '7z.exe')
            self.assertTrue(tesseract.is_relative_to(root))
            self.assertTrue(sevenzip.is_relative_to(root))

    def test_does_not_guess_python_interpreter_folder(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temp:
            executable = str(Path(temp) / 'python.exe')
            with patch.object(sys, 'executable', executable), patch.object(sys, 'frozen', False, create=True):
                self.assertEqual(app_tools_candidates('tesseract'), ())

    def test_unknown_family_is_rejected(self):
        with self.assertRaises(ValueError):
            app_tools_candidates('unknown', root=Path('C:/my-app'))


class PackagingContractsTests(unittest.TestCase):
    def test_runtime_is_isolated_and_source_files_are_shipped(self):
        stage = (ROOT / 'packaging/windows/stage.py').read_text('utf-8')
        self.assertIn('python312._pth', stage)
        self.assertIn("ROOT / 'main.py'", stage)
        self.assertIn("ROOT / 'reader_comix'", stage)
        self.assertIn("'--require-hashes'", stage)

    def test_installer_is_per_user_and_does_not_delete_library(self):
        script = (ROOT / 'packaging/windows/setup.nsi').read_text('utf-8')
        self.assertIn('RequestExecutionLevel user', script)
        self.assertIn('$LOCALAPPDATA', script)
        self.assertIn('ReaderComiX.exe', script)
        self.assertIn('uninstall-files.nsh', script)
        self.assertNotIn('RMDir /r', script)

    def test_nsis_uses_windows_separators_for_staged_inputs(self):
        script = (ROOT / 'packaging/windows/setup.nsi').read_text('utf-8-sig')
        self.assertIn(r'File /r "${BUILD}\payload\*"', script)
        self.assertIn(r'!include "${BUILD}\uninstall-files.nsh"', script)

    def test_build_includes_both_auxiliary_tools(self):
        stage = (ROOT / 'packaging/windows/stage.py').read_text('utf-8')
        for filename in ('tesseract.exe', '7z.exe', '7z.dll', 'por.traineddata',
                         'eng.traineddata', 'AVISOS_DISTRIBUICAO.md'):
            self.assertIn(filename, stage)

    def test_verify_bundle_is_explicit_and_noninteractive(self):
        entry = (ROOT / 'main.py').read_text('utf-8')
        check = (ROOT / 'reader_comix' / 'release_checks.py').read_text('utf-8')
        self.assertIn("['--verify-bundle']", entry)
        self.assertNotIn('QApplication(', check)
        self.assertNotIn('DriveSession(', check)
        workflow = (ROOT / '.github/workflows/windows-pr2-installer.yml').read_text('utf-8')
        self.assertIn('verify_bundle_windows.ps1', workflow)

    def test_public_build_does_not_bake_auth_files(self):
        stage = (ROOT / 'packaging/windows/stage.py').read_text('utf-8')
        for private in ('credentials.json', 'token.json', 'client_secret'):
            self.assertNotIn(private, stage)
        workflow = (ROOT / '.github/workflows/windows-pr2-installer.yml').read_text('utf-8')
        self.assertIn('workflow_dispatch:', workflow)
        self.assertIn('needs: build', workflow)
        self.assertIn('payload_manifest.py verify', workflow)
        self.assertIn('--source-commit $env:GITHUB_SHA', workflow)
        self.assertNotIn('gh release create', workflow)
        self.assertNotIn('contents: write', workflow)
        self.assertIn("  push:\n    branches: ['dev/rc008-quality']\n", workflow)
        self.assertEqual(workflow.count("  push:"), 1)
        self.assertIn("tools/audit_distribution.py", workflow)
        self.assertNotIn("pull_request:", workflow)

    def test_single_installer_and_optional_desktop_shortcut(self):
        stage = (ROOT / 'packaging/windows/stage.py').read_text('utf-8')
        nsis = (ROOT / 'packaging/windows/setup.nsi').read_text('utf-8-sig')
        workflow = (ROOT / '.github/workflows/windows-pr2-installer.yml').read_text('utf-8')
        self.assertNotIn('make_archive', stage)
        self.assertNotIn('Portable.zip', stage + workflow)
        self.assertIn('release/ReaderComiX-${{ steps.version.outputs.value }}-Setup.exe', workflow)
        self.assertIn('release/SHA256SUMS.txt', workflow)
        self.assertIn('release/payload-manifest.json', workflow)
        self.assertIn('build_launcher(', stage)
        self.assertNotIn("HERE / 'ReaderComiX.exe'", stage)
        self.assertIn('Section /o "Criar atalho na área de trabalho"', nsis)
        self.assertIn('SectionIn RO', nsis)
        self.assertIn('CreateShortcut "${DESKTOP_LINK}"', nsis)
        self.assertIn('Delete "${DESKTOP_LINK}"', nsis)
        self.assertIn('/DESKTOP=1', workflow)

    def test_gitignore_allows_required_build_and_test_files(self):
        data = (ROOT / '.gitignore').read_text('utf-8')
        for filename in ('!BASELINE_TESTES_LEGADOS.zip',
                         '!samples/CBZ_drive_remoto_PR2_4.cbz',
                         '!samples/PDF_misto_PR2_passo3B.pdf'):
            self.assertIn(filename, data)


if __name__ == '__main__':
    unittest.main()
