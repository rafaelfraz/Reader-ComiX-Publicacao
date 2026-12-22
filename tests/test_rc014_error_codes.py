"""RC-014: stable error catalog contract and negative tests.

No real exception message, path, account or network service is used. The raw
string below is a synthetic canary that must never reach a user-facing message
or a diagnostic detail.
"""
import ast
import json
from pathlib import Path

import pytest

from reader_comix import error_codes
from reader_comix.error_codes import (
    ALLOWED_CONTEXTS, catalog, describe, is_known, log_detail, user_message,
)

RAW = r"[Errno 13] Permission denied: 'C:\Users\ContaTeste\Documentos\segredo.pdf' ?token=abc"
EXPECTED_CODES = {
    'CMX-OPEN-001',
    'CMX-STORAGE-001',
    'CMX-RENDER-001',
    'CMX-NETWORK-001',
    'CMX-OCR-001',
    'CMX-STARTUP-001',
    'CMX-APPEARANCE-001',
}


def _assert_no_leak(text):
    assert 'ContaTeste' not in text
    assert 'segredo' not in text
    assert 'token=abc' not in text
    assert '\\' not in text and '/' not in text
    assert '?' not in text and '@' not in text
    assert 'Permission denied' not in text


def test_catalog_codes_and_existing_appearance_contract():
    assert set(catalog()) == EXPECTED_CODES
    assert is_known('CMX-APPEARANCE-001')
    assert not is_known('CMX-UNKNOWN-001')
    entry = catalog()['CMX-APPEARANCE-001']
    assert entry['code'] == 'CMX-APPEARANCE-001'
    assert entry['message'] == 'Não foi possível alterar a aparência (CMX-APPEARANCE-001).'
    assert entry['context'] == 'appearance'
    assert ALLOWED_CONTEXTS == {entry['context'] for entry in catalog().values()} | {'unspecified'}


def test_catalog_is_serializable_and_curated():
    snapshot = catalog()
    json.dumps(snapshot, ensure_ascii=False)
    for code, entry in snapshot.items():
        assert entry['code'] == code
        assert entry['title'] and entry['message']
        assert len(entry['message']) < 500
        assert entry['allowed_technical_detail']
        assert isinstance(entry['retry'], bool) and isinstance(entry['cancel'], bool)
        _assert_no_leak(entry['message'])
        _assert_no_leak(entry['allowed_technical_detail'])
        assert entry['cancel'] is True
        assert entry['retry'] is (code != 'CMX-STARTUP-001')


def test_describe_never_repeats_exception_text_or_sensitive_tokens():
    for code in sorted(EXPECTED_CODES):
        result = describe(code, RuntimeError(RAW), context='open')
        assert result['code'] == code
        assert result['message'] == catalog()[code]['message']
        assert result['log_detail'].startswith(code + ' RuntimeError context=')
        _assert_no_leak(result['message'])
        _assert_no_leak(result['log_detail'])
        assert user_message(code, OSError(RAW)) == result['message']
        detail = log_detail(code, OSError(RAW), 'storage')
        assert 'OSError' in detail and 'context=storage' in detail
        _assert_no_leak(detail)


def test_context_allowlist_fails_closed():
    result = describe('CMX-OPEN-001', ValueError(RAW),
                      context=r'C:\Users\ContaTeste\ Biblioteca')
    assert result['context'] == 'unspecified'
    assert result['log_detail'] == 'CMX-OPEN-001 ValueError context=unspecified'
    _assert_no_leak(result['log_detail'])
    assert describe('CMX-OPEN-001', context='OPEN')['context'] == 'open'
    assert describe('CMX-OPEN-001')['log_detail'] == 'CMX-OPEN-001 Exception context=unspecified'
    with pytest.raises(KeyError):
        describe('CMX-UNKNOWN-001', RuntimeError(RAW))


def test_catalog_module_has_no_gui_or_network_imports():
    tree = ast.parse(Path(error_codes.__file__).read_text(encoding='utf-8'))
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split('.')[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split('.')[0])
    assert roots <= {'dataclasses'}
