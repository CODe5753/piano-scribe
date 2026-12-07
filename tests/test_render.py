from xml.etree import ElementTree as ET

import pikepdf
import pytest
from pypdf import PdfReader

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
    original = render.verovio.toolkit.renderToSVG

    def inspect_page(toolkit, number):
        data = original(toolkit, number)
        svg = ET.fromstring(data)
        for group in svg.findall(".//*[@class='pedal']"):
            printed.extend(item.get("{http://www.w3.org/1999/xlink}href") for item in group)
        return data

    monkeypatch.setattr(render.verovio.toolkit, "renderToSVG", inspect_page)
    assert render.write_pdf(xml, tmp_path / "score.pdf", title="Pedal") == 1
    assert {glyph.split("-")[0] for glyph in printed} == {"#E650", "#E655"}
    assert len(ET.parse(xml).findall(".//pedal[@line='yes']")) == 2
    with pikepdf.open(tmp_path / "score.pdf") as pdf:
        assert pdf.get_warnings() == []
        assert pdf.check_pdf_syntax() == []


def test_multipage_pdf_preserves_print_size_labels_and_vector_music(tmp_path):
    xml = tmp_path / "score.musicxml"
    pdf = tmp_path / "score.pdf"
    measures = []
    for number in range(1, 151):
        attributes = """<attributes><divisions>1</divisions><time><beats>4</beats><beat-type>4</beat-type></time>
          <clef><sign>G</sign><line>2</line></clef></attributes>
          <direction><direction-type><metronome><beat-unit>quarter</beat-unit><per-minute>96</per-minute>
          </metronome></direction-type></direction>""" if number == 1 else ""
        measures.append(f"""<measure number="{number}">{attributes}<note><pitch><step>C</step><octave>4</octave>
          </pitch><duration>4</duration><type>whole</type></note></measure>""")
    xml.write_text(f"""<score-partwise version="4.0"><identification><rights>Edition rights</rights>
      <source>Edition source</source><miscellaneous><miscellaneous-field name="edition-credit">Edition credit
      </miscellaneous-field></miscellaneous></identification>
      <part-list><score-part id="P"><part-name>Piano</part-name></score-part></part-list>
      <part id="P">{''.join(measures)}</part></score-partwise>""", encoding="utf-8")
    title = "Score & #1"
    pages = render.write_pdf(xml, pdf, title=title)
    assert pages > 1
    with pikepdf.open(pdf) as document:
        assert len(document.pages) == pages
        assert document.check_pdf_syntax() == []
        assert str(document.docinfo["/Title"]) == title
        assert str(document.docinfo["/Subject"]) == "Edition rights\nEdition source"
        assert not any(isinstance(obj, pikepdf.Stream) and obj.get("/Subtype") == "/Image"
                       for obj in document.objects)
        for page in document.pages:
            assert [float(n) for n in page.MediaBox] == pytest.approx(
                [0, 0, render.A4_WIDTH, render.A4_HEIGHT], abs=0.01
            )
    text = [page.extract_text() for page in PdfReader(pdf).pages]
    assert title in text[0] and "Edition credit" in text[0]
    assert "\ueca5" in text[0]  # SMuFL metNoteQuarterUp from Verovio's Leipzig font.
    assert all(title not in page and "Edition credit" not in page for page in text[1:])
    assert all(f"{number} / {pages}" in page for number, page in enumerate(text, 1))
