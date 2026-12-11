"""Duty-shift scheduling for the two simultaneous FilterFolio demands.

The first witness group ``[4,2,2,1]`` (empty, A, B, AB) reduces to one exact
unit of every source combination ``[1,1,1,1]``, including the colorless group.
The shift scans exactly one physical glass per colored source (A, B, AB), the
shutter starts fully open (both color positions pass), and the shift holds only
two transmitted-position slots (``charge == 2``).

Demand cost in transmitted color positions:

* the showcase wants ONE single-registration AB composite impression (mask 3,
  cost 2) -- one physical piece; split A+B printing cannot substitute it and
  the two framing pieces cannot be cut out of a composite print;
* the framing table wants two independent pure pieces with their own white
  borders, A (cost 1) and B (cost 1).

Total demanded position cost is 4 against 2 slots, so the sequencing policy
decides which requirement class is signed out.  Both policies are executed
for real against isolated rooms; the duty policy is the irreplaceable
single-artifact priority.
"""

FIRST_WITNESS = (4, 2, 2, 1)
SHIFT_CHARGE = 2

# One independently scanned physical glass per colored source combination.
SHIFT_GLASSES = {'glass-a': 1, 'glass-b': 2, 'glass-ab': 3}

SHIFT_ORDERS = [
    {'ref': 'showcase-ab', 'role': 'showcase',
     'title': '展柜：一张单次对版的 AB 复色样（实物一张，不可分印替代）',
     'panel': 'glass-ab', 'wanted': 3, 'cost': 2},
    {'ref': 'frame-a', 'role': 'framing',
     'title': '装裱台：一张带独立白边的 A 纯色样',
     'panel': 'glass-a', 'wanted': 1, 'cost': 1},
    {'ref': 'frame-b', 'role': 'framing',
     'title': '装裱台：一张带独立白边的 B 纯色样',
     'panel': 'glass-b', 'wanted': 2, 'cost': 1},
]

STRATEGIES = {
    'composite-first': {
        'label': '复色单件优先（展柜先兑现：不可拆分的对版件一次占满两个色位额度）',
        'order': ['showcase-ab', 'frame-a', 'frame-b'],
    },
    'pure-first': {
        'label': '纯色短位优先（装裱台先兑现：先做两个一位色件，最短作业优先）',
        'order': ['frame-a', 'frame-b', 'showcase-ab'],
    },
}

# Chosen standing duty rule: protect the unique, non-substitutable showcase
# artifact first; the repeatable framing runs carry to the next shift.
DUTY_STRATEGY = 'composite-first'


def ordered_orders(strategy):
    if strategy not in STRATEGIES:
        raise KeyError(strategy)
    by_ref = {order['ref']: order for order in SHIFT_ORDERS}
    return [dict(by_ref[ref]) for ref in STRATEGIES[strategy]['order']]
