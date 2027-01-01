# SPDX-License-Identifier: Apache-2.0
# tidy.py FILE...: take the names off the `use` lines that antt reports as unused
import re,subprocess,sys
for f in sys.argv[1:]:
    for _ in range(4):
        out=subprocess.run(['antt','check',f],capture_output=True,text=True); out=out.stdout+out.stderr
        W=[l for l in out.splitlines() if 'nothing in this file uses' in l and l.startswith(f)]
        if not W: break
        s=open(f).read().split('\n'); kill={}
        for l in W:
            n=int(l.split(':')[1]); t=l.split('warning:')[1]
            names=re.findall(r'`([^`]+)`',t.split('uses it')[0] if 'uses it' in t else t.split(': take')[0])
            kill.setdefault(n-1,[]).extend(x for x in names if x!='use')
        for n in sorted(kill,reverse=True):
            line=s[n]
            if line.startswith('use '): del s[n]; continue
            j=n
            while not s[j].startswith('from '): j-=1
            e=j
            while e+1<len(s) and s[e+1].startswith('  '): e+=1
            whole=' '.join(x.strip() for x in s[j:e+1]); h,l=whole.split(' use ')
            items=[x.strip() for x in l.split(',') if x.strip() not in kill[n]]
            s[j:e+1]=[h+' use '+', '.join(items)] if items else []
        open(f,'w').write('\n'.join(s)); subprocess.run(['antt','fmt',f],capture_output=True)
