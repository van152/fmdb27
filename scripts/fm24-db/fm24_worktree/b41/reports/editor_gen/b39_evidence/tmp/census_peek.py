import json, sys
c = json.load(open('reports/editor_gen/b39_evidence/tmp/census.json', encoding='utf8'))
d = {e['path'].replace(chr(92), '/'): e for e in c}
for p in sys.argv[1:]:
    e = d[p]
    print('==', p, 'entries=', e['entry_count'], 'size=', e['size'])
    for x in e['_entries'][:25]:
        print('   ', x['path'], x['size'])
