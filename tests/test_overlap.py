from filterfolio.overlap import Analysis
from filterfolio.overlap.census import by_rank,include_count
from filterfolio.storage import Hold
from support import Case,SHOW,leaf,model,reading


class TestOverlap(Case):
    def test_empty_data_is_pending_not_zero_proof(self):
        self.shop.specimens.register(model())
        unresolved = self.shop.analysis.report(SHOW)
        self.assertEqual(unresolved['available'],0)
        self.assertEqual(unresolved['strips'][0]['status'],'pending')
        self.assertEqual(len(unresolved['strips'][0]['issues']),4)
        self.assertEqual(len(self.shop.analysis.blind_cells(SHOW)['masks']),4)
        with self.assertRaisesRegex(Hold,'still need'):
            self.shop.exporter.issue(SHOW,2)

    def test_zero_count_is_usable_and_does_not_appear_as_candidate(self):
        self.shop.sample((0,0,0,0))
        analysis = Analysis(self.shop.proof)
        totals = analysis.report(SHOW)
        self.assertEqual(totals['available'],1)
        self.assertEqual(totals['strips'][0]['samples'],0)
        self.assertEqual(totals['stock'],[{'mask':mask,'units':0} for mask in range(4)])
        self.assertEqual(analysis.scope(SHOW,1)['compatible_sources'],[])
        self.assertTrue(analysis.exact_total(SHOW)['balanced'])

    def test_raw_counters_remain_reportable_with_mask_names(self):
        self.shop.sample((5,2,2,1))
        analysis = self.shop.analysis
        check = analysis.raw_masks(SHOW,0)
        self.assertEqual(check['total_observed'],5)
        self.assertEqual(check['sheets'][0]['strip'],'witness')
        self.assertEqual(analysis.scope(SHOW,3)['filters'],['amber','blue'])
        self.assertEqual(analysis.raw_masks(SHOW,3)['total_observed'],1)
        self.assertEqual(analysis.reasons(SHOW)['blocked'],[])

    def test_containment_checks_joint_counter_and_marks_reversed_readings(self):
        self.shop.sample((8,4,4,2))
        base = self.shop.analysis.pair_gaps(SHOW,1,2)
        self.assertEqual(base['masks'],[1,2,3])
        self.assertFalse(base['strips'][0]['inconsistent'])
        self.post('replacement',reading('witness',3,5,2))
        fresh = self.shop.analysis.pair_gaps(SHOW,1,2)
        self.assertEqual(fresh['strips'][0]['counts'],[4,4,5])
        self.assertTrue(fresh['strips'][0]['inconsistent'])
        self.assertNotEqual(base['evidence'],fresh['evidence'])

    def test_delivery_partition_does_not_change_strip_review(self):
        before = self.shop.sample()
        self.post('overlap',reading('witness',3,1),reading('witness',1,2))
        current = self.shop.analysis.report(SHOW)
        self.assertEqual(current,before)
        self.assertEqual(self.shop.analysis.units_by_strip(SHOW,3)['strips'],[
            {'strip':'witness','status':'ready','units':1}])
        self.assertEqual(current['available'],1)

    def test_projection_preserves_same_source_rows_across_collapsed_outputs(self):
        self.shop.sample()
        result = self.shop.analysis.projections(SHOW,1)
        self.assertEqual([row['output'] for row in result['by_output']],[0,1])
        sources = [[x['source'] for x in row['sources']] for row in result['by_output']]
        self.assertEqual(sources,[[0,2],[1,3]])
        self.assertEqual(self.shop.analysis.units_by_strip(SHOW,3)['strips'][0]['units'],1)
        self.assertTrue(all(row['total']>0 for row in result['by_output']))

    def test_independent_marginal_back_projection_calculates_all_populations(self):
        stock = [1,2,3,4,5,6,7,8]
        self.assertEqual(include_count(stock,0),36)
        self.assertEqual(include_count(stock,5),14)
        self.assertEqual(include_count(stock,7),8)
        self.assertEqual(by_rank(stock),[
            {'population':0,'count':1},{'population':1,'count':10},
            {'population':2,'count':17},{'population':3,'count':8}])

    def test_crop_counters_allow_exact_large_calibration_units(self):
        large = (1<<53)+3
        self.shop.specimens.register(model())
        self.shop.meters.post(SHOW,leaf('large',[large,0,0,0]))
        self.assertEqual(self.shop.analysis.scope(SHOW,0)['exclusive_units'],large)
        self.assertEqual(self.shop.analysis.raw_masks(SHOW,0)['total_observed'],large)
        permit = self.shop.exporter.issue(SHOW,1)
        self.assertEqual(permit['source_stock'],[large,0,0,0])
        self.assertTrue(self.shop.analysis.exact_total(SHOW)['balanced'])
