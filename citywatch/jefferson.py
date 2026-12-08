"""Collect the current Jefferson Parish Council agenda and published addendum."""
import re
from datetime import datetime
from io import BytesIO
from urllib.parse import urljoin, urlsplit

from pypdf import PdfReader

from .core import Record

SOURCE = 'jefferson_parish_council'
HOST = 'jp-appserver.jeffparish.net'
INDEX = 'https://' + HOST + '/AGENDA/agenda_minutes.pdf'
DATE = r'[A-Za-z]+ \d{1,2}, \d{4}'


def collect(collector):
    data, _, _ = collector.fetch.get(INDEX)
    page = PdfReader(BytesIO(data)).pages[0]
    listing = page.extract_text()
    links = {}
    for annotation in page.get('/Annots', []):
        action = annotation.get_object().get('/A')
        if not action:
            continue
        uri = action.get_object().get('/URI')
        if not uri:
            continue
        target = urlsplit(urljoin(INDEX, str(uri)))
        if target.netloc.lower() == HOST and target.scheme in ('http', 'https'):
            links[target.path.lower()] = target._replace(scheme='https').geturl()

    for name, filename in [('Agenda', 'agenda_affidavit'), ('Addendum Agenda', 'addendum_affidavit')]:
        url = links.get('/agenda/' + filename + '.pdf')
        match = re.search(r'^' + name + r' Report for (' + DATE + ')', listing, re.I | re.M)
        if not match:
            if url or name == 'Agenda':
                collector.error(SOURCE, INDEX, 'Missing meeting date for ' + name)
            continue
        when = datetime.strptime(match[1], '%B %d, %Y').date().isoformat()
        if not collector.in_window(when):
            continue
        if not url:
            collector.error(SOURCE, INDEX, 'Missing PDF link for ' + name)
            continue

        def read_report():
            report, _, _ = collector.fetch.get(url)
            header = PdfReader(BytesIO(report)).pages[0].extract_text()
            date = re.search(DATE, header)
            if not date or datetime.strptime(date[0], '%B %d, %Y').date().isoformat() != when:
                raise ValueError('Report date differs from council index')
            meeting = 'Jefferson Parish Council'
            parent = Record(SOURCE + ':' + when, SOURCE, meeting, INDEX, 'meeting', '',
                            meeting=meeting, when=when)
            collector.document(meeting + ' – ' + name, url, parent)

        collector.safe(SOURCE, url, read_report)
