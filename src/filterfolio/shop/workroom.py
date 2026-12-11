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
from .shift import (DUTY_STRATEGY,FIRST_WITNESS,SHIFT_CHARGE,SHIFT_GLASSES,
                    STRATEGIES,ordered_orders)


class Shop:
    def __init__(self,room):
        directory = Path(room)
        self.root = directory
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

    def child(self,name):
        """A fully isolated meter+press pair under this exercise root."""
        return Shop(self.root/name)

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

    # --叠色见证归约对照、值班策略对照与遮片续印场景-----------------------

    def witness_contrast(self):
        """Two independent stations compare [4,2,2,1] and [4,2,2,2].

        Each station gets its own meter/press SQLite pair and scans one real
        source-A glass, then requests a pure A impression.  The first witness
        reduces to one exact pure-A group; the second's A counter is entirely
        joint AB (exact A is zero), so its A glass must be held on quota.
        """
        cases = []
        for label,totals in (('first-4221',(4,2,2,1)),('second-4222',(4,2,2,2))):
            room = self.child('contrast/'+label)
            report = room.sample(totals)
            card = room.exporter.issue(SHOW,4)
            room.exporter.send(SHOW,room.card)
            room.importer.install(open_json(room.card))
            room.rack.mount(SHOW)
            room.rack.scan(SHOW,'glass-a',1)
            before = room.rack.state(SHOW)
            receipt = room.station.act('print',print_order('a-check','glass-a',1))
            after = room.rack.state(SHOW)
            glass = room.rack.panel(SHOW,'glass-a')
            outcome = receipt['outcome']
            cases.append({'case':label,'readings':list(totals),
                          'exact_stock':[row['units'] for row in report['stock']],
                          'permit_source_stock':card['source_stock'],
                          'a_quota':card['source_stock'][1],
                          'attempt_ref':'a-check','state':outcome['state'],
                          'actual_output':outcome.get('output'),
                          'delivered':outcome['state']=='printed',
                          'panel_used':glass['used'],
                          'charge_before':before['charge'],
                          'charge_after':after['charge'],
                          'spent_after':after['spent'],
                          'receipt':receipt})
        return {'exhibit':SHOW,'mask_order':'empty,A,B,AB',
                'cases':[{'case':c['case'],'readings':c['readings'],
                          'exact_stock':c['exact_stock'],'a_quota':c['a_quota'],
                          'state':c['state'],'actual_output':c['actual_output'],
                          'delivered':c['delivered']} for c in cases],
                'stations':cases}

    def run_shift(self,strategy):
        """Execute one duty policy against a fresh isolated shift room."""
        if strategy not in STRATEGIES:
            raise Hold('unknown shift strategy: '+strategy)
        room = self.child('shift/'+strategy)
        report = room.sample(FIRST_WITNESS)
        card = room.exporter.issue(SHOW,SHIFT_CHARGE)
        room.exporter.send(SHOW,room.card)
        room.importer.install(open_json(room.card))
        room.rack.mount(SHOW)
        for glass,source in SHIFT_GLASSES.items():
            room.rack.scan(SHOW,glass,source)
        orders = ordered_orders(strategy)
        receipts = [room.station.act('print',print_order(order['ref'],order['panel'],order['wanted']))
                   for order in orders]
        state = room.rack.state(SHOW)
        panels = {row['panel']:row['used'] for row in room.rack.panels(SHOW)['panels']}
        execution = []
        for order,receipt in zip(orders,receipts):
            outcome = receipt['outcome']
            execution.append({'ref':order['ref'],'role':order['role'],'title':order['title'],
                              'panel':order['panel'],'wanted':order['wanted'],'cost':order['cost'],
                              'state':outcome['state'],'source':outcome.get('source'),
                              'shutter':outcome.get('shutter'),'output':outcome.get('output'),
                              'charged':outcome.get('charged'),'debited':outcome.get('debited'),
                              'receipt_ref':receipt['request']['ref']})
        signed = [row['ref'] for row in execution if row['state']=='printed']
        left = [{'ref':row['ref'],'state':row['state']}
                for row in execution if row['state']!='printed']
        return {'strategy':strategy,'label':STRATEGIES[strategy]['label'],
                'room':str(room.root),'input':{
                    'witness':list(FIRST_WITNESS),
                    'exact_stock':[row['units'] for row in report['stock']],
                    'charge':SHIFT_CHARGE,'shutter':(1<<2)-1,
                    'glasses':dict(SHIFT_GLASSES)},
                'execution':execution,'signed_out':signed,'left_orders':left,
                'final_charge':state['charge'],'spent':state['spent'],
                'remaining_source':state['remaining'],'panels_used':panels,
                'tally':room.station.tally(SHOW),
                'usage_check':room.station.usage_check(SHOW)}

    def shift_compare(self):
        """Run both sequencing policies on identical input in separate rooms."""
        runs = {name:self.run_shift(name) for name in STRATEGIES}
        return {'exhibit':SHOW,'mask_order':'empty,A,B,AB','duty_strategy':DUTY_STRATEGY,
                'duty_label':STRATEGIES[DUTY_STRATEGY]['label'],
                'strategies':{name:{'label':run['label'],'execution':run['execution'],
                                    'signed_out':run['signed_out'],'left_orders':run['left_orders'],
                                    'final_charge':run['final_charge'],'spent':run['spent'],
                                    'panels_used':run['panels_used'],
                                    'usage_check':run['usage_check'],
                                    'room':run['room']} for name,run in runs.items()}}

    def duty_shift(self):
        """Execute the chosen standing duty policy (irreparable AB piece first)."""
        return self.run_shift(DUTY_STRATEGY)

    def exact_guard_demo(self):
        """AB glass under an open path requesting pure A must be held exactly."""
        room = self.child('exact-guard')
        room.ready(charge=4,totals=(4,2,2,1))
        card_stock = room.importer.get(SHOW)['source_stock']
        before = room.rack.state(SHOW)
        ab_a_event = print_order('ab-for-a','glass-ab',1)
        guarded = room.station.act('print',ab_a_event)
        after_guard = room.rack.state(SHOW)
        guarded_replay = room.station.act('print',ab_a_event)
        real_a_event = print_order('real-a','glass-a',1)
        signed = room.station.act('print',real_a_event)
        signed_replay = room.station.act('print',real_a_event)
        reused = room.station.act('print',print_order('reuse-a','glass-a',1))
        state = room.rack.state(SHOW)
        return {'room':str(room.root),'witness':[4,2,2,1],'permit_source_stock':card_stock,
                'open_shutter':before['shutter'],
                'ab_for_a':{'receipt':guarded,'state':guarded['outcome']['state'],
                            'source':guarded['outcome']['source'],
                            'actual_output':guarded['outcome']['output'],
                            'ledger_unchanged':before==after_guard,
                            'receipt_before_after_equal':guarded['before']==guarded['after'],
                            'replay_identical':guarded_replay==guarded,
                            'glass_ab_used':room.rack.panel(SHOW,'glass-ab')['used']},
                'real_a':{'receipt':signed,'state':signed['outcome']['state'],
                          'actual_output':signed['outcome']['output'],
                          'charged':signed['outcome']['charged'],
                          'debited':signed['outcome']['debited'],
                          'replay_identical':signed_replay==signed},
                'reuse_used_glass':reused['outcome'],
                'final_state':state,'tally':room.station.tally(SHOW),
                'usage_check':room.station.usage_check(SHOW)}

    def continuation_demo(self):
        """[4,3,3,2]/charge3: real A print, narrow to A-only, restart, AB -> A."""
        room = self.child('continuation')
        report = room.sample((4,3,3,2))
        card = room.exporter.issue(SHOW,3)
        room.exporter.send(SHOW,room.card)
        room.importer.install(open_json(room.card))
        room.rack.mount(SHOW)
        room.rack.scan(SHOW,'glass-a',1)
        room.rack.scan(SHOW,'glass-ab',3)
        first = room.station.act('print',print_order('a-first','glass-a',1))
        shutter_change = room.station.act('shutter',shade('narrow-a',1))
        # End the process and reopen the station: fresh service objects over
        # the same SQLite room prove the rack/shutter/receipt state persists.
        reopened = Station(room.floor)
        reopened_rack = Rack(room.floor)
        second = reopened.act('print',print_order('ab-through-a','glass-ab',1))
        replay_first = Station(room.floor).act('print',print_order('a-first','glass-a',1))
        replay_shutter = Station(room.floor).act('shutter',shade('narrow-a',1))
        replay_second = Station(room.floor).act('print',print_order('ab-through-a','glass-ab',1))
        reuse_ab = reopened.act('print',print_order('ab-reuse','glass-ab',1))
        state = reopened_rack.state(SHOW)
        return {'room':str(room.root),'witness':[4,3,3,2],
                'exact_stock':[row['units'] for row in report['stock']],
                'permit_source_stock':card['source_stock'],'charge_opening':card['charge'],
                'a_first':{'receipt':first,'state':first['outcome']['state'],
                           'output':first['outcome']['output'],'charged':first['outcome']['charged'],
                           'debited':first['outcome']['debited'],'after':first['after']},
                'shutter_change':{'receipt':shutter_change,'state':shutter_change['outcome']['state'],
                                  'previous':shutter_change['outcome']['previous'],
                                  'current':shutter_change['outcome']['current']},
                'ab_through_a':{'receipt':second,'state':second['outcome']['state'],
                                'source':second['outcome']['source'],
                                'shutter':second['outcome']['shutter'],
                                'output':second['outcome']['output'],
                                'wanted':second['outcome']['wanted'],
                                'charged':second['outcome']['charged'],
                                'debited':second['outcome']['debited'],'after':second['after']},
                'replays':{'a_first_identical':replay_first==first,
                           'shutter_identical':replay_shutter==shutter_change,
                           'ab_through_a_identical':replay_second==second},
                'reuse_ab_outcome':reuse_ab['outcome'],
                'panels':{'glass-a':reopened_rack.panel(SHOW,'glass-a'),
                          'glass-ab':reopened_rack.panel(SHOW,'glass-ab')},
                'versus':reopened_rack.versus(SHOW,'glass-a','glass-ab'),
                'final_state':state,'tally':reopened.tally(SHOW),
                'usage_check':reopened.usage_check(SHOW)}

    def scenario_check(self):
        """Run every narrative scenario and fail fast if the ledger contract breaks."""
        contrast = self.witness_contrast()
        first_case,second_case = contrast['cases']
        if first_case['exact_stock'] != [1,1,1,1] or not first_case['delivered']:
            raise Hold('first witness [4,2,2,1] must yield [1,1,1,1] and deliver A')
        if second_case['exact_stock'] != [2,0,0,2] or second_case['delivered']:
            raise Hold('second witness [4,2,2,2] must yield [2,0,0,2] and hold pure A')
        if second_case['state'] != 'source-exhausted':
            raise Hold('zero exact-A quota must surface as source-exhausted')

        shift = self.shift_compare()
        runs = shift['strategies']
        if runs['composite-first']['signed_out'] != ['showcase-ab']:
            raise Hold('composite-first must sign out only the AB piece')
        if runs['composite-first']['left_orders'] != [{'ref':'frame-a','state':'charge-short'},
                                                       {'ref':'frame-b','state':'charge-short'}]:
            raise Hold('composite-first must leave both framing orders charge-short')
        if runs['pure-first']['signed_out'] != ['frame-a','frame-b']:
            raise Hold('pure-first must sign out both framing pieces')
        if runs['pure-first']['left_orders'] != [{'ref':'showcase-ab','state':'charge-short'}]:
            raise Hold('pure-first must leave the AB order charge-short')
        for name,run in runs.items():
            if not run['usage_check']['charge_matches'] or not run['usage_check']['stock_matches']:
                raise Hold('shift strategy '+name+' failed ledger reconciliation')

        guard = self.exact_guard_demo()
        ab = guard['ab_for_a']
        if ab['state']!='wrong-color' or ab['actual_output']!=3:
            raise Hold('open-path AB glass must be rejected for pure A as wrong-color')
        if not ab['ledger_unchanged'] or not ab['receipt_before_after_equal']:
            raise Hold('a color guard hold must move no rack ledger')
        if not ab['replay_identical'] or ab['glass_ab_used'] is not None:
            raise Hold('guarded request replay must keep the original receipt and glass')
        if guard['real_a']['state']!='printed' or guard['real_a']['actual_output']!=1:
            raise Hold('a real A glass on a new request must sign out pure A')
        if not guard['real_a']['replay_identical']:
            raise Hold('the real-A request replay must return its original receipt')
        if guard['reuse_used_glass']['state']!='already-used':
            raise Hold('reusing a consumed glass must return already-used')
        if not guard['usage_check']['charge_matches'] or not guard['usage_check']['stock_matches']:
            raise Hold('exact guard scenario failed ledger reconciliation')

        cont = self.continuation_demo()
        if cont['exact_stock'] != [0,1,1,2] or cont['permit_source_stock'] != [0,1,1,2]:
            raise Hold('continuation witness [4,3,3,2] must reduce to [0,1,1,2]')
        a_first = cont['a_first']
        if (a_first['state']!='printed' or a_first['output']!=1 or a_first['debited']!=1
                or a_first['charged']!=1 or a_first['after']['charge']!=2
                or a_first['after']['spent']!=[0,1,0,0]):
            raise Hold('first A impression must debit source A and one station slot')
        if cont['shutter_change']['current'] != 1 or cont['shutter_change']['previous'] != 3:
            raise Hold('the legal shutter change must narrow 3 to A-only mask 1')
        ab_a = cont['ab_through_a']
        if (ab_a['state']!='printed' or ab_a['source']!=3 or ab_a['shutter']!=1
                or ab_a['output']!=1 or ab_a['wanted']!=1 or ab_a['debited']!=3
                or ab_a['charged']!=1 or ab_a['after']['charge']!=1
                or ab_a['after']['spent']!=[0,1,0,1]):
            raise Hold('restarted AB glass through A-only shutter must print A, '
                       'debit AB source quota and one transmitted slot')
        if not all(cont['replays'].values()):
            raise Hold('every original continuation request must replay its receipt')
        if cont['reuse_ab_outcome']['state']!='already-used':
            raise Hold('the AB source plate must be single-use across the continuation')
        if cont['panels']['glass-a']['used']!='a-first' or cont['panels']['glass-ab']['used']!='ab-through-a':
            raise Hold('physical panel identities must record their winning requests')
        if cont['versus']['source_masks']!=[1,3] or cont['versus']['output_masks']!=[1,1]:
            raise Hold('origin masks must persist while both outputs collapse to A')
        if not cont['usage_check']['charge_matches'] or not cont['usage_check']['stock_matches']:
            raise Hold('continuation scenario failed ledger reconciliation')
        return {'ok':True,'duty_strategy':DUTY_STRATEGY,
                'contrast':[{'readings':c['readings'],'exact_stock':c['exact_stock'],
                             'state':c['state']} for c in contrast['cases']],
                'shift':{name:{'signed_out':run['signed_out'],'left_orders':run['left_orders'],
                                'final_charge':run['final_charge'],'spent':run['spent']}
                         for name,run in shift['strategies'].items()},
                'guard':{'ab_for_a':ab['state'],'real_a':guard['real_a']['state']},
                'continuation':{'a_first':a_first['state'],'shutter':cont['shutter_change']['current'],
                                 'ab_through_a':ab_a['state'],'final_charge':cont['final_state']['charge'],
                                 'spent':cont['final_state']['spent']}}
