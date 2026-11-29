"""Chapter 61 classification and conservative refusal regression tests."""
import json
from pathlib import Path
import pytest
from contracts.models import Fact, FactSet, FactConflict, Method, DecisionStatus as S
from contracts.pack_api import Pack
from data.hts_table import load_table
from packs.apparel_knit_61 import PACK
from packs.apparel_knit_61.legal import legal_refs

@pytest.fixture(scope='module')
def table():
    return load_table(['61'])


def facts(**changes):
    data = dict(fabric_construction='knit', garment_category='crew-neck t-shirt',
                intended_wearer='men', fibre_composition={'cotton':100},
                bottom_tightening=False, all_white=False, thermal=False,
                underwear=False, front_closure='none')
    data.update(changes)
    return FactSet(case_id='knit-test', facts={k:Fact(name=k,value=v,confidence=1,method=Method.HUMAN) for k,v in data.items() if v is not None})


def run(table, f):
    decisions = {}
    for spec in PACK.decision_map():
        d = PACK.node_functions()[spec.node_id](f, decisions, table)
        assert d.legal_refs
        assert d.answer in spec.answers or d.answer == 'UNKNOWN'
        decisions[spec.node_id] = d
    return PACK.final_code(f, decisions, table)[0], decisions


def test_protocol():
    assert isinstance(PACK, Pack)
    assert PACK.pack_id == 'apparel_knit_61'
    assert PACK.chapters == ['61']
    assert PACK.decision_map()[0].node_id == 'scope'
    assert {s.node_id for s in PACK.decision_map()} == set(PACK.node_functions())
    assert len({s.name for s in PACK.fact_specs()}) == len(PACK.fact_specs())

@pytest.mark.parametrize('wearer,category,expected', [
    ('men','t-shirt','6109.10.0012'), ('boys','t-shirt','6109.10.0014'),
    ('women','t-shirt','6109.10.0040'), ('girls','t-shirt','6109.10.0045'),
    ('men','tank top','6109.10.0018'), ('boys','tank top','6109.10.0023'),
    ('women','tank top','6109.10.0060'), ('girls','tank top','6109.10.0065'),
])
def test_cotton_tees(table,wearer,category,expected):
    assert run(table,facts(intended_wearer=wearer,garment_category=category))[0] == expected

@pytest.mark.parametrize('wearer,expected',[('men','6109.90.1007'),('boys','6109.90.1009'),('women','6109.90.1050'),('girls','6109.90.1060')])
def test_manmade_tees(table,wearer,expected):
    assert run(table,facts(intended_wearer=wearer,fibre_composition={'polyester':100}))[0] == expected

@pytest.mark.parametrize('changes,expected',[
    ({'thermal':True},'6109.10.0011'),
    ({'all_white':True,'special_white_tshirt':True},'6109.10.0004'),
    ({'all_white':True,'special_white_tshirt':False},'6109.10.0012'),
    ({'intended_wearer':'women','underwear':True},'6109.10.0037'),
    ({'thermal':True,'fibre_composition':{'polyester':100}},'6109.90.1047'),
    ({'intended_wearer':'women','thermal':True,'fibre_composition':{'polyester':100}},'6109.90.1075'),
])
def test_named_tee_lines(table,changes,expected):
    assert run(table,facts(**changes))[0] == expected

@pytest.mark.parametrize('name,node',[
    ('fabric_construction','scope'),('garment_category','scope'),
    ('fibre_composition','fibre'),('all_white','statistical_line'),
    ('thermal','statistical_line'),('bottom_tightening','subheading'),
    ('intended_wearer','statistical_line'),
])
def test_missing_never_defaults(table,name,node):
    code, ds = run(table,facts(**{name:None}))
    assert code is None
    assert ds[node].status == S.NEEDS_INFO
    assert name in ' '.join(ds[node].reasons)

@pytest.mark.parametrize('composition', [{}, {'cotton':50}, {'cotton':101,'polyester':-1}, {'unknown':100}])
def test_invalid_composition(table,composition):
    assert run(table,facts(fibre_composition=composition))[1]['fibre'].status == S.NEEDS_INFO

@pytest.mark.parametrize('construction,status',[('woven',S.OUT_OF_SCOPE),('nonwoven',S.OUT_OF_SCOPE),('mixed',S.CONFLICT)])
def test_construction(table,construction,status):
    code, ds = run(table,facts(fabric_construction=construction))
    assert code is None and ds['scope'].status == status
    if construction == 'woven': assert ds['scope'].reasons == ['woven: belongs to Chapter 62']


def test_woven_polo_conflict(table):
    assert run(table,facts(garment_category='woven polo'))[1]['scope'].status == S.CONFLICT

@pytest.mark.parametrize('name,node',[('fibre_composition','fibre'),('intended_wearer','garment_heading'),('all_white','statistical_line'),('bottom_tightening','subheading')])
def test_fact_conflicts(table,name,node):
    f = facts()
    f.conflicts.append(FactConflict(name=name,values=[f.facts[name]],explanation='Two supplier records disagree.'))
    code, ds = run(table,f)
    assert code is None and ds[node].status == S.CONFLICT


def test_closure_conflict(table):
    assert run(table,facts(front_closure='right_over_left'))[1]['wearer'].status == S.CONFLICT

@pytest.mark.parametrize('composition,expected',[({'cotton':60,'polyester':40},'cotton'),({'cotton':50,'polyester':50},'man_made')])
def test_shared_fibre_rule(table,composition,expected):
    assert run(table,facts(garment_category='sweatshirt',fibre_composition=composition))[1]['fibre'].answer == expected


def test_unisex_hoodie(table):
    code, ds = run(table,facts(garment_category='pullover hoodie',intended_wearer='unisex',
                             sweater_statistical_definition=False,knit_to_shape=False))
    assert ds['wearer'].answer == 'women_or_girls'
    # Adult/child is not required by the combined women's/girls' pullover line.
    assert 'Garments which cannot be identified' in ' '.join(r.excerpt for r in ds['wearer'].legal_refs)
    assert code is None  # Explicit age is still needed to rule out a child's playsuit.

@pytest.mark.parametrize('height,heading',[(86,'6111'),(85,'6111'),(87,'6109')])
def test_babies_body_height(table,height,heading):
    assert run(table,facts(body_height_cm=height))[1]['garment_heading'].answer == heading


def test_babies_size_range(table):
    _,ds = run(table,facts(garment_size_range='62-86 cm'))
    assert ds['garment_heading'].answer == '6111'
    assert ds['wearer'].answer == 'babies'

@pytest.mark.parametrize('wearer,expected',[('men','6105.10.0010'),('boys','6105.10.0030'),('women','6106.10.0010'),('girls','6106.10.0030')])
def test_shirts(table,wearer,expected):
    assert run(table,facts(garment_category='polo shirt',intended_wearer=wearer,stitches_per_2cm=24,
                          shirt_exclusions_absent=True,playsuit_part=False))[0] == expected


def test_shirt_low_stitch_count(table):
    assert run(table,facts(garment_category='polo shirt',stitches_per_2cm=19,shirt_exclusions_absent=True))[1]['subheading'].status == S.NEEDS_INFO

@pytest.mark.parametrize('wearer,expected',[('men','6110.20.2041'),('boys','6110.20.2044'),('women','6110.20.2046'),('girls','6110.20.2049')])
def test_sweatshirts(table,wearer,expected):
    assert run(table,facts(garment_category='sweatshirt',intended_wearer=wearer,
                          sweater_statistical_definition=False,playsuit_part=False))[0] == expected

@pytest.mark.parametrize('category,expected',[('dress','6104.42'),('trousers','6104.62'),('bathrobe','6108.91'),('scarf','6117.10'),('bodysuit','6114.20')])
def test_secondary_six_digit_coverage(table,category,expected):
    assert run(table,facts(garment_category=category,intended_wearer='women'))[1]['subheading'].answer == expected


def test_suits_hold(table):
    assert run(table,facts(garment_category='suit'))[1]['garment_heading'].status == S.NEEDS_INFO


def test_deterministic_and_no_mutation(table):
    f = facts()
    before = f.model_dump_json()
    assert run(table,f) == run(table,f)
    assert f.model_dump_json() == before


def test_legal_excerpts_from_source():
    for spec in PACK.decision_map():
        for r in legal_refs(spec.node_id):
            assert 'TODO' not in r.excerpt
            doc = r.source.split()[1]
            assert r.excerpt in (Path('data/raw/notes') / (doc+'.txt')).read_text(encoding='utf-8-sig')


def test_final_code_rejects_forgery(table):
    f = facts()
    _,ds = run(table,f)
    ds['statistical_line'].answer = '6109.10.9999'
    assert PACK.final_code(f,ds,table)[0] is None
    ds['statistical_line'].answer = '6106.10.0010'
    assert PACK.final_code(f,ds,table)[0] is None


def test_real_dev_cases(table):
    path = Path(__file__).with_name('cases_61.jsonl')
    cases = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    assert len(cases) == 20
    matches = 0
    held = {'N003181','N014139','N015970','N020089','N043340','N075297','N108927'}
    for case in cases:
        assert case['split'] == 'dev'
        f = FactSet.model_validate(case['facts'])
        code, ds = run(table,f)
        if case['ruling_no'] in held:
            assert code is None
            assert any(d.status == S.NEEDS_INFO for d in ds.values())
        else:
            assert code == case['expected_hts'], case['ruling_no']
            matches += 1
    assert matches == 13  # Selected DEV cases, not a held-out accuracy estimate.

@pytest.mark.parametrize('composition,wearer,expected',[
    ({'polyester':100},'men','6105.20.2010'),
    ({'polyester':77,'wool':23},'men','6105.20.1000'),
    ({'polyester':78,'wool':22},'women','6106.20.2010'),
    ({'polyester':77,'wool':23},'women','6106.20.1010'),
    ({'wool':100},'men','6105.90.1000'),
    ({'wool':100},'women','6106.90.1010'),
    ({'silk':100},'women','6106.90.1500'),
])
def test_shirt_fibre_thresholds(table,composition,wearer,expected):
    assert run(table,facts(garment_category='shirt',fibre_composition=composition,
                          intended_wearer=wearer,shirt_exclusions_absent=True,
                          stitches_per_2cm=22))[0] == expected

@pytest.mark.parametrize('composition,leather,shape,expected',[
    ({'cotton':100},0,False,'6110.20.2069'),
    ({'cotton':100},0,True,'6110.20.2067'),
    ({'cotton':64,'flax':36},0,False,'6110.20.1029'),
    ({'polyester':100},0,False,'6110.30.3053'),
    ({'polyester':77,'wool':23},0,False,'6110.30.1550'),
    ({'polyester':70,'silk':30},0,True,'6110.30.2051'),
    ({'polyester':100},25,False,'6110.30.1050'),
])
def test_pullover_thresholds(table,composition,leather,shape,expected):
    assert run(table,facts(garment_category='pullover',fibre_composition=composition,
                          leather_weight_pct=leather,sweater_statistical_definition=False,
                          knit_to_shape=shape))[0] == expected

@pytest.mark.parametrize('changes,name',[
    ({'garment_category':'pullover'},'sweater_statistical_definition'),
    ({'garment_category':'pullover','sweater_statistical_definition':False},'knit_to_shape'),
    ({'garment_category':'pullover','fibre_composition':{'polyester':100}},'leather_weight_pct'),
    ({'garment_category':'shirt'},'shirt_exclusions_absent'),
    ({'garment_category':'shirt','shirt_exclusions_absent':True},'stitches_per_2cm'),
    ({'all_white':True},'special_white_tshirt'),
])
def test_named_distinctions_require_evidence(table,changes,name):
    code,ds=run(table,facts(**changes))
    assert code is None
    assert name in ' '.join(r for d in ds.values() for r in d.reasons)


def test_babies_before_coated_fabric(table):
    assert run(table,facts(body_height_cm=80,coated_fabric_heading='5903'))[1]['garment_heading'].answer == '6111'

@pytest.mark.parametrize('category,extra,expected',[
    ('sock',{'graduated_compression':False},'6115.95'),
    ('glove',{'plastic_rubber_coated':False},'6116.92'),
    ('glove',{'plastic_rubber_coated':True},'6116.10'),
    ('briefs',{},'6107.11'),
    ('slip',{'intended_wearer':'women'},'6108.19'),
])
def test_additional_six_digit_branches(table,category,extra,expected):
    assert run(table,facts(garment_category=category,**extra))[1]['subheading'].answer == expected


def test_no_network_or_llm_imports():
    import ast
    root=Path('packs/apparel_knit_61')
    for path in root.glob('*.py'):
        tree=ast.parse(path.read_text(encoding='utf-8-sig'))
        imports=[n.module or '' for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)]
        imports += [a.name for n in ast.walk(tree) if isinstance(n,ast.Import) for a in n.names]
        assert not any(name.split('.')[0] in {'requests','httpx','urllib','socket','openai','anthropic','google','engine'} for name in imports)

@pytest.mark.parametrize('category,wearer,expected', [('overcoat','men','6101.90'),('overcoat','women','6102.90'),('bodysuit','women','6114.90')])
def test_wool_secondary_subheadings(table,category,wearer,expected):
    assert run(table,facts(garment_category=category,intended_wearer=wearer,fibre_composition={'wool':100}))[1]['subheading'].answer == expected
