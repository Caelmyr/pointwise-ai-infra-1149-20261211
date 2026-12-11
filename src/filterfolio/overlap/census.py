"""Summaries of overlapping instrument readings and bounded stock reports."""
from filterfolio.storage import Hold


def inventory(report):
    if any(s['status']!='ready' for s in report['strips']):
        raise Hold('some registered strips still need usable readings')
    return [row['units'] for row in report['stock']]


def exact_buckets(values):
    return list(values)


def include_count(counts,mask):
    return sum(q for i,q in enumerate(counts) if i&mask==mask)


def resolve(config,evidence):
    buckets = 1<<len(config['filters'])
    total_by_mask = [0]*buckets
    reviewed = []
    for sheet in evidence['strips']:
        if sheet['issues']:
            reviewed.append({'strip':sheet['strip'],'status':'pending','issues':sheet['issues']})
            continue
        values = [item['total'] for item in sheet['readings']]
        stock = exact_buckets(values)
        if any(q<0 for q in stock):
            reviewed.append({'strip':sheet['strip'],'status':'inconsistent','observed':values})
            continue
        reviewed.append({'strip':sheet['strip'],'status':'ready','observed':values,'stock':stock,
                         'samples':values[0]})
        for i,units in enumerate(stock):
            total_by_mask[i] += units
    return {'exhibit':config['id'],'evidence':evidence['evidence'],'strips':reviewed,
            'available':sum(row['status']=='ready' for row in reviewed),
            'stock':[{'mask':i,'units':n} for i,n in enumerate(total_by_mask)]}


def less_specific(available,number):
    return [row for row in available if row['mask']&number==number and row['units']]


def by_rank(values):
    summary = {}
    for i,amount in enumerate(values):
        rank = i.bit_count()
        summary[rank] = summary.get(rank,0)+amount
    return [{'population':k,'count':amount} for k,amount in sorted(summary.items())]
