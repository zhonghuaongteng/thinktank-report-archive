"""把一期周报正文（Markdown）渲染成电脑版格式的自包含网页。

用法：uv run python scripts/weekly/render_issue.py <issue.md> <输出目录>

正文约定（重点解读见 briefs/weekly/样刊/样刊.md，其余见 briefs/weekly/2026/2026-12-06）：
- 首行 `# 标题`，第二段为刊期说明；随后可有 `<div class="lead">` 导语块。
- `## 本期要点`（兼容 `## 本周要点`）下的列表渲染为“值得细读的发现”；`## 重点解读` 下每个 `### 标题 {#锚点}` 为一篇，
  必须有且只有一个 `<div class="explain">` 图解块（一句白话结论、一张图解、“最重要的几句话”三至五条），
  正文可有一至四幅 `<figure class="scene">` 插画、`####` 小标题；图片路径相对正文所在目录；
  `## 简讯` 下用 `###` 分组。
本地图片以内嵌方式写入网页，附件脱离目录也能完整显示。
"""
from __future__ import annotations

import base64
import mimetypes
import re
import sys
from pathlib import Path

import markdown
from bs4 import BeautifulSoup

CSS = r"""
:root{color-scheme:light}
*{box-sizing:border-box}
body{margin:0;background:#eef1f4;color:#172026;font:16px/1.85 "Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif}
main{max-width:760px;margin:28px auto;background:#fff;box-shadow:0 18px 48px rgba(23,32,38,.14);padding:0 0 40px}
.brandbar{display:flex;height:7px}.brandbar span:nth-child(1){flex:4;background:#1f5f8b}
.brandbar span:nth-child(2){flex:2;background:#b84c3d}.brandbar span:nth-child(3){flex:3;background:#4f7d5a}
.inner{padding:0 40px}
h1,h2,h3,.lead-title,.explain-say{font-family:"Source Han Serif SC","Noto Serif CJK SC","SimSun",serif}
.kicker{letter-spacing:.32em;font-size:12px;color:#b84c3d;font-weight:700;margin:26px 0 8px}
h1{font-size:34px;line-height:1.25;color:#14456e;margin:0 0 12px}
.issue-meta{color:#5f6b75;font-size:14px;border-top:1.5px solid #172026;border-bottom:1px solid #c7d0d8;padding:9px 0;margin:0 0 18px}
.lead{border-left:3px solid #1f5f8b;padding:2px 0 2px 16px;margin:0 0 10px}
.lead-title{font-size:21px;font-weight:700;color:#14456e;line-height:1.45;margin:0 0 6px}
.lead p{margin:4px 0}
h2{font-size:20px;color:#14456e;margin:34px 0 10px}
.finds{list-style:none;padding:0;margin:0}
.finds li{border-bottom:1px solid #e1e6eb;padding:12px 0}
.finds .find-title{display:block;font-weight:700;font-size:16.5px;color:#172026;font-family:"Source Han Serif SC","Noto Serif CJK SC",serif}
.finds a{font-size:13px}
.nav{background:#f5f8fa;border:1px solid #d5dfe7;border-top:3px solid #14456e;padding:14px 18px;margin:18px 0 8px}
.nav h2{margin:0 0 10px;font-size:17px}
.nav .nav-group{font-size:13px;font-weight:700;color:#176b70;margin:10px 0 4px}
.nav ol{columns:2;column-gap:26px;list-style:none;padding:0;margin:0}
.nav li{font-size:13.5px;line-height:1.6;margin:0 0 6px;break-inside:avoid}
.nav ul.brief-toc{list-style:none;padding:0;margin:0}
.nav ul.brief-toc li{font-size:13px;line-height:1.55;margin:2px 0;color:#3d505c}
a{color:#14456e;text-decoration:none}a:hover{text-decoration:underline}
.topic{border-top:1px solid #d7dee5;margin-top:36px;padding-top:18px}
.topic-head{display:flex;justify-content:space-between;align-items:center;margin-bottom:4px}
.chip{font-size:12px;font-weight:700;padding:2px 12px;border-radius:999px;background:#f3dcd8;color:#8f3528}
.counter{font-size:12px;color:#8a96a0}
.topic h3{font-size:23px;line-height:1.4;color:#14456e;margin:6px 0 4px}
.meta{color:#5f6b75;font-size:13px;margin:0 0 14px}
.explain{background:#f8f5ee;border:1px solid #e6dfd0;border-top:5px solid #176b70;border-radius:3px;padding:16px 18px 12px;margin:14px 0}
.explain .explain-say{font-size:23px;line-height:1.4;font-weight:700;color:#173448;margin:0 0 10px}
.explain figure{margin:0;border:1px solid #ddd6c6}
.explain img{width:100%;display:block}
.explain ul{list-style:none;padding:0;margin:0;counter-reset:pt}
.explain li{position:relative;padding-left:40px;margin-top:10px;line-height:1.6;counter-increment:pt}
.explain li::before{content:counter(pt);position:absolute;left:0;top:-1px;width:28px;height:28px;border-radius:50%;background:#173448;color:#fff;font:700 16px/28px sans-serif;text-align:center}
.explain li.no::before{content:"✕";background:#b84c3d}
.explain li.yes::before{content:"✓";background:#176b70}
.explain .explain-src{font-size:12px;color:#6f7a83;margin:12px 0 0}
.topic figure.scene{margin:18px 0;border:1px solid #ddd6c6}
.topic figure.scene img{width:100%;display:block}
.topic h4{font-size:18px;color:#14456e;margin:28px 0 6px}
.topic p{margin:12px 0}
.topic strong{color:#14456e}
figure.chart{margin:16px 0;padding:12px;background:#f3f6f9;border-radius:4px}
figure.chart svg{width:100%;max-width:520px;height:auto;display:block;margin:0 auto}
figcaption{font-size:12.5px;color:#5f6b75;line-height:1.6;margin-top:6px}
.briefs h3{font-size:16px;color:#fff;background:#14456e;display:inline-block;padding:2px 12px;border-radius:2px;margin:22px 0 4px}
.briefs p{margin:10px 0;padding-left:12px;border-left:2px solid #d8e0e7}
.briefs p strong{color:#b84c3d}
span.meta{display:block;margin:2px 0}
"""

PAGE = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>{title}</title><style>{css}</style></head>
<body><main><div class="brandbar"><span></span><span></span><span></span></div><div class="inner">{body}</div></main></body></html>"""


def _slug(value: str, separator: str) -> str:
    return re.sub(r"[^\w一-鿿-]+", "-", value).strip("-")[:60] or "s"


def embed(soup: BeautifulSoup, base: Path) -> None:
    for img in soup.find_all("img"):
        src = img.get("src", "")
        if src.startswith(("http:", "https:", "data:")):
            continue
        path = (base / src).resolve()
        mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
        img["src"] = f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


SAY_MAX, POINT_MAX, SCENE_MAX = 30, 60, 4
FEATURE_MAX, INSTITUTION_FEATURE_MAX = 3, 2
SIGNPOST = re.compile(r"背景|局限|没有证明|边界|不足之处")
ACADEMIC = re.compile(r"论文|讨论文件|预印本|期刊|working paper|discussion paper|nber\.org/papers|arxiv\.org|ssrn\.com|escholarship\.org|doi\.org", re.I)
POLICY_EMPIRICAL_INST = re.compile(r"RoRI|研究之研究研究所|研究的研究研究所|Good Science Project|优良科学计划", re.I)
POLICY_EMPIRICAL_TAG = re.compile(r"科技政策实证|科研评价实证|资助机制实证")
SINGLE_COMPANY_PUBLISHER = re.compile(
    r"^(?:(?:美国|中国|英国|法国)\s*)?(?:Anthropic|OpenAI|Google(?:\s*DeepMind)?|谷歌(?:\s*DeepMind)?|DeepMind|"
    r"Meta(?:\s*AI)?|Microsoft|微软|NVIDIA|英伟达|xAI|DeepSeek|Mistral(?:\s*AI)?|"
    r"Amazon|亚马逊|Apple|苹果|ByteDance|字节跳动|Alibaba|阿里(?:巴巴)?|Tencent|腾讯|Huawei|华为)(?:\b|公司|（|\(|$)",
    re.I,
)
USAGE_SURVEY_AI = re.compile(r"AI|人工智能|生成式|大模型|聊天机器人|GenAI|ChatGPT", re.I)
USAGE_SURVEY_SIGNAL = re.compile(r"用得广|用得浅|使用率|普及率|使用习惯|公众调查|受访成年人|消费者调查|AI adoption is widespread|chatbot usage", re.I)
STRATEGIC_EXEMPT = re.compile(r"研发|科研|算力|芯片|半导体|光刻|战略|产业政策|产业竞争|资助|评审|管制|供应链|聚变|量子|生物技术|出口|预算|立法")
ACADEMIC_FEATURE_MAX, ACADEMIC_BRIEF_MAX = 1, 1


def is_academic(meta, scope) -> bool:
    """按 meta 行写的类型和原文网址判断是否学术论文（工作论文、期刊论文、预印本）。"""
    meta_text = meta.get_text(" ", strip=True) if meta else ""
    if POLICY_EMPIRICAL_INST.search(meta_text) and POLICY_EMPIRICAL_TAG.search(meta_text):
        return False
    links = " ".join(a.get("href", "") for a in scope.find_all("a"))
    return bool(ACADEMIC.search(meta_text + " " + links))


def _normalize_institution(meta) -> str:
    text = meta.get_text(" ", strip=True) if meta else ""
    raw = re.split(r"\s*[·|]\s*", text, maxsplit=1)[0].strip()
    paren = re.search(r"[（(]\s*([A-Za-z][A-Za-z0-9.\-]{1,15})\b", raw)
    if paren:
        return paren.group(1).upper()
    cleaned = re.sub(r"[（(][^）)]*[）)]", "", raw).strip()
    return cleaned.upper() if re.fullmatch(r"[A-Za-z0-9.\-\s]+", cleaned) else cleaned


def check_feature_selection(title: str, features: list[tuple[str, object]]) -> None:
    """守卫主刊重点选材红线：篇数上限、单机构上限、单企动态与大众AI使用率调查排除。"""
    if title.startswith("企业基础研究专报"):
        return
    if len(features) > FEATURE_MAX:
        raise SystemExit(
            f"重点解读篇数过多：本期 {len(features)} 篇（一周两报每期最多 {FEATURE_MAX} 篇，一般 2 篇、宁缺毋滥）。"
            "请精简为最具战略深度的 2 至 3 篇，其余改为简讯（见 docs/weekly_sop.md“选材”）。"
        )
    inst_counts: dict[str, int] = {}
    for feat_title, wrap in features:
        meta = wrap.select_one("p.meta")
        meta_text = meta.get_text(" ", strip=True) if meta else ""
        raw_inst = re.split(r"\s*[·|]\s*", meta_text, maxsplit=1)[0].strip()
        inst = _normalize_institution(meta)
        if inst:
            inst_counts[inst] = inst_counts.get(inst, 0) + 1
            if SINGLE_COMPANY_PUBLISHER.search(raw_inst) or SINGLE_COMPANY_PUBLISHER.search(inst):
                raise SystemExit(
                    f"重点《{feat_title}》发布方为单一商业企业（{raw_inst or inst}）：单一企业研发动态或内部自评不进重点解读；"
                    "确属行业影响可改写为简讯，重点请换成智库、政府或国际组织的深度研究（见 docs/weekly_sop.md“选材”）。"
                )
        head_text = f"{feat_title} {meta_text}"
        if USAGE_SURVEY_AI.search(head_text) and USAGE_SURVEY_SIGNAL.search(head_text) and not STRATEGIC_EXEMPT.search(feat_title):
            raise SystemExit(
                f"重点《{feat_title}》属于一般性公众/职场 AI 使用率或普及率调查，与科技战略和科技政策关联弱："
                "请移入简讯或删除，换入技术深度测算、科技战略竞争或科研资助改革报告（见 docs/weekly_sop.md“选材”）。"
            )
    over = [(k, v) for k, v in inst_counts.items() if v > INSTITUTION_FEATURE_MAX]
    if over:
        detail = "、".join(f"{k}（{v}篇）" for k, v in over)
        raise SystemExit(
            f"同一机构重点解读超过上限：{detail}（单期同一机构最多 {INSTITUTION_FEATURE_MAX} 篇，且须分属不同领域）。"
            "请保留最有分量的至多 2 篇，其余移入简讯（见 docs/weekly_sop.md“选材”）。"
        )


def check_academic(title: str, features: list, briefs) -> None:
    """周报少收学术论文：重点最多一篇，简讯最多一则；企业基础研究专报不受此限。"""
    if title.startswith("企业基础研究专报"):
        return
    n_feat = sum(is_academic(w.select_one("p.meta"), w) for w in features)
    n_brief = sum(is_academic(p.select_one("span.meta"), p) for p in (briefs.find_all("p") if briefs else [])
                  if p.select_one("span.meta"))
    if n_feat > ACADEMIC_FEATURE_MAX or n_brief > ACADEMIC_BRIEF_MAX:
        raise SystemExit(f"学术论文收得太多：重点 {n_feat} 篇（最多 {ACADEMIC_FEATURE_MAX}）、简讯 {n_brief} 则（最多 {ACADEMIC_BRIEF_MAX}）。"
                         "换成智库报告、政府和国际组织文件或官方评估；只留结论对政策或产业有直接重大影响的论文"
                         "（见 docs/weekly_sop.md“选材”）。涉及企业基础研究的论文写进专报。")


def check_explainer(title: str, wrap) -> None:
    """每篇重点的图解要让人一眼看懂：一句白话结论、一张图、两三条短要点。不合格就停下并说明怎么改。"""
    def fail(why: str):
        raise SystemExit(f"重点《{title}》的图解不合格：{why}\n"
                         '写法：<div class="explain"><p class="explain-say">一句白话结论</p>'
                         '<figure><img src="explain/<锚点>.jpg" alt="画面说明"></figure>'
                         '<ul><li><strong>要点。</strong>一句话。</li><li>……</li></ul>'
                         '<p class="explain-src">机构 · 日期</p></div>；正文插画写成 '
                         '<figure class="scene"><img src="explain/<锚点>-1.jpg" alt="画面说明"></figure>'
                         '（见 docs/weekly_sop.md“插画”和 briefs/weekly/样刊/样刊.md）')
    for head in wrap.find_all(["h4", "strong"]):
        is_lead = head.name == "h4" or (head.parent.name == "p" and head.parent.contents[0] is head)
        if is_lead and SIGNPOST.search(head.get_text()):
            raise SystemExit(f"重点《{title}》有提示性或边界性的小标题“{head.get_text(strip=True)}”：背景在第一次用到的地方顺着讲清，"
                             "不单列“背景”段；不写“局限”“没有证明什么”一类段落（见 docs/weekly_sop.md“成品结构”“写法”）。")
    if wrap.select("div.abstract"):
        fail('“摘要导读”已并入图解块的“最重要的几句话”，删去 <div class="abstract">。')
    scenes = wrap.select("figure.scene")
    if len(scenes) > SCENE_MAX:
        fail(f"正文插画有 {len(scenes)} 幅，最多 {SCENE_MAX} 幅；只配在读者容易卡住的地方。")
    for fig in scenes:
        img = fig.find("img")
        if img is None or not (img.get("alt") or "").strip():
            fail("正文插画缺少图片或画面说明（img 的 alt）。")
    if wrap.select("div.comic"):
        fail('还在用已取消的四格插画 <div class="comic">，改成一个 <div class="explain">。')
    blocks = wrap.select("div.explain")
    if len(blocks) != 1:
        fail(f'应有且只有一个 <div class="explain">，现在有 {len(blocks)} 个。')
    box = blocks[0]
    say = box.select_one("p.explain-say")
    say_text = say.get_text(strip=True) if say else ""
    if not say_text:
        fail('缺少白话结论 <p class="explain-say">。')
    if len(say_text) > SAY_MAX:
        fail(f"白话结论有 {len(say_text)} 字，超过 {SAY_MAX} 字；只说一个结论，去掉术语和限定语。")
    if len(box.find_all("img")) != 1:
        fail(f"应只配一张图解，现在有 {len(box.find_all('img'))} 张。")
    points = box.select("ul > li")
    if not 3 <= len(points) <= 5:
        fail(f"“最重要的几句话”应为三至五条，现在有 {len(points)} 条。")
    for li in points:
        text = li.get_text(strip=True)
        if len(text) > POINT_MAX:
            fail(f"要点“{text[:12]}…”有 {len(text)} 字，超过 {POINT_MAX} 字；一条只说一件事。")


def section_after(h2) -> list:
    nodes, node = [], h2.next_sibling
    while node is not None and getattr(node, "name", None) != "h2":
        nodes.append(node)
        node = node.next_sibling
    return nodes


def new(soup, tag, cls=None, text=None, **attrs):
    el = soup.new_tag(tag, attrs={**({"class": cls} if cls else {}), **attrs})
    if text is not None:
        el.string = text
    return el


def build(md_text: str, base: Path) -> tuple[str, str]:
    html = markdown.markdown(md_text, extensions=["extra", "toc"], extension_configs={"toc": {"slugify": _slug}})
    soup = BeautifulSoup(html, "html.parser")
    h1 = soup.find("h1")
    title = h1.get_text(strip=True)
    h1.insert_before(new(soup, "p", "kicker", "GLOBAL TECH THINK TANK WATCH · 周三 / 周日"))
    h1.find_next_sibling("p")["class"] = ["issue-meta"]

    features, groups, feature_wraps, briefs_box = [], [], [], None
    for h2 in soup.find_all("h2"):
        name = h2.get_text(strip=True)
        nodes = section_after(h2)
        if name.startswith(("本期要点", "本周要点")):
            h2.string = "值得细读的发现"
            ul = next((n for n in nodes if getattr(n, "name", None) == "ul"), None)
            if ul:
                ul["class"] = ["finds"]
                for li in ul.find_all("li", recursive=False):
                    strong = li.find("strong")
                    if strong:
                        strong.name = "span"
                        strong["class"] = ["find-title"]
                        nxt = strong.next_sibling
                        if isinstance(nxt, str):
                            nxt.replace_with(nxt.lstrip("：: "))
                    for a in li.find_all("a"):
                        a.string = "阅读全文"
        elif name.startswith("重点解读"):
            h3s = [n for n in nodes if getattr(n, "name", None) == "h3"]
            for i, h3 in enumerate(h3s, 1):
                body, node = [], h3.next_sibling
                while node is not None and getattr(node, "name", None) not in ("h3", "h2"):
                    body.append(node)
                    node = node.next_sibling
                wrap = new(soup, "section", "topic", id=h3.get("id", f"t{i}"))
                h3.attrs.pop("id", None)
                h3.insert_before(wrap)
                head = new(soup, "div", "topic-head")
                head.extend([new(soup, "span", "chip", "重点"),
                             new(soup, "span", "counter", f"重点 {i:02d} / {len(h3s):02d}")])
                wrap.append(head)
                wrap.append(h3.extract())
                for n in body:
                    wrap.append(n.extract())
                for fig in wrap.find_all("figure"):
                    if fig.find("svg"):
                        fig["class"] = ["chart"]
                check_explainer(h3.get_text(strip=True), wrap)
                feature_wraps.append(wrap)
                features.append((wrap["id"], h3.get_text(strip=True)))
        elif name.startswith("简讯"):
            box = new(soup, "section", "briefs", id=h2.get("id", "briefs"))
            h2.attrs.pop("id", None)
            h2.insert_after(box)
            for n in nodes:
                box.append(n.extract())
            groups = []
            b_idx = 0
            for g in box.find_all("h3"):
                gid = g.get("id", "")
                gname = g.get_text(strip=True)
                g_briefs = []
                sib = g.next_sibling
                while sib is not None and getattr(sib, "name", None) != "h3":
                    if getattr(sib, "name", None) == "p":
                        st = sib.find("strong")
                        if st and sib.find("span", class_="meta"):
                            b_idx += 1
                            bid = f"b{b_idx:02d}"
                            sib["id"] = bid
                            g_briefs.append((bid, st.get_text(strip=True)))
                    sib = sib.next_sibling
                groups.append((gid, gname, g_briefs))
            briefs_box = box

    check_feature_selection(title, [(t, w) for (_, t), w in zip(features, feature_wraps)])
    check_academic(title, feature_wraps, briefs_box)
    nav = new(soup, "div", "nav")
    nav.append(new(soup, "h2", None, "本期目录"))
    if features:
        nav.append(new(soup, "div", "nav-group", f"重点解读（{len(features)}篇）"))
        ol = soup.new_tag("ol")
        for i, (anchor, text) in enumerate(features, 1):
            li = soup.new_tag("li")
            li.append(new(soup, "a", None, f"{i:02d} | {text}", href=f"#{anchor}"))
            ol.append(li)
        nav.append(ol)
    brief_groups = [(gid, gname, items) for gid, gname, items in groups if items]
    if brief_groups:
        total_b = sum(len(items) for _, _, items in brief_groups)
        nav.append(new(soup, "div", "nav-group", f"本期简讯（{total_b}则）"))
        ul = new(soup, "ul", "brief-toc")
        for gid, gname, items in brief_groups:
            li_g = soup.new_tag("li")
            li_g.append(new(soup, "a", None, f"▸ {gname}（{len(items)}则）", href=f"#{gid}"))
            ul.append(li_g)
            for bid, btitle in items:
                li_b = soup.new_tag("li")
                li_b["style"] = "padding-left:14px"
                li_b.append(new(soup, "a", None, f"· {btitle}", href=f"#{bid}"))
                ul.append(li_b)
        nav.append(ul)
    # 若同目录存在企业基础研究专报，也在目录末尾直观列出
    special_files = sorted(base.glob("*_企业基础研究专报.md")) if not title.startswith("企业基础研究专报") else []
    if special_files:
        sp_md = special_files[0].read_text(encoding="utf-8")
        sp_titles = [re.sub(r"\s*\{#[^}]+\}\s*$", "", m.group(1)).strip()
                     for m in re.finditer(r"^### (.+)$", sp_md, flags=re.M)]
        if sp_titles:
            nav.append(new(soup, "div", "nav-group", f"企业基础研究专报（{len(sp_titles)}篇，整合置于末篇）"))
            ul_sp = new(soup, "ul", "brief-toc")
            sp_href = f"{special_files[0].stem}.html"
            for k, stitle in enumerate(sp_titles, 1):
                li_s = soup.new_tag("li")
                li_s.append(new(soup, "a", None, f"· {k}. {stitle}", href=sp_href))
                ul_sp.append(li_s)
            nav.append(ul_sp)
    insert_target = (soup.find("div", class_="lead") or h1.find_next_sibling("p"))
    if insert_target:
        insert_target.insert_after(nav)
    else:
        topics_h2 = next((h for h in soup.find_all("h2") if h.get_text(strip=True).startswith("重点解读")), None)
        if topics_h2:
            topics_h2.insert_before(nav)
    embed(soup, base)
    return title, PAGE.format(title=title, css=CSS, body=str(soup))


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    src, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    _, html = build(src.read_text(encoding="utf-8"), src.parent)
    html_path = out_dir / f"{src.stem}.html"
    html_path.write_text(html, encoding="utf-8")
    print(f"html={html_path} size={len(html.encode()) // 1024}KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
