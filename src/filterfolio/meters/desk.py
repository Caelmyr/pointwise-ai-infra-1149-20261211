"""Batch scanner desk with explicit physical and page-level diagnostics."""
from filterfolio.specimen import get_plan,mask
from filterfolio.storage import Hold,Store,dump,token
from .counters import folio,history,reconcile,stored_pages


class MeterDesk:
    def __init__(self,room):
        self.store = Store(room)

    def post(self,exhibit,raw):
        with self.store.deal(write=True) as db:
            plan = get_plan(db,exhibit)
            page = folio(raw,plan)
            text = dump(page)
            inserted = db.execute('INSERT OR IGNORE INTO deliveries VALUES(?,?,?)',(exhibit,page['id'],text)).rowcount
            if not inserted:
                record = db.execute('SELECT body FROM deliveries WHERE exhibit=? AND page=?',(exhibit,page['id'])).fetchone()
                if record[0]!=text:
                    raise Hold('this delivery name already represents a different page')
        return {'exhibit':exhibit,'page':page['id'],'stored':bool(inserted),'rows':len(page['records']),'masked':page['masked']}

    def current(self,exhibit):
        with self.store.deal() as db:
            plan = get_plan(db,exhibit)
            pages = stored_pages(db,exhibit)
        return plan,reconcile(plan,pages)

    def report(self,exhibit):
        return self.current(exhibit)[1]

    def arrivals(self,exhibit):
        with self.store.deal() as db:
            get_plan(db,exhibit)
            rows = stored_pages(db,exhibit)
        return {'exhibit':exhibit,'pages':[{'page':x['id'],'active':len(x['records']),'masked':x['masked']} for x in rows]}

    def history(self,exhibit,strip,number):
        with self.store.deal() as db:
            plan = get_plan(db,exhibit)
            if token(strip) not in plan['strips']:
                raise Hold('unknown specimen strip')
            mask(number,len(plan['filters']))
            return {'exhibit':exhibit,'strip':strip,'mask':number,'origins':history(stored_pages(db,exhibit),strip,number)}

    def exclude(self,exhibit,without):
        with self.store.deal() as db:
            plan = get_plan(db,exhibit)
            pages = stored_pages(db,exhibit)
        retained = [p for p in pages if p['id']!=token(without)]
        if len(retained)==len(pages):
            raise Hold('the omitted page never arrived')
        a,b = (reconcile(plan,items) for items in (pages,retained))
        return {'page':without,'changes':a!=b,'before':a['evidence'],'after':b['evidence'],
                'changed_strips':[x['strip'] for x,y in zip(a['strips'],b['strips']) if x!=y]}

    def missing(self,exhibit):
        found = self.report(exhibit)
        return {'exhibit':exhibit,'issues':[{'strip':sheet['strip'],**issue} for sheet in found['strips'] for issue in sheet['issues']]}

    def coverage(self,exhibit):
        found = self.report(exhibit)
        return {'exhibit':exhibit,'coverage':[{'strip':s['strip'],'available':len(s['readings']),
             'missing':sum(row['state']=='missing' for row in s['issues']),
             'conflicts':sum(row['state']=='conflict' for row in s['issues'])} for s in found['strips']]}

    def duplicate_rows(self,exhibit):
        with self.store.deal() as db:
            get_plan(db,exhibit)
            raw = stored_pages(db,exhibit)
        sources = {}
        for sheet in raw:
            for line in sheet['records']:
                sources.setdefault(tuple(line),[]).append(sheet['id'])
        return {'exhibit':exhibit,'repeated':[{'row':list(row),'pages':sorted(names)}
                                               for row,names in sorted(sources.items()) if len(names)>1]}

    def page_coverage(self,exhibit,page):
        with self.store.deal() as db:
            plan = get_plan(db,exhibit)
            incoming = next((r for r in stored_pages(db,exhibit) if r['id']==token(page)),None)
        if incoming is None:
            raise Hold('unknown calibration delivery')
        coords = {(strip,index) for strip,index,_,_ in incoming['records']}
        by_strip = [{'strip':s,'reported':sorted(index for name,index in coords if name==s)} for s in plan['strips']]
        return {'page':page,'strips':by_strip,'masked':incoming['masked'],'physical_cells':len(coords)}

    def compare_pages(self,exhibit,first,second):
        with self.store.deal() as db:
            get_plan(db,exhibit)
            pages = {page['id']:page for page in stored_pages(db,exhibit)}
        if token(first) not in pages or token(second) not in pages:
            raise Hold('both calibration deliveries must exist')
        a,b = ({tuple(x) for x in pages[name]['records']} for name in (first,second))
        return {'pages':[first,second],'matched':len(a&b),'first_only':sorted(a-b),'second_only':sorted(b-a),
                'same_cells':{x[:2] for x in a}=={x[:2] for x in b}}

    def conflict_levels(self,exhibit,strip,index):
        point = self.history(exhibit,strip,index)
        by_rev = {}
        for row in point['origins']:
            by_rev.setdefault(row['revision'],set()).add(row['total'])
        grouped = [{'revision':v,'values':sorted(vals),'conflicts':len(vals)>1} for v,vals in sorted(by_rev.items(),reverse=True)]
        return {'strip':strip,'mask':index,'revisions':grouped,'active':grouped[0] if grouped else None}
