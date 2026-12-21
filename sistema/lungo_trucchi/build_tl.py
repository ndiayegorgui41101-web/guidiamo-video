import json,hashlib,os,subprocess,sys
sys.path.insert(0,'/home/user/guidiamo-video/sistema'); import voce
exec(open('/home/user/lavoro/copione.py').read())
KEYS={'vero','falso','vera','falsa','accelerare','triangolo','clacson','obbligatorio','prudenza','imprevedibili','unicamente','150','trappola','trucco','fretta'}
t=0.6; lines=[]; files=[]
for x in R:
  k=hashlib.md5(f'{voce.VOICE}|{voce.SPEED}|{x["t"]}'.encode()).hexdigest()[:12]
  w=os.path.join(voce.CACHE,k+'.wav'); d=voce.durata(w); files.append((w,t))
  lines.append({'s':round(t,3),'d':round(d,3),'text':x['t'],'key':sorted(KEYS)}); x['s']=t; x['d']=d; t+=d+x['p']
dur=t+1.5
vis=[]
for i,x in enumerate(R):
  v=x['v']
  if not v: continue
  if v[0]=='risposta':
    c=[y for y in vis if y['type']=='domanda'][-1]; c['ans']=v[1]; c['ansT']=round(x['s']+0.05,3); continue
  if vis: vis[-1]['e']=round(x['s']-0.05,3)
  o={'s':round(x['s'],3),'e':None,'type':v[0],'seed':i}
  if v[0]=='domanda':
    o.update(q=v[1],key=v[2])
    if len(v)>3: o['img']=f's{v[3]}.png'
    q=R[i+1]; o['think']=[round(q['s']+q['d'],3),round(q['s']+q['d']+q['p'],3)]
  elif v[0]=='titolo': o['txt']=v[1]
  elif v[0]=='num': o.update(big=v[1],small=v[2])
  vis.append(o)
vis[-1]['e']=round(dur-0.3,3)
json.dump({'dur':round(dur,2),'lines':lines,'visuals':vis},open('/home/user/lavoro/scena/timeline.json','w'),ensure_ascii=False)
# audio: voce posizionata ai tempi
inp=[];flt=[]
for j,(w,s) in enumerate(files): inp+=['-i',w]; flt.append(f'[{j}]adelay={int(s*1000)}|{int(s*1000)}[a{j}]')
flt.append(''.join(f'[a{j}]' for j in range(len(files)))+f'amix=inputs={len(files)}:normalize=0,apad,atrim=0:{dur:.2f}[o]')
open('/home/user/lavoro/mix.txt','w').write(';'.join(flt))
subprocess.run(['ffmpeg','-y','-loglevel','error',*inp,'-filter_complex_script','/home/user/lavoro/mix.txt','-map','[o]','-ac','1','-ar','44100','/home/user/lavoro/voce_raw.wav'],check=True)
print('durata',round(dur,1),'s')
