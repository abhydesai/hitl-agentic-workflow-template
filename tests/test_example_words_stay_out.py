"""Rule 20: the general code neither imports the example nor names its domain."""

import re
from pathlib import Path

GENERAL_CODE = Path(__file__).parent.parent / "hitl_workflow"
EXAMPLE_WORDS = re.compile(r"refund|payment|order|ledger", re.IGNORECASE)


def test_no_general_file_imports_the_example_or_holds_one_of_its_words() -> None:
    files = sorted(GENERAL_CODE.rglob("*.py"))
    found = [
        f"{path.name}: {match.group()}"
        for path in files
        for match in EXAMPLE_WORDS.finditer(path.read_text())
    ]

    assert len(files) >= 10
    assert found == []
