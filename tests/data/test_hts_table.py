from contracts.pack_api import TariffTable
from data.hts_table import load_table


def test_table():
    table = load_table()
    assert isinstance(table, TariffTable)
    assert table.effective_rate('6109.10.0012') == '16.5%'
    assert table.lineage('6109.10.0012')[2:4] == ["Men\'s or boys':", 'Other T-shirts:']
    assert table.get('6109.10.00.12').htsno == '6109.10.0012'
    assert table.get('9999.99.9999') is None
    assert table.get('bad') is None
    assert table.children('6109.10')
    assert all(len(r.htsno.replace('.', '')) == 10 for r in table.children('6109.10'))
    assert any(r.htsno == '6109.10.0012' for r in table.children('6109.10'))
    assert len({r.internal_id for r in table.rows}) == len(table.rows)


def test_snapshot_identity_survives_timestamps_and_copy(monkeypatch, tmp_path):
    import os
    import shutil
    from data import hts_table

    original = load_table().edition
    # copyfile intentionally does not preserve timestamps, like a fresh clone.
    for path in hts_table.RAW.glob('*.json'):
        shutil.copyfile(path, tmp_path / path.name)
    for path in tmp_path.glob('hts_ch*.json'):
        path.write_bytes(path.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n'))
    monkeypatch.setattr(hts_table, 'RAW', tmp_path)
    os.utime(tmp_path / 'hts_ch64.json', (1704067200, 1704067200))
    assert load_table().edition == original
    for chapters in (['61'], ['62'], ['64'], ['61', '62'], ['64', '61'], []):
        assert load_table(chapters).edition == original
    assert 'content-addressed snapshot sha256:' in original
    assert 'Revision 23' not in original


def test_snapshot_rejects_changed_unrequested_chapter(monkeypatch, tmp_path):
    import shutil
    import pytest
    from data import hts_table

    for path in hts_table.RAW.glob('*.json'):
        shutil.copyfile(path, tmp_path / path.name)
    monkeypatch.setattr(hts_table, 'RAW', tmp_path)
    path = tmp_path / 'hts_ch64.json'
    path.write_bytes(path.read_bytes() + b' ')
    with pytest.raises(ValueError, match='differs from tracked manifest'):
        load_table(['61', '62'])
