# 안심'S TAKE 빌드 스크립트
# 사용법: python build.py 호별데이터/2026-12-04_1호.json
# 결과: 산출물/{date}_안심S-TAKE_{no}호.html (메일·보관용 완전한 HTML)
#       산출물/artifact_안심S-TAKE.html       (아티팩트 게시용)
import io, re, json, os, sys, base64
sys.stdout.reconfigure(encoding='utf-8')
from fontTools import subset
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), '산출물')
STAGES = ['A', 'B', 'C', 'D', 'E']
SECTIONS = {'trend', 'life', 'mag', 'sec', 'adj'}

src = sys.argv[1] if len(sys.argv) > 1 else None
if not src:
    sys.exit('호별 데이터 JSON 경로를 넣어 주세요')
if not os.path.isabs(src):
    src = os.path.join(HERE, src)
d = json.load(io.open(src, encoding='utf-8'))

# ---------- 검사 ----------
errs = []
for k in ['no', 'date', 'dateline', 'footer', 'stages', 'items', 'headline', 'keywords', 'numbers', 'seeds']:
    if k not in d: errs.append(f'필수 항목 없음: {k}')
ids = set()
for i in d.get('items', []):
    for f in ['id', 'section', 'title', 'short', 'source', 'date', 'url', 'summary']:
        if not i.get(f): errs.append(f"{i.get('id')}: '{f}' 비어 있음")
    if i.get('section') not in SECTIONS: errs.append(f"{i.get('id')}: section 값 이상 {i.get('section')}")
    if i['id'] in ids: errs.append(f"id 중복: {i['id']}")
    ids.add(i['id'])
    if not str(i.get('url', '')).startswith('http'): errs.append(f"{i['id']}: url 이상")
H = d.get('headline', {})
if H.get('lead') not in ids: errs.append('headline.lead 가 기사 목록에 없음')
for x in H.get('ids', []):
    if x not in ids: errs.append(f'headline.ids 에 없는 기사 {x}')
for k in d.get('keywords', []):
    for x in k['ids']:
        if x not in ids: errs.append(f"키워드 '{k['k']}' 에 없는 기사 {x}")
for s in d.get('seeds', []):
    for x in s['from']:
        if x not in ids: errs.append(f"아이디어 '{s['title']}' 에 없는 기사 {x}")
# 주 단계 = stages 의 첫 번째 값. 기사는 주 단계 화면에만 카드로 나온다.
for i in d.get('items', []):
    if i.get('section') in ('trend', 'life') and not (i.get('stages') or []):
        errs.append(f"{i['id']}: 트렌드 기사는 stages(첫 번째 = 주 단계)가 필요")
main = lambda sec, st: sum(1 for i in d.get('items', []) if i['section'] == sec and (i.get('stages') or [None])[0] == st)
for st in STAGES:
    n = main('life', st)
    if n < 2: errs.append(f'라이프(가볍게 보는 요즘) 주 단계 {st} {n}건 — 2건 이상 필요')
    n = main('trend', st)
    if n < 1: errs.append(f'이번 주 이슈 주 단계 {st} {n}건 — 1건 이상 필요')
if errs:
    print('\n'.join('✗ ' + e for e in errs)); sys.exit(1)

# ---------- 페이지 만들기 ----------
t = io.open(os.path.join(HERE, 'template.html'), encoding='utf-8').read()
data_js = json.dumps(d, ensure_ascii=False).replace('</', '<\\/')
page = t.replace('__DATA__', data_js).replace('__NO__', str(d['no']))

# Pretendard 부분 글꼴(페이지에 쓰인 글자만 넣음)
chars = set(page) | set('0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ.,:;!?\'"()[]{}%+-–—·…→↗×#/&@ ')
if sys.platform == 'darwin':
    font = os.path.expanduser('~/Library/Fonts/PretendardVariable.ttf')
else:
    font = os.path.join(os.environ['LOCALAPPDATA'], r'Microsoft\Windows\Fonts\PretendardVariable.ttf')
opts = subset.Options(); opts.flavor = 'woff'; opts.layout_features = ['*']; opts.name_IDs = ['*']
f = TTFont(font); s = subset.Subsetter(opts); s.populate(text=''.join(chars)); s.subset(f)
tmp = os.path.join(HERE, '_font.woff'); f.flavor = 'woff'; f.save(tmp)
b64 = base64.b64encode(open(tmp, 'rb').read()).decode(); os.remove(tmp)
face = ("@font-face{font-family:\"Pretendard\";font-style:normal;font-weight:100 900;font-display:swap;"
        "src:url(data:font/woff;base64," + b64 + ") format(\"woff\")}")
page = page.replace('__FONTFACE__', face)

local = os.path.join(OUT, f"{d['date']}_안심S-TAKE_{d['no']}호.html")
io.open(local, 'w', encoding='utf-8').write(page)

head = re.search(r'<head>(.*?)</head>', page, flags=re.S).group(1)
head = re.sub(r'<meta charset[^>]*>\s*', '', head)
head = re.sub(r'<meta name="viewport"[^>]*>\s*', '', head)
title = re.search(r'<title>.*?</title>', head).group(0)
head = head.replace(title, '')
body = re.search(r'<body>(.*)</body>', page, flags=re.S).group(1)
art = title + '\n<meta name="claude:viewport-fit-sides" content="cover">\n' + head.strip() + '\n' + body.strip() + '\n'
io.open(os.path.join(OUT, 'artifact_안심S-TAKE.html'), 'w', encoding='utf-8').write(art)

cnt = {}
for i in d['items']: cnt[i['section']] = cnt.get(i['section'], 0) + 1
print('✓ 검사 통과 · 제%s호 · 기사 %d건 %s · 페이지 %dKB' % (d['no'], len(d['items']), cnt, len(page) // 1024))
print('  보관용:', local)
