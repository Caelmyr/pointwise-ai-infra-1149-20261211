from filterfolio.permit import Permits
from filterfolio.specimen import Booking
from filterfolio.storage import Hold,open_json
from support import Case,SHOW,model,reading


class TestPermit(Case):
    def test_portable_card_does_not_need_calibration_pages_on_press(self):
        issued = self.shop.ready()
        local = Permits(self.shop.floor)
        self.assertTrue(local.compare(SHOW,self.shop.card)['same'])
        self.assertEqual(local.card(SHOW)['permit'],issued['permit'])
        self.assertEqual(self.shop.meters.coverage(SHOW)['coverage'][0]['available'],4)
        self.assertNotEqual(local.store.file,self.shop.exporter.store.file)
        self.assertEqual(local.issued()[0]['charge'],4)
        self.assertEqual(local.verify_import(self.shop.card)['strips'],1)

    def test_card_replay_remains_independent_of_default_charge(self):
        issued = self.shop.ready(2)
        data = open_json(self.shop.card)
        another = self.shop.importer.install(data)
        self.assertFalse(another['installed'])
        self.assertEqual(another['permit'],issued['permit'])
        with self.assertRaisesRegex(Hold,'different permit'):
            self.shop.exporter.issue(SHOW,3)
        self.assertEqual(self.shop.importer.card(SHOW)['charge'],2)

    def test_tampered_source_stock_cannot_enter_station(self):
        self.shop.sample()
        self.shop.exporter.issue(SHOW,2)
        expected = self.shop.exporter.get(SHOW)
        doctored = {**expected,'source_stock':[99,*expected['source_stock'][1:]]}
        with self.assertRaisesRegex(Hold,'fingerprint'):
            self.shop.importer.install(doctored)
        self.assertEqual(self.shop.importer.issued(),[])
        self.assertEqual(self.shop.importer.install(expected)['permit'],expected['permit'])
        self.assertEqual(self.shop.importer.get(SHOW),expected)

    def test_late_correction_cannot_replace_old_installed_card(self):
        self.shop.ready()
        old = self.shop.importer.get(SHOW)
        self.post('revision',reading('witness',3,1,2))
        book = self.shop.exporter
        difference = book.candidate_diff(SHOW)
        self.assertTrue(difference['different'])
        self.assertTrue(difference['same_stock'])
        self.assertFalse(book.stale(SHOW)['still_current'])
        self.assertEqual(self.shop.importer.get(SHOW),old)
        self.assertEqual(open_json(self.shop.card),old)

    def test_conflicting_export_file_stays_unchanged(self):
        self.shop.sample()
        self.shop.exporter.issue(SHOW,3)
        original = {'opening':17}
        path = self.write('valuable.json',original)
        with self.assertRaisesRegex(Hold,'different exported'):
            self.shop.exporter.send(SHOW,path)
        self.assertEqual(open_json(path),original)
        first = self.shop.exporter.send(SHOW,self.shop.card)
        self.assertEqual(self.shop.exporter.send(SHOW,self.shop.card),first)

    def test_pending_strip_has_no_card_and_reports_its_name(self):
        self.shop.specimens.register(model(names=['first','other']))
        self.post('page',reading('first',0,5))
        prospective = self.shop.exporter.preview(SHOW,4)
        self.assertIsNone(prospective['draft'])
        self.assertEqual(prospective['incomplete'],['first','other'])
        self.assertEqual(self.shop.exporter.required_exhibits()['unissued'],[{'exhibit':SHOW,'incomplete':['first','other']}])
        self.assertEqual(self.shop.exporter.issued(),[])

    def test_receiving_exhibit_has_immutable_bit_slots(self):
        self.shop.sample()
        self.shop.exporter.issue(SHOW,2)
        catalog = Booking(self.shop.floor)
        catalog.register(model(filters=['blue','amber']))
        with self.assertRaisesRegex(Hold,'layout differs'):
            self.shop.importer.install(self.shop.exporter.get(SHOW))
        self.assertEqual(self.shop.importer.issued(),[])
        self.assertEqual(catalog.plan(SHOW)['filters'],['blue','amber'])
