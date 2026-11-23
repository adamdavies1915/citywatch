"""FPA-East's public Document Library Pro meeting folders (no video coverage)."""
import json
import re
from datetime import date, timedelta
from urllib.parse import unquote, urljoin, urlsplit

from .core import Record
from . import parsers as p

INDEX = 'https://www.floodauthority.org/business/board-meetings/'
ENDPOINT = 'https://www.floodauthority.org/wp-admin/admin-ajax.php'
SOURCE = 'floodauthority'
CATEGORIES = {'agendas', 'board-minutes', 'committee-minutes'}


def meeting_date(title, url):
    # Filenames are usually ISO dates; some display titles put the year last.
    for value in [unquote(urlsplit(url).path.rsplit('/', 1)[-1]), title]:
        match = re.search(r'(?<!\d)(20\d{2})[ ._-]+(\d{1,2})[ ._-]+(\d{1,2})(?!\d)', value)
        if match:
            return date(*map(int, match.groups()))
    match = re.search(r'(?<!\d)(\d{1,2})[ ._-]+(\d{1,2})[ ._-]+(20\d{2}|\d{2})(?!\d)', title)
    if match:
        month, day, year = map(int, match.groups())
        return date(year + 2000 if year < 100 else year, month, day)
    raise ValueError('Meeting date not recognized: ' + title)


def collect(collector):
    data, _, _ = collector.fetch.get(INDEX)
    html = data.decode('utf-8')
    match = re.search(r'var dlp_folders_params\s*=\s*(\{[^\n]+?\})', html)
    if not match:
        raise ValueError('FPA document-folder configuration missing')
    params = json.loads(match[1])
    if params.get('ajax_action') != 'dlp_fetch_table' or params.get('ajax_url') != ENDPOINT:
        raise ValueError('FPA document-folder endpoint changed')
    start = collector.today - timedelta(days=collector.config.get('floodauthority_lookback_days', 365))
    end = collector.end
    seen = set()
    found = set()
    for root in p.soup(data).select('.dlp-folders-root[data-shortcode-atts]'):
        atts = json.loads(root['data-shortcode-atts'])
        category = atts.get('doc_category')
        if category not in CATEGORIES:
            continue
        found.add(category)
        years = set()
        for folder in root.select('[data-category-id]'):
            label = folder.select_one('.dlp-category-name')
            year = re.search(r'\b(20\d{2})\b', label.get_text() if label else '')
            if not year:
                continue
            year = int(year[1])
            if not start.year <= year <= end.year:
                continue
            years.add(year)
            query = {'action': params['ajax_action'], '_ajax_nonce': params['ajax_nonce'],
                     'category_id': folder['data-category-id']}
            options = dict(atts, rows_per_page=10000, lazy_load='false')
            query.update({'shortcode_atts[%s]' % key: value for key, value in options.items()})
            url = ENDPOINT

            def read(url=url, query=query):
                response = json.loads(collector.fetch.post_form(url, query)[0])
                if not isinstance(response, dict) or response.get('layout') != 'table' or not isinstance(response.get('html'), str):
                    raise ValueError('Unexpected FPA folder response')
                table = p.soup(response['html']).select_one('table.posts-data-table')
                if table is None:
                    raise ValueError('FPA folder table missing; coverage cannot be verified')
                config = json.loads(table.get('data-config', '{}'))
                if config.get('serverSide') is not False:
                    raise ValueError('FPA folder requires pagination; coverage incomplete')
                rows = table.select('tbody tr[id^="post-row-"]')
                if len(rows) >= 10000:
                    collector.error(SOURCE, url, 'FPA folder row limit reached')
                for row in rows:
                    def read_row(row=row):
                        link = row.select_one('a.dlp-download-link[href]')
                        if link is None:
                            raise ValueError('FPA document download link missing: ' + row['id'])
                        document_url = urljoin(INDEX, link['href'])
                        title = row.find('td').get_text(' ', strip=True)
                        when = meeting_date(title, document_url)
                        if not start <= when <= end:
                            return
                        identity = row['id']
                        if identity in seen:
                            return
                        seen.add(identity)
                        parent = Record(SOURCE + ':' + identity, SOURCE, title, INDEX, 'meeting', '',
                                        meeting='Flood Protection Authority-East — ' + title,
                                        when=when.isoformat(), notify_on_discovery=True)
                        collector.document(title, document_url, parent)
                    collector.safe(SOURCE, url, read_row)
            collector.safe(SOURCE, url, read)
        for year in range(start.year, collector.today.year + 1):
            if year not in years:
                collector.error(SOURCE, INDEX, 'Missing %s folder for %d' % (category, year))
    if found != CATEGORIES:
        raise ValueError('Missing FPA meeting categories: ' + ', '.join(sorted(CATEGORIES - found)))
