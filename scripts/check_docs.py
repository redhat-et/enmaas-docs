#!/usr/bin/env python3
"""Check public documentation hygiene and parse structured examples offline."""
import json
from pathlib import Path
import re
import sys
import tomllib
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_REFERENCE_HOSTS = {'github.com', 'developers.openai.com', 'code.claude.com', 'opencode.ai', 'docs.vllm.ai'}
URLS = re.compile(r'https?://[^\s<>"\x27)`]+')
IPV4 = re.compile(r'(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])')
FENCES = re.compile(r'^```(json|jsonc|toml|bash|sh|console)\b[^\n]*\n(.*?)^```\s*$', re.M | re.S)
PAYLOAD = re.compile(r'(?:--data(?:-raw|-binary)?|-d)\s+\x27([^\x27]*)\x27', re.S)


def parse_config(text, language):
    if language == 'toml':
        tomllib.loads(text)
    else:
        # Downloadable JSONC uses the JSON subset so validation needs no parser extension.
        json.loads(text)


def check_text(text, name):
    errors = []
    for url in URLS.findall(text):
        try:
            host = urlsplit(url).hostname or ''
        except ValueError:
            host = ''
        if host not in PUBLIC_REFERENCE_HOSTS | {'example.com', '127.0.0.1', '10.0.0.4'} and not host.endswith('.example.com'):
            errors.append(f'{name}: unapproved hostname; use an example.com endpoint or review the public-reference allowlist')
            break
    if any(ip not in {'127.0.0.1', '0.0.0.0', '10.0.0.4'} for ip in IPV4.findall(text)):
        errors.append(f'{name}: literal deployment IP; use example.com')
    if re.search(r'\bsk-[A-Za-z0-9_-]{16,}', text):
        errors.append(f'{name}: credential-shaped value')
    for match in FENCES.finditer(text):
        language, body = match.groups()
        try:
            if language in {'json', 'jsonc', 'toml'}:
                parse_config(body, language)
            else:
                for payload in PAYLOAD.findall(body):
                    if payload.lstrip().startswith(('{', '[')):
                        json.loads(payload)
        except (ValueError, tomllib.TOMLDecodeError):
            # Never echo payloads or parser errors: examples can accidentally contain secrets.
            errors.append(f'{name}: invalid {language} example near line {text.count(chr(10), 0, match.start()) + 1}')
    return errors


def check_file(path):
    text = path.read_text()
    errors = check_text(text, str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else path.name)
    if path.suffix in {'.json', '.jsonc', '.toml'}:
        try:
            parse_config(text, path.suffix[1:])
        except (ValueError, tomllib.TOMLDecodeError):
            errors.append(f'{path.name}: invalid configuration file')
    return errors


def main():
    files = sorted(path for path in (ROOT / 'docs').rglob('*')
                   if path.is_file() and path.suffix in {'.md', '.json', '.jsonc', '.toml', '.yaml', '.yml', '.svg', '.css'})
    errors = [error for path in files for error in check_file(path)]
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        return 1
    print(f'Checked {len(files)} documentation/configuration files; no private endpoints or malformed structured examples found.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
