"""README.md is also the PyPI page: every link and image must be absolute."""

import re
from pathlib import Path

README = (Path(__file__).resolve().parent.parent / 'README.md').read_text(encoding='utf-8')
LINKS = re.findall(r'\]\(([^)\s]+)\)', README) + re.findall(r'<(?:img|a)\s[^>]*(?:src|href)="([^"]+)"', README)


def test_readme_links_are_absolute():
    relative = [link for link in LINKS if not re.match(r'^(https?://|mailto:|#)', link)]
    assert not relative, f'relative links break on PyPI, use https://github.com/Cur1iosity/hexway-hive-api/blob/main/...: {relative}'


def test_repository_links_point_to_main():
    repo = [link for link in LINKS if link.startswith('https://github.com/Cur1iosity/hexway-hive-api/blob/')]
    assert repo and all('/blob/main/' in link for link in repo)
