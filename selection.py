import re
import unicodedata
from collections import defaultdict

def key(s):
    return unicodedata.normalize('NFKC',s).strip().casefold()

def match_list(text,rows,full=True):
    # Include protected members in collision detection.
    by_name=defaultdict(set)
    for i,r in rows.items():
        name=key(r['name'])
        by_name[name].add(i)
        if not full:by_name[key(i[-6:])].add(i)
        if '~' in name or '〜' in name:
            by_name[re.split('[~〜]',name)[-1].strip()].add(i)
    matches=[]
    used=set()
    for line in re.split(r'[\r\n,，、;；\t]+',text):
        line=line.strip()
        if not line:continue
        hits={line} if full and line in rows else by_name.get(key(line),set())
        if len(hits)!=1:
            matches.append((line,None,('多人同名，請用 PMID' if full else '同名或同碼，請核對') if hits else '查無符合'))
            continue
        i=next(iter(hits))
        if not rows[i]['allowed']:matches.append((line,None,'受保護'))
        elif i in used:matches.append((line,None,'重複'))
        else:
            used.add(i)
            matches.append((line,i,'符合'))
    return matches
