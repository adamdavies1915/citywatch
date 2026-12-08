"""Resolve mailed newsletters to official public issues before digesting them."""
import re
from datetime import datetime
from email import policy
from email.parser import BytesParser
from urllib.parse import unquote

from . import parsers as p
from .core import Record, digest, normalize

BULLETIN = re.compile(r'https://content\.govdelivery\.com/accounts/(?:LANOLA|LANORTA)/bulletins/[0-9a-f]+\b', re.I)


def collect(collector, directory):
    counts = {'public_issues': 0, 'other_mail': 0}
    if not directory.is_dir():
        return counts
    for path in sorted(directory.iterdir()):
        if not path.is_file() or path.name.startswith('.'):
            continue
        when = datetime.fromtimestamp(path.stat().st_mtime, p.ZONE).date().isoformat()
        if not collector.in_window(when):
            continue
        outcome = collector.safe('newsletters', 'local newsletter inbox',
                                 lambda: read(collector, path, when))
        if outcome:
            counts[outcome] += 1
    return counts


def read(collector, path, when):
    if path.stat().st_size > 26214400:
        raise ValueError('Newsletter message exceeds inbox size limit')
    with path.open('rb') as stream:
        message = BytesParser(policy=policy.default).parse(stream)
    subject = normalize(str(message.get('Subject', ''))).casefold()
    if not subject or message.get('Auto-Submitted', 'no').lower() != 'no':
        return 'other_mail'
    urls = []
    for part in message.walk():
        if part.get_content_type() not in ('text/html', 'text/plain') or part.get_content_disposition() == 'attachment':
            continue
        # GovDelivery wraps the public URL in percent-encoded click tracking links.
        for url in BULLETIN.findall(unquote(part.get_content())):
            if url not in urls:
                urls.append(url)
    for url in urls[:5]:
        data, _, raw_hash = collector.fetch.get(url)
        page = p.soup(data)
        heading = page.select_one('.bulletin_subject')
        body = page.select_one('#bulletin_body')
        if not heading or not body or not p.text(body):
            raise ValueError('Public newsletter format changed at ' + url)
        title = p.text(heading)
        if title.casefold() == subject:
            dateline = page.select_one('.dateline')
            sent = re.search(r'\b(\d{2}/\d{2}/\d{4})\b', p.text(dateline)) if dateline else None
            if sent:
                when = datetime.strptime(sent[1], '%m/%d/%Y').date().isoformat()
            collector.record(Record('newsletter:' + digest(url), 'newsletters', title, url,
                                    'announcement', p.text(body), when=when, raw_hash=raw_hash,
                                    notify_on_discovery=True))
            return 'public_issues'
    return 'other_mail'
