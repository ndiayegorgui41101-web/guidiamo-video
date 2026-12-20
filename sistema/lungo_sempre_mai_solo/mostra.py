import json,re,sys
d=json.load(open('/tmp/quizdb/quiz.json'))
p=sys.argv[1]; only=sys.argv[2] if len(sys.argv)>2 else None
for cap,subs in d.items():
  for sub,lst in subs.items():
    for x in lst:
      if re.search(p,x['q'],re.I) and (only is None or str(x['a'])==only):
        print(('V' if x['a'] else 'F'), cap[:25], '|', x['q'], '|', x.get('img') or '')
