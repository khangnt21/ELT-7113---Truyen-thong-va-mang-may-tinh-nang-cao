#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Chuyen \texttt{...} -> \code{...} trong cac part file.
\code cho phep ngat dong (khac \texttt), giu nguyen dau '_' da escape.
Bo qua noi dung chua ky tu dac biet lam vo nghia ($, &, %, #).
"""
import io
import re
import sys

FILES = ['part1.tex', 'part2.tex', 'part3.tex', 'part4.tex', 'part5.tex']

# \texttt{...} khong chua dau { } long nhau (thi \texttt khong co the chua texttt)
COUNTER = [0]
PAT = re.compile(r'\\texttt\{((?:[^{}]|\{[^{}]*\})*)\}')

SPECIAL = set('$&#%')


def convert_body(body):
    return body


def main():
    pass
    skipped = []
    for fn in FILES:
        src = io.open(fn, encoding='utf-8').read()

        def repl(m):
            body = m.group(1)
            # bo qua neu co ky tu dac biet gay vo nghia
            if any(c in body for c in SPECIAL):
                skipped.append((fn, body))
                return m.group(0)
            COUNTER[0] += 1
            return '\\code{' + body + '}'

        out = PAT.sub(repl, src)
        if out != src:
            io.open(fn, 'w', encoding='utf-8', newline='').write(out)
    print('converted:', COUNTER[0])
    for fn, b in skipped:
        print('  SKIP', fn, repr(b[:60]))


if __name__ == '__main__':
    main()
