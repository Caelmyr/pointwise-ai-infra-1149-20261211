from filterfolio.specimen import Booking
from filterfolio.storage import Hold
from support import Case,SHOW,model


class TestSpecimen(Case):
    def test_registered_colors_keep_physical_order(self):
        plan = model()
        result = self.shop.specimens.register(plan)
        config = Booking(self.shop.proof).plan(SHOW)
        self.assertTrue(result['registered'])
        self.assertEqual(config['filters'],['amber','blue'])
        self.assertEqual(self.shop.specimens.from_filters(SHOW,['blue'])['mask'],2)
        self.assertEqual(self.shop.specimens.from_filters(SHOW,['blue','amber'])['mask'],3)
        self.assertEqual(self.shop.specimens.from_filters(SHOW,[])['mask'],0)

    def test_page_registration_replays_reordered_roster(self):
        draft = model(names=['upper','lower'])
        first = self.shop.specimens.register(draft)
        draft['strips'].reverse()
        draft['jobs'].reverse()
        second = self.shop.specimens.register(draft)
        self.assertFalse(second['registered'])
        self.assertEqual(first['plan'],second['plan'])
        self.assertEqual(self.shop.specimens.plan(SHOW)['strips'],['lower','upper'])
        self.assertEqual(len(self.shop.specimens.roster()),1)

    def test_filter_reorder_conflicts_with_immutable_catalog(self):
        book = self.shop.specimens
        before = model()
        book.register(before)
        altered = {**before,'filters':list(reversed(before['filters']))}
        with self.assertRaisesRegex(Hold,'already fixed'):
            book.register(altered)
        self.assertEqual(book.plan(SHOW)['filters'],before['filters'])
        self.assertEqual(book.meaning(SHOW,1)['selected'],['amber'])

    def test_invalid_mask_and_repeated_catalog_id_are_atomic(self):
        book = self.shop.specimens
        invalid = model()
        invalid['jobs'][0]['wanted'] = 4
        with self.assertRaises(Hold):
            book.register(invalid)
        duplicate = model()
        duplicate['jobs'].append(duplicate['jobs'][0])
        with self.assertRaisesRegex(Hold,'repeats'):
            book.register(duplicate)
        self.assertEqual(book.roster(),[])
        self.assertTrue(book.register(model())['registered'])

    def test_definition_of_containing_mask_includes_more_colors(self):
        current = self.shop.specimens
        current.register(model())
        by_amber = current.meaning(SHOW,1)
        self.assertEqual([r['mask'] for r in by_amber['compatible']],[1,3])
        self.assertEqual(by_amber['compatible'][1]['extra'],['blue'])
        combined = current.shared_colors(SHOW,1,3)
        self.assertEqual(combined['shared'],['amber'])
        self.assertEqual(combined['charge_separate'],3)
        self.assertEqual(combined['charge_combined'],2)

    def test_mask_relabeling_preserves_physical_filter_identity(self):
        book = self.shop.specimens
        book.register(model())
        book.register(model(name='reverse',filters=['blue','amber']))
        transformed = book.relabel(SHOW,'reverse',1)
        self.assertEqual(transformed['target_mask'],2)
        self.assertEqual(transformed['mapped'],['amber'])
        self.assertFalse(book.compare(SHOW,'reverse')['bit_order_matches'])
        self.assertTrue(book.strip_changes(SHOW,'reverse')['equal_roster'])

    def test_named_jobs_keep_source_glass_labels_separate(self):
        book = self.shop.specimens
        book.register(model(names=['one','two']))
        plan = book.agenda_groups(SHOW)
        self.assertEqual(len(plan['items']),3)
        self.assertEqual(book.agenda_cost(SHOW,'mixed')['charge'],2)
        self.assertEqual(book.job_positions(SHOW)['jobs']['blue'],['mixed','pure-b'])
        self.assertEqual(book.mask_widths(SHOW)['physical_cells'],8)
        self.assertEqual(book.cover(SHOW,1)['bypass_filters'],['blue'])
