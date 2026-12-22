"""Librina regression tests: source adapter parsing and local library behavior."""
import sys, tempfile, unittest, hashlib, json
from pathlib import Path
from threading import Event
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from felina_fetcher.engines.librina import core
from felina_fetcher.engines.librina.sources import ADAPTERS

class Response:
    def __init__(self, data=None, content=b"", chunks=()):
        self.data,self.content,self.chunks=data,content,chunks
    def json(self): return self.data
    def __enter__(self): return self
    def __exit__(self,*_): pass
    def iter_content(self,**_): yield from self.chunks

class Client:
    def __init__(self,*responses): self.responses=iter(responses); self.cancel=Event()
    def get(self,*a,**kw): return next(self.responses)

class LibrinaTests(unittest.TestCase):
    def book(self):
        return core.BookRecord("gutenberg","../a/b:c","CON",["A/B"],formats={"pdf":"https://example.org/book.pdf"})

    def test_metadata_then_download_then_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp, core.CatalogDB(Path(tmp)/"catalog.sqlite") as db:
            b=self.book(); root=Path(tmp)/"files"
            db.upsert_book(b,None,None)
            self.assertFalse(db.exists_source_id(b.source,b.external_id))
            meta=core.download_book(Client(),b,root,("pdf",),True)
            self.assertEqual(json.loads(meta[0].read_text())["title"],b.title)
            db.upsert_book(b,*meta)
            self.assertFalse(db.exists_duplicate(b.canonical_key))
            file=b"%PDF-1.5 test payload"
            saved=core.download_book(Client(Response(chunks=[file])),b,root,("pdf",))
            self.assertTrue(saved[0].is_relative_to(root))
            self.assertEqual(saved[1],hashlib.sha256(file).hexdigest())
            db.upsert_book(b,*saved)
            self.assertTrue(db.exists_source_id(b.source,b.external_id,"pdf"))
            self.assertTrue(db.exists_duplicate(b.canonical_key))
            db.upsert_book(b,*meta)
            self.assertEqual(db.rows()[0]["local_path"],str(saved[0]))
            again=core.download_book(Client(Response(chunks=[file+b"2"])),b,root,("pdf",))
            self.assertNotEqual(again[0],saved[0])
            self.assertEqual(saved[0].read_bytes(),file)
            self.assertEqual(list(root.rglob("*.part")),[])

    def test_exact_format_and_error_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            b=self.book()
            self.assertIsNone(core.download_book(Client(),b,root,("epub",)))
            self.assertRaises(ValueError,core.download_book,Client(Response(chunks=[b"<html>Login</html>"])),b,root,("pdf",))
            self.assertFalse(list(root.rglob("*.part")))
            self.assertFalse(list(root.rglob("*.pdf")))

    def test_cancel_midstream(self):
        with tempfile.TemporaryDirectory() as tmp:
            client=Client()
            def chunks():
                yield b"%PDF-first"
                client.cancel.set()
                yield b"cancel"
            client.responses=iter([Response(chunks=chunks())])
            self.assertRaises(core.Cancelled,core.download_book,client,self.book(),Path(tmp),("pdf",))
            self.assertFalse(list(Path(tmp).rglob("*.part")))
            self.assertFalse(list(Path(tmp).rglob("*.pdf")))

    def test_all_nine_adapter_fixtures(self):
        atom=b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Book</title><id>1</id><link rel="http://opds-spec.org/acquisition" type="application/epub+zip" href="/book.epub"/></entry></feed>'
        gallica=b'<root xmlns:srw="http://www.loc.gov/zing/srw/" xmlns:dc="http://purl.org/dc/elements/1.1/"><srw:recordData><dc:title>Book</dc:title><dc:identifier>https://gallica.bnf.fr/ark:/12148/bpt6k1</dc:identifier></srw:recordData></root>'
        oapen=b'<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/"><record><header><identifier>one</identifier></header><metadata><dc xmlns="http://www.openarchives.org/OAI/2.0/oai_dc/" xmlns:d="http://purl.org/dc/elements/1.1/"><d:title>Book</d:title><d:identifier>https://example.org/book.pdf</d:identifier><d:rights>https://creativecommons.org/licenses/by/4.0/</d:rights></dc></metadata></record></OAI-PMH>'
        fixtures={
            "gutenberg":[Response({"results":[{"id":1,"title":"Book","copyright":False,"formats":{"application/epub+zip":"https://example.org/a.epub"}}]})],
            "standard_ebooks":[Response(content=atom)],
            "internet_archive":[Response({"response":{"docs":[{"identifier":"one","title":"Book","licenseurl":"https://creativecommons.org/licenses/by/4.0/"}]}}),Response({"files":[{"name":"book.pdf"},{"name":"private.epub","private":True}]})],
            "wikisource":[Response({"query":{"search":[{"pageid":1,"title":"Book"}]}})],
            "gallica":[Response(content=gallica)],
            "loc":[Response({"results":[{"title":"Book","id":"id","url":"https://example.org"}]})],
            "oapen":[Response(content=oapen)],
            "openstax":[Response([{"title":"Book","pdf_url":"https://example.org/book.pdf"}])],
            "open_library":[Response({"docs":[{"title":"Book","key":"/works/1","ia":["one"]}]})],
        }
        self.assertEqual(set(fixtures),set(ADAPTERS))
        for name,responses in fixtures.items():
            with self.subTest(name=name):
                books=ADAPTERS[name](Client(*responses),"Book",5)
                self.assertEqual(len(books),1)
                self.assertEqual(books[0].source,name)
                if name in ("open_library","gallica","loc"):
                    self.assertFalse(core.available_formats(books[0]))
                else:
                    self.assertTrue(core.available_formats(books[0]))
                if name=="internet_archive":
                    self.assertEqual(list(books[0].formats),["pdf"])

    def test_restricted_and_unknown_rights(self):
        b=ADAPTERS["gutenberg"](Client(Response({"results":[{"id":1,"title":"Book","formats":{"text/plain":"https://example.org/book.txt"}}]})),"Book")[0]
        self.assertFalse(b.formats)
        b=ADAPTERS["internet_archive"](Client(Response({"response":{"docs":[{"identifier":"one","licenseurl":"https://creativecommons.org/licenses/by/4.0/"}]}}),Response({"metadata":{"access-restricted-item":"true"},"files":[{"name":"a.pdf"}]})),"Book")[0]
        self.assertFalse(b.formats)

    def test_optional_calibre(self):
        with tempfile.TemporaryDirectory() as tmp, core.CatalogDB(Path(tmp)/"catalog.sqlite") as db, patch("shutil.which",return_value=None):
            with self.assertRaisesRegex(RuntimeError,"Install Calibre"):
                core.export_to_calibre(db,Path(tmp))

if __name__=="__main__": unittest.main(verbosity=2)
