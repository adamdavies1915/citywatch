import unittest
from unittest.mock import Mock, patch

from citywatch import jefferson


class JeffersonCouncilTests(unittest.TestCase):
    def test_stale_addendum_does_not_hide_current_agenda(self):
        index = Mock()
        index.extract_text.return_value = (
            'Agenda Report for December 09, 2026\nAddendum Agenda Report for December 09, 2026'
        )
        links = []
        for filename in ('agenda_affidavit', 'addendum_affidavit'):
            link = Mock()
            link.get_object.return_value.get.return_value.get_object.return_value = {
                '/URI': 'http://' + jefferson.HOST + '/AGENDA/' + filename + '.pdf'
            }
            links.append(link)
        index.get.return_value = links
        agenda, stale = Mock(), Mock()
        agenda.extract_text.return_value = 'Wednesday, December 9, 2026'
        stale.extract_text.return_value = 'Wednesday, November 18, 2026'
        collector = Mock()
        collector.fetch.get.return_value = (b'', '', '')
        from citywatch.collect import Collector
        collector.safe.side_effect = lambda *args: Collector.safe(collector, *args)
        with patch.object(jefferson, 'PdfReader', side_effect=[
            Mock(pages=[page]) for page in (index, agenda, stale)
        ]):
            jefferson.collect(collector)
        collector.document.assert_called_once()
        _, url, parent = collector.document.call_args.args
        self.assertTrue(url.startswith('https://'))
        self.assertEqual(parent.when, '2026-12-09')
        collector.error.assert_called_once()
