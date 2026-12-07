"""Engrave an A4 vector PDF with Verovio and the macOS print graphics stack."""

import base64
import os
import re
import shutil
import subprocess
from contextlib import contextmanager
from ctypes.util import find_library
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

import AppKit
import CoreText
import objc
import pikepdf
import Quartz
import verovio
from fontTools.ttLib import woff2

A4_WIDTH = 210 * 72 / 25.4
A4_HEIGHT = 297 * 72 / 25.4


def _cairo_svg():
    # A standalone CPython (including uv's) doesn't search Homebrew's ARM
    # library prefix. Limit the additional dyld path to CairoSVG's import.
    original = os.environ.get("DYLD_FALLBACK_LIBRARY_PATH")
    if find_library("cairo") is None:
        brew = shutil.which("brew")
        if not brew:
            raise RuntimeError("Cairo를 찾을 수 없습니다. brew install cairo 로 설치하세요.")
        prefix = subprocess.check_output([brew, "--prefix", "cairo"], text=True).strip()
        directory = Path(prefix) / "lib"
        if not (directory / "libcairo.dylib").is_file():
            raise RuntimeError("Cairo를 찾을 수 없습니다. brew install cairo 로 설치하세요.")
        os.environ["DYLD_FALLBACK_LIBRARY_PATH"] = os.pathsep.join(filter(None, (original, str(directory))))
    try:
        import cairosvg
        return cairosvg
    finally:
        if original is None:
            os.environ.pop("DYLD_FALLBACK_LIBRARY_PATH", None)
        else:
            os.environ["DYLD_FALLBACK_LIBRARY_PATH"] = original


cairosvg = _cairo_svg()


@contextmanager
def _music_font(toolkit):
    # Cairo's SVG reader ignores CSS web fonts. Register Verovio's matching
    # SMuFL font with CoreText in this process so tempo/pedal text prints too.
    css = (Path(toolkit.getResourcePath()) / "Leipzig.css").read_text(encoding="utf-8")
    encoded = re.search(r"base64,([^)]*)", css).group(1)
    with TemporaryDirectory(prefix="piano-font-") as directory:
        path = Path(directory) / "Leipzig.ttf"
        woff2.decompress(BytesIO(base64.b64decode(encoded)), str(path))
        url = AppKit.NSURL.fileURLWithPath_(str(path))
        scope = CoreText.kCTFontManagerScopeProcess
        registered, _ = CoreText.CTFontManagerRegisterFontsForURL(url, scope, None)
        try:
            yield
        finally:
            if registered:
                CoreText.CTFontManagerUnregisterFontsForURL(url, scope, None)


def _draw_text(text, rect, font):
    style = AppKit.NSMutableParagraphStyle.alloc().init()
    style.setAlignment_(AppKit.NSTextAlignmentCenter)
    attributes = {AppKit.NSFontAttributeName: font, AppKit.NSParagraphStyleAttributeName: style}
    label = AppKit.NSAttributedString.alloc().initWithString_attributes_(text, attributes)
    options = AppKit.NSStringDrawingUsesLineFragmentOrigin | AppKit.NSStringDrawingTruncatesLastVisibleLine
    label.drawWithRect_options_context_(rect, options, None)


def write_generated_pdf(xml_path: Path, pdf_path: Path, *, title: str) -> int:
    from .score_tuplets import complete_tuplet_boundaries

    complete_tuplet_boundaries(xml_path)
    return write_pdf(xml_path, pdf_path, title=title)


def write_pdf(xml_path: Path, pdf_path: Path, *, title: str) -> int:
    toolkit = verovio.toolkit()
    toolkit.setOptions({
        "inputFrom": "xml", "breaks": "auto", "adjustPageHeight": False, "mmOutput": True,
        "pageWidth": 2100, "pageHeight": 2970, "unit": 8,
        "pageMarginLeft": 130, "pageMarginRight": 130,
        "pageMarginTop": 235, "pageMarginBottom": 135,
        "header": "none", "footer": "none", "smuflTextFont": "none",
    })
    # Short start/release spans within the same rest can collapse in Verovio's
    # MusicXML line-pedal importer. Each individual pedal glyph has its own anchor.
    score = ET.parse(xml_path)
    for pedal in score.iter("pedal"):
        pedal.set("line", "no")
        pedal.set("sign", "yes")
    if not toolkit.loadData(ET.tostring(score.getroot(), encoding="unicode")) or toolkit.getPageCount() == 0:
        raise ValueError(f"MusicXML을 조판할 수 없습니다. {toolkit.getLog()}")

    page_count = toolkit.getPageCount()
    credit_line = score.findtext("identification/miscellaneous/miscellaneous-field[@name='edition-credit']")
    rights = [el.text for el in score.findall("identification/rights") if el.text]
    source = score.findtext("identification/source")
    with TemporaryDirectory(prefix=".piano-pdf-", dir=pdf_path.parent) as directory:
        native = Path(directory) / "quartz.pdf"
        normalized = Path(directory) / "score.pdf"
        _write_pages(toolkit, native, title, page_count, credit_line)
        # Quartz can mark unused font objects as live at byte zero. Rebuild the
        # cross-reference table before publishing the document to other readers.
        with pikepdf.open(native) as document:
            if rights:
                document.docinfo["/Subject"] = "\n".join(dict.fromkeys(rights + ([source] if source else [])))
            document.save(normalized)
        normalized.replace(pdf_path)
    return page_count


def _write_pages(toolkit, path, title, page_count, credit_line):
    url = AppKit.NSURL.fileURLWithPath_(str(path.resolve()))
    page_box = Quartz.CGRectMake(0, 0, A4_WIDTH, A4_HEIGHT)
    context = Quartz.CGPDFContextCreateWithURL(url, page_box, {Quartz.kCGPDFContextTitle: title})
    if context is None:
        raise OSError(f"PDF를 생성할 수 없습니다. {path}")
    try:
        with _music_font(toolkit):
            for number in range(1, page_count + 1):
                with objc.autorelease_pool():
                    _draw_page(toolkit, context, title, number, page_count, credit_line)
    finally:
        Quartz.CGPDFContextClose(context)


def _draw_page(toolkit, context, title, number, page_count, credit_line):
    svg = toolkit.renderToSVG(number)
    page_bytes = cairosvg.svg2pdf(bytestring=svg.encode("utf-8"))
    provider = Quartz.CGDataProviderCreateWithCFData(page_bytes)
    page = Quartz.CGPDFDocumentCreateWithProvider(provider)
    Quartz.CGPDFContextBeginPage(context, None)
    Quartz.CGContextDrawPDFPage(context, Quartz.CGPDFDocumentGetPage(page, 1))
    AppKit.NSGraphicsContext.saveGraphicsState()
    try:
        AppKit.NSGraphicsContext.setCurrentContext_(
            AppKit.NSGraphicsContext.graphicsContextWithCGContext_flipped_(context, False)
        )
        if number == 1:
            _draw_text(title, ((32, A4_HEIGHT - 60), (A4_WIDTH - 64, 45)),
                       AppKit.NSFont.fontWithName_size_("Times-Roman", 16))
            if credit_line:
                _draw_text(credit_line, ((32, 24), (A4_WIDTH - 64, 12)), AppKit.NSFont.systemFontOfSize_(7))
        if page_count > 1:
            _draw_text(f"{number} / {page_count}", ((32, 13), (A4_WIDTH - 64, 15)),
                       AppKit.NSFont.systemFontOfSize_(9))
    finally:
        AppKit.NSGraphicsContext.restoreGraphicsState()
    Quartz.CGPDFContextEndPage(context)
