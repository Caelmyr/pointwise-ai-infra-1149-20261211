"""Publish an immutable permit and transport it to a separate press database."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from filterfolio.meters import MeterDesk
from filterfolio.overlap import inventory,resolve
from filterfolio.specimen import decode,get_plan,mask
from filterfolio.storage import Hold,Store,dump,open_json
from .card import brief,colors,read_card,seal,verify


class Permits:
    def __init__(self,room):
        self.desk = MeterDesk(room)
        self.store = Store(room)

    def issue(self,exhibit,charge):
        cfg,proof = self.desk.current(exhibit)
        body = resolve(cfg,proof)
        permit = seal(cfg,inventory(body),proof['evidence'],charge)
        return self.install(permit)

    def install(self,raw):
        card = verify(raw)
        plan = card['exhibit']
        name = plan['id']
        with self.store.deal(write=True) as db:
            db.execute('INSERT OR IGNORE INTO exhibitions VALUES(?,?)',(name,dump(plan)))
            if get_plan(db,name)!=plan:
                raise Hold('local filter layout differs from the permit')
            inserted = db.execute('INSERT OR IGNORE INTO permits VALUES(?,?)',(name,dump(card))).rowcount
            if not inserted and read_card(db,name)!=card:
                raise Hold('this exhibit already has a different permit')
        return {**brief(card),'installed':bool(inserted)}

    def get(self,name):
        with self.store.deal() as db:
            return read_card(db,name)

    def card(self,name):
        data = self.get(name)
        return {**brief(data),'filter_order':colors(data),'total_units':sum(data['source_stock'])}

    def send(self,name,destination):
        card = self.get(name)
        target = Path(destination)
        target.parent.mkdir(parents=True,exist_ok=True)
        with NamedTemporaryFile(dir=target.parent,mode='w',encoding='utf-8') as pending:
            pending.write(dump(card)+'\n')
            pending.flush()
            os.fsync(pending.fileno())
            try:
                os.link(pending.name,target)
            except FileExistsError:
                if open_json(target)!=card:
                    raise Hold('cannot replace a different exported card')
        return brief(card)

    def compare(self,name,path):
        a,b = (self.get(name),verify(open_json(path)))
        return {'exhibit':name,'same':a==b,'mine':a['permit'],'theirs':b['permit'],
                'different':[key for key in sorted(a) if a[key]!=b[key]]}

    def stale(self,name):
        local = self.get(name)
        evidence = self.desk.report(name)['evidence']
        return {**brief(local),'current_evidence':evidence,'still_current':evidence==local['evidence']}

    def issued(self):
        with self.store.deal() as db:
            return [brief(json.loads(row[0])) for row in db.execute('SELECT card FROM permits ORDER BY exhibit')]

    def preview(self,name,charge):
        cfg,proof = self.desk.current(name)
        plan = resolve(cfg,proof)
        return {'exhibit':name,'incomplete':[s['strip'] for s in plan['strips'] if s['status']!='ready'],
                'draft':brief(seal(cfg,inventory(plan),proof['evidence'],charge)) if plan['available']==len(cfg['strips']) else None}

    def pending(self):
        with self.store.deal() as db:
            return [row[0] for row in db.execute('SELECT id FROM exhibitions EXCEPT SELECT exhibit FROM permits ORDER BY id')]

    def units_for_jobs(self,name):
        card = self.get(name)
        return {'exhibit':name,'by_job':[{'request':row['id'],'raw_stock':card['source_stock'][row['wanted']],
                                         'charge':row['wanted'].bit_count()} for row in card['exhibit']['jobs']]}

    def candidate_diff(self,name):
        earlier = self.get(name)
        preview = self.preview(name,earlier['charge'])
        draft = preview['draft']
        if draft is None:
            return {'exhibit':name,'different':True,'same_stock':None,'needs':preview['incomplete']}
        return {'exhibit':name,'different':draft['permit']!=earlier['permit'],
                'same_stock':draft['source_stock']==earlier['source_stock'],
                'deltas':[y-x for x,y in zip(earlier['source_stock'],draft['source_stock'])]}

    def required_exhibits(self):
        need = self.pending()
        return {'unissued':[{'exhibit':name,'incomplete':self.preview(name,0)['incomplete']} for name in need]}

    def mask_scope(self,name,mask_id):
        card = self.get(name)
        labels = colors(card)
        profile = mask(mask_id,len(labels))
        return {'exhibit':name,'permit':card['permit'],'mask':profile,'colors':decode(labels,profile),
                'available':card['source_stock'][profile],'cost':profile.bit_count()}

    def charges_for(self,name,ref):
        card = self.get(name)
        match = next((job for job in card['exhibit']['jobs'] if job['id']==ref),None)
        if match is None:
            raise Hold('unknown requested plate')
        cost = match['wanted'].bit_count()
        return {'exhibit':name,'request':ref,'opening_charge':card['charge'],'cost':cost,
                'spare_after':card['charge']-cost,'possible':cost<=card['charge']}

    def verify_import(self,path):
        card = verify(open_json(path))
        return {**brief(card),'strips':len(card['exhibit']['strips']),
                'positive_sources':sum(q>0 for q in card['source_stock']),
                'filter_order':colors(card),
                'meter_limit':card['charge']}
