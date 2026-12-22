"""Fail-closed J7 interval and two-word comparisons; no FEM execution."""
from fractions import Fraction
import math

LOWER = Fraction('39668036121770942941526160240439197/81129638414606681695789005144064')
UPPER = Fraction('331275693871094010811811673401478299863850100656179516490567/670840697640778999272055336284979200000000000000000000000')
LIMIT = Fraction(1, 50)


def finite_float(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError('missing or non-finite numeric data')
    return float(value)


def public_words(doc, count, require_low):
    def extract(key):
        rows = doc.get(key)
        if not isinstance(rows, list) or len(rows) != count:
            raise ValueError('missing or incomplete displacement word: ' + key)
        out = []
        for index, row in enumerate(rows):
            if not isinstance(row, dict) or row.get('node') != index or set(row.get('dofs', {})) != {'UX', 'UY', 'UZ'}:
                raise ValueError('invalid displacement node/DOF identity')
            out.extend(finite_float(row['dofs'][axis]) for axis in ('UX', 'UY', 'UZ'))
        return out
    high = extract('displacements')
    low = extract('displacements_low') if require_low else [0.0] * len(high)
    return high, low


def weighted_fraction(high, low, tip_nodes):
    if len(high) != len(low) or not tip_nodes or len(set(tip_nodes)) != len(tip_nodes):
        raise ValueError('invalid two-word or reading identity')
    try:
        return sum((Fraction.from_float(finite_float(high[3*n+2])) +
                    Fraction.from_float(finite_float(low[3*n+2])) for n in tip_nodes), Fraction()) / len(tip_nodes)
    except (IndexError, TypeError) as exc:
        raise ValueError('missing reading data') from exc


def decision(signed):
    signed = Fraction(signed)
    if signed >= 0:
        return {'decision': 'EXCLUDED_SIGN', 'signed_m_fraction': str(signed)}
    d = -signed
    minimum = max(Fraction(), 1-d/LOWER, d/UPPER-1)
    maximum = max(abs(d/LOWER-1), abs(d/UPPER-1))
    verdict = 'WITHIN_2_PERCENT_FOR_ENTIRE_INTERVAL' if maximum <= LIMIT else ('EXCLUDED_2_PERCENT' if minimum > LIMIT else 'INDETERMINATE')
    return {'decision': verdict, 'signed_m_fraction': str(signed), 'signed_m': float(signed),
            'reference_m_fraction': [str(LOWER), str(UPPER)],
            'relative_error_min_fraction': str(minimum), 'relative_error_max_fraction': str(maximum),
            'relative_error_min': float(minimum), 'relative_error_max': float(maximum),
            'relative_error_limit': float(LIMIT), 'inclusive': True}


def same_physical_pair(left, right):
    import copy
    a, b = copy.deepcopy(left), copy.deepcopy(right)
    if len(a.get('elements', [])) != len(b.get('elements', [])) or not a.get('elements'):
        raise ValueError('element identity')
    if any(e.get('type') != 'HEX8_L1_EXPERIMENTAL' for e in a['elements']) or any(e.get('type') != 'HEX8' for e in b['elements']):
        raise ValueError('formulation identity')
    for element in a['elements']:
        element['type'] = 'HEX8'
    if a != b:
        raise ValueError('physical identity differs')
    return True
