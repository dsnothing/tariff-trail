"""Conservative, deterministic Chapter 61 decisions; no extraction or network I/O."""
from __future__ import annotations

import math
from functools import cached_property
import re
from contracts import normalize_hts
from contracts.models import (DecisionNodeSpec, DecisionResult, DecisionStatus as S,
                              FactSet, FactSpec, LegalRef, Method, TEXTILE_FACTS)
from .legal import legal_refs
from packs._textile_common.rules import chief_fibre, wearer_rule, FIBRE_GROUP

TODO = 'TODO: verify against data/raw/notes'
NODES = ['scope', 'garment_heading', 'wearer', 'fibre', 'subheading', 'statistical_line']
EXTRA = [
    ('body_height_cm', 'number', 'Maximum intended body height in cm; babies means at most 86 cm.'),
    ('all_white', 'bool', 'Entire garment is white.'),
    ('special_white_tshirt', 'bool', 'Meets EVERY construction condition in HTS 6109.10.0004, including no pockets, trim or embroidery.'),
    ('thermal', 'bool', 'Garment is a thermal undershirt.'),
    ('underwear', 'bool', 'Garment is designed as underwear.'),
    ('knit_to_shape', 'bool', 'Meets Chapter 61 statistical note 6; do not infer from knit fabric.'),
    ('playsuit_part', 'bool', 'Imported as part of a playsuit.'),
    ('leather_weight_pct', 'number', 'Leather share by weight of the garment, including zero if absent.'),
    ('stitches_per_2cm', 'number', 'Average stitches per linear 2 cm in BOTH directions, minimum, counted over at least 10 by 10 cm.'),
    ('shirt_exclusions_absent', 'bool', 'No pockets below waist, ribbed waistband or other bottom tightening; not sleeveless for men.'),
    ('sweater_statistical_definition', 'bool', 'Meets Chapter 61 statistical definition of sweater; category name alone is insufficient.'),
    ('graduated_compression', 'bool', 'Graduated compression hosiery, not simply a tight fit.'),
    ('plastic_rubber_coated', 'bool', 'Gloves impregnated, coated, covered or laminated with plastics or rubber.'),
    ('bottom_tightening', 'bool', 'Drawstring, ribbed waistband or other tightening at the bottom; excludes heading 6109.'),
    ('coated_fabric_heading', 'text', '5903, 5906 or 5907 if garment fabric belongs to those headings; none if ruled out.'),
]


def value(facts, name):
    fact = facts.facts.get(name)
    return fact.value if fact else None


def ref(source='HTSUS Chapter 61 notes', table=None, excerpt=TODO):
    return LegalRef(source=source, edition=table.edition if table else 'Unverified notes',
                    excerpt=excerpt, url='https://hts.usitc.gov/')


def result(node, answer='UNKNOWN', status=S.DECIDED, reasons=None, used=(), refs=None, confidence=.9, alternatives=None):
    return DecisionResult(node_id=node, answer=answer, status=status, method=Method.RULE,
                          reasons=reasons or [], facts_used=list(used), legal_refs=refs or legal_refs(node),
                          confidence=(min(confidence, .6) if any('TODO:' in r.excerpt for r in (refs or legal_refs(node))) else confidence) if status == S.DECIDED else 0,
                          alternatives=alternatives or {})


class Hold(Exception):
    def __init__(self, name):
        self.name = name


def require(facts, name, used):
    used.add(name)
    v = value(facts, name)
    if v is None or v == 'unknown':
        raise Hold(name)
    expected = next((t for n,t,_ in EXTRA if n == name), None)
    if expected == 'bool' and type(v) is not bool: raise Hold(name)
    if expected == 'number' and (type(v) not in (int,float) or not math.isfinite(v) or v < 0): raise Hold(name)
    return v


def babies(facts):
    height = value(facts, 'body_height_cm')
    if isinstance(height, (int, float)) and 0 < height <= 86:
        return True
    # Only explicit centimetre sizes establish the legal body-height boundary.
    size = str(value(facts, 'garment_size_range') or '').lower()
    numbers = re.findall(r'\d+(?:\.\d+)?', size)
    return bool('cm' in size and numbers and 0 < max(map(float, numbers)) <= 86)


def wearer(facts):
    return wearer_rule(value(facts, 'intended_wearer'), value(facts, 'front_closure'), babies(facts))


def category(facts):
    return str(value(facts, 'garment_category') or '').lower().replace('t shirt', 't-shirt').replace('tee', 't-shirt')


def group(facts):
    return chief_fibre(value(facts, 'fibre_composition')).group


def shares(facts, names):
    return sum(float(v) for k, v in value(facts, 'fibre_composition').items() if k.strip().lower() in names)


def wool(facts):
    return shares(facts, {k for k, v in FIBRE_GROUP.items() if v == 'wool'})


def sex(facts):
    return wearer(facts).answer == 'men_or_boys'


def age(facts, used):
    w = value(facts, 'intended_wearer')
    used.add('intended_wearer')
    if w in ('men', 'women'):
        return 'adult'
    if w in ('boys', 'girls'):
        return 'child'
    raise Hold('intended_wearer')


def heading(facts, used):
    c = require(facts, 'garment_category', used)
    c = category(facts)
    used.update(['intended_wearer', 'front_closure', 'garment_size_range', 'body_height_cm', 'coated_fabric_heading'])
    if wearer(facts).answer == 'babies':
        return '6111'
    if value(facts, 'coated_fabric_heading') in ('5903', '5906', '5907'):
        return '6113'
    if (re.search(r'\bsuits?\b', c) or 'ensemble' in c) and not any(x in c for x in ('swimsuit', 'swim suit')):
        raise Hold('set_components_and_legal_review')
    if any(x in c for x in ('t-shirt', 'tank top', 'singlet', 'undershirt')): return '6109'
    if any(x in c for x in ('sweater', 'pullover', 'hoodie', 'sweatshirt', 'cardigan', 'vest', 'waistcoat')): return '6110'
    if any(x in c for x in ('overcoat', 'anorak', 'windbreaker', 'cloak', 'cape', 'ski jacket')): return '6101' if sex(facts) else '6102'
    if any(x in c for x in ('pajama', 'pyjama', 'nightshirt', 'nightdress', 'bathrobe', 'brief', 'panties', 'underpants', 'petticoat', 'slip')): return '6107' if sex(facts) else '6108'
    if any(x in c for x in ('shirt', 'blouse', 'polo')): return '6105' if sex(facts) else '6106'
    if any(x in c for x in ('trousers', 'pants', 'shorts', 'blazer', 'dress', 'skirt', 'overalls')): return '6103' if sex(facts) else '6104'
    if any(x in c for x in ('swim', 'bathing')): return '6112'
    if any(x in c for x in ('sock', 'hosiery', 'pantyhose', 'tights', 'stocking')): return '6115'
    if any(x in c for x in ('glove', 'mitten', 'mitt')): return '6116'
    if any(x in c for x in ('scarf', 'scarves', 'shawl', 'muffler', 'veil', 'accessory', 'garment part')): return '6117'
    if c in ('other garment', 'bodysuit', 'leotard'): return '6114'
    raise Hold('garment_category')


def subcode(facts, h, used):
    g, c = group(facts), category(facts)
    used.add('fibre_composition')
    if h in ('6105', '6106'):
        if require(facts, 'shirt_exclusions_absent', used) is not True: raise Hold('garment_category')
        if require(facts, 'stitches_per_2cm', used) < 20: raise Hold('garment_category')
        return h + ('.10' if g == 'cotton' else ('.20' if h == '6105' else '.20') if g == 'man_made' else '.90')
    if h == '6109':
        if require(facts, 'bottom_tightening', used): raise Hold('garment_category')
        return h + ('.10' if g == 'cotton' else '.90')
    if h == '6110':
        if g == 'wool':
            cashmere = shares(facts, {'cashmere'})
            raw_wool = shares(facts, {'wool', 'merino'})
            return h + ('.12' if cashmere > 50 else '.11' if raw_wool > 50 else '.19')
        return h + {'cotton': '.20', 'man_made': '.30'}.get(g, '.90')
    if h in ('6101', '6102'): return h + {'cotton': '.20', 'man_made': '.30'}.get(g, '.90')
    if h == '6111': return h + {'cotton': '.20', 'man_made': '.30' if synthetic(facts, used) else '.90'}.get(g, '.90')
    if h == '6113': return '6113.00'
    if h == '6114': return h + {'cotton': '.20', 'man_made': '.30'}.get(g, '.90')
    if h == '6117': return h + ('.10' if any(x in c for x in ('scarf', 'scarves', 'shawl', 'muffler', 'veil')) else '.90' if 'part' in c else '.80')
    if h in ('6103', '6104'):
        if any(x in c for x in ('blazer', 'jacket')): base = '3'
        elif 'dress' in c: base = '4'
        elif 'skirt' in c: base = '5'
        else: base = '4' if h == '6103' else '6'
        fibre = {'wool': '1', 'cotton': '2', 'man_made': '3' if synthetic(facts, used) else '4' if base == '4' and h == '6104' else '9'}.get(g, '9')
        return h + '.' + base + fibre
    if h in ('6107', '6108'):
        base = ('1' if any(x in c for x in ('underpants', 'brief')) else '2' if any(x in c for x in ('pajama', 'pyjama', 'nightshirt')) else '9') if h == '6107' else ('1' if any(x in c for x in ('slip', 'petticoat')) else '2' if any(x in c for x in ('brief', 'panties')) else '3' if any(x in c for x in ('pajama', 'pyjama', 'nightdress')) else '9')
        if h == '6108' and base == '1': return h + ('.11' if g == 'man_made' else '.19')
        if h == '6107' and base == '9': return h + ('.91' if g == 'cotton' else '.99')
        return h + '.' + base + ('1' if g == 'cotton' else '2' if g == 'man_made' else '9')
    if h == '6112':
        if 'swim' in c or 'bathing' in c: return h + ('.31' if synthetic(facts, used) else '.39') if sex(facts) else h + ('.41' if synthetic(facts, used) else '.49')
    if h == '6115':
        if require(facts, 'graduated_compression', used): return h + '.10'
        if 'sock' in c: return h + {'wool': '.94', 'cotton': '.95', 'man_made': '.96' if synthetic(facts, used) else '.99'}.get(g, '.99')
    if h == '6116':
        if require(facts, 'plastic_rubber_coated', used): return h + '.10'
        return h + {'wool': '.91', 'cotton': '.92', 'man_made': '.93' if synthetic(facts, used) else '.99'}.get(g, '.99')
    raise Hold('specialized_heading_details')


def synthetic(facts, used):
    used.add('fibre_composition')
    comp = value(facts, 'fibre_composition') or {}
    syn = sum(v for k, v in comp.items() if FIBRE_GROUP.get(k.lower()) == 'synthetic')
    art = sum(v for k, v in comp.items() if FIBRE_GROUP.get(k.lower()) == 'artificial')
    return syn > art


def linecode(facts, sub, used):
    h, g, c, male = sub[:4], group(facts), category(facts), sex(facts)
    if h in ('6105', '6106'):
        if g == 'cotton': prefix = sub + '.00'
        elif g == 'man_made': prefix = sub + ('.10' if wool(facts) >= 23 else '.20')
        elif g == 'wool': prefix = sub + '.10'
        elif g == 'silk' and shares(facts, {'silk'}) >= 70: return sub + ('.4000' if h == '6105' else '.1500')
        else: raise Hold('textile_restraint_category')
        if h == '6105' and prefix in ('6105.20.10', '6105.90.10'): return prefix + '00'
        adult = age(facts, used) == 'adult'
        if adult: return prefix + '10'
        if h == '6106' and prefix in ('6106.20.10', '6106.90.10'): return prefix + '20'
        return prefix + ('20' if require(facts, 'playsuit_part', used) else '30')
    if h == '6109':
        thermal = require(facts, 'thermal', used)
        if g == 'cotton':
            prefix = '6109.10.00'
            if male:
                if thermal: return prefix + '11'
                white = require(facts, 'all_white', used)
                if 't-shirt' in c:
                    if white and require(facts, 'special_white_tshirt', used): return prefix + '04'
                    return prefix + ('12' if age(facts, used) == 'adult' else '14')
                if 'singlet' in c and white: raise Hold('white_singlet_without_trim')
                if 'tank' in c or 'singlet' in c: return prefix + ('18' if age(facts, used) == 'adult' else '23')
                raise Hold('garment_category')
            if require(facts, 'underwear', used): return prefix + '37'
            a = age(facts, used) == 'adult'
            if 't-shirt' in c: return prefix + ('40' if a else '45')
            if 'tank' in c: return prefix + ('60' if a else '65')
            raise Hold('garment_category')
        if g == 'man_made':
            prefix = '6109.90.10'
            if thermal: return prefix + ('47' if male else '75')
            a = age(facts, used) == 'adult'
            if 't-shirt' in c: return prefix + (('07' if a else '09') if male else ('50' if a else '60'))
            if 'tank' in c or 'singlet' in c: return prefix + (('13' if a else '25') if male else ('65' if a else '70'))
        raise Hold('specialized_fibre_line')
    if h == '6110':
        if g == 'cotton':
            prefix = sub + ('.10' if shares(facts, {'flax', 'linen'}) >= 36 else '.20')
        elif g == 'man_made':
            leather = require(facts, 'leather_weight_pct', used)
            prefix = sub + ('.10' if leather >= 25 else '.15' if wool(facts) >= 23 else '.20' if shares(facts, {'silk'}) >= 30 else '.30')
        else: raise Hold('specialized_fibre_line')
        common = prefix in ('6110.20.20', '6110.30.30')
        if common:
            w = value(facts, 'intended_wearer')
            used.add('intended_wearer')
            if w not in ('men', 'women') and require(facts, 'playsuit_part', used): return prefix + '05'
        sweater = require(facts, 'sweater_statistical_definition', used)
        if sweater:
            a = age(facts, used) == 'adult'
            if common: return prefix + (('10' if a else '15') if male else ('20' if a else '25'))
            return prefix + ('10' if male else '20')
        vest = 'vest' in c or 'waistcoat' in c
        if vest: return prefix + (('30' if male else '35') if common else ('30' if male else '40'))
        if common and 'sweatshirt' in c:
            a = age(facts, used) == 'adult'
            return prefix + (('41' if a else '44') if male else ('46' if a else '49') if g == 'cotton' else '45')
        if prefix in ('6110.30.10', '6110.30.15'): return prefix + ('50' if male else '60')
        shape = require(facts, 'knit_to_shape', used)
        if prefix == '6110.20.20': return prefix + (('67' if shape else '69') if male else ('77' if shape else '79'))
        if prefix == '6110.20.10': return prefix + (('26' if shape else '29') if male else ('31' if shape else '33'))
        if prefix == '6110.30.20': return prefix + (('51' if shape else '53') if male else ('61' if shape else '63'))
        return prefix + (('51' if shape else '53') if male else ('57' if shape else '59'))
    raise Hold('statistical_line_details')


class KnitPack:
    pack_id = 'apparel_knit_61'
    title = 'Knitted or crocheted clothing (HTSUS Chapter 61)'
    chapters = ['61']

    def fact_specs(self):
        return [s.model_copy(deep=True) for s in TEXTILE_FACTS] + [FactSpec(name=n, type=t, description=d) for n,t,d in EXTRA]

    @cached_property
    def _specs(self):
        # Codes are enumerated from the bundled official export, never supplied by an LLM.
        import json
        from pathlib import Path
        rows = json.loads((Path(__file__).resolve().parents[2] / 'data/raw/hts/hts_ch61.json').read_text(encoding='utf-8-sig'))
        codes = [normalize_hts(r['htsno']) for r in rows if r['htsno']]
        answers = [['in_scope', 'out_of_scope'], [str(h) for h in range(6101,6118)],
                   ['men_or_boys','women_or_girls','babies'], ['cotton','wool','man_made','silk','other_vegetable'],
                   sorted({c[:7] for c in codes if len(c) >= 7}), [c for c in codes if len(c.replace('.','')) == 10]]
        deps = [['fabric_construction','garment_category'], ['garment_category','intended_wearer','front_closure','garment_size_range','body_height_cm','coated_fabric_heading'],
                ['intended_wearer','front_closure','garment_size_range','body_height_cm'], ['fibre_composition'],
                ['fibre_composition','shirt_exclusions_absent','stitches_per_2cm','bottom_tightening','graduated_compression','plastic_rubber_coated'], [s.name for s in self.fact_specs()]]
        return [DecisionNodeSpec(node_id=n, question=q, answers=a, method=Method.RULE,
                    why_this_method='Fixed textile rules and official table lookups are deterministic.',
                    depends_on_facts=d, depends_on_nodes=NODES[:i], min_confidence=.8, legal_refs=legal_refs(n))
                for i,(n,q,a,d) in enumerate(zip(NODES,['Is the garment knitted or crocheted?', 'Which garment heading applies?', 'Which wearer group applies?', 'Which fibre governs?', 'Which six-digit subheading applies?', 'Which ten-digit statistical line applies?'],answers,deps))]

    def decision_map(self):
        return [spec.model_copy(deep=True) for spec in self._specs]

    def node_functions(self):
        return {n: (lambda facts, prior, table, n=n: self._run(n, facts, prior, table)) for n in NODES}

    def _run(self, node, facts, prior, table):
        spec = next(s for s in self._specs if s.node_id == node)
        conflicts = [c.name for c in facts.conflicts if c.name in spec.depends_on_facts]
        if conflicts: return result(node, status=S.CONFLICT, reasons=['Conflicting facts: ' + ', '.join(conflicts)], used=conflicts)
        if any(n not in prior or prior[n].status != S.DECIDED for n in spec.depends_on_nodes):
            return result(node, status=S.SKIPPED, reasons=['An earlier required decision is unresolved.'])
        used = set()
        for dependency in spec.depends_on_nodes:
            used.update(prior[dependency].facts_used)
        try:
            if node == 'scope':
                construction = require(facts, 'fabric_construction', used)
                if construction == 'woven': return result(node, 'out_of_scope', S.OUT_OF_SCOPE, ['woven: belongs to Chapter 62'], used)
                if construction == 'mixed': return result(node, status=S.CONFLICT, reasons=['Both knit and woven construction; broker must resolve.'], used=used)
                if construction != 'knit': return result(node, 'out_of_scope', S.OUT_OF_SCOPE, ['Not knitted or crocheted.'], used)
                require(facts, 'garment_category', used)
                if any(x in category(facts) for x in ('brassiere', 'bra ', 'headgear', 'hat', 'surgical belt', 'orthopedic', 'worn clothing')):
                    return result(node, 'out_of_scope', S.OUT_OF_SCOPE, ['Article belongs outside Chapter 61; chapter and section exclusions apply.'], used)
                if 'woven' in category(facts): return result(node, status=S.CONFLICT, reasons=['Category says woven but fabric_construction says knit.'], used=['garment_category','fabric_construction'])
                answer = 'in_scope'
            elif node == 'garment_heading': answer = heading(facts, used)
            elif node == 'wearer':
                used.update(spec.depends_on_facts)
                w = wearer(facts)
                if w.conflict: return result(node, status=S.CONFLICT, reasons=w.reasons, used=used)
                # Missing is not evidence of legally unidentifiable/unisex design.
                if not any(value(facts,n) not in (None,'unknown') for n in ('intended_wearer','front_closure')) and not babies(facts): raise Hold('intended_wearer')
                answer = w.answer
            elif node == 'fibre':
                comp = require(facts, 'fibre_composition', used)
                if not isinstance(comp, dict) or any(not math.isfinite(v) or v < 0 for v in comp.values()): raise Hold('fibre_composition')
                outcome = chief_fibre(comp)
                if outcome.group is None: raise Hold('fibre_composition')
                answer = outcome.group
            elif node == 'subheading':
                answer = subcode(facts, prior['garment_heading'].answer, used)
                if not table.children(answer) and table.get(answer) is None: raise Hold('subheading_legal_review')
            else:
                answer = normalize_hts(linecode(facts, prior['subheading'].answer, used))
                row = table.get(answer)
                if row is None or len(answer.replace('.','')) != 10: raise Hold('statistical_line_legal_review')
                if answer not in {r.htsno for r in table.children(prior['subheading'].answer)}: raise Hold('statistical_line_legal_review')
                return result(node, answer, reasons=['Official table path: ' + ' / '.join(table.lineage(answer)), 'Candidate is for broker approval only.'], used=sorted(used), refs=legal_refs(node) + [ref('HTSUS '+answer, table, ' / '.join(table.lineage(answer)))])
            references = legal_refs(node)
            row = table.get(answer)
            if row: references.append(ref('HTSUS '+answer,table,row.description))
            reasons = outcome.reasons if node == 'fibre' else w.reasons if node == 'wearer' else [f'{node}: {answer}.']
            return result(node, answer, reasons=reasons, used=sorted(used), refs=references)
        except Hold as hold:
            alternatives = {}
            if node in ('subheading','statistical_line'):
                prefix = prior.get('subheading') or prior.get('garment_heading')
                if prefix: alternatives = {r.htsno: 0.0 for r in table.children(prefix.answer)}
            return result(node, status=S.NEEDS_INFO, reasons=['Required fact: '+hold.name], used=sorted(used), alternatives=alternatives)

    def final_code(self, facts, decisions, table):
        if facts.conflicts: return None, ['Unresolved conflicting facts require review.']
        if any(n not in decisions or decisions[n].status != S.DECIDED for n in NODES): return None, ['Required decisions are unresolved.']
        code = decisions['statistical_line'].answer
        try: code = normalize_hts(code)
        except ValueError: return None, ['Invalid statistical code.']
        if len(code.replace('.','')) != 10 or not code.startswith('61') or table.get(code) is None:
            return None, ['Code is not an official Chapter 61 ten-digit line.']
        if not code.startswith(decisions['subheading'].answer): return None, ['Statistical code disagrees with subheading.']
        return code, ['Candidate exists in the official table; broker approval is required.']


PACK = KnitPack()
