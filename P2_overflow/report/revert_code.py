"""Hoan tac: \\code{X} -> \\texttt{X}, \\codetext{X} -> \\texttt{X}.
Khoi phuc escape dau '_' bi bo trong qua trinh chuyen doi truoc.
"""
import re
import glob

total = 0
for f in sorted(glob.glob('part*.tex')):
    s = open(f, encoding='utf-8').read()

    def repl(m):
        global total
        macro = m.group(1)
        body = m.group(2)
        # khoi phuc escape '_' (chi escape dau '_' chua duoc escape)
        body = re.sub(r'(?<!\\)_', r'\\_', body)
        total += 1
        return '\\texttt{' + body + '}'

    s = re.sub(r'\\(code|codetext)\{((?:[^{}]|\{[^{}]*\})*)\}', repl, s)
    open(f, 'w', encoding='utf-8').write(s)
    print(f, 'done')
print('total replaced:', total)
