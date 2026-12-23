"""把一期周报正文（Markdown）渲染成电脑版格式的自包含网页。

用法：uv run python scripts/weekly/render_issue.py <issue.md> <输出目录>

正文约定（重点解读见 briefs/weekly/样刊/样刊.md，其余见 briefs/weekly/2026/2026-12-06）：
- 首行 `# 标题`，第二段为刊期说明；随后可有 `<div class="lead">` 导语块。
- `## 本期要点`（兼容 `## 本周要点`）下的列表渲染为“值得细读的发现”；`## 重点解读`（《视野之外》用 `## 认知拓展`）
  下每个 `### 标题 {#锚点}` 为一篇，必须有且只有一个 `<div class="explain">` 图解块（一句白话结论、一张图解、
  “最重要的几句话”三至五条），正文可配 `<figure class="scene">` 插画、`####` 小标题；图片路径须在当期目录内；
  `## 简讯` 下用 `###` 分组。
本地图片以内嵌方式写入网页，附件脱离目录也能完整显示。
"""
from __future__ import annotations

import base64
import mimetypes
import re
import sqlite3
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import markdown
import yaml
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
.chip.horizon{background:#dceef0;color:#14585c}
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
.quiz{background:#f4f8f9;border:1px solid #cddce2;border-top:4px solid #176b70;border-radius:3px;padding:16px 20px;margin:26px 0 12px}
.quiz h4{margin:0 0 10px;color:#14456e;font-size:18px}
.quiz > ol{margin:0 0 12px;padding-left:22px}
.quiz > ol li{margin:8px 0;line-height:1.7}
.quiz-answers{margin-top:12px;border-top:1px dashed #b9cdd4;padding-top:10px}
.quiz-answers summary{cursor:pointer;font-size:14px;font-weight:700;color:#176b70;user-select:none}
.quiz-answers ol{margin:10px 0 0;padding-left:22px;font-size:14.5px;color:#354a54}
.quiz-answers li{margin:6px 0;line-height:1.65}
"""

PAGE = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>{title}</title><style>{css}</style></head>
<body><main><div class="brandbar"><span></span><span></span><span></span></div><div class="inner">{body}</div></main></body></html>"""

REPO_ROOT = Path(__file__).resolve().parents[2]
ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
TRACKING_PARAMS = {"fbclid", "gclid", "mc_cid", "mc_eid"}
RISKY_HOSTS = (
    "amazonaws.com",
    "cloudfront.net",
    "assets.claude.com",
    "blob.core.windows.net",
    "storage.googleapis.com",
    "aliyuncs.com",
    "myqcloud.com",
    "r2.dev",
    "supabase.co",
    "filesusr.com",
)


def _slug(value: str, separator: str) -> str:
    return re.sub(r"[^\w一-鿿-]+", "-", value).strip("-")[:60] or "s"


def _resolve_local_image(base: Path, src: str) -> Path:
    base_resolved = base.resolve()
    try:
        path = (base_resolved / src).resolve(strict=True)
    except OSError as exc:
        raise SystemExit(f"图片文件不存在或不可读：{src}") from exc
    if not path.is_relative_to(base_resolved):
        raise SystemExit(f"禁止引用当期目录之外的本地图片：{src}")
    if path.suffix.lower() not in ALLOWED_IMAGE_EXTS:
        raise SystemExit(f"不支持的图片格式（{path.suffix}）：{src}")
    return path


def embed(soup: BeautifulSoup, base: Path) -> None:
    for img in soup.find_all("img"):
        src = img.get("src", "")
        if src.startswith(("http:", "https:", "data:")):
            continue
        path = _resolve_local_image(base, src)
        mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
        img["src"] = f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


SAY_MAX, POINT_MAX, SCENE_MAX = 30, 60, 4
HORIZON_SCENE_MAX = 2
FEATURE_MAX, INSTITUTION_FEATURE_MAX = 3, 2
SIGNPOST = re.compile(r"背景|局限|没有证明|边界|不足之处")
HORIZON_SIGNPOST = re.compile(r"背景|局限|没有证明|不足之处")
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
USAGE_SURVEY_SIGNAL = re.compile(r"用得广|用得浅|使用率|普及率|使用习惯|公众调查|受访成年人|消费者调查|AI adoption|chatbot usage", re.I)
STRATEGIC_EXEMPT = re.compile(r"研发|科研|算力|芯片|半导体|光刻|战略|产业政策|产业竞争|资助|评审|管制|供应链|聚变|量子|生物技术|出口|预算|立法")
ACADEMIC_FEATURE_MAX, ACADEMIC_BRIEF_MAX = 1, 1
HORIZON_MIN_LINKS, HORIZON_QUIZ_COUNT = 2, 3
OPEN_ENDED_QUIZ = re.compile(
    r"你怎么看|有何启示|有什么启示|谈谈.{0,12}(?:看法|理解|体会|想法|感受)|"
    r"试谈.{0,16}(?:看法|前景|影响)|请你展望|展望.{0,10}未来|你如何评价|"
    r"(?:应该|应当|应)如何(?:发展|应对|推进|布局)|提出.{0,6}(?:政策)?建议|对你(?:的工作|们)有什么"
)
BOUNDED_CHOICE_RE = re.compile(r"还是|二选一|哪一项|哪一种|哪类|哪个|为什么|为何|如何区别|本质区别|什么条件|哪种机制")
QUESTION_FORM_RE = re.compile(r"[？?]|判断|推导|辨析|区分|解释为何|解释为什么|指出.{0,12}原因|计算|选择|比较.{0,12}差异|哪(?:个|类|一项|一种)")
ZPD_LEVEL_RE = re.compile(r"\bL[123]\b")


def _clean_doc_title(title: str) -> str:
    return re.sub(r"[《》\s]+", "", title or "")


def _is_horizon_doc(title: str, src_name: str = "") -> bool:
    return _clean_doc_title(title).startswith("视野之外") or src_name.endswith("_视野之外.md")


def _is_special_doc(title: str, src_name: str = "") -> bool:
    return _clean_doc_title(title).startswith("企业基础研究专报") or src_name.endswith("_企业基础研究专报.md")


def _valid_http_url(url: str, article_url: bool = False) -> bool:
    if not isinstance(url, str) or not url.strip() or re.search(r"[\s\x00-\x1f\x7f]", url.strip()):
        return False
    try:
        parsed = urlsplit(url.strip())
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            return False
        if parsed.username is not None or parsed.password is not None:
            return False
        _ = parsed.port
        if article_url and (parsed.fragment or (parsed.path in {"", "/"} and not parsed.query)):
            return False
        return True
    except ValueError:
        return False


def _is_risky_host(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in RISKY_HOSTS)


def _canonical_url(url: str) -> str:
    if not _valid_http_url(url):
        return ""
    parsed = urlsplit(url.strip())
    path = re.sub(r"(?i)^/index%2ephp(?=/)", "", parsed.path)
    while "//" in path:
        path = path.replace("//", "/")
    path = path.rstrip("/") or "/"
    query_pairs = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if not k.lower().startswith("utm_") and k.lower() not in TRACKING_PARAMS
    ]
    query = urlencode(query_pairs, doseq=True)
    return urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), path, query, ""))


def _extract_sibling_urls(base: Path, issue_date: str) -> set[str]:
    urls: set[str] = set()
    if not issue_date:
        return urls
    for name in (f"{issue_date}_国际科技智库周报.md", f"{issue_date}_企业基础研究专报.md"):
        p = base / name
        if not p.exists():
            continue
        sib_html = markdown.markdown(p.read_text(encoding="utf-8"), extensions=["extra"])
        sib_soup = BeautifulSoup(sib_html, "html.parser")
        for a in sib_soup.find_all("a"):
            href = (a.get("href") or "").strip()
            if _valid_http_url(href):
                urls.add(_canonical_url(href))
    return urls


def check_beyond_horizon(
    title: str,
    features: list[tuple[str, object]],
    base: Path,
    *,
    issue_date: str = "",
    src_name: str = "",
    log_path: Path | None = None,
    sqlite_path: Path | None = None,
) -> None:
    """守卫《视野之外》专属规范：1篇拓展、元信息含ZPD难度、非单企/使用率水文、标准参考来源≥2条独立URL、
    严格3道非开放检验题+非默认展开折叠答案、以及台账/SQLite/同刊防重。"""
    if not _is_horizon_doc(title, src_name):
        return
    if len(features) != 1:
        raise SystemExit(f"《视野之外》每期应有且仅有 1 篇认知拓展报告，当前有 {len(features)} 篇。")
    feat_title, wrap = features[0]
    meta = wrap.select_one("p.meta")
    meta_text = meta.get_text(" ", strip=True) if meta else ""
    if not meta_text:
        raise SystemExit(f"《视野之外》缺少元信息段落 <p class=\"meta\">（须写明机构、原发布日期、报告类型及 ZPD 难度 L1/L2/L3）。")
    if not ZPD_LEVEL_RE.search(meta_text):
        raise SystemExit(f"《视野之外》元信息缺少 ZPD 难度标识（须注明 L1、L2 或 L3）：{meta_text}")
    scenes = wrap.select("figure.scene")
    if len(scenes) > HORIZON_SCENE_MAX:
        raise SystemExit(f"《视野之外》正文插画最多 {HORIZON_SCENE_MAX} 幅，当前有 {len(scenes)} 幅。")

    raw_inst = re.split(r"\s*[·|]\s*", meta_text, maxsplit=1)[0].strip()
    inst = _normalize_institution(meta)
    if inst and (SINGLE_COMPANY_PUBLISHER.search(raw_inst) or SINGLE_COMPANY_PUBLISHER.search(inst)):
        raise SystemExit(f"《视野之外》禁止选用单一商业企业常规/公关发布（{raw_inst or inst}）：请更换为权威工程院、科学院、国家实验室或独立研究机构报告。")
    head_text = f"{feat_title} {meta_text}"
    if USAGE_SURVEY_AI.search(head_text) and USAGE_SURVEY_SIGNAL.search(head_text) and not STRATEGIC_EXEMPT.search(feat_title):
        raise SystemExit(f"《视野之外》禁止选用公众/职场一般性 AI 使用率调查《{feat_title}》。")

    # 强制存在标准“原文：”段落与“参考来源”小节，校验 URL 合法性与去重后独立来源数 >= 2
    origin_p = next((p for p in wrap.find_all("p") if p.get_text(" ", strip=True).startswith("原文：")), None)
    if origin_p is None:
        raise SystemExit("《视野之外》文末缺少标准“原文：”段落（须附主报告官方网页链接）。")
    origin_links = [a.get("href", "").strip() for a in origin_p.find_all("a")]
    if not origin_links or not all(_valid_http_url(u, article_url=True) for u in origin_links):
        raise SystemExit("《视野之外》“原文：”段落须包含有效且具体的官方文章/报告 URL（禁止裸域名首页、片段 # 或无效地址）。")
    if _is_risky_host(origin_links[0]):
        raise SystemExit(f"《视野之外》主报告原文链接禁止使用公共云存储直链：{origin_links[0]}")

    ref_h4 = next((h for h in wrap.find_all("h4") if "参考来源" in h.get_text(strip=True)), None)
    if ref_h4 is None:
        raise SystemExit("《视野之外》缺少 `#### 参考来源` 小节。")
    ref_list = ref_h4.find_next_sibling(["ul", "ol"])
    if ref_list is None:
        raise SystemExit("《视野之外》`#### 参考来源` 下须使用无序或有序列表列出参考来源及链接。")
    ref_anchors = ref_list.find_all("a")
    ref_links: list[str] = []
    for a in ref_anchors:
        href = (a.get("href") or "").strip()
        if not _valid_http_url(href):
            raise SystemExit(f"《视野之外》参考来源包含无效 URL：{href!r}")
        if _valid_http_url(a.get_text(strip=True)):
            raise SystemExit(f"《视野之外》参考来源锚文本禁止直接写裸链接（微信会替换成无意义文字），请写明机构、题名与日期：{href}")
        ref_links.append(href)

    distinct_sources = {_canonical_url(u) for u in (*origin_links, *ref_links) if _canonical_url(u)}
    if len(distinct_sources) < HORIZON_MIN_LINKS:
        raise SystemExit(
            f"《视野之外》独立可核实参考来源链接不足：归一化去重后仅 {len(distinct_sources)} 条"
            f"（要求至少 {HORIZON_MIN_LINKS} 条不同来源，含主报告与至少 1 条独立支撑/跨学科来源）。"
        )

    # 校验 <div class="quiz"> 结构、位置、3题非开放性及非展开折叠答案
    quizzes = wrap.select("div.quiz")
    if len(quizzes) != 1:
        raise SystemExit(
            f"《视野之外》缺少或重复包含原理检验区块 <div class=\"quiz\">（当前 {len(quizzes)} 个，要求恰好 1 个）。"
        )
    quiz_box = quizzes[0]
    trailing = [
        sib for sib in quiz_box.next_siblings
        if getattr(sib, "name", None) is not None and sib is not origin_p
    ]
    if trailing:
        raise SystemExit("《视野之外》`<div class=\"quiz\">` 必须置于正文末尾（其后仅允许放最终的“原文：”段落）。")

    direct_ols = [child for child in quiz_box.children if getattr(child, "name", None) == "ol"]
    if len(direct_ols) != 1:
        raise SystemExit(f"《视野之外》`<div class=\"quiz\">` 须有且仅有 1 个直属题目 `<ol>`，当前有 {len(direct_ols)} 个。")
    questions = direct_ols[0].find_all("li", recursive=False)
    if len(questions) != HORIZON_QUIZ_COUNT:
        raise SystemExit(
            f"《视野之外》核心原理检验题数量不符：当前 {len(questions)} 题（要求恰好 {HORIZON_QUIZ_COUNT} 道具体、可回答且非开放性的问题）。"
        )
    for idx, q_li in enumerate(questions, 1):
        q_text = q_li.get_text(" ", strip=True)
        if len(q_text) < 12:
            raise SystemExit(f"《视野之外》第 {idx} 道检验题过于简略，请写明具体条件与原理考点。")
        if not QUESTION_FORM_RE.search(q_text):
            raise SystemExit(f"《视野之外》第 {idx} 道检验题缺少明确设问或限定作答指令（不能只是陈述句）：{q_text[:30]}")
        hit = OPEN_ENDED_QUIZ.search(q_text)
        if hit and not BOUNDED_CHOICE_RE.search(q_text):
            raise SystemExit(
                f"《视野之外》第 {idx} 道检验题包含开放式空泛提问（“{hit.group(0)}”）："
                "必须改为具体、可回答、有明确判定标准的非开放性原理检验题。"
            )

    all_details = quiz_box.select("details.quiz-answers")
    if len(all_details) != 1:
        raise SystemExit(
            f"《视野之外》原理检验区块须有且仅有 1 个折叠答案 `<details class=\"quiz-answers\">`，当前有 {len(all_details)} 个。"
        )
    ans_details = all_details[0]
    if ans_details.has_attr("open"):
        raise SystemExit("《视野之外》折叠答案 `<details class=\"quiz-answers\">` 禁止设置 `open` 默认展开属性。")
    summary_el = ans_details.find("summary")
    if summary_el is None or len(summary_el.get_text(" ", strip=True)) < 4:
        raise SystemExit("《视野之外》折叠答案缺少有效的 `<summary>` 提示文字。")
    ans_ols = ans_details.find_all("ol", recursive=False)
    if len(ans_ols) != 1:
        raise SystemExit(f"《视野之外》折叠答案内须有且仅有 1 个 `<ol>`，当前有 {len(ans_ols)} 个。")
    answers = ans_ols[0].find_all("li", recursive=False)
    if len(answers) != HORIZON_QUIZ_COUNT:
        raise SystemExit(
            f"《视野之外》参考答案条数不符：当前 {len(answers)} 条（须与 {HORIZON_QUIZ_COUNT} 道检验题一一对应）。"
        )
    for idx, a_li in enumerate(answers, 1):
        if len(a_li.get_text(" ", strip=True)) < 10:
            raise SystemExit(f"《视野之外》第 {idx} 条参考核对要点为空或过于简略，请写明核心原理判定依据。")

    # 双重防重：1) 历史学习台账（仅比对更早日期条目）；2) articles.sqlite（已归档且非同日写入）；3) 当期主刊/专报不重复
    primary_canon = [_canonical_url(u) for u in origin_links if _canonical_url(u)]
    resolved_log = log_path if log_path is not None else (REPO_ROOT / "state" / "beyond_horizon_log.yaml")
    if resolved_log.exists():
        data = yaml.safe_load(resolved_log.read_text(encoding="utf-8-sig"))
        if data is not None:
            if not isinstance(data, dict) or not isinstance(data.get("entries", []), list):
                raise SystemExit(f"学习台账格式损坏（请检查 YAML 结构）：{resolved_log}")
            past_urls: dict[str, str] = {}
            for entry in data.get("entries") or []:
                if not isinstance(entry, dict) or not isinstance(entry.get("url"), str):
                    continue
                e_date = str(entry.get("date") or "").strip()
                if issue_date and e_date and e_date >= issue_date:
                    continue
                norm = _canonical_url(entry["url"])
                if norm:
                    past_urls[norm] = e_date or "历史记录"
            for u, norm in zip(origin_links, primary_canon):
                if norm in past_urls:
                    raise SystemExit(
                        f"《视野之外》主报告与历史学习记录重复（曾于 {past_urls[norm]} 推送：{u}）："
                        "请更换尚未推荐过的科技创新报告（见 state/beyond_horizon_log.yaml）。"
                    )

    resolved_db = sqlite_path if sqlite_path is not None else (REPO_ROOT / "state" / "articles.sqlite")
    if resolved_db.exists():
        conn = sqlite3.connect(str(resolved_db))
        try:
            exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='articles'").fetchone()
            if exists:
                archived_map: dict[str, str] = {}
                for row_url, row_updated, row_pub in conn.execute(
                    "SELECT url, updated_at, published_date FROM articles WHERE url IS NOT NULL AND url != ''"
                ):
                    norm = _canonical_url(row_url)
                    if not norm:
                        continue
                    upd_day = str(row_updated or "")[:10]
                    if issue_date and upd_day == issue_date:
                        continue
                    archived_map[norm] = str(row_pub or upd_day or "历史库")
                for u, norm in zip(origin_links, primary_canon):
                    if norm in archived_map:
                        raise SystemExit(
                            f"《视野之外》主报告已收录于历史文章库（{archived_map[norm]}：{u}）："
                            "请更换尚未收录过的科技创新报告（见 state/articles.sqlite）。"
                        )
        finally:
            conn.close()

    sibling_urls = _extract_sibling_urls(base, issue_date)
    for u, norm in zip(origin_links, primary_canon):
        if norm in sibling_urls:
            raise SystemExit(f"《视野之外》主报告与本期主刊或企业基础研究专报重复：{u}")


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


def check_feature_selection(title: str, features: list[tuple[str, object]], src_name: str = "") -> None:
    """守卫主刊重点选材红线：篇数上限、单机构上限、单企动态与大众AI使用率调查排除。"""
    if _is_special_doc(title, src_name) or _is_horizon_doc(title, src_name):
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


def check_academic(title: str, features: list, briefs, src_name: str = "") -> None:
    """周报少收学术论文：重点最多一篇，简讯最多一则；企业基础研究专报与视野之外不受此限。"""
    if _is_special_doc(title, src_name) or _is_horizon_doc(title, src_name):
        return
    n_feat = sum(is_academic(w.select_one("p.meta"), w) for w in features)
    n_brief = sum(is_academic(p.select_one("span.meta"), p) for p in (briefs.find_all("p") if briefs else [])
                  if p.select_one("span.meta"))
    if n_feat > ACADEMIC_FEATURE_MAX or n_brief > ACADEMIC_BRIEF_MAX:
        raise SystemExit(f"学术论文收得太多：重点 {n_feat} 篇（最多 {ACADEMIC_FEATURE_MAX}）、简讯 {n_brief} 则（最多 {ACADEMIC_BRIEF_MAX}）。"
                         "换成智库报告、政府和国际组织文件或官方评估；只留结论对政策或产业有直接重大影响的论文"
                         "（见 docs/weekly_sop.md“选材”）。涉及企业基础研究的论文写进专报。")


def check_explainer(title: str, wrap, is_horizon: bool = False) -> None:
    """每篇重点的图解要让人一眼看懂：一句白话结论、一张图、两三条短要点。不合格就停下并说明怎么改。"""
    def fail(why: str):
        raise SystemExit(f"重点《{title}》的图解不合格：{why}\n"
                         '写法：<div class="explain"><p class="explain-say">一句白话结论</p>'
                         '<figure><img src="explain/<锚点>.jpg" alt="画面说明"></figure>'
                         '<ul><li><strong>要点。</strong>一句话。</li><li>……</li></ul>'
                         '<p class="explain-src">机构 · 日期</p></div>；正文插画写成 '
                         '<figure class="scene"><img src="explain/<锚点>-1.jpg" alt="画面说明"></figure>'
                         '（见 docs/weekly_sop.md“插画”和 briefs/weekly/样刊/样刊.md）')
    signpost_re = HORIZON_SIGNPOST if is_horizon else SIGNPOST
    for head in wrap.find_all(["h4", "strong"]):
        is_lead = head.name == "h4" or (head.parent.name == "p" and head.parent.contents[0] is head)
        if is_lead and signpost_re.search(head.get_text()):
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


def _find_companion_file(base: Path, suffix: str, issue_date: str) -> Path | None:
    if issue_date:
        exact = base / f"{issue_date}_{suffix}"
        return exact if exact.exists() else None
    found = sorted(base.glob(f"*_{suffix}"))
    return found[-1] if found else None


def build(
    md_text: str,
    base: Path,
    issue_date: str = "",
    src_name: str = "",
    log_path: Path | None = None,
    sqlite_path: Path | None = None,
) -> tuple[str, str]:
    html = markdown.markdown(md_text, extensions=["extra", "toc"], extension_configs={"toc": {"slugify": _slug}})
    soup = BeautifulSoup(html, "html.parser")
    h1 = soup.find("h1")
    title = h1.get_text(strip=True)
    is_horizon = _is_horizon_doc(title, src_name)
    is_special = _is_special_doc(title, src_name)
    kicker_text = "BEYOND THE HORIZON · 最近发展区认知拓展" if is_horizon else "GLOBAL TECH THINK TANK WATCH · 周三 / 周日"
    h1.insert_before(new(soup, "p", "kicker", kicker_text))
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
        elif name.startswith(("重点解读", "认知拓展")):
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
                if is_horizon:
                    head.extend([new(soup, "span", "chip horizon", "视野之外"),
                                 new(soup, "span", "counter", f"认知拓展 {i:02d} / {len(h3s):02d}")])
                else:
                    head.extend([new(soup, "span", "chip", "重点"),
                                 new(soup, "span", "counter", f"重点 {i:02d} / {len(h3s):02d}")])
                wrap.append(head)
                wrap.append(h3.extract())
                for n in body:
                    wrap.append(n.extract())
                for fig in wrap.find_all("figure"):
                    if fig.find("svg"):
                        fig["class"] = ["chart"]
                check_explainer(h3.get_text(strip=True), wrap, is_horizon=is_horizon)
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

    feature_pairs = [(t, w) for (_, t), w in zip(features, feature_wraps)]
    check_feature_selection(title, feature_pairs, src_name=src_name)
    check_academic(title, feature_wraps, briefs_box, src_name=src_name)
    check_beyond_horizon(
        title,
        feature_pairs,
        base,
        issue_date=issue_date,
        src_name=src_name,
        log_path=log_path,
        sqlite_path=sqlite_path,
    )
    nav = new(soup, "div", "nav")
    nav.append(new(soup, "h2", None, "本期目录"))
    if features:
        group_label = "认知拓展（1篇）" if is_horizon else f"重点解读（{len(features)}篇）"
        nav.append(new(soup, "div", "nav-group", group_label))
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
    # 主刊目录末尾按业务日期精确匹配同期的企业基础研究专报与《视野之外》，避免跨期串期
    is_main = not is_special and not is_horizon
    special_file = _find_companion_file(base, "企业基础研究专报.md", issue_date) if is_main else None
    horizon_file = _find_companion_file(base, "视野之外.md", issue_date) if is_main else None
    if special_file:
        sp_md = special_file.read_text(encoding="utf-8")
        sp_titles = [re.sub(r"\s*\{#[^}]+\}\s*$", "", m.group(1)).strip()
                     for m in re.finditer(r"^### (.+)$", sp_md, flags=re.M)]
        if sp_titles:
            pos_note = "整合单篇，置于视野之外前" if horizon_file else "整合置于末篇"
            nav.append(new(soup, "div", "nav-group", f"企业基础研究专报（{len(sp_titles)}篇，{pos_note}）"))
            ul_sp = new(soup, "ul", "brief-toc")
            sp_href = f"{special_file.stem}.html"
            for k, stitle in enumerate(sp_titles, 1):
                li_s = soup.new_tag("li")
                li_s.append(new(soup, "a", None, f"· {k}. {stitle}", href=sp_href))
                ul_sp.append(li_s)
            nav.append(ul_sp)
    if horizon_file:
        hz_md = horizon_file.read_text(encoding="utf-8")
        hz_titles = [re.sub(r"\s*\{#[^}]+\}\s*$", "", m.group(1)).strip()
                     for m in re.finditer(r"^### (.+)$", hz_md, flags=re.M)]
        if hz_titles:
            nav.append(new(soup, "div", "nav-group", "视野之外（认知拓展 · 压轴末篇）"))
            ul_hz = new(soup, "ul", "brief-toc")
            hz_href = f"{horizon_file.stem}.html"
            for htitle in hz_titles:
                li_h = soup.new_tag("li")
                li_h.append(new(soup, "a", None, f"· {htitle}", href=hz_href))
                ul_hz.append(li_h)
            nav.append(ul_hz)
    insert_target = (soup.find("div", class_="lead") or h1.find_next_sibling("p"))
    if insert_target:
        insert_target.insert_after(nav)
    else:
        topics_h2 = next((h for h in soup.find_all("h2") if h.get_text(strip=True).startswith(("重点解读", "认知拓展"))), None)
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
    m_date = re.match(r"(\d{4}-\d{2}-\d{2})", src.name)
    _, html = build(
        src.read_text(encoding="utf-8"),
        src.parent,
        issue_date=m_date.group(1) if m_date else "",
        src_name=src.name,
    )
    html_path = out_dir / f"{src.stem}.html"
    html_path.write_text(html, encoding="utf-8")
    print(f"html={html_path} size={len(html.encode()) // 1024}KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
