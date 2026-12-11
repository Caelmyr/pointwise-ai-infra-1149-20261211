"""Normalize delivered overlap readings before computing usable physical cells."""
from collections import defaultdict
import json
from filterfolio.specimen import mask
from filterfolio.storage import Hold,array,count,fingerprint,shape,token


def folio(raw,plan):
    shape(raw,'page','readings')
    keep,masked = set(),0
    for item in array(raw['readings'],10000):
        shape(item,'strip','mask','rev','visible','total')
        if type(item['visible']) is not bool:
            raise Hold('visibility must be a boolean')
        if not item['visible']:
            masked += 1
            continue
        strip = token(item['strip'])
        if strip not in plan['strips']:
            raise Hold('reading was taken outside the registered strip roster')
        index = mask(item['mask'],len(plan['filters']))
        keep.add((strip,index,count(item['rev'],1,1000000),count(item['total'])))
    return {'id':token(raw['page']),'records':sorted(map(list,keep)),'masked':masked}


def stored_pages(db,exhibit):
    return [json.loads(row[0]) for row in db.execute(
        'SELECT body FROM deliveries WHERE exhibit=? ORDER BY page',(exhibit,))]


def reconcile(plan,pages):
    gathered = defaultdict(lambda:defaultdict(set))
    for leaf in pages:
        for strip,index,revision,total in leaf['records']:
            gathered[strip,index][revision].add(total)
    strips = []
    for strip in plan['strips']:
        observed,issues = [],[]
        for index in range(1<<len(plan['filters'])):
            versions = gathered.get((strip,index))
            if not versions:
                issues.append({'mask':index,'state':'missing'})
                continue
            rev = max(versions)
            values = versions[rev]
            if len(values)!=1:
                issues.append({'mask':index,'state':'conflict','revision':rev})
            else:
                observed.append({'mask':index,'revision':rev,'total':next(iter(values))})
        strips.append({'strip':strip,'readings':observed,'issues':issues})
    body = {'exhibit':plan['id'],'strips':strips}
    return {**body,'evidence':fingerprint(body)}


def history(pages,strip,index):
    rows = [{'page':page['id'],'revision':rev,'total':value}
            for page in pages for name,cell,rev,value in page['records'] if name==strip and index==cell]
    return sorted(rows,key=lambda rec:(-rec['revision'],rec['page'],rec['total']))
