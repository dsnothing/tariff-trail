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
