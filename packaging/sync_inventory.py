"""Copy only the generated inventory block from a pinned Platform launcher."""
import argparse
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
START = '# BEGIN GENERATED INVENTORY (shared/baseline.py)'
END = '# END GENERATED INVENTORY'
PIN = '# Platform inventory commit: '


def block(source):
    _, body = source.split(START)
    body, _ = body.split(END)
    if not body.startswith('\nclass Stock:') or 'def support_snapshot(stock):' not in body:
        raise ValueError('Unexpected Platform inventory layout')
    return body


def pinned(source):
    commit, = re.findall('^' + PIN + '([a-f0-9]{40})$', source, re.M)
    return commit


def sync(source, platform, commit):
    current = pinned(source)
    if not re.fullmatch('[a-f0-9]{40}', commit):
        raise ValueError('Expected a full Platform commit')
    old, new = block(source), block(platform)
    if old == new:
        return source
    return source.replace(PIN + current, PIN + commit).replace(START + old + END, START + new + END)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--update')
    args = parser.parse_args()
    target = ROOT / 'installer/setup.py'
    source = target.read_text()
    if not args.source:
        print(pinned(source))
    elif args.update:
        target.write_text(sync(source, args.source.read_text(), args.update))
    elif block(source) != block(args.source.read_text()):
        raise SystemExit('Installer inventory differs from the pinned Platform launcher')


if __name__ == '__main__':
    main()
