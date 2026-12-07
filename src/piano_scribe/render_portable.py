"""Place Verovio's SVG pages, titles and edition credits in a vector PDF."""

from pathlib import Path

import typst


_PAGE_LAYOUT = b"""
#set page(paper: "a4", margin: 0pt)
#set document(title: sys.inputs.title)
#let total = int(sys.inputs.pages)
#let label(value, size, height) = block(
  width: 210mm - 64pt, height: height, clip: true,
  align(center, text(size: size, value)),
)
#for n in range(1, total + 1) {
  if n > 1 { pagebreak() }
  place(top + left, image("page-" + str(n) + ".svg", width: 210mm, height: 297mm))
  if n == 1 {
    place(top + center, dy: 16pt, label(sys.inputs.title, 16pt, 45pt))
    if sys.inputs.credit != "" {
      place(bottom + center, dy: -24pt, label(sys.inputs.credit, 7pt, 12pt))
    }
  }
  if total > 1 {
    place(bottom + center, dy: -13pt, label(str(n) + " / " + str(total), 9pt, 15pt))
  }
}
"""


def write_pages(toolkit, path: Path, title: str, page_count: int, credit_line: str | None, font: Path) -> None:
    # Stage each page in the render's private working directory. User-supplied
    # titles and credits enter the fixed layout as strings, never as Typst code.
    directory = path.parent
    template = directory / "score.typ"
    template.write_bytes(_PAGE_LAYOUT)
    for number in range(1, page_count + 1):
        (directory / f"page-{number}.svg").write_text(toolkit.renderToSVG(number), encoding="utf-8")
    typst.compile(
        template, output=path, root=directory, font_paths=[font.parent],
        sys_inputs={"title": title, "credit": credit_line or "", "pages": str(page_count)},
    )
