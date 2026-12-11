from filterfolio.rack import Rack
from filterfolio.storage import Hold
from support import Case,SHOW,print_order,shade


class TestRack(Case):
    def test_scanned_glass_cannot_change_its_source(self):
        self.shop.ready()
        rack = self.shop.rack
        same = rack.scan(SHOW,'glass-ab',3)
        self.assertFalse(same['registered'])
        self.assertIsNone(same['used'])
        with self.assertRaisesRegex(Hold,'different source'):
            rack.scan(SHOW,'glass-ab',1)
        self.assertEqual(rack.panel(SHOW,'glass-ab')['source'],3)
        self.assertEqual(len(rack.panels(SHOW)['panels']),4)

    def test_mount_replay_preserves_rack_and_physical_use(self):
        self.shop.ready()
        a = self.shop.station.act('print',print_order('first','glass-a',1))
        self.shop.station.act('shutter',shade('amber-only',1))
        fresh = Rack(self.shop.floor)
        reread = fresh.mount(SHOW)
        self.assertFalse(reread['installed'])
        self.assertEqual(reread['shutter'],1)
        self.assertEqual(reread['charge'],a['after']['charge'])
        self.assertEqual(fresh.panel(SHOW,'glass-a')['used'],'first')

    def test_new_shutter_predicts_multiple_source_colors_at_one_output(self):
        self.shop.ready()
        rack = self.shop.rack
        start = rack.shade_candidates(SHOW,1)
        self.assertEqual(start['current'],3)
        adjusted = {r['panel']:(r['source'],r['projected_output']) for r in start['changeable']}
        self.assertEqual(adjusted,{'glass-ab':(3,1),'glass-b':(2,0)})
        self.assertEqual(rack.state(SHOW)['step'],0)
        self.assertEqual(rack.plate_charge(SHOW,'glass-ab')['expected_charge'],2)

    def test_live_shade_preserves_origin_but_changes_expected_charge(self):
        self.shop.ready()
        self.shop.station.act('print',print_order('initial','glass-a',1))
        self.shop.station.act('shutter',shade('crease',1))
        rack = self.shop.rack
        after = rack.plate_charge(SHOW,'glass-ab')
        self.assertEqual(after['source'],3)
        self.assertEqual(after['projected_output'],1)
        self.assertEqual(after['expected_charge'],1)
        self.assertEqual(rack.shade(SHOW)['blocked'],['blue'])
        self.assertEqual(rack.versus(SHOW,'glass-a','glass-ab')['output_masks'],[1,1])

    def test_scan_quota_does_not_claim_pending_plate_early(self):
        self.shop.ready(charge=3)
        self.shop.rack.scan(SHOW,'more-pure',1)
        sources = self.shop.rack.origin_summary(SHOW)['stock']
        self.assertEqual(sources[1]['scanned'],3)
        self.assertEqual(sources[1]['consumed'],0)
        initial = self.shop.rack.pending_panels(SHOW)
        self.assertIn('more-pure',initial['pending'])
        self.assertEqual(initial['consumed'],[])
        self.assertEqual(self.shop.rack.state(SHOW)['charge'],3)

    def test_composite_requires_two_charge_even_with_available_glass(self):
        self.shop.ready(charge=1)
        choices = self.shop.rack.capacity(SHOW)['output_capacity']
        both = next(row for row in choices if row['mask']==3)
        self.assertEqual(both,{'mask':3,'glass_available':1,'first_print_fits_charge':False})
        treatment = self.shop.rack.reach(SHOW,3)
        self.assertFalse(treatment['charge_ok'])
        self.assertEqual(treatment['glass'],[{'panel':'glass-ab','source':3,'within_quota':True}])
        self.assertIsNone(self.shop.rack.panel(SHOW,'glass-ab')['used'])

    def test_unregistered_panel_never_consumes_a_reserve(self):
        self.shop.ready()
        untouched = self.shop.rack.state(SHOW)
        with self.assertRaisesRegex(Hold,'glass scan'):
            self.shop.station.act('print',print_order('last','alien',1))
        self.assertEqual(self.shop.rack.state(SHOW),untouched)
        self.shop.rack.scan(SHOW,'alien',1)
        outcome = self.shop.station.act('print',print_order('last','alien',1))
        self.assertEqual(outcome['outcome']['state'],'printed')
        self.assertEqual(self.shop.rack.panel(SHOW,'alien')['used'],'last')
