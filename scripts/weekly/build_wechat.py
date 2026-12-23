"""把一期周报正文（Markdown）编排成公众号“这事有研究”的多图文草稿包。

用法：uv run python scripts/weekly/build_wechat.py <issue.md> <输出目录> [--allow-missing-horizon]

产出：固定顺序为——
1. 第 1 篇（头条）：简报导读页（含本期目录、本期要点与全部简讯）；
2. 中间各篇：每篇重点解读各单独成文；
3. 倒数第 2 篇（如有）：同目录有 <日期>_企业基础研究专报.md 时，将全部企业基础研究条目整合成一篇；
4. 最后 1 篇（压轴，2026-12-23 起每期必备）：同目录有 <日期>_视野之外.md 时，先通过桌面渲染守卫校验再作为压轴末篇单发（附核心原理 3 题检验与文末隔空极简核对要点）。
重点篇与《视野之外》的微信“阅读原文”绑定该篇第一个官方原文链接；简报导读与多篇整合专报不设单篇原文入口，原文网址保留在 manifest 的内部清单。
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

import markdown
from bs4 import BeautifulSoup

ACCOUNT = "这事有研究"
HORIZON_REQUIRED_SINCE = "2026-12-23"
ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
NAVY, TEAL, GOLD, INK, MUTED = "#173448", "#176b70", "#b47721", "#293d49", "#687b86"
STYLE = {
    "section": f"font-family:system-ui,-apple-system,Microsoft YaHei,sans-serif;font-size:17px;line-height:1.85;color:{INK};word-wrap:break-word;",
    "p": "margin:16px 0;",
    "h2": f"font-size:19px;font-weight:700;color:{NAVY};margin:30px 0 10px;padding-bottom:6px;border-bottom:2px solid {GOLD};",
    "h3": f"font-size:17px;font-weight:700;color:{NAVY};margin:26px 0 6px;",
    "strong": f"font-weight:700;color:{TEAL};",
    "ul": "padding-left:1.2em;margin:12px 0;",
    "li": "margin:8px 0;",
    "meta": f"font-size:13px;line-height:1.6;color:{MUTED};margin:4px 0 12px;",
    "caption": f"font-size:13px;line-height:1.6;color:{MUTED};margin:6px 0 20px;",
    "img": "width:100%;display:block;margin:18px 0 0;",
}
MASTHEAD = (f'<section style="padding:12px 16px;margin:0 0 22px;background:{NAVY};border-top:3px solid {GOLD};">'
            f'<p style="font-size:13px;line-height:1.5;color:#fff;letter-spacing:2px;margin:0;">{ACCOUNT}'
            f'<span style="color:#a8c9ca;font-size:11px;letter-spacing:1px;"> / 国际科技智库周报</span></p></section>')


def _load_render_issue():
    spec = importlib.util.spec_from_file_location("render_issue", Path(__file__).with_name("render_issue.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def split_issue(md_text: str) -> dict:
    """拆出刊期行、本期要点、各篇重点和简讯。"""
    period = md_text.split("\n\n", 2)[1].strip()
    sections = re.split(r"^## ", md_text, flags=re.M)
    lead = re.search(r'<div class="lead">.*?</div>', md_text, flags=re.S)
    found = {"period": period, "lead": lead.group(0) if lead else "", "points": "", "features": [], "briefs": ""}
    for sec in sections[1:]:
        head, _, body = sec.partition("\n")
        if head.startswith(("本期要点", "本周要点")):
            found["points"] = body
        elif head.startswith(("重点解读", "认知拓展")):
            for part in re.split(r"^### ", body, flags=re.M)[1:]:
                title_line, _, text = part.partition("\n")
                title = re.sub(r"\s*\{#[^}]+\}\s*$", "", title_line).strip()
                found["features"].append({"title": title, "body": text})
        elif head.startswith("简讯"):
            found["briefs"] = body
    return found


RISKY_WECHAT_HOSTS = (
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


def is_risky_wechat_host(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in RISKY_WECHAT_HOSTS)


def valid_wechat_source_url(url: str, article_url: bool = False) -> bool:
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


def _resolve_local_image(src_dir: Path, rel_src: str) -> Path:
    base = src_dir.resolve()
    try:
        path = (base / rel_src).resolve(strict=True)
    except OSError as exc:
        raise SystemExit(f"图片文件不存在或不可读：{rel_src}") from exc
    if not path.is_relative_to(base):
        raise SystemExit(f"禁止读取当期目录之外的本地图片：{rel_src}")
    if path.suffix.lower() not in ALLOWED_IMAGE_EXTS:
        raise SystemExit(f"不支持的图片格式（{path.suffix}）：{rel_src}")
    return path


def first_source(body: str, *, require_origin: bool = False) -> tuple[str, list[str]]:
    """通过 Markdown→DOM 完整提取链接（兼容括号 URL 与 HTML <a>），校验微信“阅读原文”规范。"""
    soup = BeautifulSoup(markdown.markdown(body, extensions=["extra"]), "html.parser")
    all_urls = [
        (a.get("href") or "").strip()
        for a in soup.find_all("a")
        if valid_wechat_source_url((a.get("href") or "").strip())
    ]
    origin_p = next((p for p in soup.find_all("p") if p.get_text(" ", strip=True).startswith("原文：")), None)
    origin_urls = [
        (a.get("href") or "").strip()
        for a in (origin_p.find_all("a") if origin_p else [])
        if valid_wechat_source_url((a.get("href") or "").strip())
    ]
    if require_origin and not origin_urls:
        raise SystemExit("缺少标准“原文：”段落或其中无有效 http/https 链接，无法绑定微信“阅读原文”。")
    pool = origin_urls if origin_urls else ([] if require_origin else all_urls)
    valid_article_urls = [u for u in pool if valid_wechat_source_url(u, article_url=True)]
    safe_html = [u for u in valid_article_urls if not is_risky_wechat_host(u) and not urlsplit(u).path.lower().endswith(".pdf")]
    safe_any = [u for u in valid_article_urls if not is_risky_wechat_host(u)]
    chosen = safe_html[0] if safe_html else (safe_any[0] if safe_any else (pool[0] if pool else ""))
    if require_origin and not valid_wechat_source_url(chosen, article_url=True):
        raise SystemExit(f"微信“阅读原文”链接不合规（禁止带 # 片段、裸首页或非法地址）：{chosen}")
    if chosen and is_risky_wechat_host(chosen):
        raise SystemExit(
            f"微信“阅读原文”禁止绑定公共云存储或资产CDN直链（会触发微信安全风险拦截）：{chosen}\n"
            f"处理办法：请将该报告在发布机构官网的正式网页地址放在“原文：”行第一个链接位置。"
        )
    return chosen, list(dict.fromkeys(all_urls))


def to_wechat_html(md_body: str, src_dir: Path, out: Path, prefix: str, page) -> tuple[str, list[str]]:
    """Markdown 片段转公众号内联样式 HTML；内联 SVG 图转成 PNG。返回 (html, 图片相对路径)。"""
    md_body = re.sub(r"^原文：.*$", "", md_body, flags=re.M)
    md_body = re.sub(r"\s*\[详见\]\(#[^)]*\)", "", md_body)
    md_body = re.sub(r"\s*\{#[^}]+\}", "", md_body)
    soup = BeautifulSoup(markdown.markdown(md_body, extensions=["extra"]), "html.parser")
    images = []
    for n, fig in enumerate([f for f in soup.find_all("figure") if f.find("svg")], 1):
        svg = fig.find("svg")
        name = f"images/{prefix}-fig{n}.png"
        page.set_content(f'<html><body style="margin:0;background:#fff;color:{INK}">'
                         f'<div id="f" style="width:680px;padding:16px;background:#f3f6f9">{svg}</div></body></html>')
        page.locator("#f").screenshot(path=str(out / name))
        caption = fig.find("figcaption")
        new = soup.new_tag("section")
        img = soup.new_tag("img", src=name, style=STYLE["img"])
        new.append(img)
        if caption:
            cap = soup.new_tag("p", style=STYLE["caption"])
            cap.string = caption.get_text(" ", strip=True)
            new.append(cap)
        fig.replace_with(new)
        images.append(name)
    for ex in soup.select("div.explain"):
        box = soup.new_tag("section", style="margin:20px 0;padding:14px 12px 8px;background:#f8f5ee;border-top:4px solid " + TEAL + ";")
        say = soup.new_tag("p", style=f"font-size:20px;font-weight:700;line-height:1.45;color:{NAVY};margin:0 0 10px;")
        say.string = ex.select_one(".explain-say").get_text(strip=True)
        box.append(say)
        name = f"images/{prefix}-explain.jpg"
        (out / name).write_bytes(_resolve_local_image(src_dir, ex.find("img")["src"]).read_bytes())
        box.append(soup.new_tag("img", src=name, style=STYLE["img"] + "margin:0;"))
        images.append(name)
        for k, li in enumerate(ex.select("ul > li"), 1):
            cls = li.get("class") or []
            mark, color = ("✕", "#b84c3d") if "no" in cls else ("✓", TEAL) if "yes" in cls else (f"{k}.", NAVY)
            row = soup.new_tag("p", style="font-size:16px;line-height:1.7;color:#2b3a44;margin:10px 0 0;")
            tag = soup.new_tag("span", style=f"font-weight:700;color:{color};")
            tag.string = mark + " "
            row.append(tag)
            for child in list(li.contents):
                row.append(child.extract())
            box.append(row)
        src_line = ex.select_one(".explain-src")
        if src_line:
            cap = soup.new_tag("p", style=f"font-size:13px;line-height:1.6;color:{MUTED};margin:10px 0 0;")
            cap.string = src_line.get_text(strip=True)
            box.append(cap)
        ex.replace_with(box)
    for k, fig in enumerate(soup.select("figure.scene"), 1):
        name = f"images/{prefix}-scene{k}.jpg"
        (out / name).write_bytes(_resolve_local_image(src_dir, fig.find("img")["src"]).read_bytes())
        box = soup.new_tag("section", style="margin:18px 0;")
        box.append(soup.new_tag("img", src=name, style=STYLE["img"] + "margin:0;"))
        fig.replace_with(box)
        images.append(name)
    for lead in soup.select("div.lead"):
        box = soup.new_tag("section", style=f"margin:0 0 20px;padding:4px 0 4px 14px;border-left:3px solid {TEAL};")
        t = lead.select_one(".lead-title")
        if t:
            h = soup.new_tag("p", style=f"font-size:18px;font-weight:700;color:{NAVY};line-height:1.5;margin:0 0 6px;")
            h.string = t.get_text()
            box.append(h)
        for para in lead.find_all("p"):
            if "lead-title" in (para.get("class") or []):
                continue
            q = soup.new_tag("p", style="margin:4px 0;")
            q.string = para.get_text()
            box.append(q)
        lead.replace_with(box)
    # 视野之外：核心原理检验卡片 + 微信不支持 <details> 折叠，转为充分留白隔空后的极简核对要点。
    for quiz in soup.select("div.quiz"):
        qbox = soup.new_tag("section", style=f"margin:24px 0 12px;padding:14px 14px 12px;background:#f4f8f9;border:1px solid #d2e0e5;border-top:4px solid {TEAL};")
        qhead = quiz.find(["h4", "h3"])
        qh = soup.new_tag("p", style=f"font-size:18px;font-weight:700;color:{NAVY};margin:0 0 10px;")
        qh.string = qhead.get_text(strip=True) if qhead else "核心原理检验（3题）"
        qbox.append(qh)
        q_ol = next((child for child in quiz.children if getattr(child, "name", None) == "ol"), None)
        if q_ol:
            for idx, li in enumerate(q_ol.find_all("li", recursive=False), 1):
                qp = soup.new_tag("p", style=f"font-size:16px;line-height:1.75;color:{INK};margin:10px 0;")
                num = soup.new_tag("span", style=f"font-weight:700;color:{TEAL};")
                num.string = f"{idx}. "
                qp.append(num)
                for child in list(li.contents):
                    qp.append(child.extract())
                qbox.append(qp)
        ans_box = quiz.select_one("details.quiz-answers")
        if ans_box:
            sep = soup.new_tag("section", style="margin:64px 0 0;padding-top:18px;border-top:1px dashed #b9cdd4;")
            hint = soup.new_tag("p", style=f"font-size:13px;color:{MUTED};text-align:center;margin:0 0 14px;")
            hint.string = "▼ 先合上屏幕独立作答，再向下滑核对极简要点 ▼"
            sep.append(hint)
            ans_card = soup.new_tag("section", style="padding:10px 12px;background:#f8fafb;border-radius:3px;")
            ans_ol = ans_box.find("ol")
            if ans_ol:
                for idx, li in enumerate(ans_ol.find_all("li", recursive=False), 1):
                    ap = soup.new_tag("p", style="font-size:14px;line-height:1.7;color:#4a5d68;margin:6px 0;")
                    atag = soup.new_tag("span", style=f"font-weight:700;color:{NAVY};")
                    atag.string = f"要点{idx}："
                    ap.append(atag)
                    for child in list(li.contents):
                        ap.append(child.extract())
                    ans_card.append(ap)
            sep.append(ans_card)
            qbox.append(sep)
        quiz.replace_with(qbox)
    # 简讯段落形如“**标题** <span class=meta>机构·日期</span> 正文”，拆成标题、说明、正文三段。
    for p in list(soup.find_all("p")):
        kids = [k for k in p.contents if not (isinstance(k, str) and not k.strip())]
        if len(kids) > 2 and getattr(kids[0], "name", "") == "strong" and "meta" in (kids[1].get("class") or [] if hasattr(kids[1], "get") else []):
            title = soup.new_tag("p")
            title["data-role"] = "brief-title"
            title.string = kids[0].get_text()
            meta = soup.new_tag("p")
            meta["class"] = ["meta"]
            meta.string = kids[1].get_text()
            kids[0].extract()
            kids[1].extract()
            p.insert_before(title)
            p.insert_before(meta)
    for tag in soup.find_all(True):
        cls = tag.get("class") or []
        if "meta" in cls:
            tag.name = "p"
            tag["style"] = STYLE["meta"]
        elif tag.get("data-role") == "brief-title" or tag.name in ("h3", "h4"):
            tag["style"] = STYLE["h3"]
        elif tag.name == "h2":
            tag["style"] = STYLE["h2"]
        elif tag.name in STYLE and tag.name != "img" and not tag.get("style"):
            tag["style"] = STYLE[tag.name]
        for attr in ("class", "id", "data-role"):
            tag.attrs.pop(attr, None)
    return f'<section style="{STYLE["section"]}">{MASTHEAD}{soup}</section>', images


def estimate_uploaded_html_length(html: str, kind: str, image_count: int) -> int:
    """估算经 wechat_stage_issue.py 替换链接、追加阅读原文提示和替换为 mmbiz 图片地址后的字符长度。"""
    soup = BeautifulSoup(html, "html.parser")
    for a in list(soup.find_all("a")):
        span = soup.new_tag("span")
        span.string = a.get_text()
        a.replace_with(span)
    extra = 80 if kind == "feature" else 0
    extra += image_count * 140
    return len(str(soup)) + extra


def render_cover(page, out: Path, name: str, kicker: str, title: str) -> str:
    """封面 900×383（2.35:1），标题居中，方形裁切也能看全。"""
    path = f"images/{name}.jpg"
    page.set_content(f'''<html><body style="margin:0"><div id="c" style="width:900px;height:383px;background:{NAVY};
      border-top:8px solid {GOLD};box-sizing:border-box;display:flex;flex-direction:column;justify-content:center;
      align-items:center;font-family:'Microsoft YaHei',sans-serif;color:#fff;text-align:center;padding:0 262px">
      <div style="font-size:20px;letter-spacing:2px;color:#a8c9ca;margin-bottom:16px">{kicker}</div>
      <div style="font-size:40px;font-weight:700;line-height:1.3">{title}</div></div></body></html>''')
    page.locator("#c").screenshot(path=str(out / path), type="jpeg", quality=92)
    return path


def feature_cover(page, out: Path, i: int, title: str, imgs: list[str], kicker: str = "这事有研究 · 本期研究") -> dict:
    """重点篇封面：把整张图解放在 2.35:1 的纸色底上，图上的标注不被裁掉；没有图解时用标题封面。"""
    explain = next((x for x in imgs if x.endswith("-explain.jpg")), None)
    if not explain:
        return {"cover_file": render_cover(page, out, f"cover-{i:02d}", kicker, title)}
    from PIL import Image

    im = Image.open(out / explain).convert("RGB")
    im = im.resize((round(im.width * 766 / im.height), 766), Image.LANCZOS)
    cover = Image.new("RGB", (1800, 766), im.getpixel((4, 4)))
    cover.paste(im, ((1800 - im.width) // 2, 0))
    path = f"images/cover-{i:02d}.jpg"
    cover.save(out / path, "JPEG", quality=90)
    return {"cover_file": path}


def extract_brief_groups(briefs_md: str) -> list[tuple[str, list[str]]]:
    """提取简讯各分组及每条简讯标题，供简报页目录展示。"""
    groups: list[tuple[str, list[str]]] = []
    for part in re.split(r"^### ", briefs_md, flags=re.M)[1:]:
        group_name, _, body = part.partition("\n")
        group_name = re.sub(r"\s*\{#[^}]+\}\s*$", "", group_name).strip()
        if not group_name or "未能读到原文" in group_name:
            continue
        titles = [m.group(1).strip() for m in re.finditer(r"^\*\*(.+?)\*\*\s*$", body, flags=re.M)]
        if titles:
            groups.append((group_name, titles))
    return groups


def build_toc_html(
    features: list[dict],
    briefs_md: str,
    special_features: list[dict],
    horizon_features: list[dict] | None = None,
) -> str:
    """生成放在简报头条页顶部的「本期目录」卡片 HTML，方便读者一眼扫全本期内容。"""
    horizon_features = horizon_features or []
    rows: list[str] = []
    if features:
        rows.append(f'<p style="font-size:14px;font-weight:700;color:{TEAL};margin:8px 0 4px;">重点解读（第 2 至 {len(features) + 1} 篇）</p>')
        for i, feat in enumerate(features, 1):
            meta_match = re.search(r'<p class="meta">(.*?)</p>', feat["body"])
            inst = re.split(r"\s*[·|]\s*", meta_match.group(1), maxsplit=1)[0].strip() if meta_match else ""
            suffix = f"（{inst}）" if inst else ""
            rows.append(f'<p style="font-size:14.5px;line-height:1.6;color:{INK};margin:3px 0;">{i:02d}. {feat["title"]}{suffix}</p>')
    groups = extract_brief_groups(briefs_md)
    if groups:
        rows.append(f'<p style="font-size:14px;font-weight:700;color:{TEAL};margin:12px 0 4px;">本期简讯（本文下半部分）</p>')
        for gname, titles in groups:
            rows.append(f'<p style="font-size:13.5px;font-weight:700;color:{NAVY};margin:6px 0 2px;">· {gname}（{len(titles)}则）</p>')
            for t in titles:
                rows.append(f'<p style="font-size:13.5px;line-height:1.55;color:#3d505c;margin:2px 0 2px 10px;">- {t}</p>')
    if special_features:
        pos = len(features) + 2
        pos_desc = f"第 {pos} 篇整合呈现" if horizon_features else f"末篇，第 {pos} 篇整合呈现"
        rows.append(f'<p style="font-size:14px;font-weight:700;color:{GOLD};margin:12px 0 4px;">企业基础研究专报（{pos_desc}）</p>')
        for k, feat in enumerate(special_features, 1):
            rows.append(f'<p style="font-size:14px;line-height:1.6;color:{INK};margin:3px 0;">· {k}. {feat["title"]}</p>')
    if horizon_features:
        hpos = len(features) + 2 + (1 if special_features else 0)
        rows.append(f'<p style="font-size:14px;font-weight:700;color:{TEAL};margin:12px 0 4px;">视野之外 · 认知拓展（压轴末篇，第 {hpos} 篇）</p>')
        for feat in horizon_features:
            rows.append(f'<p style="font-size:14px;line-height:1.6;color:{INK};margin:3px 0;">· {feat["title"]}</p>')
    if not rows:
        return ""
    return (
        f'<section style="margin:0 0 20px;padding:12px 14px;background:#f4f7f9;border:1px solid #d9e2e8;border-top:3px solid {NAVY};">'
        f'<p style="font-size:16px;font-weight:700;color:{NAVY};margin:0 0 6px;">本期目录</p>'
        + "".join(rows)
        + "</section>"
    )


def parse_window_label(period: str) -> tuple[str, str]:
    """解析刊期行中的起止日期（支持同月、跨月和跨年，如 2026年12月31日—2027年1月3日）。"""
    window = re.findall(r"(\d{4})年(\d{1,2})月(\d{1,2})日—(?:(\d{4})年)?(?:(\d{1,2})月)?(\d{1,2})日", period)
    if not window:
        raise SystemExit(f"刊期行缺少可识别的日期窗口：{period}")
    y, m, d1, y2, m2, d2 = window[0]
    cross_year = bool(y2 and y2 != y)
    label = (
        f"{int(m)}月{int(d1)}日—"
        + (f"{y2}年" if cross_year else "")
        + (f"{int(m2)}月" if m2 and (m2 != m or cross_year) else "")
        + f"{int(d2)}日"
    )
    return f"{y}-{int(m):02d}-{int(d1):02d}", label


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="编排公众号多图文草稿包")
    parser.add_argument("src", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--allow-missing-horizon", action="store_true", help="历史旧刊兼容开关：允许缺少《视野之外》文件")
    args = parser.parse_args(argv)
    from playwright.sync_api import sync_playwright

    src, out = args.src, args.out
    (out / "images").mkdir(parents=True, exist_ok=True)
    m_date = re.match(r"(\d{4}-\d{2}-\d{2})", src.name)
    if not m_date:
        raise SystemExit(f"主刊文件名须以 YYYY-MM-DD 开头：{src.name}")
    date = m_date.group(1)

    render_issue = _load_render_issue()
    # 编排前先执行《视野之外》存在性与桌面守卫校验，阻断不合规草稿生成 draft_upload_approved=True
    horizon = src.with_name(f"{date}_视野之外.md")
    if not horizon.exists():
        if date >= HORIZON_REQUIRED_SINCE and not args.allow_missing_horizon:
            raise SystemExit(
                f"缺少本期压轴栏目《视野之外》文件（{horizon.name}）："
                "按 2026-12-23 起生效的新规程，每期须配备 1 篇《视野之外》压轴；如为历史旧刊回编请显式加 --allow-missing-horizon。"
            )
        horizon_features = []
    else:
        horizon_text = horizon.read_text(encoding="utf-8")
        render_issue.build(horizon_text, horizon.parent, issue_date=date, src_name=horizon.name)
        horizon_features = split_issue(horizon_text)["features"]
        if len(horizon_features) != 1:
            raise SystemExit(f"《视野之外》必须恰好包含 1 篇认知拓展，当前解析到 {len(horizon_features)} 篇。")

    issue = split_issue(src.read_text(encoding="utf-8"))
    window_start, label = parse_window_label(issue["period"])
    articles = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(device_scale_factor=2)
        special = src.with_name(f"{date}_企业基础研究专报.md")
        special_features = split_issue(special.read_text(encoding="utf-8"))["features"] if special.exists() else []

        # 1. 简报导读固定排在第 1 篇（头条），顶部自带「本期目录」
        toc_html = build_toc_html(issue["features"], issue["briefs"], special_features, horizon_features)
        brief_count = issue["briefs"].count('<span class="meta">')
        special_note = f" · 另有企业基础研究专报{len(special_features)}篇" if special_features else ""
        horizon_note = " · 压轴《视野之外》1篇" if horizon_features else ""
        guide_md = (
            f'<p class="meta">{label} · 重点解读{len(issue["features"])}篇 · '
            f'简讯{brief_count}则{special_note}{horizon_note}</p>\n\n'
            f'{toc_html}\n\n{issue["lead"]}\n\n## 本期要点\n{issue["points"]}\n\n## 简讯\n{issue["briefs"]}'
        )
        _, guide_urls = first_source(issue["briefs"])
        html, imgs = to_wechat_html(guide_md, src.parent, out, "01", page)
        articles.append({"slug": "guide", "kind": "guide", "title": f"国际科技智库周报｜{label}",
                         "html": html, "images": imgs, "source_url": "", "content_source_url": "",
                         "source_urls": guide_urls,
                         "cover_file": render_cover(page, out, "cover-01", f"国际科技智库周报 · {label}", "目录、要点与简讯")})

        # 2. 中间依次排各篇重点解读
        for i, feat in enumerate(issue["features"], 2):
            source, urls = first_source(feat["body"], require_origin=True)
            html, imgs = to_wechat_html(feat["body"], src.parent, out, f"{i:02d}", page)
            articles.append({"slug": f"feature-{i:02d}", "kind": "feature", "title": feat["title"],
                             "html": html, "images": imgs, "source_url": source, "content_source_url": source,
                             "source_urls": urls,
                             **feature_cover(page, out, i, feat["title"], imgs)})

        # 3. 企业基础研究专报整合成 1 篇（置于压轴《视野之外》之前）
        if special_features:
            if len(special_features) == 1:
                feat = special_features[0]
                source, urls = first_source(feat["body"], require_origin=True)
                html, imgs = to_wechat_html(feat["body"], special.parent, out, "j1", page)
                br_title = feat["title"] if feat["title"].startswith("企业基础研究") else f"企业基础研究｜{feat['title']}"
                articles.append({"slug": "basic-research", "kind": "feature", "title": br_title,
                                 "html": html, "images": imgs, "source_url": source, "content_source_url": source,
                                 "source_urls": urls, **feature_cover(page, out, 51, feat["title"], imgs)})
            else:
                parts, all_urls, all_imgs = [], [], []
                toc_items = "".join(f"<li>{k}. {f['title']}</li>" for k, f in enumerate(special_features, 1))
                parts.append(f'<p class="meta">{label} · 企业基础研究专报合辑（共 {len(special_features)} 篇）</p>\n'
                             f'<ul>{toc_items}</ul>')
                for k, feat in enumerate(special_features, 1):
                    _, urls = first_source(feat["body"])
                    all_urls.extend(urls)
                    sub_html, sub_imgs = to_wechat_html(f"## {k}. {feat['title']}\n\n{feat['body']}", special.parent, out, f"j{k}", page)
                    inner = re.sub(r'^<section style="[^"]*">' + re.escape(MASTHEAD), "", sub_html)
                    inner = re.sub(r"</section>$", "", inner)
                    parts.append(inner)
                    all_imgs.extend(sub_imgs)
                head_html, _ = to_wechat_html(parts[0], special.parent, out, "j0", page)
                head_inner = re.sub(r'^<section style="[^"]*">' + re.escape(MASTHEAD), "", head_html)
                head_inner = re.sub(r"</section>$", "", head_inner)
                combined_html = f'<section style="{STYLE["section"]}">{MASTHEAD}{head_inner}' + "".join(parts[1:]) + "</section>"
                br_title = f"企业基础研究专报｜{label}（{len(special_features)}篇）"
                if len(br_title) > 32:
                    br_title = f"企业基础研究专报｜{label}"
                articles.append({"slug": "basic-research", "kind": "guide", "title": br_title,
                                 "html": combined_html, "images": all_imgs, "source_url": "", "content_source_url": "",
                                 "source_urls": list(dict.fromkeys(all_urls)),
                                 **feature_cover(page, out, 51, f"企业基础研究专报（{len(special_features)}篇）", all_imgs)})

        # 4. 《视野之外》固定排在全刊最后 1 篇压轴
        if horizon_features:
            feat = horizon_features[0]
            source, urls = first_source(feat["body"], require_origin=True)
            html, imgs = to_wechat_html(feat["body"], horizon.parent, out, "bh", page)
            bh_title = feat["title"] if feat["title"].startswith("视野之外") else f"视野之外｜{feat['title']}"
            articles.append({
                "slug": "beyond-horizon",
                "kind": "feature",
                "title": bh_title,
                "html": html,
                "images": imgs,
                "source_url": source,
                "content_source_url": source,
                "source_urls": urls,
                **feature_cover(page, out, 91, feat["title"], imgs, kicker="这事有研究 · 视野之外"),
            })
        browser.close()
    if len(articles) > 8:
        raise SystemExit(f"公众号一次最多8篇，本期{len(articles)}篇：减少重点篇数，企业基础研究专报与《视野之外》不减。")
    reviewed, index_parts, manifest_articles = {}, [], []
    for n, art in enumerate(articles, 1):
        if len(art["title"]) > 32:
            raise SystemExit(f"标题超过32字（请精简原题，禁止截断）：{art['title']}")
        est_len = estimate_uploaded_html_length(art["html"], art["kind"], len(art["images"]))
        if len(art["html"]) >= 20000 or est_len >= 20000:
            raise SystemExit(
                f"正文将超过公众号20000字符上限（当前 {len(art['html'])}，含链接与图片转换估算 {est_len}）：{art['title']}"
            )
        name = f"{n:02d}-{art['slug']}.wechat.html"
        (out / name).write_text(art["html"], encoding="utf-8")
        for rel in [name, art["cover_file"], *art["images"]]:
            reviewed[rel] = sha(out / rel)
        index_parts.append(f'<h1 style="font:600 15px sans-serif;color:#888;margin:40px 0 8px">{n}. {art["title"]}</h1>'
                           f'<img src="{art["cover_file"]}" style="width:100%;max-width:420px">{art["html"]}')
        manifest_articles.append({k: art[k] for k in ("slug", "kind", "title", "images", "cover_file",
                                                     "source_url", "content_source_url", "source_urls")
                                  if k in art} | {"order": n, "content_html_file": name})
    (out / "index.html").write_text('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
                                    '<body style="max-width:430px;margin:0 auto;padding:12px">' + "".join(index_parts),
                                    encoding="utf-8")
    manifest = {"account_name": ACCOUNT, "business_date": date, "window": [window_start, date],
                "edition": "claude-weekly-v1", "link_policy": "original_read_more_v1",
                "draft_upload_approved": True, "publication_state": "reviewed_for_draft_only",
                "article_count": len(articles), "articles": manifest_articles, "reviewed_files_sha256": reviewed}
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"articles": len(articles), "sizes": [len(a["html"]) for a in articles], "out": str(out)},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
