from lxml import etree

from piano_scribe.score_tuplets import complete_tuplet_boundaries


def head(length, kind, *, staff=1, voice=1, marker="", ratio=(3, 2), other="", chord=False):
    modification = (f"<time-modification><actual-notes>{ratio[0]}</actual-notes>"
                    f"<normal-notes>{ratio[1]}</normal-notes></time-modification>" if ratio else "")
    chord_tag = "<chord/>" if chord else ""
    return (f"<note>{chord_tag}<rest/><duration>{length}</duration><voice>{voice}</voice><type>{kind}</type>"
            f"{modification}<staff>{staff}</staff>{marker}{other}</note>")


def write_score(tmp_path, bars):
    file = tmp_path / "input.musicxml"
    file.write_text('<!DOCTYPE score-partwise SYSTEM "score.dtd"><score-partwise><!--retain--><part id="p">' +
                    "".join(f'<measure number="{i}"><attributes><divisions>96</divisions></attributes>{bar}</measure>'
                            for i, bar in enumerate(bars, 1)) + "</part></score-partwise>")
    return file


def test_exact_mixed_values_keep_pitch_timing_and_repeat_without_rewriting(tmp_path):
    file = write_score(tmp_path, [head(2, "128th", other="<lyric><text>a</text></lyric>") + head(4, "64th")])
    assert complete_tuplet_boundaries(file) == 1
    tree = etree.parse(str(file))
    assert tree.xpath("//tuplet/@type") == ["start", "stop"]
    assert tree.xpath("//duration/text()") == ["2", "4"]
    assert tree.xpath("name(//lyric/preceding-sibling::*[1])") == "notations"
    assert tree.docinfo.system_url == "score.dtd" and tree.xpath("//comment()")[0].text == "retain"
    same = file.read_bytes()
    assert complete_tuplet_boundaries(file) == 0 and file.read_bytes() == same


def test_preserves_partial_conflicting_and_already_marked_runs(tmp_path):
    start = '<notations><tuplet type="start" number="1"/></notations>'
    stop = '<notations><tuplet type="stop" number="1"/></notations>'
    plain = head(96, "quarter", ratio=None)
    groups = [head(2, "128th") * 2, head(3, "128th") + head(3, "64th"),
              head(2, "128th", marker=start) + head(4, "64th", marker=stop),
              head(2, "128th") + head(2, "128th", chord=True) + head(4, "64th"),
              head(2, "128th") + '<forward><duration>2</duration></forward>' + head(4, "64th"),
              head(2, "128th") + head(4, "64th", staff=2),
              head(2, "128th") + head(4, "64th", voice=2)]
    file = write_score(tmp_path, [plain + group + plain for group in groups])
    initial = file.read_bytes()
    assert complete_tuplet_boundaries(file) == 0 and file.read_bytes() == initial


def test_preserves_cross_bar_groups_and_nested_ornaments(tmp_path):
    start = '<notations><tuplet type="start" number="1"/></notations>'
    stop = '<notations><tuplet type="stop" number="1"/></notations>'
    trem = '<notations><ornaments><tremolo type="start">3</tremolo></ornaments></notations>'
    plain = head(96, "quarter", ratio=None)
    file = write_score(tmp_path, [head(2, "128th"), head(4, "64th") + plain,
                                  head(3, "128th", marker=start, ratio=(5, 4)) + head(2, "128th") + head(4, "64th") +
                                  head(3, "128th", marker=stop, ratio=(5, 4)) + plain,
                                  head(2, "128th", marker=trem) + head(4, "64th")])
    initial = file.read_bytes()
    assert complete_tuplet_boundaries(file) == 0 and file.read_bytes() == initial
