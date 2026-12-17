"""把一期周报正文（Markdown）编排成公众号“这事有研究”的多图文草稿包。

用法：uv run python scripts/weekly/build_wechat.py <issue.md> <输出目录>

产出：固定顺序为——
1. 第 1 篇（头条）：简报导读页（含本期目录、本期要点与全部简讯）；
2. 中间各篇：每篇重点解读各单独成文；
3. 最后 1 篇（压轴）：同目录有 <日期>_企业基础研究专报.md 时，将全部企业基础研究条目整合成一篇放在最后。
重点篇的微信“阅读原文”绑定该篇第一个原文链接；简报导读与多篇整合专报不设单篇原文入口，原文网址保留在 manifest 的内部清单。
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

import markdown
from bs4 import BeautifulSoup

ACCOUNT = "这事有研究"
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
        elif head.startswith("重点解读"):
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


def first_source(body: str) -> tuple[str, list[str]]:
    urls = re.findall(r"\]\((https?://[^)\s]+)\)", body)
    origin_line = re.search(r"^原文：.*$", body, flags=re.M)
    origin_urls = re.findall(r"\]\((https?://[^)\s]+)\)", origin_line.group(0)) if origin_line else urls
    safe_html = [u for u in origin_urls if not is_risky_wechat_host(u) and not urlsplit(u).path.lower().endswith(".pdf")]
    safe_any = [u for u in origin_urls if not is_risky_wechat_host(u)]
    chosen = (safe_html[0] if safe_html else (safe_any[0] if safe_any else (origin_urls[0] if origin_urls else "")))
    if chosen and is_risky_wechat_host(chosen):
        raise SystemExit(
            f"微信“阅读原文”禁止绑定公共云存储或资产CDN直链（会触发微信安全风险拦截）：{chosen}\n"
            f"处理办法：请将该报告在发布机构官网的正式网页地址放在“原文：”行第一个链接位置。"
        )
    return chosen, list(dict.fromkeys(urls))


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
        (out / name).write_bytes((src_dir / ex.find("img")["src"]).read_bytes())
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
        (out / name).write_bytes((src_dir / fig.find("img")["src"]).read_bytes())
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


def feature_cover(page, out: Path, i: int, title: str, imgs: list[str]) -> dict:
    """重点篇封面：把整张图解放在 2.35:1 的纸色底上，图上的标注不被裁掉；没有图解时用标题封面。"""
    explain = next((x for x in imgs if x.endswith("-explain.jpg")), None)
    if not explain:
        return {"cover_file": render_cover(page, out, f"cover-{i:02d}", "这事有研究 · 本期研究", title)}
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


def build_toc_html(features: list[dict], briefs_md: str, special_features: list[dict]) -> str:
    """生成放在简报头条页顶部的「本期目录」卡片 HTML，方便读者一眼扫全本期内容。"""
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
        rows.append(f'<p style="font-size:14px;font-weight:700;color:{GOLD};margin:12px 0 4px;">企业基础研究专报（末篇，第 {pos} 篇整合呈现）</p>')
        for k, feat in enumerate(special_features, 1):
            rows.append(f'<p style="font-size:14px;line-height:1.6;color:{INK};margin:3px 0;">· {k}. {feat["title"]}</p>')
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


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    from playwright.sync_api import sync_playwright

    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    (out / "images").mkdir(parents=True, exist_ok=True)
    date = re.match(r"\d{4}-\d{2}-\d{2}", src.name).group(0)
    issue = split_issue(src.read_text(encoding="utf-8"))
    window_start, label = parse_window_label(issue["period"])
    articles = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(device_scale_factor=2)
        special = src.with_name(f"{date}_企业基础研究专报.md")
        special_features = split_issue(special.read_text(encoding="utf-8"))["features"] if special.exists() else []

        # 1. 简报导读固定排在第 1 篇（头条），顶部自带「本期目录」
        toc_html = build_toc_html(issue["features"], issue["briefs"], special_features)
        brief_count = issue["briefs"].count('<span class="meta">')
        special_note = f" · 另有企业基础研究专报{len(special_features)}篇（整合于末篇）" if special_features else ""
        guide_md = (
            f'<p class="meta">{label} · 重点解读{len(issue["features"])}篇 · '
            f'简讯{brief_count}则{special_note}</p>\n\n'
            f'{toc_html}\n\n{issue["lead"]}\n\n## 本期要点\n{issue["points"]}\n\n## 简讯\n{issue["briefs"]}'
        )
        _, guide_urls = first_source(issue["briefs"])
        html, imgs = to_wechat_html(guide_md, src.parent, out, "01", page)
        articles.append({"slug": "guide", "kind": "guide", "title": f"国际科技智库周报｜{label}",
                         "html": html, "images": imgs, "source_url": "", "content_source_url": "",
                         "source_urls": guide_urls,
                         "cover_file": render_cover(page, out, "cover-01", f"国际科技智库周报 · {label}", "本期目录、要点与简讯")})

        # 2. 中间依次排各篇重点解读
        for i, feat in enumerate(issue["features"], 2):
            source, urls = first_source(feat["body"])
            html, imgs = to_wechat_html(feat["body"], src.parent, out, f"{i:02d}", page)
            articles.append({"slug": f"feature-{i:02d}", "kind": "feature", "title": feat["title"],
                             "html": html, "images": imgs, "source_url": source, "content_source_url": source,
                             "source_urls": urls,
                             **feature_cover(page, out, i, feat["title"], imgs)})

        # 3. 企业基础研究专报整合成 1 篇固定放在最后
        if special_features:
            if len(special_features) == 1:
                feat = special_features[0]
                source, urls = first_source(feat["body"])
                html, imgs = to_wechat_html(feat["body"], special.parent, out, "j1", page)
                br_title = f"企业基础研究｜{feat['title']}"
                if len(br_title) > 32:
                    br_title = br_title[:32]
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
                    # 去掉子篇重复的 MASTHEAD 外壳，合并到同一篇里
                    inner = re.sub(r'^<section style="[^"]*">' + re.escape(MASTHEAD), "", sub_html)
                    inner = re.sub(r"</section>$", "", inner)
                    parts.append(inner)
                    all_imgs.extend(sub_imgs)
                # 顶部概览用标准样式渲染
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
        browser.close()
    if len(articles) > 8:
        raise SystemExit(f"公众号一次最多8篇，本期{len(articles)}篇：减少重点篇数，企业基础研究专报不减。")
    reviewed, index_parts, manifest_articles = {}, [], []
    for n, art in enumerate(articles, 1):
        if len(art["title"]) > 32:
            raise SystemExit(f"标题超过32字：{art['title']}")
        if len(art["html"]) >= 20000:
            raise SystemExit(f"正文超过公众号20000字符上限（{len(art['html'])}）：{art['title']}")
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
