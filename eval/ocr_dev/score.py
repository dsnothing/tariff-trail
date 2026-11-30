"""Locked plan metric: bag-of-words F1 AND exact critical tokens AND usable read."""
from collections import Counter
import math
import re
import unicodedata

FIBRES = set('cotton polyester elastane spandex nylon polyamide wool viscose rayon acrylic linen silk modal lyocell cashmere'.split())
UNITS = {'gsm', 'g/m2', 'cm', 'kg'}


def tokens(text):
    values = []
    for word in unicodedata.normalize('NFKC', text).lower().split():
        while word and unicodedata.category(word[0])[0] in 'PS':
            word = word[1:]
        while word and unicodedata.category(word[-1])[0] in 'PS' and not (word[-1] == '%' and any(c.isdigit() for c in word)):
            word = word[:-1]
        if word:
            values.append(word)
    return values


def edit_distance(a, b):
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j-1] + (x != y)))
        previous = current
    return previous[-1]


def score(truth, output, status='ok'):
    expected, actual = Counter(tokens(truth)), Counter(tokens(output))
    overlap = sum((expected & actual).values())
    f1 = 2 * overlap / max(1, sum(expected.values()) + sum(actual.values()))
    critical = {t for t in expected if any(c.isdigit() for c in t) or t in FIBRES or t in UNITS}
    missing = sorted(critical - actual.keys())
    return dict(passed=status == 'ok' and f1 >= .95 and not missing, f1=f1, missing_critical=missing,
                critical_count=len(critical), critical_hits=len(critical) - len(missing),
                cer=edit_distance(unicodedata.normalize('NFKC', truth).lower(), unicodedata.normalize('NFKC', output).lower()) / max(1,len(truth)))


def wilson(passes, n):
    z = 1.95996398454
    p = passes / n
    center = (p + z*z/(2*n)) / (1 + z*z/n)
    half = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1 + z*z/n)
    return [center-half, center+half]
