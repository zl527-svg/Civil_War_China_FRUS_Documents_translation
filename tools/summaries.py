#!/usr/bin/env python3
"""导读文件夹 summaries/ 的脚本。
  summaries.py check 代号…   检查章节总结草稿(drafts/summaries/代号.md)
  summaries.py build         由草稿生成 summaries/ 下各章页面、titles.csv 和目录
"""
import csv, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(ROOT, "drafts", "summaries"); O = os.path.join(ROOT, "summaries")
SEC = ["这一章在干啥", "时间线", "最值得先看的文件", "容易看错的地方"]
def rows(p):
    with open(os.path.join(ROOT, p), encoding="utf-8-sig", newline="") as f: return list(csv.DictReader(f))
CH = {r["代号"]: r for r in rows("plan/chapters.csv")}
def read(p):
    with open(p, encoding="utf-8") as f: return f.read()
def parse(code):
    return read(os.path.join(D, code + ".md")).strip(), {d: x for d in CH[code]["文件"].split(";") if (x := title(CH[code]["卷"], d))}
OT = {r["文件"]: r["标题"] for r in rows("plan/old_titles.csv")}
def title(v, d):
    p = os.path.join(ROOT, "drafts", v, d + ".md")
    if not os.path.exists(p): return OT.get(f"{v}/{d}", "")
    m = re.search(r"^- 标题:\s*(.+)$", read(p).split("\n## 译文")[0], re.M); return m[1].strip() if m else ""
def refs(t, vol):  # 文中提到的文件编号,不带卷号的算本卷
    return [("frus" + m[1] if m[1] else vol, m[2]) for m in re.finditer(r"(?:(?<![\w/])(\d{4}v\d\d)[ /]*)?(?<![\w/])(d\d+)\b", t)]
def exists(v, d): return os.path.exists(os.path.join(ROOT, v, d + ".md")) or os.path.exists(os.path.join(ROOT, "drafts", v, d + ".md"))
def check(code):
    e = []; c = CH[code]; t = read(os.path.join(D, code + ".md")); body, tt = parse(code); ds = c["文件"].split(";")
    e += [f"缺小节:{s}" for s in SEC if f"\n## {s}" not in t]
    if not re.search(r"^\*\*一句话:\*\* ?\S", body, re.M): e.append("缺“**一句话:**”")
    if miss := [d for d in ds if d not in tt]: e.append("缺标题:" + " ".join(miss))
    for d, x in tt.items():
        n = len(re.findall(r"[\u4e00-\u9fff]", x)) + len(re.findall(r"[A-Za-z]+|[\d,.]+", x))
        if n < 6 or n > 30: e.append(f"标题长度 {n}:{d} {x}")
        if re.search(r"致.{0,12}(电|函|备忘录)$|^关于", x): e.append(f"标题太空:{d} {x}")
    if bad := sorted({f"{v[4:]} {d}" for v, d in refs(body, c["卷"]) if not exists(v, d)}): e.append("提到但没有译稿的编号:" + " ".join(bad))
    sec = body.split("\n## 时间线")[-1].split("\n## ")[0]
    for l in sec.split("\n"):
        if l.startswith("| 1") and not re.search(r"d\d+", l): e.append("时间线缺编号:" + l[:40])
    print(("! " if e else "✓ ") + code); [print("    - " + x) for x in e]; return bool(e)
def link(t, vol, up="../../"):
    f = lambda m: f"[{m[0]}]({up}{'frus' + m[1] if m[1] else vol}/{m[2]}.md)" if os.path.exists(os.path.join(ROOT, "frus" + m[1] if m[1] else vol, m[2] + ".md")) else m[0]
    return re.sub(r"(?:(?<![\w/\[])(\d{4}v\d\d)[ /]*)?(?<![\w/\[])(d\d+)\b", f, t)
def meta(v, d):
    t = read(os.path.join(ROOT, v, d + ".md")); g = lambda k: (re.search(r"\*\*" + k + r":\*\* (.*)", t) or [0, ""])[1]
    return g("日期 / Date").split(" / ")[0], g("主题 / Summary")
NOTE = "> AI 依据本仓库译稿整理,未经人工校对。引用请回到所列文件,对照英文原文。"
def titles(): return {(c["卷"], d): x for c in CH.values() for d in c["文件"].split(";") if (x := title(c["卷"], d))}
def build():
    for s in ("chapters", "topics"): os.makedirs(os.path.join(O, s), exist_ok=True)
    T = titles(); idx = []
    with open(os.path.join(O, "titles.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(["文件", "日期", "标题"])
        for c in CH.values():
            for d in c["文件"].split(";"):
                if (c["卷"], d) in T and exists(c["卷"], d) and os.path.exists(os.path.join(ROOT, c["卷"], d + ".md")): w.writerow([f"{c['卷'][4:]} {d}", meta(c["卷"], d)[0], T[(c["卷"], d)]])
    for code, c in CH.items():
        v = c["卷"]; ds = [d for d in c["文件"].split(";") if os.path.exists(os.path.join(ROOT, v, d + ".md"))]
        if not ds: continue
        has = os.path.exists(os.path.join(D, code + ".md")); body = parse(code)[0] if has else f"# {c['章节']}\n\n本章总结待写。"
        name = re.match(r"# (.+)", body)[1]; one = (re.search(r"^\*\*一句话:\*\* ?(.+)$", body, re.M) or [0, "(总结待写)"])[1]
        head, rest = body.split("\n", 1); o = [head, "", f"- **卷章:** {v[4:]} {c['章节']}", f"- **篇数:** 已译 {len(ds)} / {c['篇数']}", "", NOTE, link(rest, v).rstrip(), "", "## 本章全部文件", "", "| 文件 | 日期 | 标题 | 内容 |", "| --- | --- | --- | --- |"]
        for d in ds: a, b = meta(v, d); o.append(f"| [{d}](../../{v}/{d}.md) | {a} | {T.get((v, d), '')} | {b} |")
        open(os.path.join(O, "chapters", code + ".md"), "w", encoding="utf-8").write("\n".join(o) + "\n"); idx.append((c["阶段"], code, name, one, len(ds), c["篇数"]))
    tp = []
    for f in sorted(os.listdir(os.path.join(D, "topics"))) if os.path.isdir(os.path.join(D, "topics")) else []:
        t = read(os.path.join(D, "topics", f)); head, rest = t.strip().split("\n", 1)
        open(os.path.join(O, "topics", f), "w", encoding="utf-8").write(head + "\n\n" + NOTE + "\n" + link(rest, "") + "\n"); tp.append((f, head[2:], (re.search(r"^\*\*一句话:\*\* ?(.+)$", t, re.M) or [0, ""])[1]))
    st = {"1": "军援", "2": "政治军事", "3": "财经贸易", "4": "台湾、承认、中苏"}
    def table(up): return ["| 专题 | 一句话 |", "| --- | --- |"] + [f"| [{n}]({up}topics/{f}) | {re.sub(chr(10), ' ', x)} |" for f, n, x in tp]
    def chap(up):
        r = []
        for k, n in st.items():
            L = sorted((x for x in idx if x[0] == k), key=lambda x: (x[1][:4], {"1946v09": 0}.get(x[1][:7], 1), x[1]))
            if L: r += ["", f"**{n}**", "", "| 章 | 一句话 | 篇数 |", "| --- | --- | --- |"] + [f"| [{x[2]}]({up}chapters/{x[1]}.md)<br>{x[1]} | {x[3]} | {x[4]} |" for x in L]
        return r
    open(os.path.join(O, "README.md"), "w", encoding="utf-8").write("\n".join(["# 导读:这些文件大概在干啥", "", NOTE, "", "- **专题小结:** 把散在各卷、讲同一件事的文件串起来。", "- **章节总结:** 每章先说清来龙去脉,再列时间线、最值得先看的文件、容易看错的地方和全章目录。", "- **每篇标题:** 见 [titles.csv](titles.csv),可按编号或日期查。", "", "## 专题小结", ""] + table("") + ["", "## 章节总结"] + chap("")) + "\n")
    blk = "\n".join(["<!-- 初稿开始:由 tools/summaries.py build 生成,勿手改 -->", "### AI 初稿(未经人工校对)", "", f"已有 {sum(x[4] for x in idx) - 17} 篇初稿,按章列出;点进去是这一章的总结和全部文件,每篇都有一句标题。总入口见 [summaries/](summaries/README.md)。引用前务必对照英文原文。", "", "**专题小结**", ""] + table("summaries/") + chap("summaries/") + ["<!-- 初稿结束 -->"])
    p = os.path.join(ROOT, "README.md"); t = read(p); t = re.sub(r"<!-- 初稿开始.*?初稿结束 -->", lambda m: blk, t, flags=re.S); open(p, "w", encoding="utf-8").write(t)
    print("标题", len(T), "章", len(idx), "专题", len(tp))
if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["check"]: sys.exit(1 if sum(check(c) for c in a[1:]) else 0)
    if a == ["build"]: build()
    else: sys.exit(__doc__)
