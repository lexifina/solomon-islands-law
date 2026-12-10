#!/usr/bin/env python3
"""Recreate the commit of the Constitution (Amendment) (Constituent Assembly) Act 2023 on constitution/.

constitution/ holds the Constitution of Solomon Islands as the Attorney-General's reprint gives it "as in force at"
2024-02-05 (version 11, published under the Legislation Act 2023). The Constitution (Amendment) (Constituent
Assembly) Act 2023 (No. 18 of 2023) commenced later, on 2024-11-05, the day Legal Notice No. 99 of 2024 appoints
under section 2 of the Act. Section 5 of the Act inserts subsections (6) to (18) after subsection (5) of section 61.

Run from anywhere inside the repository (Python 3.9+, standard library and git only):

    python tools/constitution/append.py            # download the sources, check sha256, show the change
    python tools/constitution/append.py --commit   # also write the commits on top of HEAD and move the branch

What it does:
1. Downloads the reprint, the Act as printed for the National Parliament and the Gazette supplement carrying the
   commencement notice into a cache folder outside the repository (--cache, default: the system temp folder), and
   stops unless each file's sha256 is the one recorded in SOURCES and in constitution/README.md.
2. The Act is a scan without a text layer, so the new subsections come from act-2023-18-s5.txt next to this file:
   the text of section 5 of the Act, transcribed and checked against the page images and two OCR passes. Only the
   amending Act's opening and closing quotation marks are left out.
3. Reads constitution/sec-061.md and constitution/README.md from the base commit (--base, default HEAD), checks that
   section 61 still ends with subsection (5), appends subsections (6) to (18) and adds the current-version note with
   the sources to the README.
4. With --commit, writes through a temporary index (the working tree is not touched) one commit for the Act (author
   "Act 18 of 2023 <act-2023-18@parliament.gov.sb.invalid>", author date noon on 2024-11-05 in Honiara, +11:00) and
   one commit adding this tool and the transcription (author Lexifina). Committer: Lexifina
   <solomon-islands-law@lexifina.com>, committer date now (never before the base commit's). It then moves the
   current branch to the new head, if the branch is still at the base, and prints its id. Pushing is left to you.
"""
import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRANSCRIPTION = HERE / 'act-2023-18-s5.txt'
RETRIEVED = '2026-12-10'
IN_FORCE = '2024-11-05'
AUTHOR = ('Act 18 of 2023', 'act-2023-18@parliament.gov.sb.invalid', '2024-11-05T12:00:00+11:00')
COMMITTER = ('Lexifina', 'solomon-islands-law@lexifina.com')
ACT_URL = 'https://parliament.gov.sb/business/acts/files/2023/Constitution_Amendment_Constituent_Assembly_Act_2023.pdf'
NOTICE_PAGE = ('https://attorneygenerals.gov.sb/legislation-dashboard/download-info/'
               'gaz-no-164-sup-no-71-tuesday-5th-november-2024/')
REPRINT_PAGE = ('https://attorneygenerals.gov.sb/legislation-dashboard/download-info/'
                'constitution-of-solomon-islands-1978-v11_as-at-050224/')
# (label, download URL, page to cite, sha256, file name)
SOURCES = [
    ('Reprint, version 11, as in force at 2024-02-05 (Attorney-General\'s Chambers)',
     'https://attorneygenerals.gov.sb/Download/constitution-of-solomon-islands-1978-v11_as-at-050224/', REPRINT_PAGE,
     '15ebab0609c8896975975a7d92bcfc6c1190f0cec7300199331d9cffa22f2982', 'constitution-v11-as-at-050224.pdf'),
    ('Constitution (Amendment) (Constituent Assembly) Act 2023, No. 18 of 2023 (National Parliament; a scan, '
     'section 5 transcribed in tools/constitution/act-2023-18-s5.txt)', ACT_URL, ACT_URL,
     '0b33adbebacf8d7edeb72572e46c36774cac27950fbb78398428f49802371121', 'act-2023-18.pdf'),
    ('Legal Notice No. 99 of 2024, commencement notice (Gazette No. 164, Supplement No. 71, 5 November 2024)',
     'https://attorneygenerals.gov.sb/Download/gaz-no-164-sup-no-71-tuesday-5th-november-2024/', NOTICE_PAGE,
     '7c23c8047b9fc32e2476c3f63e87db2054b379952cff8afc9fd877a029152d8c', 'gazette-2024-164-sup-71.pdf'),
]
SEC = 'constitution/sec-061.md'
README = 'constitution/README.md'
LAST_OF_5 = ('(iv) to making any other provision that is repugnant to or otherwise inconsistent with it.')
OLD_INTRO = ('The current text is the reprint the Attorney-General publishes under the Legislation Act 2023 '
             '(<https://attorneygenerals.gov.sb/legislation/legislation-portal/>);')
NEW_INTRO = ('The current text is the reprint the Attorney-General publishes under the Legislation Act 2023 '
             '(<https://attorneygenerals.gov.sb/legislation/legislation-portal/>), as in force at 2024-02-05, with '
             'the later amendment under "Current version" below;')

MESSAGE_ACT = f"""Constitution of Solomon Islands 1978 (Constitution): section 61 amended by Act 18 of 2023, in force {IN_FORCE}

The Constitution (Amendment) (Constituent Assembly) Act 2023 (No. 18 of 2023), passed by the National
Parliament on 19 December 2023 and assented to on 29 December 2023, inserts subsections (6) to (18)
after subsection (5) of section 61 (Alteration of Constitution): the Constitution may be repealed in
its entirety and a new one adopted through a Constituent Assembly, which considers the Draft
Constitution (the Constitution of the Republic of Solomon Islands - Final Draft, sections 3 and 4 of
the Act), and a vote of three quarters of Parliament.

The Act commences on the date the Minister appoints by notice in the Gazette (section 2): Legal Notice
No. 99 of 2024, in the Gazette supplement of 5 November 2024, appoints 5 November 2024. The
Attorney-General's reprint held here, as in force at 2024-02-05, predates it.

Text of section 5 of the Act as printed for the National Parliament (a scan without a text layer),
transcribed and checked against the page images and two OCR passes; the amending Act's opening and
closing quotation marks are left out. constitution/README.md names the sources with their sha256.

Law: Constitution
Kind: constitution
In-force: {IN_FORCE}
In-force-basis: commencement-notice
Amended-by: Act 18 of 2023
Act: Constitution (Amendment) (Constituent Assembly) Act 2023
Assent: 2023-12-29
Source: {ACT_URL}
Commencement-source: {NOTICE_PAGE}
Text-source: transcription of the printed Act
"""

MESSAGE_TOOL = """tools/constitution: append.py and the transcription of Act 18 of 2023, section 5

append.py downloads the Attorney-General's reprint of the Constitution (as in force at 2024-02-05),
the Constitution (Amendment) (Constituent Assembly) Act 2023 as printed for the National Parliament
and the Gazette supplement with its commencement notice, checks their sha256 and recreates the commit
that inserts section 61(6) to (18), in force 2024-11-05, through a temporary index.
act-2023-18-s5.txt is the transcription of section 5 of the Act, which is a scan without a text
layer. Standard library only.
"""


def git(*args, data=None, env=None, cwd=None):
    r = subprocess.run(['git', *args], input=data, capture_output=True, env=env, cwd=cwd or ROOT)
    if r.returncode:
        sys.exit(f'git {" ".join(args)}: {r.stderr.decode(errors="replace").strip()}')
    return r.stdout


ROOT = Path(subprocess.run(['git', 'rev-parse', '--show-toplevel'], cwd=HERE, capture_output=True, text=True,
                           check=True).stdout.strip())


def fetch(cache: Path, offline: bool):
    cache.mkdir(parents=True, exist_ok=True)
    for label, url, _page, sha, name in SOURCES:
        path = cache / name
        if not path.exists():
            if offline:
                sys.exit(f'{path} missing (run without --offline)')
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=180) as resp:
                path.write_bytes(resp.read())
        got = hashlib.sha256(path.read_bytes()).hexdigest()
        if got != sha:
            sys.exit(f'{name}: sha256 {got}, expected {sha} ({url}); the source changed, check it before going on')
        print(f'ok  {sha[:12]}  {name}')


def new_section(base: str) -> str:
    text = git('cat-file', 'blob', f'{base}:{SEC}').decode('utf-8')
    if '(6) Despite anything else in this section' in text:
        sys.exit(f'{SEC} at {base} already holds subsection (6)')
    if not text.rstrip('\n').endswith(LAST_OF_5):
        sys.exit(f'{SEC} at {base} does not end with subsection (5)(b)(iv) as the reprint prints it')
    insert = TRANSCRIPTION.read_text(encoding='utf-8').strip('\n')
    return text.rstrip('\n') + '\n\n' + insert + '\n'


def new_readme(base: str) -> str:
    text = git('cat-file', 'blob', f'{base}:{README}').decode('utf-8')
    if '## Current version' in text or OLD_INTRO not in text:
        sys.exit(f'{README} at {base} is not the reprint README this tool expects')
    rows = '\n'.join(f'| [{label}]({page}) | {RETRIEVED} | `{sha}` |' for label, _u, page, sha, _n in SOURCES)
    note = f"""
## Current version

As in force on {IN_FORCE}: the Attorney-General's reprint as in force at 2024-02-05, with section 61(6) to (18) inserted by the Constitution (Amendment) (Constituent Assembly) Act 2023 (No. 18 of 2023), in force on {IN_FORCE} (Legal Notice No. 99 of 2024). In those subsections "Draft Constitution" means the Constitution of the Republic of Solomon Islands - Final Draft (sections 3 and 4 of the Act). The National Parliament's list of Acts for 2024 to 2026 holds no later Act altering the Constitution (checked {RETRIEVED}).

| Source | Retrieved | sha256 |
| --- | --- | --- |
{rows}

`tools/constitution/append.py` recreates the commit for Act No. 18 of 2023 from these sources.
"""
    return text.replace(OLD_INTRO, NEW_INTRO).rstrip('\n') + '\n' + note


def commit(base: str, files: dict, author: tuple, message: str, when: int) -> str:
    fd, index = tempfile.mkstemp(prefix='constitution-index-')
    os.close(fd)
    os.unlink(index)
    env = dict(os.environ, GIT_INDEX_FILE=index)
    try:
        git('read-tree', base, env=env)
        for path, data in files.items():
            blob = git('hash-object', '-w', '--stdin', data=data).decode().strip()
            git('update-index', '--add', '--cacheinfo', f'100644,{blob},{path}', env=env)
        tree = git('write-tree', env=env).decode().strip()
    finally:
        if os.path.exists(index):
            os.unlink(index)
    env = dict(os.environ, GIT_AUTHOR_NAME=author[0], GIT_AUTHOR_EMAIL=author[1], GIT_AUTHOR_DATE=author[2],
               GIT_COMMITTER_NAME=COMMITTER[0], GIT_COMMITTER_EMAIL=COMMITTER[1], GIT_COMMITTER_DATE=f'{when} +0000')
    return git('commit-tree', tree, '-p', base, '-F', '-', data=message.encode('utf-8'), env=env).decode().strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--base', default='HEAD', help='commit to build on (default HEAD)')
    ap.add_argument('--cache', type=Path, default=Path(tempfile.gettempdir()) / 'solomon-islands-constitution')
    ap.add_argument('--offline', action='store_true', help='use the cached downloads only')
    ap.add_argument('--commit', action='store_true', help='write the commits and move the current branch')
    a = ap.parse_args()
    fetch(a.cache, a.offline)
    base = git('rev-parse', '--verify', f'{a.base}^{{commit}}').decode().strip()
    sec, readme = new_section(base), new_readme(base)
    added = sec.count('\n\n') - git('cat-file', 'blob', f'{base}:{SEC}').decode('utf-8').count('\n\n')
    print(f'{SEC}: {added} paragraphs added (subsections (6) to (18)); {README}: current-version note')
    if not a.commit:
        return
    when = max(int(time.time()), int(git('log', '-1', '--format=%ct', base).decode().strip()))
    law = commit(base, {SEC: sec.encode('utf-8'), README: readme.encode('utf-8')}, AUTHOR, MESSAGE_ACT, when)
    tools = {f'tools/constitution/{p.name}': p.read_bytes().replace(b'\r\n', b'\n')
             for p in (HERE / 'append.py', TRANSCRIPTION)}
    head = commit(law, tools, (COMMITTER[0], COMMITTER[1], f'{when} +0000'), MESSAGE_TOOL, when)
    if git('rev-parse', 'HEAD').decode().strip() == base:
        git('update-ref', '-m', 'constitution: Act 18 of 2023', 'HEAD', head, base)
    print(f'{law} Act 18 of 2023\n{head} tools')


if __name__ == '__main__':
    main()
