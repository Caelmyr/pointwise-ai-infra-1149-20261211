"""Boundary regressions for inclusive mask counters -> exact source groups.

The counter grid is inclusive (``r[m] = sum_{i superset m} x[i]``); the permit
needs the Möbius-inverted exact combination counts, including mask 0.
"""
from pathlib import Path

from filterfolio.overlap import Analysis
from filterfolio.overlap.census import exact_buckets, include_count
from filterfolio.permit import Permits
from filterfolio.storage import Hold
from filterfolio.shop import Shop
from support import Case, SHOW, leaf, model, reading


class TestExactReduction(Case):
    def test_task_contrast_vectors_invert_to_exact_groups(self):
        self.assertEqual(exact_buckets([4, 2, 2, 1]), [1, 1, 1, 1])
        self.assertEqual(exact_buckets([4, 2, 2, 2]), [2, 0, 0, 2])
        self.assertEqual(exact_buckets([4, 3, 3, 2]), [0, 1, 1, 2])
        self.assertEqual(exact_buckets([5, 2, 2, 1]), [2, 1, 1, 1])

    def test_inversion_round_trips_three_color_grid(self):
        exact = [1, 2, 3, 4, 5, 6, 7, 8]
        inclusive = [include_count(exact, mask) for mask in range(8)]
        self.assertEqual(inclusive, [36, 20, 22, 12, 26, 14, 15, 8])
        self.assertEqual(exact_buckets(inclusive), exact)

    def test_reconstructed_counters_close_against_raw_readings(self):
        self.shop.sample((4, 2, 2, 1))
        report = self.shop.analysis.report(SHOW)
        strip = report['strips'][0]
        self.assertEqual(strip['status'], 'ready')
        self.assertEqual(strip['observed'], [4, 2, 2, 1])
        self.assertEqual(strip['stock'], [1, 1, 1, 1])
        self.assertEqual(strip['rebuilt'], [4, 2, 2, 1])
        self.assertTrue(strip['closed'])
        self.assertEqual(report['stock'], [
            {'mask': 0, 'units': 1}, {'mask': 1, 'units': 1},
            {'mask': 2, 'units': 1}, {'mask': 3, 'units': 1}])
        check = self.shop.analysis.fit_check(SHOW, 'witness')
        self.assertTrue(check['checked'] and check['all_equal'])
        self.assertEqual(self.shop.analysis.reconciliation(SHOW)['strips'][0]['exact_groups'],
                         [1, 1, 1, 1])

    def test_second_contrast_has_no_exact_pure_a_or_b(self):
        self.shop.sample((4, 2, 2, 2))
        report = self.shop.analysis.report(SHOW)
        self.assertEqual([row['units'] for row in report['stock']], [2, 0, 0, 2])
        self.assertTrue(self.shop.analysis.exact_total(SHOW)['balanced'])

    def test_impossible_grid_names_strip_and_suspends_issuance(self):
        self.shop.specimens.register(model())
        self.post('bad-grid', *[reading('witness', i, q)
                                for i, q in enumerate([4, 3, 3, 1])])
        report = self.shop.analysis.report(SHOW)
        strip = report['strips'][0]
        self.assertEqual(strip['status'], 'inconsistent')
        self.assertEqual(strip['stock'], [-1, 2, 2, 1])
        self.assertEqual(strip['contradictions'], [{'mask': 0, 'exact': -1}])
        blocked = self.shop.analysis.reasons(SHOW)['blocked']
        self.assertEqual(blocked, [{'strip': 'witness', 'reason': 'inconsistent'}])
        with self.assertRaisesRegex(Hold, 'witness'):
            self.shop.exporter.issue(SHOW, 4)
        self.assertEqual(self.shop.exporter.issued(), [])
        totals = self.shop.analysis.exact_total(SHOW)
        self.assertFalse(totals['complete'])
        self.assertTrue(totals['contradictions'])

    def test_one_contradictory_strip_cannot_be_offset_by_another(self):
        self.shop.specimens.register(model(names=['good', 'bad']))
        self.shop.meters.post(SHOW, leaf('good-page', [4, 2, 2, 1], strip='good'))
        self.shop.meters.post(SHOW, leaf('bad-page', [4, 3, 3, 1], strip='bad'))
        report = Analysis(self.shop.proof).report(SHOW)
        statuses = {sheet['strip']: sheet['status'] for sheet in report['strips']}
        self.assertEqual(statuses, {'good': 'ready', 'bad': 'inconsistent'})
        # The good strip alone would contribute [1,1,1,1]; the batch card must
        # still be refused because the bad strip has a negative colorless group.
        with self.assertRaisesRegex(Hold, 'bad'):
            Permits(self.shop.proof).issue(SHOW, 4)
        self.assertEqual(Permits(self.shop.proof).issued(), [])

    def test_split_pages_and_single_page_build_identical_permit(self):
        self.shop.sample((4, 2, 2, 1))  # splits masks 0-1 and 2-3 across pages
        split_card = self.shop.exporter.issue(SHOW, 4)
        equivalent = Shop(Path(self.root) / 'equivalent')
        equivalent.specimens.register(model())
        equivalent.meters.post(SHOW, leaf('whole', [4, 2, 2, 1]))
        whole_card = equivalent.exporter.issue(SHOW, 4)
        self.assertEqual(split_card['evidence'], whole_card['evidence'])
        self.assertEqual(split_card['source_stock'], [1, 1, 1, 1])
        self.assertEqual(split_card['permit'], whole_card['permit'])

    def test_reordered_equivalent_readings_keep_same_evidence(self):
        self.shop.specimens.register(model())
        page = leaf('source', [4, 2, 2, 1])
        self.assertTrue(self.shop.meters.post(SHOW, page)['stored'])
        canonical = self.shop.meters.report(SHOW)
        reordered = {**page, 'readings': list(reversed(page['readings']))}
        self.assertFalse(self.shop.meters.post(SHOW, reordered)['stored'])
        self.assertEqual(self.shop.meters.report(SHOW), canonical)

    def test_occluded_cell_stays_pending_and_blocks_card(self):
        self.shop.specimens.register(model())
        readings = [reading('witness', 0, 4), reading('witness', 1, 2),
                    {'strip': 'witness', 'mask': 3, 'rev': 1, 'total': 1, 'visible': False}]
        self.post('partly-occluded', *readings)
        report = self.shop.analysis.report(SHOW)
        self.assertEqual(report['strips'][0]['status'], 'pending')
        self.assertTrue(any(issue['state'] == 'missing' for issue in report['strips'][0]['issues']))
        with self.assertRaisesRegex(Hold, 'still need'):
            self.shop.exporter.issue(SHOW, 4)
