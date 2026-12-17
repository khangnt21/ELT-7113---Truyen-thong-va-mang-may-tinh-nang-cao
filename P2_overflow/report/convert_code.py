"""Chuyen \texttt{X} -> \code{X} (cho phep ngat dong), bo escape \\_ -> _.
Bo qua cac khung lstlisting. Khong doi \texttt chua ky tu dac biet."""
import re, glob

SKIP = re.compile(r'(\\begin\{lstlisting\}.*?\\end\{lstlisting\})', re.S)


def convert_region(region):
    out = []
    pos = 0
    converted = 0
    skipped = []
    for m in re.finditer(r'\\texttt\{', region):
        i = m.end()
        d = 1
        j = i
        while j < len(region) and d > 0:
            if region[j] == '{':
                d += 1
            elif region[j] == '}':
                d -= 1
            j += 1
        if d != 0:
            continue
        body = region[i:j - 1]
        # bo qua neu co ky tu dac biet (khong xu ly duoc boi \code)
        if '$' in body or '\\' in body.replace('\\_', ''):
            skipped.append(body)
            continue
        out.append(region[pos:m.start()])
        out.append('\\code{' + body.replace('\\_', '_') + '}')
        pos = j
        converted += 1
    out.append(region[pos:])
    return ''.join(out), converted, skipped


total = 0
for f in sorted(glob.glob('part*.tex')):
    src = open(f, encoding='utf-8').read()
    pieces = []
    pos = 0
    cnt = 0
    sk = []
    for m in SKIP.finditer(src):
        reg, c, s = convert_region(src[pos:m.start()])
        pieces.append(reg)
        cnt += c
        sk += s
        pieces.append(m.group(1))
        pos = m.end()
    reg, c, s = convert_region(src[pos:])
    pieces.append(reg)
    cnt += c
    sk += s
    open(f, 'w', encoding='utf-8').write(''.join(pieces))
    total += cnt
    print(f'{f}: converted {cnt}, skipped {len(sk)}')
    for x in sk:
        print('   SKIP:', repr(x))
print('total converted:', total)
