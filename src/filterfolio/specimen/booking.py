"""Register physical designs and resolve filter names and catalog requests."""
import json
from filterfolio.storage import Hold,Store,dump,fingerprint
from .design import decode,design,encode,get_plan,mask,patterns,related


class Booking:
    def __init__(self,room):
        self.store = Store(room)

    def register(self,raw):
        plan = design(raw)
        text = dump(plan)
        with self.store.deal(write=True) as db:
            added = db.execute('INSERT OR IGNORE INTO exhibitions VALUES(?,?)',(plan['id'],text)).rowcount
            if not added and get_plan(db,plan['id'])!=plan:
                raise Hold('the registered filter order or strip roster is already fixed')
        return {'exhibit':plan['id'],'plan':fingerprint(plan),'registered':bool(added)}

    def plan(self,exhibit):
        with self.store.deal() as db:
            return get_plan(db,exhibit)

    def masks(self,exhibit):
        return {'exhibit':exhibit,'masks':patterns(self.plan(exhibit)['filters'])}

    def meaning(self,exhibit,number):
        cfg = self.plan(exhibit)
        return {'exhibit':exhibit,**related(cfg['filters'],number)}

    def from_filters(self,exhibit,labels):
        names = self.plan(exhibit)['filters']
        group = encode(names,labels)
        return {'exhibit':exhibit,'mask':group,'filters':decode(names,group)}

    def jobs(self,exhibit):
        contents = self.plan(exhibit)
        return [{'mask':job['wanted'],'colors':decode(contents['filters'],job['wanted']),
                 'request':job['id'],'panel':job['panel']} for job in contents['jobs']]

    def roster(self):
        with self.store.deal() as db:
            registry = [json.loads(row[0]) for row in db.execute('SELECT plan FROM exhibitions ORDER BY id')]
        return [{'exhibit':plan['id'],'strip_count':len(plan['strips']),
                 'filters':plan['filters'],'job_count':len(plan['jobs'])} for plan in registry]

    def compare(self,first,second):
        a,b = (self.plan(exhibit) for exhibit in (first,second))
        ax,bx = (set(x['strips']) for x in (a,b))
        return {'plans':[first,second],'shared_strips':sorted(ax&bx),'removed_strips':sorted(ax-bx),
                'added_strips':sorted(bx-ax),'bit_order_matches':a['filters']==b['filters']}

    def agenda_cost(self,exhibit,name):
        for row in self.jobs(exhibit):
            if row['request']==name:
                return {**row,'charge':row['mask'].bit_count()}
        raise Hold('unknown agenda request')

    def cover(self,exhibit,number):
        filters = self.plan(exhibit)['filters']
        normalized = mask(number,len(filters))
        return {'exhibit':exhibit,'mask':normalized,'single_filters':decode(filters,normalized),
                'bypass_filters':decode(filters,((1<<len(filters))-1)^normalized)}

    def job_positions(self,exhibit):
        cfg = self.plan(exhibit)
        bits_order = cfg['filters']
        by_color = {label:[] for label in bits_order}
        for row in cfg['jobs']:
            for label in decode(bits_order,row['wanted']):
                by_color[label].append(row['id'])
        return {'exhibit':exhibit,'positions':{name:i for i,name in enumerate(bits_order)},'jobs':by_color}

    def shared_colors(self,exhibit,first,second):
        labels = self.plan(exhibit)['filters']
        a,b = (mask(n,len(labels)) for n in (first,second))
        return {'exhibit':exhibit,'combined':decode(labels,a|b),'shared':decode(labels,a&b),
                'first_only':decode(labels,a&~b),'second_only':decode(labels,b&~a),
                'charge_separate':a.bit_count()+b.bit_count(),'charge_combined':(a|b).bit_count()}

    def agenda_groups(self,exhibit):
        gathered = {}
        for row in self.jobs(exhibit):
            group = gathered.setdefault(row['panel'],[])
            group.append({'job':row['request'],'mask':row['mask']})
        return {'exhibit':exhibit,'items':[{'panel':plate,'obligations':rows,
                'exclusive':len(rows)>1} for plate,rows in sorted(gathered.items())]}

    def mask_widths(self,exhibit):
        cfg = self.plan(exhibit)
        counts = [0]*(len(cfg['filters'])+1)
        for group in patterns(cfg['filters']):
            size = len(group['filters'])
            counts[size] += 1
        return {'exhibit':exhibit,'by_width':[{'filters':i,'witness_cells':n} for i,n in enumerate(counts)],
                'physical_cells':sum(counts)*len(cfg['strips'])}

    def relabel(self,first,second,number):
        a,b = (self.plan(exhibit)['filters'] for exhibit in (first,second))
        labels = decode(a,mask(number,len(a)))
        shared = [name for name in labels if name in b]
        missing = sorted(set(labels)-set(shared))
        return {'exhibits':[first,second],'old_mask':number,'mapped':shared,'missing':missing,
                'target_mask':None if missing else encode(b,shared)}

    def around(self,exhibit,number):
        labels = self.plan(exhibit)['filters']
        here = mask(number,len(labels))
        return {'exhibit':exhibit,'mask':here,'adjacent':[
            {'toggle':label,'neighbor':here^(1<<i),'other':decode(labels,here^(1<<i))}
            for i,label in enumerate(labels)]}

    def strip_changes(self,first,second):
        summary = self.compare(first,second)
        before,after = (self.plan(name) for name in (first,second))
        return {**summary,'equal_roster':before['strips']==after['strips'],
                'old_position_names':before['filters'],
                'new_position_names':after['filters'],
                'reading_cells':[len(plan['strips'])*(1<<len(plan['filters'])) for plan in (before,after)]}
