import json,re,sys
d=json.load(open('/tmp/quizdb/quiz.json'))
qs=[]
for cap,subs in d.items():
  for sub,lst in subs.items():
    for x in lst: qs.append((cap,sub,x['q'],x['a'],x.get('img')))
print('totale',len(qs))
pats={'sempre':r'\bsempre\b','mai':r'\bmai\b','solo':r'\bsolo\b|\bsoltanto\b|\bsolamente\b','in ogni caso':r'in ogni caso','esclusivamente':r'\besclusivamente\b','anche':r'\banche\b','possono/può':r'\bpu[oò]\b|\bpossono\b','obbligatorio':r'obbligatori','vietato':r'vietat','tutti/tutte':r'\btutt[ie]\b'}
tv=sum(1 for q in qs if q[3]); print('vere tot',tv, round(100*tv/len(qs),1))
for k,p in pats.items():
  m=[q for q in qs if re.search(p,q[2],re.I)]
  v=sum(1 for q in m if q[3])
  print(f'{k:15} n={len(m):5} vere={v:5} false={len(m)-v:5} %vere={100*v/len(m):.1f}')
