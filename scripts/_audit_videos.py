import json,collections,re,os
d=json.load(open('backend-java/src/main/resources/data/videos.json',encoding='utf-8'))
cm={c['id']:c for c in d['meta']['biliCourses']}
print('courses',len(cm),'videos',len(d['videos']),'size MB',round(os.path.getsize('backend-java/src/main/resources/data/videos.json')/1048576,2))
errs=[]; stems=collections.Counter()
for c in d['meta']['biliCourses']:
    if not c['pages']: errs.append((c['id'],'no pages'))
    nums=[p['page'] for p in c['pages']]
    if len(nums)!=len(set(nums)): errs.append((c['id'],'dup pages'))
    for i,p in enumerate(c['pages']):
        if p.get('lectureNo')!=i+1: errs.append((c['id'],'lectureNo',i,p.get('lectureNo')))
        if not p.get('chapter'): errs.append((c['id'],'no chapter',i))
        if not p.get('part'): errs.append((c['id'],'no part',i))
for v in d['videos']:
    c=cm.get(v.get('biliCourseId'))
    if not c: errs.append((v['id'],'no course')); continue
    s=v.get('biliStart')
    if not isinstance(s,int) or not (0<=s<len(c['pages'])): errs.append((v['id'],'bad start',s)); continue
    p=c['pages'][s]
    if ('?p='+str(p['page'])) not in v['bilibiliUrl']: errs.append((v['id'],'url p mismatch',v['bilibiliUrl'],p['page']))
    if p.get('bvid') and p['bvid'] not in v['bilibiliUrl']: errs.append((v['id'],'url bvid mismatch'))
    if not re.search('第 \\d+ 讲',v.get('lectureLabel','')): errs.append((v['id'],'no lectureLabel'))
    if len(v['scenes'])!=12: errs.append((v['id'],'scenes',len(v['scenes'])))
    for sc in v['scenes']:
        if not sc.get('title') or not sc.get('bullets') or not sc.get('narration') or not sc.get('kicker'): errs.append((v['id'],'scene incomplete',sc.get('title')))
    if len(v['quiz'])!=5: errs.append((v['id'],'quiz',len(v['quiz'])))
    for q in v['quiz']:
        stems[q['stem']]+=1
        keys=[o['key'] for o in q.get('options',[])]
        if q.get('type')=='single' and str(q.get('answer')) not in keys: errs.append((q['id'],'bad ans',q.get('answer')))
        for f in ('answer','approach','process','pitfalls'):
            if not str((q.get('explanation') or {}).get(f,'')).strip(): errs.append((q['id'],'exp',f))
print('errs',len(errs),errs[:15])
print('quiz total',sum(stems.values()),'dup stems',[(k[:25],v) for k,v in stems.items() if v>1])
print('scenes total',sum(len(v['scenes']) for v in d['videos']))
for sub in ['ds','co','os','cn']:
    vs=[v for v in d['videos'] if v.get('subSubject')==sub]
    print('408',sub,len(vs),[(v['id'],v['lectureLabel'],v['biliPage']) for v in vs])
