from concurrent.futures import ThreadPoolExecutor
import sqlite3
from filterfolio.press import Station
from filterfolio.storage import Hold
from support import Case,SHOW,print_order,shade


class TestPress(Case):
    def setUp(self):
        super().setUp()
        self.shop.ready()
        self.counter = self.shop.station

    def test_replay_returns_original_consumption_without_debit(self):
        event = print_order('first','glass-a',1)
        a = self.counter.act('print',event)
        current = self.shop.rack.state(SHOW)
        after = Station(self.shop.floor)
        self.assertEqual(after.act('print',event),a)
        self.assertEqual(after.receipt(SHOW,'first'),a)
        self.assertEqual(self.shop.rack.state(SHOW),current)
        self.assertEqual(after.tally(SHOW)['charges'],1)

    def test_receipt_db_failure_rolls_back_panel_state_and_charge(self):
        before = self.shop.rack.state(SHOW)
        with self.counter.store.deal(write=True) as db:
            db.execute("CREATE TRIGGER blocked BEFORE INSERT ON receipts BEGIN SELECT RAISE(ABORT,'jam'); END")
        event = print_order('again','glass-a',1)
        with self.assertRaisesRegex(sqlite3.IntegrityError,'jam'):
            self.counter.act('print',event)
        self.assertEqual(self.shop.rack.state(SHOW),before)
        self.assertIsNone(self.shop.rack.panel(SHOW,'glass-a')['used'])
        with self.counter.store.deal(write=True) as db:
            db.execute('DROP TRIGGER blocked')
        self.assertEqual(self.counter.act('print',event)['outcome']['state'],'printed')

    def test_concurrent_requests_consume_physical_panel_once(self):
        def start(ref):
            return Station(self.shop.floor).act('print',print_order(ref,'glass-a',1))
        with ThreadPoolExecutor(max_workers=2) as workers:
            reports = list(workers.map(start,('left','right')))
        self.assertCountEqual([r['outcome']['state'] for r in reports],['already-used','printed'])
        self.assertEqual(self.counter.tally(SHOW)['charges'],1)
        self.assertEqual(self.shop.rack.state(SHOW)['charge'],3)
        self.assertTrue(self.counter.usage_check(SHOW)['stock_matches'])

    def test_held_color_cannot_consume_live_resources(self):
        payload = print_order('incorrect','glass-b',3)
        failure = self.counter.act('print',payload)
        self.assertEqual(failure['before'],failure['after'])
        self.assertEqual(failure['outcome']['state'],'wrong-color')
        self.assertEqual(self.counter.receipt(SHOW,'incorrect'),failure)
        self.assertIsNone(self.shop.rack.panel(SHOW,'glass-b')['used'])
        valid = self.counter.act('print',print_order('correct','glass-b',2))
        self.assertEqual(valid['outcome']['output'],2)
        self.assertEqual(self.counter.held(SHOW)['unfinished'][0]['ref'],'incorrect')

    def test_shutter_change_must_follow_physical_print_and_replays(self):
        event = shade('screen',1)
        with self.assertRaisesRegex(Hold,'first completed'):
            self.counter.act('shutter',event)
        self.counter.act('print',print_order('first','glass-a',1))
        record = self.counter.act('shutter',event)
        opened = Station(self.shop.floor)
        self.assertEqual(opened.act('shutter',event),record)
        self.assertEqual(record['before']['shutter'],3)
        self.assertEqual(record['after']['shutter'],1)
        with self.assertRaisesRegex(Hold,'one alternate'):
            opened.act('shutter',shade('second',0))

    def test_receipt_cursor_order_matches_commit_order(self):
        a = self.counter.act('print',print_order('zulu','glass-a',1))
        b = self.counter.act('print',print_order('alpha','glass-b',2))
        first = self.counter.receipts(SHOW,0,1)
        second = self.counter.receipts(SHOW,first['next'],1)
        tail = self.counter.receipts(SHOW,second['next'],1)
        self.assertEqual(first['receipts'][0]['outcome'],a['outcome'])
        self.assertEqual(second['receipts'][0]['outcome'],b['outcome'])
        self.assertEqual(tail['receipts'],[])
        self.assertEqual(tail['next'],second['next'])

    def test_tally_reconciles_single_and_composite_plate_debits(self):
        first = self.counter.act('print',print_order('start','glass-a',1))
        last = self.counter.act('print',print_order('mixed','glass-ab',3))
        self.assertEqual(last['outcome']['charged'],2)
        self.assertEqual(first['outcome']['charged'],1)
        self.assertEqual(self.counter.delta(SHOW,'start','mixed')['more_charge'],2)
        self.assertEqual(self.counter.source_uses(SHOW,3)['impressions'],[{'ref':'mixed','actual':3,'charged':2}])
        self.assertEqual(self.counter.projected_receipt(SHOW,'mixed')['projected'],3)
        self.assertTrue(self.counter.usage_check(SHOW)['charge_matches'])

    def test_request_number_cannot_cross_action_types(self):
        completed = self.counter.act('print',print_order('printed','glass-a',1))
        with self.assertRaisesRegex(Hold,'different operation'):
            self.counter.act('shutter',shade('printed',1))
        state = self.shop.rack.state(SHOW)
        self.assertEqual(state['shutter'],3)
        self.assertEqual(self.counter.receipt(SHOW,'printed'),completed)
        movement = self.counter.act('shutter',shade('new',1))
        self.assertEqual(movement['before']['charge'],movement['after']['charge'])
        self.assertEqual(movement['before']['spent'],movement['after']['spent'])
        self.assertEqual(self.shop.rack.panel(SHOW,'glass-a')['used'],'printed')
