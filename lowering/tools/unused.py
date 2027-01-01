#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Remove the names that AnTT says a file imports and never uses. Run it in a library's folder, such as
thumb, with `antt` on the PATH. It changes src/*.antt and prints how many lines still have a warning.
It stops if there is no src to look at, so that the wrong folder cannot look like a clean run."""
import re,subprocess,glob,collections,sys
files=sorted(glob.glob('src/*.antt'))
if not files:
    sys.exit('unused.py: no src/*.antt here. Run it in a library folder, such as lowering/thumb.')
for f in files:
    for _ in range(3):
        o=subprocess.run(['antt','check',f],capture_output=True,text=True); o=o.stdout+o.stderr
        bad=collections.defaultdict(set)
        for m in re.finditer(re.escape(f)+r':(\d+):\d+: warning: (.*)',o):
            t=m[2]
            if 'nothing in this file uses' not in t: continue
            head=t.split(': take')[0]
            for n in re.findall(r'`([^`]+)`',head): bad[int(m[1])].add(n)
        if not bad: break
        L=open(f).read().split('\n'); out=[];k=0
        while k<len(L):
            l=L[k]; st=k
            if re.match(r'(from \S+ )?use\b',l):
                while L[k].rstrip().endswith((',','use')): k+=1
                text=' '.join(x.strip() for x in L[st:k+1])
                names=set().union(*[bad.get(j+1,set()) for j in range(st,k+1)])
                if names:
                    m=re.match(r'from (\S+) use (.*)',text)
                    if m:
                        keep=[x.strip() for x in m[2].split(',') if x.strip() not in names]
                        if keep: out.append('from %s use %s'%(m[1],', '.join(keep)))
                    elif text[4:].strip() not in names: out.append(text)
                else: out+=L[st:k+1]
            else: out.append(l)
            k+=1
        open(f,'w').write('\n'.join(out))
    print(f,len(bad))
