"""Discover newsletter issues listed on official Council member profiles."""
from datetime import datetime
from urllib.parse import urljoin, urlsplit

from . import parsers as p
from .core import Record, digest

DIRECTORY = 'https://council.nola.gov/councilmembers/'
SOURCE = 'newsletters'


def collect(collector):
    directory = p.soup(collector.fetch.get(DIRECTORY)[0])
    profiles = {urljoin(DIRECTORY, a['href']): p.text(a)
                for a in directory.select('main a[href]') if p.text(a).startswith('Learn more about ')}
    if len(profiles) != 7:
        collector.error(SOURCE, DIRECTORY, f'Expected seven councilmember profiles, found {len(profiles)}')
    coverage = {}
    for url, label in sorted(profiles.items()):
        name = label.removeprefix('Learn more about ')
        coverage[name] = collector.safe(SOURCE, url, lambda: read_profile(collector, url))
    return coverage


def read_profile(collector, url):
    page = p.soup(collector.fetch.get(url)[0])
    if not page.select_one('main h1 small'):
        raise ValueError('Councilmember profile missing')
    heading = next((h for h in page.select('main h2, main h3, main h4')
                    if p.text(h).casefold() == 'newsletters'), None)
    if heading is None:
        return 'No newsletter list'
    listing = heading.find_next_sibling()
    if not listing or listing.name != 'ul':
        raise ValueError('Newsletter list format changed')
    rows = listing.find_all('li', recursive=False)
    for row in rows:
        collector.safe(SOURCE, url, lambda: read_issue(collector, url, row))
    return len(rows)


def read_issue(collector, profile, row):
    when = datetime.strptime(p.text(row.find('strong')), '%B %d, %Y').date().isoformat()
    if not collector.in_window(when):
        return
    link = row.select_one('a[href]')
    url = p.canonical(urljoin(profile, link['href']))
    title = p.text(link)
    record = Record('newsletter:' + digest(url), SOURCE, title, url, 'announcement', '',
                    when=when, parent_url=profile, notify_on_discovery=True)
    if urlsplit(url).hostname == 'content.govdelivery.com':
        data, _, record.raw_hash = collector.fetch.get(url)
        body = p.soup(data).select_one('#bulletin_body')
        if not body or not p.text(body):
            raise ValueError('Newsletter body missing at ' + url)
        record.text = p.text(body)
        collector.record(record)
    else:
        collector.document(title, url, record)
