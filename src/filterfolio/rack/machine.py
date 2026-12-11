"""Persist and inspect the live physical press setup."""
from filterfolio.permit import colors,read_card
from filterfolio.specimen import mask
from filterfolio.storage import Hold,Store,dump,token
from .physical import item,mounted,panel_pool


class Rack:
    def __init__(self,room):
        self.store = Store(room)

    def mount(self,name):
        with self.store.deal(write=True) as db:
            card = read_card(db,name)
            width = len(colors(card))
            installed = db.execute('INSERT OR IGNORE INTO racks VALUES(?,?,?,?,?)',
                  (name,0,(1<<width)-1,card['charge'],dump([0]*(1<<width)))).rowcount
            return {'exhibit':name,'permit':card['permit'],'installed':bool(installed),**mounted(db,name)}

    def state(self,name):
        with self.store.deal() as db:
            card = read_card(db,name)
            state = mounted(db,name)
        return {'exhibit':name,'permit':card['permit'],**state,'remaining':[
            q-used for q,used in zip(card['source_stock'],state['spent'])]}

    def scan(self,name,panel,source):
        with self.store.deal(write=True) as db:
            card = read_card(db,name)
            mounted(db,name)
            stable = mask(source,len(colors(card)))
            new = db.execute('INSERT OR IGNORE INTO panels VALUES(?,?,?,NULL)',(name,token(panel),stable)).rowcount
            registered = item(db,name,panel)
            if registered['source']!=stable:
                raise Hold('physical glass identity already has a different source color')
        return {'exhibit':name,'registered':bool(new),**registered}

    def panels(self,name):
        with self.store.deal() as db:
            mounted(db,name)
            return {'exhibit':name,'panels':panel_pool(db,name)}

    def panel(self,name,glass):
        with self.store.deal() as db:
            mounted(db,name)
            return {'exhibit':name,**item(db,name,glass)}

    def available(self,name):
        with self.store.deal() as db:
            state = mounted(db,name)
            card = read_card(db,name)
            pool = panel_pool(db,name)
        by_source = {}
        for row in pool:
            source = row['source']
            entry = by_source.setdefault(source,{'unused':0,'finished':0,'transmitted':source&state['shutter']})
            entry['finished' if row['used'] is not None else 'unused'] += 1
        return {'exhibit':name,'remaining_charge':state['charge'],'sources':[{'source':k,**v,
                 'quota_left':card['source_stock'][k]-state['spent'][k]} for k,v in sorted(by_source.items())]}

    def reach(self,name,wanted):
        with self.store.deal() as db:
            card = read_card(db,name)
            room = mounted(db,name)
            panels = panel_pool(db,name)
        desired = mask(wanted,len(colors(card)))
        options = [row for row in panels if row['used'] is None and row['source']&room['shutter']==desired]
        return {'exhibit':name,'requested':desired,'charge_ok':desired.bit_count()<=room['charge'],
                'glass':[{'panel':r['panel'],'source':r['source'],'within_quota':room['spent'][r['source']]<card['source_stock'][r['source']]}
                         for r in options]}

    def shade(self,name):
        with self.store.deal() as db:
            card = read_card(db,name)
            work = mounted(db,name)
        names = colors(card)
        return {'exhibit':name,'shutter':work['shutter'],'change_count':work['step'],
                'passes':[label for i,label in enumerate(names) if work['shutter']&(1<<i)],
                'blocked':[label for i,label in enumerate(names) if not work['shutter']&(1<<i)]}

    def capacity(self,name):
        grouped = self.available(name)
        charge = grouped['remaining_charge']
        outputs = {}
        for entry in grouped['sources']:
            actual = entry['transmitted']
            capacity = min(entry['unused'],entry['quota_left'])
            outputs.setdefault(actual,0)
            outputs[actual] += capacity
        return {'exhibit':name,'output_capacity':[{'mask':n,'glass_available':units,
                'first_print_fits_charge':n.bit_count()<=charge} for n,units in sorted(outputs.items())]}

    def shade_candidates(self,name,proposed):
        with self.store.deal() as db:
            card = read_card(db,name)
            current = mounted(db,name)
            available = panel_pool(db,name)
        alteration = mask(proposed,len(colors(card)))
        if alteration&~current['shutter']:
            raise Hold('proposed cover would reopen a closed color')
        return {'exhibit':name,'current':current['shutter'],'candidate':alteration,
                'before':current['step'],'changeable':[{'panel':x['panel'],'source':x['source'],
                  'opening_output':x['source']&current['shutter'],'projected_output':x['source']&alteration}
                  for x in available if x['used'] is None and x['source']&current['shutter']!=x['source']&alteration]}

    def origin_summary(self,name):
        with self.store.deal() as db:
            mounted(db,name)
            card = read_card(db,name)
            pool = panel_pool(db,name)
        size = len(card['source_stock'])
        arrived = [0]*size
        used = [0]*size
        for panel in pool:
            index = panel['source']
            arrived[index] += 1
            used[index] += panel['used'] is not None
        return {'exhibit':name,'stock':[{'source':i,'scanned':arrived[i],'consumed':used[i],
                'permit_limit':card['source_stock'][i]} for i in range(size)]}

    def versus(self,name,first,second):
        with self.store.deal() as db:
            current = mounted(db,name)
            a,b = (item(db,name,label) for label in (first,second))
        return {'panels':[first,second],'source_masks':[a['source'],b['source']],
                'output_masks':[x['source']&current['shutter'] for x in (a,b)],
                'available':[x['used'] is None for x in (a,b)]}

    def plate_charge(self,name,plate):
        with self.store.deal() as db:
            state = mounted(db,name)
            glass = item(db,name,plate)
        output = glass['source']&state['shutter']
        return {'exhibit':name,'panel':plate,'source':glass['source'],'projected_output':output,
                'expected_charge':output.bit_count(),'available_charge':state['charge'],
                'used':glass['used'] is not None}

    def pending_panels(self,name):
        candidates = self.panels(name)['panels']
        return {'exhibit':name,'pending':[p['panel'] for p in candidates if p['used'] is None],
                'consumed':[p['panel'] for p in candidates if p['used'] is not None]}
