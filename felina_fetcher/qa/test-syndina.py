"""Offline unit tests; actual requests loopback and feedparser fixture tests when available."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine_test_support import load_engine
load_engine('syndina')
from felina_fetcher.engines.syndina import feed_engine as fe, enclosure_downloader as ed, provider_store as ps
from felina_fetcher.engines.syndina.provider_catalogue import STARTER_FEEDS
from felina_fetcher.core.discovery import discover_specs

RSS = b'''<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">
<channel><title>Example podcast</title><link>https://example.org/</link><description>Test</description>
<item><title>Episode one</title><link>https://example.org/episode</link><guid>urn:one</guid>
<pubDate>Fri, 18 Dec 2026 12:00:00 GMT</pubDate><description>Example summary</description>
<itunes:duration>12:34</itunes:duration><enclosure url="https://example.org/track.mp3" length="3" type="audio/mpeg"/></item>
<item><title>Undated</title><description>Unknown publication</description></item></channel></rss>'''
ATOM = b'''<feed xmlns="http://www.w3.org/2005/Atom"><title>Atom test</title><id>urn:test</id>
<updated>2026-12-10T12:00:00Z</updated><entry><title>Atom entry</title><id>urn:item</id>
<updated>2026-12-09T12:00:00Z</updated><link href="https://example.org/entry"/>
<link rel="enclosure" type="audio/mpeg" length="3" href="https://example.org/atom.mp3"/>
<summary>Summary</summary></entry></feed>'''

def fixture(raw, **kwargs):
    return {'version':'rss20','feed':{'title':'Fixture'},'entries':[
        {'id':'urn:1','title':'Episode','published':'Fri, 18 Dec 2026 12:00:00 GMT',
         'link':'episode','itunes_duration':'12:34','summary':'<b>summary</b>',
         'enclosures':[{'href':'track.mp3','type':'audio/mpeg','length':'3'}]},
        {'title':'Undated','enclosures':[{'href':'file:///tmp/x'},{'href':'https://example.org/zero.mp3','length':'0'}]}
    ]}

class CoreTests(unittest.TestCase):
    def test_identity(self):
        spec=next(s for s in discover_specs() if s.id=="syndina")
        self.assertEqual(spec.id,'syndina')
        self.assertIn(spec.version, ('0.0.7', '0.0.8'))
        self.assertTrue(spec.logo.is_file())

    def test_catalogue(self):
        self.assertEqual(len(STARTER_FEEDS),44)
        self.assertEqual(len(set(STARTER_FEEDS.values())),44)
        self.assertIn('NPR Planet Money',STARTER_FEEDS)
        self.assertEqual(sum(x.startswith('http:') for x in STARTER_FEEDS.values()),3)

    def test_provider_casefold_override_and_resolve(self):
        merged=ps.merged_providers({'bbc news':'https://example.org/custom'})
        self.assertEqual(len(merged),44)
        self.assertEqual(ps.resolve_provider('BBC NEWS',merged)[1],'https://example.org/custom')
        self.assertEqual(ps.resolve_provider('https://example.org/a',merged),('Custom Feed','https://example.org/a'))

    def test_provider_transactions(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'new'/'feeds.json'
            self.assertEqual(ps.load_personal(p),{})
            current=ps.save_personal(p,{'My Feed':'https://example.org/feed'},expected={})
            self.assertEqual(ps.load_personal(p),current)
            with self.assertRaises(fe.FetchError):
                ps.save_personal(p,{},expected={})
            old=p.read_bytes()
            with self.assertRaises(fe.FetchError):
                ps.save_personal(p,{'A':'file:///tmp/x'},expected=current)
            self.assertEqual(old,p.read_bytes())
            p.write_text('broken')
            with self.assertRaises(fe.FetchError):
                ps.save_personal(p,{})
            self.assertEqual(p.read_text(),'broken')
            self.assertEqual(list(p.parent.iterdir()),[p])

    def test_provider_casefold_duplicate(self):
        with self.assertRaises(fe.FetchError):
            ps.validate_mapping({'Name':'https://a.test/a','name':'https://b.test/b'})

    def test_normalization(self):
        f=fe.parse_feed(RSS,'Provider','https://example.org/feed.xml',parser=fixture)
        self.assertEqual(f.items[0].enclosures[0].url,'https://example.org/track.mp3')
        self.assertEqual(f.items[0].published_utc,'2026-12-18T12:00:00+00:00')
        self.assertEqual(f.items[1].published,'')
        self.assertEqual(f.items[1].published_utc,'')
        self.assertEqual(len(f.items[1].enclosures),1)
        self.assertEqual(f.items[1].enclosures[0].length,0)
        value=f.to_dict()
        self.assertNotIn('raw',value)
        self.assertEqual(value['items'][0]['enclosures'][0]['size_readable'],'3 B')
        json.dumps(value)

    def test_limit_and_dates(self):
        self.assertEqual(len(fe.parse_feed(RSS,'X','https://a.test/',limit=0,parser=fixture).items),0)
        self.assertEqual(len(fe.parse_feed(RSS,'X','https://a.test/',limit=1,parser=fixture).items),1)
        for bad in (-1,10001,True):
            with self.assertRaises(fe.FetchError): fe.valid_limit(bad)
        for bad in (0,121,float('nan'),True):
            with self.assertRaises(fe.FetchError): fe.valid_timeout(bad)

    def test_url_validation(self):
        for bad in ('file:///tmp/x','ftp://a.test/a','https://user:password@a.test','https://','http://a.test:99999','https://a.test/a b','https://a.test\\b','https://a.test:0'):
            with self.subTest(bad=bad),self.assertRaises(fe.FetchError): fe.validate_url(bad)
        self.assertEqual(fe.validate_url('  https://example.org/a '),'https://example.org/a')

    def test_parse_errors(self):
        with self.assertRaises(fe.FetchError): fe.parse_feed(b'<html/>','X','https://a.test/',parser=lambda *a,**kw:{})
        with self.assertRaises(fe.FetchError): fe.parse_feed(b'<!DOCTYPE rss><rss/>','X','https://a.test/',parser=fixture)
        with self.assertRaises(fe.FetchError): fe.parse_feed(RSS,'X','https://a.test/',parser=lambda *a,**kw:{'bozo':True,'bozo_exception':'bad XML'})
        f=fe.parse_feed(RSS,'X','https://a.test/',parser=lambda *a,**kw:{**fixture(RSS),'bozo':True,'bozo_exception':'recoverable'})
        self.assertEqual(f.warnings,('recoverable',))
        empty=fe.parse_feed(RSS,'X','https://a.test/',parser=lambda *a,**kw:{'version':'rss20','entries':[]})
        self.assertEqual(empty.total_entries,0)

    def test_cancellation(self):
        stop=threading.Event(); stop.set()
        with self.assertRaises(fe.Cancelled): fe.parse_feed(RSS,'X','https://a.test/',cancel=stop,parser=fixture)
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(fe.Cancelled):
                ed.download_enclosure('https://a.test/a',Path(d)/'none',cancel=stop)
            self.assertFalse((Path(d)/'none').exists())

    def test_lengths(self):
        self.assertEqual(fe.format_bytes(0),'0 B')
        self.assertEqual(fe.format_bytes(1024),'1.0 KiB')
        for bad in ('nan','inf',-1,'x'):
            self.assertEqual(fe.format_bytes(bad),'Unknown')
            self.assertIsNone(fe.parse_length(bad))

    def test_safe_filenames(self):
        self.assertEqual(ed.filename_for('https://example.org/CON.mp3'),'_CON.mp3')
        self.assertEqual(ed.filename_for('https://example.org/'),'enclosure')
        self.assertNotIn('/',ed.filename_for('https://example.org/a%2Fb.mp3'))
        self.assertLessEqual(len(ed.filename_for('https://example.org/'+'é'*600+'.mp3').encode()),180)

    def test_no_clobber_and_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d); target=folder/'a.mp3'; target.write_bytes(b'original')
            tmp=folder/'temp';tmp.write_bytes(b'new')
            with patch.object(ed.os,'link',side_effect=OSError('no hardlinks')):
                final=ed.publish_temp(tmp,folder,'a.mp3')
            self.assertEqual(target.read_bytes(),b'original')
            self.assertEqual(final.name,'a-1.mp3')
            self.assertEqual(final.read_bytes(),b'new')
            self.assertFalse(tmp.exists())

    def test_stream_limits_and_lengths(self):
        class Response:
            headers={'Content-Length':'2'}
            def iter_content(self,**kw): yield b'123'
        with self.assertRaises(fe.FetchError): list(fe.iter_bytes(Response(),2,None))
        with self.assertRaises(fe.FetchError): list(fe.iter_bytes(Response(),100,None))
        stop=threading.Event()
        class CancelResponse:
            headers={}
            def iter_content(self,**kw):
                yield b'1';stop.set();yield b'2'
        with self.assertRaises(fe.Cancelled): list(fe.iter_bytes(CancelResponse(),100,stop))

@unittest.skipUnless(importlib.util.find_spec('feedparser'),'real feedparser unavailable')
class RealParserTests(unittest.TestCase):
    def test_rss_podcast(self):
        f=fe.parse_feed(RSS,'Podcast','https://example.org/feed.xml')
        self.assertEqual(f.feed_title,'Example podcast')
        self.assertEqual(f.items[0].duration,'12:34')
        self.assertEqual(f.items[0].enclosures[0].length,3)
        self.assertEqual(f.items[1].published,'')
    def test_atom(self):
        f=fe.parse_feed(ATOM,'Atom','https://example.org/feed.xml')
        self.assertEqual(f.feed_title,'Atom test')
        self.assertEqual(f.items[0].enclosures[0].url,'https://example.org/atom.mp3')
        self.assertEqual(f.items[0].published_utc,'2026-12-09T12:00:00+00:00')

@unittest.skipUnless(importlib.util.find_spec('requests'),'requests unavailable')
class LocalTransportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_GET(self):
                if self.path=='/redirect':
                    self.send_response(302);self.send_header('Location','/feed');self.end_headers();return
                if self.path=='/bad-scheme':
                    self.send_response(302);self.send_header('Location','file:///tmp/secret');self.end_headers();return
                if self.path=='/loop':
                    self.send_response(302);self.send_header('Location','/loop');self.end_headers();return
                if self.path=='/404':
                    self.send_error(404);return
                if self.path=='/oversize':
                    self.send_response(200);self.send_header('Content-Length',str(fe.MAX_FEED_BYTES+1));self.end_headers();return
                payload=RSS if self.path=='/feed' else b'abc'
                self.send_response(200);self.send_header('Content-Length',str(len(payload)))
                self.send_header('Content-Type','application/rss+xml' if self.path=='/feed' else 'audio/mpeg')
                self.end_headers();self.wfile.write(payload)
        try:
            cls.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        except OSError as exc:
            raise unittest.SkipTest(f'loopback unavailable: {exc}')
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.base=f'http://127.0.0.1:{cls.server.server_port}'
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join(5)
    def test_redirect_fetch(self):
        f=fe.fetch_feed(self.base+'/redirect',parser=fixture)
        self.assertEqual(f.raw,RSS)
        self.assertEqual(f.final_url,self.base+'/feed')
    def test_bad_redirect_and_limit(self):
        for path in ('/bad-scheme','/loop','/oversize'):
            with self.subTest(path=path),self.assertRaises(fe.FetchError):
                fe.fetch_feed(self.base+path,parser=fixture)
    def test_download_without_clobber(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d);(folder/'track.mp3').write_bytes(b'original')
            item=ed.download_enclosure(self.base+'/track.mp3',folder)
            self.assertEqual(Path(item.path).name,'track-1.mp3')
            self.assertEqual(Path(item.path).read_bytes(),b'abc')
            self.assertEqual((folder/'track.mp3').read_bytes(),b'original')
            self.assertFalse(list(folder.glob('*.part')))
    def test_download_cancellation_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            stop=threading.Event()
            with self.assertRaises(fe.Cancelled):
                ed.download_enclosure(self.base+'/track.mp3',d,cancel=stop,progress=lambda *args:stop.set())
            self.assertFalse(list(Path(d).iterdir()))
    def test_download_failure_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(fe.FetchError):
                ed.download_enclosure(self.base+'/track.mp3',d,maximum=2)
            self.assertFalse(list(Path(d).iterdir()))
            with self.assertRaises(Exception):
                ed.download_enclosure(self.base+'/404',d)
            self.assertFalse(list(Path(d).iterdir()))

if __name__=='__main__':
    unittest.main(verbosity=2)
