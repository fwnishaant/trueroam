import bz2
import gzip

from travel_agent.ingest.dump import iter_pages, read_wikidata_ids

DUMP = """<mediawiki xmlns="http://www.mediawiki.org/xml/export-0.11/" version="0.11" xml:lang="en">
  <siteinfo><sitename>Wikivoyage</sitename></siteinfo>
  <page><title>Kyoto</title><ns>0</ns><id>18579</id>
    <revision><id>1001</id><timestamp>2026-11-20T10:00:00Z</timestamp>
      <contributor><username>x</username><id>77</id></contributor>
      <text xml:space="preserve">'''Kyoto''' &amp; temples</text></revision></page>
  <page><title>Talk:Kyoto</title><ns>1</ns><id>2</id>
    <revision><id>1002</id><timestamp>2026-11-20T10:00:00Z</timestamp><text>chat</text></revision></page>
  <page><title>Bangalore</title><ns>0</ns><id>3</id><redirect title="Bengaluru" />
    <revision><id>1003</id><timestamp>2026-11-20T10:00:00Z</timestamp>
      <text>#REDIRECT [[Bengaluru]]</text></revision></page>
  <page><title>Empty</title><ns>0</ns><id>4</id>
    <revision><id>1004</id><timestamp>2026-11-20T10:00:00Z</timestamp><text /></revision></page>
</mediawiki>"""

# Same layout as the real file: each row is on its own line, after the INSERT line.
PROPS = """CREATE TABLE `page_props` (
  `pp_page` int(10) unsigned NOT NULL
);
INSERT INTO `page_props` VALUES
(18579,'geocrumb-is-in','18580',18580),
(18579,'page_image_free','Temple\\'s_(1),x.jpg',NULL),
(18579,'wikibase_item','Q34600',NULL),
(18579,'wikibase-badge-Q17437798','',17437798);
INSERT INTO `page_props` VALUES
(10298,'wikibase_item','Q17',NULL),(10299,'wikibase_item','Q18',NULL);
"""


def test_reads_articles_and_redirects_only(tmp_path):
    path = tmp_path / "d.xml.bz2"
    path.write_bytes(bz2.compress(DUMP.encode()))
    pages = {p.title: p for p in iter_pages(path)}
    assert set(pages) == {"Kyoto", "Bangalore", "Empty"}
    assert pages["Bangalore"].redirect_to == "Bengaluru"
    kyoto = pages["Kyoto"]
    assert (kyoto.page_id, kyoto.revision_id) == (18579, 1001)
    assert kyoto.wikitext == "'''Kyoto''' & temples"
    assert kyoto.revised_at.isoformat() == "2026-11-20T10:00:00+00:00"
    assert kyoto.redirect_to is None
    assert pages["Empty"].wikitext == ""


def test_reads_wikidata_ids(tmp_path):
    path = tmp_path / "p.sql.gz"
    path.write_bytes(gzip.compress(PROPS.encode()))
    assert read_wikidata_ids(path) == {18579: "Q34600", 10298: "Q17", 10299: "Q18"}
