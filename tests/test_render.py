from xml.etree import ElementTree as ET

import pikepdf

from piano_scribe import render


def test_short_pedal_press_during_rest_prints_both_symbols(tmp_path, monkeypatch):
    xml = tmp_path / "score.musicxml"
    xml.write_text("""<score-partwise version="4.0">
      <part-list><score-part id="P"><part-name>Piano</part-name></score-part></part-list>
      <part id="P"><measure number="1">
      <attributes><divisions>4</divisions><time><beats>4</beats><beat-type>4</beat-type></time>
      <clef><sign>F</sign><line>4</line></clef></attributes>
      <direction><direction-type><pedal type="start" line="yes"/></direction-type><offset>2</offset></direction>
      <direction><direction-type><pedal type="stop" line="yes"/></direction-type><offset>4</offset></direction>
      <note><rest/><duration>16</duration><type>whole</type></note>
      </measure></part></score-partwise>""")
    printed = []
    original = render.cairosvg.svg2pdf

    def inspect_page(*, bytestring):
        svg = ET.fromstring(bytestring)
        for group in svg.findall(".//*[@class='pedal']"):
            printed.extend(item.get("{http://www.w3.org/1999/xlink}href") for item in group)
        return original(bytestring=bytestring)

    monkeypatch.setattr(render.cairosvg, "svg2pdf", inspect_page)
    assert render.write_pdf(xml, tmp_path / "score.pdf", title="Pedal") == 1
    assert {glyph.split("-")[0] for glyph in printed} == {"#E650", "#E655"}
    assert len(ET.parse(xml).findall(".//pedal[@line='yes']")) == 2
    with pikepdf.open(tmp_path / "score.pdf") as pdf:
        assert pdf.get_warnings() == []
        assert pdf.check_pdf_syntax() == []
