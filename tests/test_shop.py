from contextlib import redirect_stdout
from io import StringIO
import json
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request,urlopen
from filterfolio.__main__ import main
from filterfolio.http import server
from support import Case,SHOW,leaf,model,print_order


class TestShop(Case):
    def test_ordinary_demo_uses_two_physical_single_color_plates(self):
        result = self.shop.demo()
        self.assertEqual(result['totals']['outcomes'],{'printed':2})
        self.assertEqual(result['totals']['charges'],2)
        self.assertEqual(result['remaining']['charge'],2)
        self.assertEqual([r['outcome']['output'] for r in result['impressions']],[1,2])
        self.assertTrue(all(r['permit']==result['permit']['permit'] for r in result['impressions']))
        self.assertEqual(sum(result['remaining']['spent']),2)

    def test_fault_replay_keeps_held_record_and_available_plate(self):
        result = self.shop.fault()
        self.assertEqual(result['refused']['outcome']['state'],'wrong-color')
        self.assertEqual(result['refused']['before'],result['refused']['after'])
        self.assertEqual(result['later']['outcome']['output'],2)
        self.assertTrue(result['still_same'])
        self.assertEqual(result['unused']['source'],3)
        self.assertIsNone(result['unused']['used'])

    def test_shutter_demo_keeps_original_impression_after_cold_read(self):
        result = self.shop.route()
        self.assertEqual(result['first']['outcome']['output'],1)
        self.assertEqual(result['opening']['shutter'],1)
        self.assertEqual(result['shutter']['before']['shutter'],3)
        self.assertTrue(result['same_completed'])
        quota = result['quota']['sources']
        mixed = next(s for s in quota if s['source']==3)
        self.assertEqual(mixed['transmitted'],1)
        self.assertEqual(mixed['finished'],0)

    def test_duplicate_proof_does_not_perturb_card_summary(self):
        result = self.shop.proof_demo()
        self.assertTrue(result['same'])
        self.assertEqual(result['missing']['issues'],[])
        self.assertEqual(len(result['duplicates']['repeated']),3)
        self.assertEqual(self.shop.meters.report(SHOW)['evidence'],result['evidence'])
        self.assertEqual(self.shop.analysis.report(SHOW)['available'],1)
        self.assertTrue(self.shop.specimens.masks(SHOW)['masks'])

    def test_charged_composite_leaves_later_plate_intact(self):
        result = self.shop.charge_demo()
        self.assertEqual(result['compound']['outcome']['output'],3)
        self.assertEqual(result['compound']['outcome']['charged'],2)
        self.assertEqual(result['held']['outcome']['state'],'charge-short')
        self.assertEqual(result['left'],0)
        self.assertTrue(result['replay'])
        self.assertIsNone(self.shop.rack.panel(SHOW,'glass-a')['used'])

    def test_bench_counts_only_real_printed_pieces(self):
        report = self.shop.bench(9)
        self.assertEqual(report['printed'],9)
        self.assertEqual(report['actual']['outcomes'],{'printed':9})
        self.assertEqual(report['actual']['charges'],9)
        self.assertEqual(report['station']['charge'],0)
        self.assertGreater(report['peak_bytes'],0)
        self.assertGreater(report['throughput'],0)
        self.assertGreater(report['p95_ms'],0)

    def test_late_cell_revision_unblocks_ordinary_certification(self):
        report = self.shop.correction_demo()
        self.assertEqual(report['before']['available'],1)
        self.assertIsNone(report['blocked']['draft'])
        self.assertEqual(report['blocked']['incomplete'],['witness'])
        self.assertEqual(report['after']['available'],1)
        self.assertEqual(report['incomplete']['blocked'],[])
        self.assertEqual(report['issued']['evidence'],report['after']['evidence'])
        self.assertNotEqual(report['issued']['evidence'],report['before']['evidence'])

    def test_cli_and_http_share_portable_card_and_press_receipt(self):
        scan_room,press_room = map(str,(self.shop.proof,self.shop.floor))
        stdout = StringIO()
        with redirect_stdout(stdout):
            self.assertEqual(main(['--room',scan_room,'register',self.write('plan.json',model())]),0)
            witness = self.write('readings.json',leaf('page',[5,2,2,1]))
            self.assertEqual(main(['--room',scan_room,'ingest',SHOW,witness]),0)
            self.assertEqual(main(['--room',scan_room,'issue',SHOW,'3']),0)
            self.assertEqual(main(['--room',scan_room,'export',SHOW,str(self.shop.card)]),0)
            self.assertEqual(main(['--room',press_room,'install',str(self.shop.card)]),0)
            self.assertEqual(main(['--room',press_room,'mount',SHOW]),0)
        snapshots = list(map(json.loads,stdout.getvalue().splitlines()))
        self.assertEqual(snapshots[-1]['permit'],snapshots[-4]['permit'])
        with server(press_room,port=0) as http:
            thread = Thread(target=http.serve_forever,kwargs={'poll_interval':.005})
            thread.start()
            def request(route,payload=None):
                data = json.dumps(payload).encode() if payload else None
                url = f'http://127.0.0.1:{http.server_port}{route}'
                with urlopen(Request(url,data=data),timeout=3) as answer:
                    return json.load(answer)
            try:
                self.assertEqual(request('/healthz'),{'status':'ready'})
                self.assertTrue(request('/scan',dict(exhibit=SHOW,panel='piece',source=1))['registered'])
                book = request('/print',print_order('first','piece',1))
                self.assertEqual(book['outcome']['output'],1)
                self.assertEqual(request('/receipt/lantern/first'),book)
                self.assertEqual(request('/rack/lantern')['charge'],2)
                with self.assertRaises(HTTPError) as missing:
                    request('/panel/lantern/absent')
                self.assertEqual(missing.exception.code,422)
            finally:
                http.shutdown()
                thread.join(timeout=2)
