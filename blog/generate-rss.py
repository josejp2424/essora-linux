#!/usr/bin/env python3
"""Generate Essora's RSS 2.0 feed from blog/index.html (Python standard library)."""
import argparse
from datetime import datetime, timezone
from email.utils import format_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin
import xml.etree.ElementTree as ET

BASE = 'https://www.essora.org/blog/'
ATOM = 'http://www.w3.org/2005/Atom'
ET.register_namespace('atom', ATOM)
MONTHS = {m: i for i, m in enumerate('jan feb mar apr may jun jul aug sep oct nov dec'.split(), 1)}

class Posts(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.posts = []
        self.post = None
        self.field = None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = a.get('class', '').split()
        if tag == 'a' and 'post' in classes:
            self.finish()
            self.post = {'href': a.get('href', ''), 'title': '', 'description': '', 'date': ''}
        if self.post is not None:
            if tag == 'h2': self.field = 'title'
            elif tag == 'p': self.field = 'description'
            elif tag == 'span' and 'post-date' in classes: self.field = 'date'
    def handle_data(self, data):
        if self.post is not None and self.field:
            self.post[self.field] += data
    def handle_endtag(self, tag):
        if tag == 'a' and self.post is not None: self.finish()
        elif (tag, self.field) in [('h2','title'),('p','description'),('span','date')]: self.field = None
    def finish(self):
        if self.post is not None:
            self.posts.append({k: ' '.join(v.split()) for k,v in self.post.items()})
            self.post = None
            self.field = None

def parse_date(value):
    month, day, year = value.replace(',', '').split()
    return datetime(int(year), MONTHS[month[:3].lower()], int(day), tzinfo=timezone.utc)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('index', nargs='?', type=Path, default=Path(__file__).resolve().with_name('index.html'))
    ap.add_argument('-o', '--output', type=Path)
    args = ap.parse_args()
    parser = Posts()
    parser.feed(args.index.read_text(encoding='utf-8'))
    parser.close(); parser.finish()
    if not parser.posts: raise SystemExit('No blog posts found; RSS not overwritten.')
    entries = []
    for post in parser.posts:
        if not all(post.values()): raise SystemExit(f'Incomplete post: {post}')
        url = urljoin(BASE, post['href'])
        if not url.startswith(BASE + 'posts/'): raise SystemExit(f'Unexpected blog post URL: {url}')
        entries.append((parse_date(post['date']), url, post))
    entries.sort(key=lambda entry: entry[0], reverse=True)
    rss = ET.Element('rss', version='2.0')
    channel = ET.SubElement(rss, 'channel')
    for tag, value in [('title','Essora Linux Blog'), ('link',BASE), ('description','Official Essora Linux news, releases and development updates.'), ('language','en'), ('lastBuildDate',format_datetime(entries[0][0], usegmt=True))]:
        ET.SubElement(channel, tag).text = value
    ET.SubElement(channel, f'{{{ATOM}}}link', href=BASE+'rss.xml', rel='self', type='application/rss+xml')
    seen = set()
    for date, url, post in entries:
        if url in seen: continue
        seen.add(url)
        item = ET.SubElement(channel, 'item')
        for tag, value in [('title',post['title']),('link',url),('description',post['description']),('pubDate',format_datetime(date,usegmt=True))]:
            ET.SubElement(item, tag).text = value
        ET.SubElement(item, 'guid', isPermaLink='true').text = url
    ET.indent(rss, space='  ')
    output = args.output or args.index.with_name('rss.xml')
    ET.ElementTree(rss).write(output, encoding='utf-8', xml_declaration=True)
    print(f'{len(seen)} posts written to {output}')

if __name__ == '__main__': main()
