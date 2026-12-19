from __future__ import annotations

import subprocess
import sys


def test_top_level_import_is_offline_and_lazy() -> None:
    code = """
import sys
before = set(sys.modules)
import asterisk
loaded = sorted(name for name in set(sys.modules) - before if name.startswith(("urllib", "http")))
assert loaded == [], loaded
from asterisk import WikidataProvider
assert WikidataProvider.__name__ == "WikidataProvider"
"""
    subprocess.run([sys.executable, "-c", code], check=True)
