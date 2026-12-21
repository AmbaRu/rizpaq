from __future__ import annotations

import argparse
import getpass
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import recovery


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Расшифровать Rizpaq recovery-файл (.rzpr)")
    parser.add_argument("path", help="путь к .rzpr")
    parser.add_argument("--phrase", help="парольная фраза (иначе запрос)")
    args = parser.parse_args()
    phrase = args.phrase or getpass.getpass("Парольная фраза: ")
    try:
        data = recovery.read(args.path, phrase)
    except Exception as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
