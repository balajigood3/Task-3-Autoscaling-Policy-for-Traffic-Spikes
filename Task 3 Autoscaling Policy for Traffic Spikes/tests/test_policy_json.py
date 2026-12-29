import json
from pathlib import Path

def test_policy_files_parse():
    p=Path(__file__).parents[1]/"policies"
    for f in p.glob("*.json"):
        json.loads(f.read_text())
