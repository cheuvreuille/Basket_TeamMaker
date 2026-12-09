"""Refresh the inline script hashes in the standalone app's security policy."""

from base64 import b64encode
from hashlib import sha256
from pathlib import Path
import re


PAGE = Path(__file__).resolve().parents[1] / 'basket-equipes-autonome.html'


def update_policy(html):
    scripts = re.findall(r'<script>(.*?)</script>', html, re.DOTALL)
    if not scripts:
        raise ValueError('No inline scripts found')
    hashes = ' '.join(f"'sha256-{b64encode(sha256(script.encode()).digest()).decode()}'" for script in scripts)
    result, replacements = re.subn(r'(?<=script-src )[^;]+(?=;)', hashes, html)
    if replacements != 1:
        raise ValueError('Expected exactly one script-src directive')
    return result


if __name__ == '__main__':
    html = PAGE.read_text(encoding='utf-8')
    updated = update_policy(html)
    if updated != html:
        PAGE.write_text(updated, encoding='utf-8')
