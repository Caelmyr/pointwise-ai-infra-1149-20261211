"""Replay ordinary bench work with a portable card and physical glass scans."""
from pathlib import Path
from statistics import median,quantiles
from time import perf_counter
import tracemalloc
from filterfolio.meters import MeterDesk
from filterfolio.overlap import Analysis
from filterfolio.permit import Permits
from filterfolio.press import Station
from filterfolio.rack import Rack
from filterfolio.specimen import Booking
from filterfolio.storage import Hold,open_json
from .samples import SHOW,leaf,model,print_order,reading,shade,standard_panels


class Shop:
    def __init__(self,room):
        directory = Path(room)
        self.proof = directory/'meter-room'
        self.floor = directory/'press-room'
        self.card = directory/'quota.json'
        self.specimens = Booking(self.proof)
        self.meters = MeterDesk(self.proof)
        self.analysis = Analysis(self.proof)
        self.exporter = Permits(self.proof)
        self.importer = Permits(self.floor)
        self.rack = Rack(self.floor)
        self.station = Station(self.floor)

    def sample(self,totals=(5,2,2,1)):
        self.specimens.register(model())
        measurements = leaf('whole',totals)
        first,second = measurements['readings'][:2],measurements['readings'][2:]
        self.meters.post(SHOW,{'page':'near','readings':first})
        self.meters.post(SHOW,{'page':'far','readings':second})
        return self.analysis.report(SHOW)

    def ready(self,charge=4,totals=(5,2,2,1)):
        self.sample(totals)
        permit = self.exporter.issue(SHOW,charge)
        self.exporter.send(SHOW,self.card)
        local = self.importer.install(open_json(self.card))
        if permit!=local:
            raise Hold('metrology and equipment permits differ')
        self.rack.mount(SHOW)
        for glass,source in standard_panels().items():
            self.rack.scan(SHOW,glass,source)
        return local

    def demo(self):
        certificate = self.ready()
        solo = self.station.act('print',print_order('amber','glass-a',1))
        other = self.station.act('print',print_order('blue','glass-b',2))
        return {'permit':certificate,'impressions':[solo,other],'remaining':self.rack.state(SHOW),
                'totals':self.station.tally(SHOW)}

    def fault(self):
        self.ready()
        wanted = print_order('missing-colors','glass-b',3)
        rejected = self.station.act('print',wanted)
        cold = Station(self.floor)
        printed = cold.act('print',print_order('fulfilled','glass-b',2))
        return {'refused':rejected,'later':printed,'still_same':cold.act('print',wanted)==rejected,
                'unused':self.rack.panel(SHOW,'glass-ab')}

    def route(self):
        self.ready()
        first = self.station.act('print',print_order('old','glass-a',1))
        changed = self.station.act('shutter',shade('plate',1))
        cold = Station(self.floor)
        return {'first':first,'shutter':changed,'opening':self.rack.shade(SHOW),
                'same_completed':cold.receipt(SHOW,'old')==first,'quota':self.rack.available(SHOW)}

    def proof_demo(self):
        old = self.sample()
        copy = {'page':'overlap','readings':[reading('witness',index,value) for index,value in [(0,5),(1,2),(2,2)]]}
        self.meters.post(SHOW,copy)
        after = self.analysis.report(SHOW)
        return {'same':old==after,'duplicates':self.meters.duplicate_rows(SHOW),
                'missing':self.meters.missing(SHOW),'evidence':old['evidence']}

    def move_card(self):
        self.ready()
        summary = self.importer.compare(SHOW,self.card)
        inventory = self.rack.panels(SHOW)
        return {'transport':summary,'separate_rooms':self.exporter.store.file!=self.importer.store.file,
                'measured_panels':inventory['panels'],'pending':self.importer.pending()}

    def bench(self,count):
        if not 5<=count<=200:
            raise Hold('benchmark runs between 5 and 200 physical plates')
        self.ready(charge=count,totals=(count+3,count+1,2,1))
        times = []
        tracemalloc.start()
        begin = perf_counter()
        try:
            for i in range(count):
                start = perf_counter()
                name = f'plate-{i}'
                self.rack.scan(SHOW,name,1)
                receipt = self.station.act('print',print_order(f'print-{i}',name,1))
                if receipt['outcome']['state']!='printed':
                    raise Hold('normal benchmark could not consume a plate')
                times.append(perf_counter()-start)
            elapsed = perf_counter()-begin
            _,peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        return {'printed':count,'seconds':elapsed,'throughput':count/elapsed,
                'p50_ms':1000*median(times),'p95_ms':1000*quantiles(times,n=20,method='inclusive')[18],
                'peak_bytes':peak,'actual':self.station.tally(SHOW),'station':self.rack.state(SHOW)}

    def charge_demo(self):
        self.ready(charge=2)
        proof = self.station.act('print',print_order('both','glass-ab',3))
        exhausted = self.station.act('print',print_order('after','glass-a',1))
        cold = Station(self.floor)
        return {'compound':proof,'held':exhausted,'replay':cold.receipt(SHOW,'after')==exhausted,
                'left':self.rack.state(SHOW)['charge'],'balances':self.station.tally(SHOW)}

    def correction_demo(self):
        before = self.sample()
        new = {'page':'conflict','readings':[reading('witness',1,6),reading('witness',1,7)]}
        self.meters.post(SHOW,new)
        blocked = self.exporter.preview(SHOW,2)
        self.meters.post(SHOW,{'page':'rescanned','readings':[reading('witness',1,2,rev=2)]})
        after = self.analysis.report(SHOW)
        return {'before':before,'blocked':blocked,'after':after,'incomplete':self.analysis.reasons(SHOW),
                'issued':self.exporter.issue(SHOW,2)}

    def throughput_by_source(self):
        self.ready(charge=2)
        self.station.act('print',print_order('one','glass-a',1))
        self.station.act('print',print_order('two','glass-b',2))
        return {'actual':self.station.tally(SHOW),'available':self.rack.available(SHOW),
                'consume_only_once':self.station.act('print',print_order('clone','glass-b',2))['outcome']}
