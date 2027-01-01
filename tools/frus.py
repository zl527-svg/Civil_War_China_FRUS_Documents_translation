#!/usr/bin/env python3
"""FRUS 中译流水线(只用标准库)。
  source 卷/编号…            打印英文原文(与仓库格式一致,含页码标记和原注)
  pack   批次名 卷/编号…     生成 batches/批次名.md:本批原文 + 只含本批用到的锁定译名
  build  卷/编号…            drafts/卷/编号.md(只有中文)+ 官方原文 -> 卷/编号.md
  batch  批次号…            按 plan/batches.csv 打包整批(如 batch A003 A004)
  index                      更新 README 初稿表、catalog 链接和 plan/progress.csv
  check  卷/编号…            检查锁定译名、页码标记、原注编号、数字、段落数
XML 放在 $FRUS_XML(默认 .cache/),缺了会自动下载。"""
import csv, os, re, sys, urllib.request
import xml.etree.ElementTree as ET
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRAFTS = os.environ.get("FRUS_DRAFTS", os.path.join(ROOT, "drafts"))
XML = os.environ.get("FRUS_XML", os.path.join(ROOT, ".cache"))
T, ID = "{http://www.tei-c.org/ns/1.0}", "{http://www.w3.org/XML/1998/namespace}id"
VOLS = {"frus1945v07": ("1945年第七卷", "Foreign Relations of the United States, Diplomatic Papers, 1945, The Far East, China, Volume VII", "1945, Vol. VII"),
 "frus1946v09": ("1946年第九卷", "Foreign Relations of the United States, 1946, The Far East: China, Volume IX", "1946, Vol. IX"),
 "frus1946v10": ("1946年第十卷", "Foreign Relations of the United States, 1946, The Far East: China, Volume X", "1946, Vol. X"),
 "frus1947v07": ("1947年第七卷", "Foreign Relations of the United States, 1947, The Far East: China, Volume VII", "1947, Vol. VII"),
 "frus1948v07": ("1948年第七卷", "Foreign Relations of the United States, 1948, The Far East: China, Volume VII", "1948, Vol. VII"),
 "frus1948v08": ("1948年第八卷", "Foreign Relations of the United States, 1948, The Far East: China, Volume VIII", "1948, Vol. VIII"),
 "frus1949v08": ("1949年第八卷", "Foreign Relations of the United States, 1949, The Far East: China, Volume VIII", "1949, Vol. VIII"),
 "frus1949v09": ("1949年第九卷", "Foreign Relations of the United States, 1949, The Far East: China, Volume IX", "1949, Vol. IX")}
_docs = {}

def load(vol):
    if vol not in VOLS: sys.exit("未知卷号 " + vol)
    if vol not in _docs:
        p = os.path.join(XML, vol + ".xml")
        if not os.path.exists(p):
            os.makedirs(XML, exist_ok=True)
            urllib.request.urlretrieve(f"https://raw.githubusercontent.com/HistoryAtState/frus/master/volumes/{vol}.xml", p)
        page, docs = None, {}
        for e in ET.parse(p).getroot().iter():       # 文档顺序遍历,记住每篇开始时所在页
            if e.tag == T + "pb": page = e.get("n")
            if e.tag == T + "div" and e.get("type") == "document": docs[e.get(ID)] = (e, page)
        _docs[vol] = docs
    return _docs[vol]

sq = lambda s: re.sub(r"\s+", " ", re.sub(r"\s*\x01", "", s)).strip()

class Render:
    def __init__(self, div, start):
        self.out, self.notes, self.pages, self.src = [], [], [start] if start else [], ""
        self.blocks(div)
    def inline(self, e):
        s = e.text or ""
        for c in e: s += self.node(c) + (c.tail or "")
        return s
    def node(self, c):
        t = c.tag.replace(T, "")
        if t == "note":
            if c.get("type") == "source" and c.get("rend") == "inline": self.src = sq(self.inline(c)); return ""
            n = c.get("n") or "*"; self.notes.append((n, sq(self.inline(c)))); return f"\x01[{n}]"
        if t == "pb": self.pages.append(c.get("n")); return f" [Page {c.get('n')}] "
        if t == "lb": return "\n"
        if t in ("del",): return f"~~{self.inline(c)}~~"
        return self.inline(c)
    def add(self, s, pre=""):
        s = "\n".join(sq(x) for x in re.sub(r"[ \t]*\n[ \t]+", " ", re.sub(r"\s*\x01", "", s)).split("\n")).strip()
        if s: self.out.append("\n".join(pre + x for x in s.split("\n") if x))
    def blocks(self, e, pre=""):
        if (e.text or "").strip(): self.add(e.text, pre)
        for c in e:
            t = c.tag.split("}")[-1]
            if t == "note" and c.get("type") == "source" and c.get("rend") == "inline": self.node(c)
            elif t == "table": self.table(c)
            elif t == "list": self.lst(c, pre)
            elif t == "quote" and len(c): self.blocks(c, pre + "> ")
            elif t in ("div", "opener", "closer", "postscript", "attachment", "floatingText", "body", "text") : self.blocks(c, pre)
            elif t == "p" and any(x.tag.split("}")[-1] in ("list", "table", "quote") for x in c): self.mixed(c, pre)
            else: self.add(self.node(c), pre)
            if (c.tail or "").strip(): self.add(c.tail, pre)
    def mixed(self, p, pre):
        buf = p.text or ""
        for c in p:
            t = c.tag.split("}")[-1]
            if t in ("list", "table") or (t == "quote" and any(x.tag == T + "p" for x in c)):
                self.add(buf, pre); buf = ""
                if t == "list": self.lst(c, pre)
                elif t == "table": self.table(c)
                else: self.blocks(c, pre + "> ")
            else: buf += self.node(c)
            buf += c.tail or ""
        self.add(buf, pre)
    def lst(self, l, pre):
        lab = ""
        for c in l:
            t = c.tag.split("}")[-1]
            if t == "label": lab = sq(self.inline(c))
            elif t == "item":
                if any(x.tag.split("}")[-1] in ("list", "table", "p") for x in c):
                    n = len(self.out); self.mixed(c, pre) if c.find(T + "p") is None else self.blocks(c, pre)
                    if lab and len(self.out) > n: self.out[n] = pre + lab + " " + self.out[n][len(pre):]
                else: self.add((lab + " " if lab else "") + self.inline(c), pre)
                lab = ""
            else: self.add(self.node(c), pre)
    def table(self, t):
        rows = [[sq(self.inline(c)).replace("|", "\\|").replace("$", "\\$") for c in r if c.tag == T + "cell"] for r in t.iter(T + "row")]
        h = t.find(T + "head")
        if h is not None: self.add(self.inline(h))
        w = max((len(r) for r in rows), default=0)
        if not w: return
        rows = [r + [""] * (w - len(r)) for r in rows]
        f = lambda r: "| " + " | ".join(r) + " |"
        self.out.append("\n".join([f(rows[0]), "|" + " --- |" * w] + [f(r) for r in rows[1:]]))
    def text(self):
        s = "\n\n".join(self.out)
        if self.notes: s += "\n\n**FRUS 原注 / Footnotes**\n\n" + "\n".join(f"- [{n}] {x}" for n, x in self.notes)
        return s

def render(key):
    vol, i = key.split("/"); d = load(vol).get(i)
    if d is None: sys.exit("没有这篇:" + key)
    return Render(*d)

def glossary():
    with open(os.path.join(ROOT, "glossary", "glossary.csv"), encoding="utf-8-sig") as f: return list(csv.DictReader(f))
def forms(g): return [g["英文"]] + [x for x in g["异体"].split(";") if x]
def hits(text):
    res = []
    for g in glossary():
        if any(re.search(r"(?<![A-Za-z-])" + re.escape(f).replace(r"\ ", r"\s+") + r"(?![A-Za-z]|-[a-z])", text) for f in forms(g)): res.append(g)
    return res

def pack(name, keys):
    txt = {k: render(k) for k in keys}; allt = "\n".join(r.text() for r in txt.values())
    o = [f"# 批次 {name}", "", "## 锁定译名(本批出现的)", "", "| 英文 | 中文 | 说明 |", "| --- | --- | --- |"]
    o += [f"| {'; '.join(forms(g))} | {g['中文']}{'(可简称 ' + g['简称'].replace(';', '、') + ')' if g['简称'] else ''} | {g['备注']}{' 【待核】' if g['状态'] == '待核' else ''} |" for g in hits(allt)]
    for k, r in txt.items(): o += ["", "---", "", f"## {k}", "", f"档案号:{r.src or '无'};页码:{r.pages}", "", r.text()]
    p = os.path.join(ROOT, "batches", name + ".md"); open(p, "w").write("\n".join(o) + "\n"); print(p, len(allt.split()), "英文词")

def draft(key):
    s = open(os.path.join(DRAFTS, key + ".md")).read()
    m = re.match(r"(.*?)\n## 译文\s*\n(.*?)\n## 译注\s*\n(.*)$", s, re.S)
    if not m: raise ValueError("缺少“## 译文”或“## 译注”")
    meta = dict(x.split(":", 1) for x in re.findall(r"^- (.+)$", m[1], re.M) if ":" in x)
    return {k.strip(): v.strip() for k, v in meta.items()}, m[2].strip(), m[3].strip()

def build(key):
    vol, i = key.split("/"); r = render(key); meta, zh, notes = draft(key); n = i[1:]; cn, title, short = VOLS[vol]
    pg = [p for p in r.pages if p]; pages = f"第{pg[0]}页" if len(pg) < 2 else f"第{pg[0]}—{pg[-1]}页"
    o = [f"# FRUS {short}, Document {n} / 《美国对外关系文件集》{cn} 第{n}号文件", "",
         f"- **来源链接 / Source:** <https://history.state.gov/historicaldocuments/{vol}/{i}>", f"- **出处 / Series:** *{title}*"]
    if r.src: o.append(f"- **档案号 / File:** {r.src}")
    for k, lab in (("类型", "文件类型 / Type"), ("发文", "发文 / From"), ("收文", "收文 / To"), ("日期", "日期 / Date")):
        if meta.get(k): o.append(f"- **{lab}:** {meta[k]}")
    o += [f"- **原文页码 / Pages:** FRUS {pages}", f"- **主题 / Summary:** {meta['主题']}", f"- **关键词 / Keywords:** {meta['关键词']}", "- **校对状态 / Status:** AI 初稿,未经人工校对", "",
          "> 说明:原文由脚本取自 FRUS 官方电子文本(美国国务院历史学家办公室),为美国政府出版物。`[Page XXXX]` 为原书页码;FRUS 原注附于原文和译文之后。译文借助 AI 整理,译注见文末。", "", "---", "",
          "## 一、原文 / Original Text", "", r.text(), "", "---", "", "## 二、译文 / Chinese Translation", "", zh, "", "---", "", "## 三、译注 / Translator's Notes", "", notes, ""]
    os.makedirs(os.path.join(ROOT, vol), exist_ok=True); p = os.path.join(ROOT, vol, i + ".md")
    if os.path.exists(p) and "校对状态 / Status:** AI 初稿" not in open(p).read(): sys.exit("已有译文且不是未校对初稿,不覆盖:" + p)
    open(p, "w").write("\n".join(o)); print("已生成", os.path.relpath(p, ROOT))

def nums(s):
    s = re.sub(r"(?<=\d),(?=\d{3})", "", s); return set(re.findall(r"\d+(?:\.\d+)?", s))
MONTHS = "January February March April May June July August September October November December".split()
def lastmonth(en, zh, date):
    """“last February” 之类:月份早于行文月份是今年,否则是去年;译反就报"""
    d = re.search(r"(\d{4})年(\d{1,2})月", date or ""); res = []
    if not d: return res
    now = int(d[2])
    for m in re.finditer(r"\b[Ll]ast\s+(" + "|".join(MONTHS) + r")\b", en):
        k = MONTHS.index(m[1]) + 1; ok, bad = ("今年", "去年") if k < now else ("去年", "今年")
        if re.search(f"{bad}{k}月", zh) and not re.search(f"{ok}{k}月", zh): res.append(f"{m[0]} 应为{ok}{k}月,译文作{bad}")
    for m in re.finditer(r"\b[Ll]ast\s+(spring|summer|fall|autumn|winter)\b", en):
        s, k = {"spring": ("春", 5), "summer": ("夏", 8), "fall": ("秋", 11), "autumn": ("秋", 11), "winter": ("冬", 13)}[m[1]]
        ok, bad = ("今年", "去年") if k < now else ("去年", "今年")
        if re.search(f"{bad}{s}", zh) and not re.search(f"{ok}{s}", zh): res.append(f"{m[0]} 似应为{ok}{s}季,译文作{bad}")
    return sorted(set(res))
def check(key):
    r = render(key); en = r.text(); bad = []
    try: meta, zh, notes = draft(key)
    except Exception as x: print("✗", key, x); return 1
    for k in ("类型", "日期", "主题", "关键词"):
        if not meta.get(k): bad.append("缺字段 " + k)
    pg = re.findall(r"\[Page (\d+)\]", en); zp = re.findall(r"\[第(\d+)页\]", zh)
    if pg != zp: bad.append(f"页码标记不一致:原文{pg} 译文{zp}")
    n = [a for a, _ in r.notes]; main, _, fn = zh.partition("**FRUS 原注(译文)**")
    if n:
        a = re.findall(r"\[注([^\]]+)\]", main); b = re.findall(r"^- \[注([^\]]+)\]", fn, re.M)
        if sorted(a) != sorted(n): bad.append(f"正文注号不一致:原文{n} 译文{a}")
        if sorted(b) != sorted(n): bad.append(f"原注译文不齐:原文{n} 译文{b}")
    hd = re.sub(r"\[\w+\]", "", en)
    zn = nums(zh); UNIT = {"million": 10**6, "billion": 10**9, "billions": 10**9}
    val = {x: float(x) for x in nums(hd)}
    for a, u in re.findall(r"(\d[\d,]*(?:\.\d+)?) (million|billions?)\b", hd): val[a.replace(",", "")] = float(a.replace(",", "")) * UNIT[u]
    def conv(x): return any(f"{val[x] / k:g}{u}" in re.sub(r"(?<=\d),(?=\d{3})", "", zh) for k, u in ((10**4, "万"), (10**8, "亿")))
    miss = sorted((x for x in nums(hd) - zn if (len(x) > 2 or "." in x) and not conv(x)), key=float)
    if miss: bad.append("译文缺数字(核对换算):" + " ".join(miss))
    for g in hits(en):
        if g["检查"] == "是" and not any(z in zh for z in [g["中文"]] + [x for x in g["简称"].split(";") if x]): bad.append(f"译名未用:{g['英文']} → {g['中文']}")
    bad += lastmonth(re.sub(r"\s+", " ", en), zh, meta.get("日期"))
    c = len(re.findall(r"[\u4e00-\u9fff]", zh)); w = len(re.findall(r"[A-Za-z0-9][\w'’.,–-]*", en)); ratio = c / max(w, 1)
    if w > 80 and not 1.1 <= ratio <= 2.3: bad.append(f"字数比异常 {ratio:.2f}(可能漏译或增译)")
    ep = len([x for x in r.out if not x.startswith("|")]); zpn = len([x for x in re.split(r"\n\s*\n", main) if x.strip() and not x.strip().startswith("|")])
    if abs(ep - zpn) > max(1, ep * .08): bad.append(f"段落数不一致:原文{ep} 译文{zpn}")
    print("✓" if not bad else "!", key, f"{w}词→{c}字 比{ratio:.2f}"); [print("    -", b) for b in bad]; return len(bad)

def rows(p):
    with open(os.path.join(ROOT, p), encoding="utf-8-sig", newline="") as f: return list(csv.DictReader(f))
def batch(names):
    b = {r["批次"]: r for r in rows("plan/batches.csv")}
    for n in names: pack(n, [b[n]["卷"] + "/" + i for i in b[n]["文件"].split(";")])
def index():
    done = {}
    for v in VOLS:
        d = os.path.join(ROOT, v)
        for f in sorted(os.listdir(d), key=lambda x: int(re.search(r"\d+", x)[0])) if os.path.isdir(d) else []:
            t = open(os.path.join(d, f)).read(); g = lambda k: (re.search(r"\*\*" + k + r":\*\* (.*)", t) or [0, ""])[1]
            m = re.search(r"校对状态 / Status:\*\* (.*)", t)
            done[v + "/" + f[:-3]] = ("已有译文" if not m else "AI初稿" if m[1].startswith("AI 初稿") else "已校对", g("日期 / Date"), g("主题 / Summary"), g("关键词 / Keywords"))
    o = ["<!-- 初稿开始:由 tools/frus.py index 生成,勿手改 -->", "### AI 初稿(未经人工校对)", "", "引用前务必对照英文原文。校对后把文件里的\"校对状态\"改成\"已校对\",再运行 `python3 tools/frus.py index`。", "", "| 文件 | 日期 | 内容 | 关键词 / Keywords |", "| --- | --- | --- | --- |"]
    o += [f"| [{k[4:].replace('/', ' / ')}]({k}.md) | {x[1].split(' / ')[0]} | {x[2]} | {x[3]} |" for k, x in done.items() if x[0] == "AI初稿"] + ["<!-- 初稿结束 -->"]
    p = os.path.join(ROOT, "README.md"); t = open(p).read(); blk = "\n".join(o)
    t = re.sub(r"<!-- 初稿开始.*?初稿结束 -->", lambda m: blk, t, flags=re.S) if "<!-- 初稿开始" in t else t.replace("\n## 二、八卷总目录", "\n" + blk + "\n\n## 二、八卷总目录", 1)
    open(p, "w").write(t)
    for v in VOLS:
        p = os.path.join(ROOT, "catalog", v + ".md"); L = open(p).read().split("\n")
        for n, l in enumerate(L):
            m = re.match(r"\| \[(d\w+)\]", l); x = m and done.get(f"{v}/{m[1]}")
            if x and x[0] != "已有译文":
                c = l.split(" | "); c[2] = re.sub(r" ?\[(📝AI初稿|✅本仓库译文)\]\([^)]*\)", "", c[2]) + f" [{'📝AI初稿' if x[0] == 'AI初稿' else '✅本仓库译文'}](../{v}/{m[1]}.md)"; L[n] = " | ".join(c)
        open(p, "w").write("\n".join(L))
    R = rows("plan/progress.csv")
    for r in R:
        if r["文件"] in done: r["状态"] = done[r["文件"]][0]
    with open(os.path.join(ROOT, "plan/progress.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, R[0].keys()); w.writeheader(); w.writerows(R)
    from collections import Counter; print("进度:", dict(Counter(r["状态"] for r in R)))

if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["index"]: index(); sys.exit()
    if len(a) < 2: sys.exit(__doc__)
    if a[0] == "batch": batch(a[1:]); sys.exit()
    if a[0] == "source": [print(render(k).text(), "\n") for k in a[1:]]
    elif a[0] == "pack": pack(a[1], a[2:])
    elif a[0] == "build": [build(k) for k in a[1:]]
    elif a[0] == "check": sys.exit(1 if sum(check(k) for k in a[1:]) else 0)
    else: sys.exit(__doc__)
