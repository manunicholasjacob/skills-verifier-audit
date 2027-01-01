# Separate recount of the labelled estimate, straight from the raw reports. Usage: exp_c_label_recount.py DATA_DIR
import json,os,re,random,collections,statistics as st,importlib.util,sys
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
from exp_c_items import mask
from exp_b_ctrf import norm_test
from exp_b_fired import fired
from exp_b_trace import bug
L=os.path.join(HERE,'..','results','exp_c_labels',''); rd=lambda p:{x['id']:x['label'] for x in json.load(open(p,encoding='utf-8'))}
A={};B={}
for b in '1234': A.update(rd(L+f'A_{b}.json'));B.update(rd(L+f'B_{b}.json'))
T=rd(L+'third.json'); ids=json.load(open(L+'map.json',encoding='utf-8'))
F={i:A[i] if A[i]==B[i] else T[i] for i in A}
C=collections.defaultdict(lambda:{'with':[],'without':[]})
ROOT=sys.argv[1]
for l in sorted(os.path.relpath(os.path.join(d,f),ROOT).replace(os.sep,'/') for d,_,fs in os.walk(ROOT) for f in fs if f=='ctrf.json'):
    p=l.split('/'); d=p[3]; task=p[5].split('__')[0]; arm='with' if 'with-skills' in d.split('__')[0] else 'without'; model=d.split('__')[1]
    R=json.load(open(os.path.join(ROOT,*l.split('/')),encoding='utf-8'))['results']['tests']
    bad=[t for t in R if t['status'] not in('passed','skipped')]
    if not bad: c='pass';anyf=0
    else:
        labs=[];bg=False
        for t in bad:
            s,e=fired(t.get('trace') or t.get('message'))
            bg|=bug(task,s,e); labs.append(F[ids['\x1f'.join((task,norm_test(t.get('name','')),s,mask(e)))]])
        c='bug' if bg else 'form' if set(labs)=={'form'} else 'content'; anyf=int(not bg and 'form' in labs)
    C[(model,task)][arm].append((c,anyf,len(R),sum(t['status']=='passed' for t in R)))
K={k:v for k,v in C.items() if v['with'] and v['without']}
m=lambda v,f: st.mean(f(x) for x in v)
rows=[(k[1],m(v['with'],lambda x:x[0]=='pass')-m(v['without'],lambda x:x[0]=='pass'),m(v['without'],lambda x:x[0]=='form')-m(v['with'],lambda x:x[0]=='form'),m(v['without'],lambda x:x[1])-m(v['with'],lambda x:x[1]),m(v['without'],lambda x:x[0]=='content')-m(v['with'],lambda x:x[0]=='content')) for k,v in K.items()]
mean=lambda i,R=rows: sum(r[i] for r in R)/len(R)
print(len(rows),'lift',mean(1),'form',mean(2),'any-form',mean(3),'content',mean(4),'S',mean(2)/mean(1),'S_any',mean(3)/mean(1))
by=collections.defaultdict(list)
for r in rows: by[r[0]].append(r)
t=sorted(by);rng=random.Random(5);D=[]
for _ in range(5000):
    R=[r for _ in t for r in by[rng.choice(t)]]; D.append((mean(2,R)/mean(1,R),mean(3,R)/mean(1,R),mean(3,R)))
for j in range(3): x=sorted(d[j] for d in D); print(j,x[125],x[4874])
for arm in('without','with'):
    v=[x for c in C.values() for x in c[arm] if x[0]!='pass']; print(arm,len(v),collections.Counter(x[0] for x in v),'anyform',sum(x[1] for x in v))
# matched: pairs of cells where every no-skill trial fails and every skill trial passes
z=[(k,v) for k,v in K.items() if all(x[0]!='pass' for x in v['without']) and all(x[0]=='pass' for x in v['with'])]
print('clean flips',len(z),len({k[1] for k,_ in z}),collections.Counter('form' if all(x[0]=='form' for x in v['without']) else 'some form' if any(x[0]=='form' for x in v['without']) else 'none form' for _,v in z), sorted({k[1] for k,v in z if all(x[0]=='form' for x in v['without'])}))
