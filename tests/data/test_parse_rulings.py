import hashlib
import pytest
from data.hts_table import load_table
from data.scripts.parse_rulings import parse_ruling, product_facts, Drop
from data.scripts.build_eval_cases import make_case

DESCRIPTION = "The submitted men's T-shirt is constructed of 100 percent cotton knitted fabric. It has short sleeves, a crew neckline, a hemmed bottom and no pockets."


def raw(text=None):
    return dict(text=text or ('CATEGORY: Classification\r\rMs. Broker\r123 Example Road\r\rDear Ms. Broker:\r\r'+DESCRIPTION+'\r\rThe applicable subheading will be 6109.10.0012. The rate is 16.5 percent ad valorem.'),
                rulingNumber='N999999', rulingDate='2024-12-31T00:00:00', tariffs='6109.10.0012', subject='Test')


def test_ny_only_facts_and_raw_hash():
    source = raw(); record = parse_ruling(source)
    assert record['facts_text'] == DESCRIPTION
    assert 'Broker' not in record['facts_text']
    assert record['tariff_numbers'] == ['6109.10.0012']
    assert record['sha256'] == hashlib.sha256(source['text'].encode()).hexdigest()
    assert record['multi_item'] is False


@pytest.mark.parametrize('separator', ['ISSUE:', 'ISSUE'])
@pytest.mark.parametrize('facts_header', ['FACTS:', 'FACTS'])
def test_headquarters_facts_section(separator, facts_header):
    text = 'CATEGORY: Classification\n'+facts_header+'\n'+DESCRIPTION+'\n'+separator+'\nWhich code?\nLAW AND ANALYSIS:\n6109.10.0012\nHOLDING:\nAnswer'
    assert parse_ruling(raw(text))['facts_text'] == DESCRIPTION


@pytest.mark.parametrize('cue', ['The applicable subheading', 'This is classified', 'The classification of the item', 'HOLDING', 'LAW AND ANALYSIS'])
def test_answer_cues_cut_from_sentence(cue):
    assert product_facts('Dear Sir:\n\n'+DESCRIPTION+' '+cue+' is 6109.10.0012.') == DESCRIPTION


def test_drop_instead_of_leaking_numeric_heading():
    with pytest.raises(Drop, match='residual_leakage'):
        product_facts('Dear Sir:\n\n'+DESCRIPTION+' Item 6109 is blue.')


def test_multiple_products_same_code_are_excluded():
    source = raw(); source['text'] = source['text'].replace(DESCRIPTION, 'Two styles of shirts are submitted. '+DESCRIPTION)
    assert parse_ruling(source)['multi_item']


def test_time_split_boundary_and_current_code():
    table = load_table(); record = parse_ruling(raw())
    case, reason = make_case(record,table)
    assert reason is None and case.split == 'dev'
    record['date'] = '2025-01-01'
    assert make_case(record,table)[0].split == 'test'
    record['tariff_numbers'] = ['6109.10.9999']
    assert make_case(record,table)[1] == 'code_not_current'


def test_no_salutation_or_facts_boundary_drops():
    with pytest.raises(Drop, match='no_facts_boundary'):
        parse_ruling(raw('CATEGORY: Classification\n'+DESCRIPTION))


def test_flattened_current_ruling_with_inline_salutation():
    source = raw('CATEGORY: Classification    Ms. Broker    Dear Ms. Broker,    '+DESCRIPTION+'    The applicable subheading is 6109.10.0012.')
    assert parse_ruling(source)['facts_text'] == DESCRIPTION


def test_flattened_headquarters_sections():
    source = raw('CATEGORY: Classification    Dear Mr. Broker:    FACTS: '+DESCRIPTION+'    ISSUE: Which code? LAW AND ANALYSIS: Legal reasoning HOLDING: Answer')
    assert parse_ruling(source)['facts_text'] == DESCRIPTION
