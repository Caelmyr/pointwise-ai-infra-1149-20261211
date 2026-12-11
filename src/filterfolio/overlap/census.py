"""Summaries of overlapping instrument readings and bounded stock reports.

Mask counters are *inclusive*: reading ``r[m]`` counts every sample whose color
set contains ``m`` (a mask is a bit set of required colors).  The permit, by
contrast, needs the complete integer count of every *exact* source combination
``x[i]``, including the colorless bucket ``0``.  The two are related by the
superset zeta transform

    r[m] = sum_{i superset m} x[i]

and recovered with Möbius inversion on the Boolean lattice:

    x[m] = sum_{i superset m} (-1)^{|i|-|m|} r[i].

A complete reading grid that inverts to a negative integer cannot correspond to
any physical collection of samples; the owning strip is reported
``inconsistent`` and issuance is suspended instead of offset by other strips.
"""
from filterfolio.storage import Hold


def inventory(report):
    blocked = [sheet for sheet in report['strips'] if sheet['status'] != 'ready']
    if blocked:
        detail = '; '.join(
            sheet['strip'] + ':' + sheet['status'] + (
                ' negative exact groups [' + ','.join(
                    f"mask={item['mask']} exact={item['exact']}"
                    for item in sheet.get('contradictions', [])) + ']'
                if sheet['status'] == 'inconsistent' else '')
            for sheet in blocked)
        raise Hold('some registered strips still need usable readings (' + detail + ')')
    return [row['units'] for row in report['stock']]


def exact_buckets(values):
    """Invert inclusive mask totals into exact per-combination integer counts.

    ``values`` is ordered by mask index ``0 .. 2**k-1`` (empty mask first,
    the first registered color at bit 0).
    """
    width = len(values)
    exact = [0] * width
    for mask in range(width):
        rebuilt = 0
        for superset in range(width):
            if superset & mask != mask:
                continue
            sign = -1 if (superset.bit_count() - mask.bit_count()) & 1 else 1
            rebuilt += sign * values[superset]
        exact[mask] = rebuilt
    return exact


def include_count(counts, mask):
    """Inclusive counter: sum exact buckets whose color set contains ``mask``."""
    return sum(q for i, q in enumerate(counts) if i & mask == mask)


def reduce_strip(values):
    """Return exact groups, the counter grid rebuilt from them, and negatives."""
    stock = exact_buckets(values)
    rebuilt = [include_count(stock, mask) for mask in range(len(values))]
    contradictions = [{'mask': mask, 'exact': units}
                       for mask, units in enumerate(stock) if units < 0]
    return stock, rebuilt, contradictions


def resolve(config, evidence):
    buckets = 1 << len(config['filters'])
    total_by_mask = [0] * buckets
    reviewed = []
    for sheet in evidence['strips']:
        if sheet['issues']:
            reviewed.append({'strip': sheet['strip'], 'status': 'pending',
                             'issues': sheet['issues']})
            continue
        by_mask = {row['mask']: row['total'] for row in sheet['readings']}
        values = [by_mask[mask] for mask in range(buckets)]
        stock, rebuilt, contradictions = reduce_strip(values)
        if contradictions:
            reviewed.append({
                'strip': sheet['strip'], 'status': 'inconsistent',
                'observed': values, 'stock': stock, 'rebuilt': rebuilt,
                'closed': False, 'contradictions': contradictions,
                'issues': [{'mask': item['mask'], 'state': 'contradiction',
                            'exact': item['exact']} for item in contradictions]})
            continue
        reviewed.append({'strip': sheet['strip'], 'status': 'ready',
                         'observed': values, 'stock': stock, 'rebuilt': rebuilt,
                         'closed': rebuilt == values, 'samples': values[0]})
        for i, units in enumerate(stock):
            total_by_mask[i] += units
    return {'exhibit': config['id'], 'evidence': evidence['evidence'],
            'strips': reviewed,
            'available': sum(row['status'] == 'ready' for row in reviewed),
            'stock': [{'mask': i, 'units': n} for i, n in enumerate(total_by_mask)]}


def less_specific(available, number):
    return [row for row in available if row['mask'] & number == number and row['units']]


def by_rank(values):
    summary = {}
    for i, amount in enumerate(values):
        rank = i.bit_count()
        summary[rank] = summary.get(rank, 0) + amount
    return [{'population': k, 'count': amount} for k, amount in sorted(summary.items())]
