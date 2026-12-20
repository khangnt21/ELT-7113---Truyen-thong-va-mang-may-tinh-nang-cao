import json
import sys

path = sys.argv[1] if len(sys.argv) > 1 else 'results/20261219-231836-106941/summary.json'
with open(path) as handle:
    stages = json.load(handle)['stages']
for stage in stages:
    print('%-24s %.6f  %s' % (stage['name'], stage['epoch'], stage['utc']))
