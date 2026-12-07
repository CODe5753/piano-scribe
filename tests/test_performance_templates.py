from io import BytesIO
from pathlib import Path

import numpy as np

from piano_scribe import performance_templates


def test_damaged_optional_clock_pack_falls_back_to_normal_matching(tmp_path, monkeypatch):
    source = next(Path(performance_templates.__file__).with_name("data").joinpath("performance-templates").glob("*.npz"))
    target = tmp_path / "data/performance-templates" / source.name
    target.parent.mkdir(parents=True)
    monkeypatch.setattr(performance_templates, "files", lambda _: tmp_path)
    incomplete = BytesIO()
    np.savez(incomplete, edition=source.stem.encode())
    for damage in (source.read_bytes()[:-25], b"broken file", incomplete.getvalue()):
        target.write_bytes(damage)
        assert performance_templates.load_performance_templates(source.stem) == []
