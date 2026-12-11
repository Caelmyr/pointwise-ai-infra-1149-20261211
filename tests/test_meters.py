from filterfolio.meters import MeterDesk
from filterfolio.storage import Hold
from support import Case,SHOW,leaf,model,reading


class TestMeters(Case):
    def setUp(self):
        super().setUp()
        self.shop.specimens.register(model())
        self.meters = self.shop.meters

    def test_explicit_zero_and_opaque_record_are_distinct(self):
        mask = {'strip':None,'mask':None,'rev':None,'total':None,'visible':False}
        posted = self.post('page',mask,reading('witness',0,0))
        self.assertEqual(posted['masked'],1)
        self.assertEqual(posted['rows'],1)
        proof = self.meters.report(SHOW)
        self.assertEqual(proof['strips'][0]['readings'],[{'mask':0,'revision':1,'total':0}])
        self.assertEqual(len(proof['strips'][0]['issues']),3)
        self.assertEqual(self.meters.coverage(SHOW)['coverage'][0]['missing'],3)

    def test_replay_canonicalizes_line_order(self):
        first = leaf('source',[5,2,2,1])
        self.assertTrue(self.meters.post(SHOW,first)['stored'])
        canonical = self.meters.report(SHOW)
        changed_order = {**first,'readings':list(reversed(first['readings']))}
        self.assertFalse(self.meters.post(SHOW,changed_order)['stored'])
        self.assertEqual(self.meters.report(SHOW),canonical)
        self.assertEqual(len(self.meters.arrivals(SHOW)['pages']),1)
        with self.assertRaisesRegex(Hold,'different page'):
            self.meters.post(SHOW,leaf('source',[6,2,2,1]))

    def test_repeat_cell_on_distinct_pages_has_one_calibration_identity(self):
        self.meters.post(SHOW,leaf('source',[5,2,2,1]))
        before = self.meters.report(SHOW)
        self.post('duplicate',reading('witness',0,5),reading('witness',3,1))
        cold = MeterDesk(self.shop.proof)
        self.assertEqual(cold.report(SHOW),before)
        duplicated = cold.duplicate_rows(SHOW)['repeated']
        self.assertEqual(len(duplicated),2)
        self.assertEqual(duplicated[0]['pages'],['duplicate','source'])
        self.assertFalse(cold.exclude(SHOW,'duplicate')['changes'])

    def test_highest_conflict_needs_new_revision(self):
        self.post('initial',reading('witness',3,1,2))
        self.post('same-revision',reading('witness',3,2,2))
        stable = self.meters.report(SHOW)
        self.post('older',reading('witness',3,1))
        self.assertEqual(self.meters.report(SHOW),stable)
        conflict = self.meters.conflict_levels(SHOW,'witness',3)
        self.assertEqual(conflict['active'],{'revision':2,'values':[1,2],'conflicts':True})
        self.post('recap',reading('witness',3,2,3))
        self.assertEqual(self.meters.history(SHOW,'witness',3)['origins'][0]['total'],2)
        self.assertEqual(self.meters.coverage(SHOW)['coverage'][0]['conflicts'],0)

    def test_outside_physical_strip_aborts_entire_page(self):
        standard = reading('witness',2,1)
        alien = reading('unlisted',1,4)
        before = self.meters.report(SHOW)
        with self.assertRaisesRegex(Hold,'roster'):
            self.post('whole',standard,alien)
        self.assertEqual(self.meters.report(SHOW),before)
        self.assertEqual(self.meters.arrivals(SHOW)['pages'],[])
        self.assertTrue(self.post('whole',standard)['stored'])
        self.assertEqual(self.meters.page_coverage(SHOW,'whole')['physical_cells'],1)

    def test_omitting_only_origin_removes_support(self):
        self.post('old',reading('witness',0,2),reading('witness',1,1))
        self.post('new',reading('witness',0,5,rev=2))
        result = self.meters.exclude(SHOW,'new')
        self.assertTrue(result['changes'])
        self.assertEqual(result['changed_strips'],['witness'])
        self.assertNotEqual(result['before'],result['after'])
        self.assertEqual(self.meters.report(SHOW)['evidence'],result['before'])
        self.assertEqual(self.meters.history(SHOW,'witness',0)['origins'][0]['total'],5)

    def test_compare_pages_detects_conflicting_versions_on_same_cell(self):
        self.post('first',reading('witness',2,1,1))
        self.post('second',reading('witness',2,2,2))
        changes = self.meters.compare_pages(SHOW,'first','second')
        self.assertTrue(changes['same_cells'])
        self.assertEqual(changes['matched'],0)
        self.assertEqual(changes['first_only'],[('witness',2,1,1)])
        self.assertEqual(changes['second_only'],[('witness',2,2,2)])
        self.assertEqual(self.meters.report(SHOW)['strips'][0]['readings'][0]['revision'],2)

    def test_different_strips_with_same_mask_never_overwrite_each_other(self):
        other = model(name='two-strips',names=['north','south'])
        self.shop.specimens.register(other)
        self.meters.post('two-strips',leaf('north-a',[8,2,2,1],strip='north',rev=5))
        self.meters.post('two-strips',leaf('south-a',[4,1,3,1],strip='south',rev=1))
        data = self.meters.report('two-strips')
        north,south = data['strips']
        self.assertEqual(north['readings'][0]['total'],8)
        self.assertEqual(south['readings'][0]['total'],4)
        self.assertEqual(south['readings'][0]['revision'],1)
        self.assertEqual(north['issues'],[])
        self.assertEqual(south['issues'],[])
