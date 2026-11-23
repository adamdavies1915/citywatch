import json
import tempfile
import unittest
from dataclasses import replace
from datetime import date
from unittest.mock import Mock

from citywatch.collect import Collector
from citywatch.core import Matcher, Record, Store
from citywatch.floodauthority import INDEX, collect, meeting_date


def index():
    roots = []
    for category in ('agendas', 'board-minutes', 'committee-minutes'):
        roots.append('<ul class="dlp-folders-root" data-shortcode-atts=\'%s\'>%s</ul>' % (
            json.dumps({'doc_category': category}), ''.join(
                '<li data-category-id="%s-%s"><span class="dlp-category-name">%s %s</span></li>' %
                (category, year, category, year) for year in (2024, 2025, 2026))))
    return ('<script>var dlp_folders_params = ' + json.dumps({
        'ajax_action': 'dlp_fetch_table', 'ajax_nonce': 'fresh',
        'ajax_url': 'https://www.floodauthority.org/wp-admin/admin-ajax.php'}) + '</script>' + ''.join(roots)).encode()


def listing(title='2026 10 15 Board Minutes', filename='2026-10-15-minutes.pdf'):
    return {'layout': 'table', 'html': '''<table class="posts-data-table" data-config='{"serverSide":false}'>
    <tbody><tr id="post-row-42"><td>%s</td><td><a class="dlp-download-link" href="https://www.floodauthority.org/wp-content/uploads/%s">Download</a></td></tr></tbody></table>''' % (title, filename)}


class FloodAuthorityTests(unittest.TestCase):
    def collector(self):
        fetch = Mock()
        fetch.get.return_value = (index(), 'text/html', 'hash')
        fetch.post_form.return_value = (json.dumps(listing()).encode(), 'application/json', 'hash')
        c = Collector(fetch, {'lookback_days':45, 'lookahead_days':60}, date(2026,11,22), Mock())
        c.document = Mock()
        return c

    def test_dynamic_year_folders_and_duplicate_document(self):
        c = self.collector();collect(c)
        self.assertFalse(c.errors)
        self.assertEqual(c.fetch.post_form.call_count, 6)
        for call in c.fetch.post_form.call_args_list:
            query = call.args[1]
            self.assertEqual(query['_ajax_nonce'], 'fresh')
            self.assertNotIn('2024', query['category_id'])
        c.document.assert_called_once()
        parent = c.document.call_args.args[2]
        self.assertEqual(parent.when, '2026-10-15')
        self.assertTrue(parent.notify_on_discovery)

    def test_one_failed_folder_keeps_other_documents(self):
        c = self.collector()
        c.fetch.post_form.side_effect = [ValueError('unavailable')] + [(json.dumps(listing()).encode(), 'application/json','hash')] * 5
        collect(c)
        self.assertEqual(len(c.errors), 1)
        c.document.assert_called_once()

    def test_unknown_dates_and_pagination_are_reported(self):
        c = self.collector();c.fetch.post_form.return_value = (json.dumps(listing('Minutes', 'minutes.pdf')).encode(),'application/json','hash');collect(c)
        self.assertTrue(c.errors);c.document.assert_not_called()
        c = self.collector();data = listing();data['html'] = data['html'].replace('false', 'true')
        c.fetch.post_form.return_value = (json.dumps(data).encode(),'application/json','hash');collect(c)
        self.assertTrue(c.errors);c.document.assert_not_called()

    def test_older_documents_skip_but_late_minutes_within_year_are_collected(self):
        c = self.collector();c.fetch.post_form.return_value = (json.dumps(listing('2025 12 18 Board Minutes', '2025-12-18-minutes.pdf')).encode(),'application/json','hash')
        collect(c);c.document.assert_called_once()
        c = self.collector();c.fetch.post_form.return_value = (json.dumps(listing('2024 11 21 Board Minutes', '2024-11-21-minutes.pdf')).encode(),'application/json','hash')
        collect(c);c.document.assert_not_called()

    def test_missing_categories_fail_visibly(self):
        c = self.collector();c.fetch.get.return_value = (index().replace(b'board-minutes',b'other'), 'text/html','hash')
        with self.assertRaisesRegex(ValueError, 'Missing FPA meeting categories'):collect(c)

    def test_dates_from_filename_and_us_title(self):
        self.assertEqual(meeting_date('07 17 2025 Board Minutes', 'https://www.floodauthority.org/untitled.pdf'),date(2025,7,17))
        self.assertEqual(meeting_date('Minutes', 'https://www.floodauthority.org/2026%2010%2015.pdf'),date(2026,10,15))

    def test_nonstandard_site_dates(self):
        self.assertEqual(meeting_date('Notice of Public Meeting 12.11.2025', 'https://www.floodauthority.org/notice.pdf'), date(2025,12,11))
        self.assertEqual(meeting_date('08 21 25 Board Meeting Minutes', 'https://www.floodauthority.org/minutes.pdf'), date(2025,8,21))

    def test_late_minutes_alert_once_and_revisions_alert_baseline_respected(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(tmp)
            matcher = Matcher([{'id':'cycling','priority':'direct','pattern':'bicycles'}])
            r = Record('fpa:42:p1','floodauthority','Minutes',INDEX,'document','Restrict bicycles.',
                       when='2026-10-15',notify_on_discovery=True)
            today = date(2026,11,22)
            self.assertTrue(store.observe(r,matcher,today))
            self.assertFalse(store.observe(r,matcher,today))
            self.assertTrue(store.observe(replace(r,text='Permit bicycles.'),matcher,today))
            self.assertFalse(store.observe(replace(r,key='baseline'),matcher,today,baseline=True))
            self.assertFalse(store.observe(replace(r,key='other',notify_on_discovery=False),matcher,today))
            store.db.close()

if __name__ == '__main__': unittest.main()
