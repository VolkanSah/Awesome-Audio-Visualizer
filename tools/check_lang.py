"""Vergleicht die im Code benutzten Texte t("...") mit den Sprachdateien in lang/.

    python tools/check_lang.py              zeigt pro Sprache fehlende und überholte Einträge
    python tools/check_lang.py --template fr  legt lang/fr.json mit allen Texten an (leer = Deutsch)
Ein Eintrag mit leerem Text gilt als nicht übersetzt und fällt auf Deutsch zurück.
"""
import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP = {'tests', 'tools', '__pycache__', '.git'}


def used_keys(root=ROOT):
    keys = set()
    for path in sorted(Path(root).glob('*.py')):
        for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ('t', 'n_')
                    and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                keys.add(node.args[0].value)
    return keys


def load(path):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    return {k: v for k, v in data.items() if not k.startswith('_')}, data


def report(root=ROOT):
    keys, result = used_keys(root), {}
    for path in sorted((Path(root) / 'lang').glob('*.json')):
        table, _ = load(path)
        result[path.stem] = {'missing': sorted(k for k in keys if not table.get(k)),
                             'unused': sorted(k for k in table if k not in keys)}
    return keys, result


def main(argv):
    if len(argv) == 3 and argv[1] == '--template':
        target = ROOT / 'lang' / f'{argv[2]}.json'
        if target.exists():
            raise SystemExit(f'{target} existiert schon.')
        content = {'_name': argv[2]}
        content.update({key: '' for key in sorted(used_keys())})
        target.write_text(json.dumps(content, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(f'{target} angelegt mit {len(content) - 1} Texten.')
        return 0
    keys, result = report()
    print(f'{len(keys)} Texte im Code.')
    for code, info in result.items():
        print(f"{code}: {len(info['missing'])} fehlen, {len(info['unused'])} überholt")
        for key in info['missing']:
            print(f'   fehlt: {key}')
        for key in info['unused']:
            print(f'   überholt: {key}')
    return 1 if any(info['missing'] for info in result.values()) and '--strict' in argv else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
