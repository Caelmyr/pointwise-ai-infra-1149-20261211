"""End-to-end regressions for the duty shift, exact-color sign-out and restart."""
import json
from pathlib import Path
from threading import Thread
from urllib.request import Request, urlopen

from filterfolio.http import server
from filterfolio.press import Station
from filterfolio.rack import Rack
from filterfolio.storage import Hold
from filterfolio.shop.shift import DUTY_STRATEGY, STRATEGIES
from support import Case, SHOW, print_order, shade


class TestWitnessContrastStations(Case):
    def test_independent_stations_deliver_a_only_from_first_witness(self):
        result = self.shop.witness_contrast()
        by_case = {row['case']: row for row in result['cases']}
        first = by_case['first-4221']
        second = by_case['second-4222']
        self.assertEqual(first['readings'], [4, 2, 2, 1])
        self.assertEqual(first['exact_stock'], [1, 1, 1, 1])
        self.assertEqual(first['a_quota'], 1)
        self.assertTrue(first['delivered'])
        self.assertEqual(first['state'], 'printed')
        self.assertEqual(first['actual_output'], 1)

        self.assertEqual(second['readings'], [4, 2, 2, 2])
        self.assertEqual(second['exact_stock'], [2, 0, 0, 2])
        self.assertEqual(second['a_quota'], 0)
        self.assertFalse(second['delivered'])
        self.assertEqual(second['state'], 'source-exhausted')

        stations = {row['case']: row for row in result['stations']}
        self.assertEqual(stations['first-4221']['charge_after'], 3)
        self.assertEqual(stations['first-4221']['spent_after'], [0, 1, 0, 0])
        self.assertEqual(stations['first-4221']['panel_used'], 'a-check')
        self.assertEqual(stations['second-4222']['charge_after'], 4)
        self.assertEqual(stations['second-4222']['spent_after'], [0, 0, 0, 0])
        self.assertIsNone(stations['second-4222']['panel_used'])

        # The two trials are separate physical rooms with their own SQLite files.
        first_db = self.root / 'contrast' / 'first-4221' / 'press-room' / 'folio.sqlite'
        second_db = self.root / 'contrast' / 'second-4222' / 'press-room' / 'folio.sqlite'
        self.assertTrue(first_db.exists() and second_db.exists())
        self.assertNotEqual(first_db, second_db)


class TestShiftStrategyComparison(Case):
    def test_same_input_two_policies_sign_out_different_orders(self):
        result = self.shop.shift_compare()
        self.assertEqual(result['duty_strategy'], DUTY_STRATEGY)
        self.assertEqual(DUTY_STRATEGY, 'composite-first')
        runs = result['strategies']
        self.assertEqual(set(runs), set(STRATEGIES))

        composite = runs['composite-first']
        self.assertEqual([row['ref'] for row in composite['execution']],
                         ['showcase-ab', 'frame-a', 'frame-b'])
        self.assertEqual(composite['signed_out'], ['showcase-ab'])
        self.assertEqual(composite['left_orders'], [
            {'ref': 'frame-a', 'state': 'charge-short'},
            {'ref': 'frame-b', 'state': 'charge-short'}])
        ab = composite['execution'][0]
        self.assertEqual((ab['source'], ab['shutter'], ab['output'], ab['charged'],
                          ab['debited']), (3, 3, 3, 2, 3))
        self.assertEqual(composite['final_charge'], 0)
        self.assertEqual(composite['spent'], [0, 0, 0, 1])
        self.assertEqual(composite['panels_used'],
                         {'glass-a': None, 'glass-b': None, 'glass-ab': 'showcase-ab'})
        self.assertTrue(composite['usage_check']['charge_matches'])
        self.assertTrue(composite['usage_check']['stock_matches'])

        pure = runs['pure-first']
        self.assertEqual([row['ref'] for row in pure['execution']],
                         ['frame-a', 'frame-b', 'showcase-ab'])
        self.assertEqual(pure['signed_out'], ['frame-a', 'frame-b'])
        self.assertEqual(pure['left_orders'], [
            {'ref': 'showcase-ab', 'state': 'charge-short'}])
        self.assertEqual(pure['final_charge'], 0)
        self.assertEqual(pure['spent'], [0, 1, 1, 0])
        self.assertEqual(pure['panels_used'],
                         {'glass-a': 'frame-a', 'glass-b': 'frame-b', 'glass-ab': None})
        self.assertTrue(pure['usage_check']['charge_matches'])
        self.assertTrue(pure['usage_check']['stock_matches'])

    def test_unknown_strategy_is_rejected(self):
        with self.assertRaisesRegex(Hold, 'unknown shift strategy'):
            self.shop.run_shift('rainbow-first')

    def test_duty_policy_is_actually_executable_through_station(self):
        run = self.shop.run_shift(DUTY_STRATEGY)
        station = Station(Path(run['room']) / 'press-room')
        receipt = station.receipt(SHOW, 'showcase-ab')
        self.assertEqual(receipt['outcome']['state'], 'printed')
        # Replaying every order ref returns the original receipts.
        for row in run['execution']:
            event = print_order(row['ref'], row['panel'], row['wanted'])
            self.assertEqual(station.act('print', event),
                             station.receipt(SHOW, row['ref']))


class TestExactColorSignOut(Case):
    def test_open_path_ab_for_pure_a_is_held_then_real_a_signs(self):
        result = self.shop.exact_guard_demo()
        guarded = result['ab_for_a']
        self.assertEqual(guarded['state'], 'wrong-color')
        self.assertEqual(guarded['actual_output'], 3)
        self.assertTrue(guarded['ledger_unchanged'])
        self.assertTrue(guarded['receipt_before_after_equal'])
        self.assertTrue(guarded['replay_identical'])
        self.assertIsNone(guarded['glass_ab_used'])

        real_a = result['real_a']
        self.assertEqual(real_a['state'], 'printed')
        self.assertEqual(real_a['actual_output'], 1)
        self.assertEqual((real_a['charged'], real_a['debited']), (1, 1))
        self.assertTrue(real_a['replay_identical'])

        self.assertEqual(result['reuse_used_glass']['state'], 'already-used')
        self.assertEqual(result['reuse_used_glass']['previous'], 'real-a')
        self.assertEqual(result['final_state']['charge'], 3)
        self.assertEqual(result['final_state']['spent'], [0, 1, 0, 0])
        self.assertTrue(result['usage_check']['charge_matches'])
        self.assertTrue(result['usage_check']['stock_matches'])

    def test_http_uses_same_exact_color_and_replay_rules(self):
        self.shop.ready(charge=4, totals=(4, 2, 2, 1))
        with server(self.shop.floor, port=0) as httpd:
            thread = Thread(target=httpd.serve_forever, kwargs={'poll_interval': .005})
            thread.start()

            def post(route, payload):
                request = Request(f'http://127.0.0.1:{httpd.server_port}{route}',
                                  data=json.dumps(payload).encode(),
                                  headers={'Content-Type': 'application/json'}, method='POST')
                with urlopen(request, timeout=3) as answer:
                    return json.load(answer)

            def get(route):
                with urlopen(f'http://127.0.0.1:{httpd.server_port}{route}', timeout=3) as answer:
                    return json.load(answer)

            try:
                bad = post('/print', print_order('http-ab-a', 'glass-ab', 1))
                self.assertEqual(bad['outcome']['state'], 'wrong-color')
                self.assertEqual(bad['outcome']['output'], 3)
                good = post('/print', print_order('http-a', 'glass-a', 1))
                self.assertEqual(good['outcome']['state'], 'printed')
                self.assertEqual(good['outcome']['output'], 1)
                self.assertEqual(post('/print', print_order('http-a', 'glass-a', 1)), good)
                self.assertEqual(get('/rack/lantern')['charge'], 3)
                self.assertIsNone(get('/panel/lantern/glass-ab')['used'])
            finally:
                httpd.shutdown()
                thread.join(timeout=2)


class TestShutterContinuationRestart(Case):
    def test_4332_shift_print_narrow_restart_ab_through_a(self):
        result = self.shop.continuation_demo()
        self.assertEqual(result['exact_stock'], [0, 1, 1, 2])
        self.assertEqual(result['permit_source_stock'], [0, 1, 1, 2])

        first = result['a_first']
        self.assertEqual(first['state'], 'printed')
        self.assertEqual((first['output'], first['charged'], first['debited']), (1, 1, 1))
        self.assertEqual(first['after']['charge'], 2)
        self.assertEqual(first['after']['spent'], [0, 1, 0, 0])

        change = result['shutter_change']
        self.assertEqual(change['state'], 'shutter-set')
        self.assertEqual((change['previous'], change['current']), (3, 1))

        second = result['ab_through_a']
        self.assertEqual(second['state'], 'printed')
        self.assertEqual((second['source'], second['shutter'], second['output'],
                          second['wanted']), (3, 1, 1, 1))
        self.assertEqual((second['charged'], second['debited']), (1, 3))
        self.assertEqual(second['after']['charge'], 1)
        self.assertEqual(second['after']['spent'], [0, 1, 0, 1])

        self.assertTrue(all(result['replays'].values()))
        self.assertEqual(result['reuse_ab_outcome']['state'], 'already-used')
        self.assertEqual(result['reuse_ab_outcome']['previous'], 'ab-through-a')
        self.assertEqual(result['panels']['glass-a']['used'], 'a-first')
        self.assertEqual(result['panels']['glass-ab']['used'], 'ab-through-a')
        self.assertEqual(result['versus']['source_masks'], [1, 3])
        self.assertEqual(result['versus']['output_masks'], [1, 1])
        self.assertEqual(result['tally']['source_debits'],
                         [{'mask': 1, 'units': 1}, {'mask': 3, 'units': 1}])
        self.assertTrue(result['usage_check']['charge_matches'])
        self.assertTrue(result['usage_check']['stock_matches'])

        # A brand-new station over the same room reads the persisted state.
        reopened = Station(Path(result['room']) / 'press-room')
        state = Rack(Path(result['room']) / 'press-room').state(SHOW)
        self.assertEqual(state['shutter'], 1)
        self.assertEqual(state['charge'], 1)
        self.assertEqual(state['spent'], [0, 1, 0, 1])
        self.assertEqual(reopened.receipt(SHOW, 'ab-through-a')['outcome']['state'], 'printed')

    def test_symmetric_narrow_b_allows_ab_through_b_and_debits_ab_source(self):
        self.shop.ready(charge=4, totals=(4, 2, 2, 1))
        station = self.shop.station
        first = station.act('print', print_order('a-first', 'glass-a', 1))
        self.assertEqual(first['outcome']['state'], 'printed')
        change = station.act('shutter', shade('narrow-b', 2))
        self.assertEqual(change['outcome']['current'], 2)
        through_b = station.act('print', print_order('ab-through-b', 'glass-ab', 2))
        outcome = through_b['outcome']
        self.assertEqual(outcome['state'], 'printed')
        self.assertEqual((outcome['source'], outcome['shutter'], outcome['output'],
                          outcome['wanted']), (3, 2, 2, 2))
        self.assertEqual((outcome['charged'], outcome['debited']), (1, 3))
        state = self.shop.rack.state(SHOW)
        self.assertEqual(state['charge'], 2)
        self.assertEqual(state['spent'], [0, 1, 0, 1])
        self.assertTrue(station.usage_check(SHOW)['stock_matches'])

    def test_shutter_cannot_rewrite_scanned_origin_and_held_print_moves_nothing(self):
        self.shop.ready(charge=4, totals=(4, 2, 2, 1))
        self.shop.station.act('print', print_order('a-first', 'glass-a', 1))
        self.shop.station.act('shutter', shade('narrow-a', 1))
        # glass-b (source 2) through an A-only path lands mask 0, never pure A.
        held = self.shop.station.act('print', print_order('b-as-a', 'glass-b', 1))
        self.assertEqual(held['outcome']['state'], 'wrong-color')
        self.assertEqual(held['outcome']['output'], 0)
        self.assertEqual(held['before'], held['after'])
        self.assertIsNone(self.shop.rack.panel(SHOW, 'glass-b')['used'])
        state = self.shop.rack.state(SHOW)
        self.assertEqual(state['charge'], 3)
        self.assertEqual(state['spent'], [0, 1, 0, 0])
        # The scan origin is untouched by the shutter.
        self.assertEqual(self.shop.rack.panel(SHOW, 'glass-ab')['source'], 3)
