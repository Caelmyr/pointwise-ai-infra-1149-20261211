"""Commit physical units and independent machine receipts atomically."""
from collections import Counter
import json
from filterfolio.permit import read_card
from filterfolio.rack import mounted,save
from filterfolio.storage import Hold,Store,count,dump,token
from .engine import command,flip,prepare


def lookup(db,exhibit,ref):
    got = db.execute('SELECT body FROM receipts WHERE exhibit=? AND ref=?',(exhibit,ref)).fetchone()
    return json.loads(got[0]) if got else None


class Station:
    def __init__(self,room):
        self.store = Store(room)

    def act(self,action,raw):
        exhibit = token(raw.get('exhibit') if isinstance(raw,dict) else None)
        with self.store.deal(write=True) as db:
            card = read_card(db,exhibit)
            event = command(action,raw,card)
            ref = event['ref']
            previous = lookup(db,exhibit,ref)
            if previous:
                if previous['action']!=action or previous['request']!=event:
                    raise Hold('the request number belongs to a different operation')
                return previous
            rack = mounted(db,exhibit)
            outcome,state = prepare(db,exhibit,card,rack,event) if action=='print' else flip(rack,event)
            if outcome['state']=='printed':
                db.execute('UPDATE panels SET used=? WHERE exhibit=? AND panel=?',(ref,exhibit,event['panel']))
            if rack!=state:
                save(db,exhibit,state)
            receipt = {'permit':card['permit'],'action':action,'request':event,'outcome':outcome,'before':rack,'after':state}
            db.execute('INSERT INTO receipts(exhibit,ref,action,body) VALUES(?,?,?,?)',(exhibit,ref,action,dump(receipt)))
            return receipt

    def receipt(self,name,ref):
        with self.store.deal() as db:
            opened = lookup(db,token(name),token(ref))
        if opened is None:
            raise Hold('machine receipt not recorded')
        return opened

    def receipts(self,name,after=0,size=100):
        start,length = count(after),count(size,1,1000)
        with self.store.deal() as db:
            mounted(db,name)
            cursor = db.execute('SELECT idx,ref,body FROM receipts WHERE exhibit=? AND idx>? ORDER BY idx LIMIT ?',
                                (name,start,length))
            rows = [{'idx':i,'ref':ref,**json.loads(body)} for i,ref,body in cursor]
        return {'exhibit':name,'next':rows[-1]['idx'] if rows else start,'receipts':rows}

    def tally(self,name):
        with self.store.deal() as db:
            mounted(db,name)
            events = [json.loads(data)['outcome'] for data, in db.execute('SELECT body FROM receipts WHERE exhibit=?',(name,))]
        states = Counter(row['state'] for row in events)
        debits = Counter(row['debited'] for row in events if row['state']=='printed')
        return {'exhibit':name,'outcomes':dict(states),'charges':sum(row.get('charged',0) for row in events),
                'source_debits':[{'mask':mask,'units':units} for mask,units in sorted(debits.items())]}

    def delta(self,name,left,right):
        a,b = [self.receipt(name,ref) for ref in (left,right)]
        orig,new = a['after'],b['after']
        return {'refs':[left,right],'same_permit':a['permit']==b['permit'],'more_charge':orig['charge']-new['charge'],
                'same_shutter':orig['shutter']==new['shutter'],
                'spent_delta':[y-x for x,y in zip(orig['spent'],new['spent'])]}

    def trace(self,name,panel):
        with self.store.deal() as db:
            mounted(db,name)
            rows = [json.loads(r[0]) for r in db.execute('SELECT body FROM receipts WHERE exhibit=? ORDER BY idx',(name,))]
        return {'exhibit':name,'panel':panel,'requests':[{'ref':doc['request']['ref'],'result':doc['outcome']}
                for doc in rows if doc['request'].get('panel')==panel]}

    def projected_receipt(self,name,ref):
        found = self.receipt(name,ref)
        result = found['outcome']
        source = result.get('source')
        return {'ref':ref,'state':result['state'],'permit':found['permit'],
                'source':source,'request':result.get('wanted'),'actual':result.get('output'),
                'step':found['before']['step'],'equipment':found['before']['shutter'],
                'projected':None if source is None else source&found['before']['shutter']}

    def held(self,name):
        rows = self.receipts(name,0,1000)['receipts']
        failures = [r for r in rows if r['action']=='print' and r['outcome']['state']!='printed']
        return {'exhibit':name,'unfinished':[{'ref':r['ref'],'state':r['outcome']['state'],
                'panel':r['request']['panel'],'request':r['request']['wanted'],'after_step':r['after']['step']} for r in failures]}

    def source_uses(self,name,source):
        count(source)
        with self.store.deal() as db:
            card = read_card(db,name)
            state = mounted(db,name)
            if source>=len(card['source_stock']):
                raise Hold('unknown source color')
            rows = [json.loads(r[0]) for r in db.execute('SELECT body FROM receipts WHERE exhibit=? ORDER BY idx',(name,))]
        items = [{'ref':r['request']['ref'],'actual':r['outcome']['output'],'charged':r['outcome']['charged']}
                 for r in rows if r['outcome']['state']=='printed' and r['outcome']['debited']==source]
        return {'exhibit':name,'source':source,'quota':card['source_stock'][source],
                'remaining':card['source_stock'][source]-state['spent'][source],'impressions':items}

    def usage_check(self,name):
        with self.store.deal() as db:
            rack = mounted(db,name)
            card = read_card(db,name)
            rows = [json.loads(r[0]) for r in db.execute('SELECT body FROM receipts WHERE exhibit=?',(name,))]
        printed = [r['outcome'] for r in rows if r['outcome']['state']=='printed']
        charged = sum(x['charged'] for x in printed)
        indices = Counter(r['debited'] for r in printed)
        return {'exhibit':name,'charge_matches':card['charge']-charged==rack['charge'],
                'stock_matches':all(q==indices[i] for i,q in enumerate(rack['spent']))}
