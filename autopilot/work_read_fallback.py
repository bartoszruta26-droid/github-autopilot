"""Read-only fallback for a host-verified installation root. Never attests native loading."""
import argparse
import hashlib
import json
from pathlib import Path

FILES = ('SKILL.md', 'references/host-execution-contract.md',
         'references/default-profile.md', 'references/bootstrap.md',
         'references/initialization.md')
MANIFESTS = ('plugin.json', '.codex-plugin/plugin.json')


def read_bundle(root, *, host, version):
    """Return all five bodies or raise. Caller verifies installation identity and host."""
    if host != 'work' or not isinstance(version, str) or not version.strip():
        raise ValueError('Work and expected version required')
    root = Path(root).absolute()
    if root.resolve(strict=True) != root:
        raise ValueError('Indirect installation path')

    def read(name):
        path = root / name
        if path.resolve(strict=True) != path or not path.is_file():
            raise ValueError(name)
        return path.read_text(encoding='utf-8')

    before = [read(name) for name in MANIFESTS]
    for raw in before:
        meta = json.loads(raw)
        if (not isinstance(meta, dict) or meta.get('name') != 'github-autopilot'
                or meta.get('version') != version):
            raise ValueError('VERSION_MISMATCH')
    result = {}
    for name in FILES:
        text = read('skills/github-batch-operator/' + name)
        body, _, marker = text.partition('<!-- AP-END ')
        body = body.rstrip() + '\n'
        digest = hashlib.sha256(body.encode()).hexdigest()[:12]
        if not body.strip() or marker.rstrip() != f'{version} {digest} -->':
            raise ValueError(name)
        result[name] = body
    if before != [read(name) for name in MANIFESTS]:
        raise ValueError('Installation changed')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('host', 'root', 'version'):
        parser.add_argument('--' + key, required=True)
    args = parser.parse_args()
    try:
        bundle = read_bundle(**vars(args))
    except (ValueError, OSError, RuntimeError) as error:
        parser.exit(1, f'PARTIAL: {error}\n')
    print('WORK_FALLBACK 5/5', args.version, 'native=unverified')
    for name, body in bundle.items():
        print(name, hashlib.sha256(body.encode()).hexdigest()[:12])


if __name__ == '__main__':
    main()
