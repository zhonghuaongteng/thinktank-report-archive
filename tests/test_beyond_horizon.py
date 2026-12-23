"""《视野之外》最近发展区（ZPD）全链路回归测试：
覆盖抓取过滤硬边界、舒适区精确过滤、URL规范化与SQLite/台账双重防重、异地CWD、
桌面渲染与目录精确匹配、图片路径越界防护、非开放题与折叠答案校验，
以及公众号压轴编排与 wechat_stage_issue 真实契约校验。
"""
from __future__ import annotations

import csv
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest
import yaml
from bs4 import BeautifulSoup
from PIL import Image

from thinktank_watch.audit import write_beyond_horizon_queue
from thinktank_watch.beyond_horizon import (
    evaluate_beyond_horizon_candidate,
    load_archived_urls,
    load_cognitive_profile,
    load_learning_log,
)
from thinktank_watch.cli import _load_config
from thinktank_watch.config import load_institutions, load_priority_rules, load_topics
from thinktank_watch.interests import load_research_interests
from thinktank_watch.models import ArticleCandidate
from thinktank_watch.scoring import score_candidate

ROOT = Path(__file__).resolve().parents[1]

_render_spec = importlib.util.spec_from_file_location("render_issue", ROOT / "scripts/weekly/render_issue.py")
render_issue = importlib.util.module_from_spec(_render_spec)
_render_spec.loader.exec_module(render_issue)

_bw_spec = importlib.util.spec_from_file_location("build_wechat", ROOT / "scripts/weekly/build_wechat.py")
build_wechat = importlib.util.module_from_spec(_bw_spec)
_bw_spec.loader.exec_module(build_wechat)

GOOD_EXPLAIN = (
    '<div class="explain"><p class="explain-say">构网型逆变器用算法模拟转子惯量稳住高比例新能源电网</p>'
    '<figure><img src="explain/bh01.jpg" alt="传统同步发电机重转子与电力电子逆变器虚拟惯量环路对比"></figure>'
    '<ul><li><strong>惯量缺失风险。</strong>风电光伏经电力电子并网，缺少旋转机械惯量缓冲频率跌落。</li>'
    '<li><strong>跟网转构网。</strong>构网型逆变器自主建立电压与频率参考，在毫秒级响应扰动。</li>'
    '<li><strong>过流物理边界。</strong>半导体器件耐流上限决定了构网逆变器必须配套储能裕度。</li></ul>'
    '<p class="explain-src">美国洛基山国家实验室 · 2026-12-10</p></div>'
)
GOOD_SCENE = '<figure class="scene"><img src="explain/bh01-1.jpg" alt="同步机机械惯量与逆变器过流限幅对比"></figure>'
GOOD_QUIZ = (
    '<div class="quiz">\n'
    '<h4>核心原理检验（3题）</h4>\n'
    '<ol>\n'
    '<li><strong>机制辨析：</strong>当电网突发大型火电机组跳闸导致频率骤降时，跟网型逆变器与构网型逆变器在最初数十毫秒内的控制响应有何本质区别？</li>\n'
    '<li><strong>物理约束推导：</strong>如果仅靠升级控制算法而不增加电力电子开关的过流裕度与直流侧储能容量，构网型逆变器为何仍无法在短路故障中完全替代同步调相机？</li>\n'
    '<li><strong>跨学科类比验证：</strong>你认为故障发生后应该先维持内部电压源相位还是先依赖锁相环追踪外部电网？请结合分布式时钟同步机制给出二选一判定及理由。</li>\n'
    '</ol>\n'
    '<details class="quiz-answers">\n'
    '<summary>点击核对核心原理参考要点</summary>\n'
    '<ol>\n'
    '<li>跟网型依赖锁相环追踪既有电网电压相位，频率突变时易滞后甚至脱网；构网型自主维持内部电压源相位与频率，可瞬时释放有功支撑惯量响应。</li>\n'
    '<li>功率半导体器件承受短路过流的能力远低于铜铁绕组同步机（通常仅 1.1—1.5 倍额定电流），无额外硬件与直流侧能量裕度就会触发限流保护。</li>\n'
    '<li>应先维持内部电压源相位；若全网均依赖外部锁相环追踪，一旦同步参考源占比跌破阈值，局部相位误差会相互放大导致全局失锁。</li>\n'
    '</ol>\n'
    '</details>\n'
    '</div>'
)
GOOD_REFS = (
    "#### 参考来源\n\n"
    "- [Grid-Forming Inverters for High-Renewable Power Systems (NLR, 2026-12-10)](https://www.nlr.gov/analysis/grid-forming(2026)-report)\n"
    "- [Energy System Integration (EASAC, 2026-09-15)](https://easac.eu/publications/details/energy-system-integration)\n"
)


def make_horizon_md(
    *,
    doc_title: str = "# 视野之外",
    title: str = "新能源并网后，电网为何失去机械惯量？",
    meta: str = "美国洛基山国家实验室（NLR） · 2026-12-10 · 工程技术报告 · ZPD 难度 L2（电网物理与长时储能）",
    explain: str = GOOD_EXPLAIN,
    body: str = f"#### 半导体开关的物理边界在哪？\n\n反问与案例拆解正文。\n\n{GOOD_SCENE}",
    refs: str = GOOD_REFS,
    quiz: str = GOOD_QUIZ,
    origin: str = "原文：[Grid-Forming Inverters for High-Renewable Power Systems (NLR)](https://www.nlr.gov/analysis/grid-forming(2026)-report)",
    trailing: str = "",
) -> str:
    return (
        f"{doc_title}\n\n"
        "2026年12月20日—12月23日 · 视野之外 · 认知拓展1篇 · 难度 L2\n\n"
        "## 认知拓展\n\n"
        f"### {title} {{#bh01}}\n\n"
        f'<p class="meta">{meta}</p>\n\n'
        f"{explain}\n\n{body}\n\n{refs}\n\n{quiz}\n\n{trailing}{origin}\n"
    )


@pytest.fixture()
def issue_dir(tmp_path):
    (tmp_path / "explain").mkdir()
    for name in ("bh01.jpg", "bh01-1.jpg", "f01.jpg", "s01.jpg"):
        Image.new("RGB", (60, 40), "#f8f5ee").save(tmp_path / "explain" / name)
    return tmp_path


def test_new_cross_disciplinary_sources_loaded_and_scoring_variants():
    institutions = {item.slug: item for item in load_institutions(ROOT / "config/institutions")}
    for slug in {"acatech", "easac", "espi", "nlr", "sfi", "breakthrough-institute"}:
        assert slug in institutions
        assert institutions[slug].batch == 1
    for slug in {"ebrc", "oecd-nea"}:
        assert slug in institutions
        assert institutions[slug].batch == 3

    topics = load_topics(ROOT / "config/topics.yaml")
    rules = load_priority_rules(ROOT / "config/priorities.yaml")
    for title in [
        "Grid-forming inverters for high-renewable power systems",
        "Grid forming inverters for power stability",
        "Grid\u2013forming inverters and long-duration storage",
        "高比例新能源电网中的构网型逆变器机理",
    ]:
        cand = ArticleCandidate(
            institution_slug="nlr",
            institution_name="National Laboratory of the Rockies",
            institution_type="national_laboratory",
            title=title,
            url="https://www.nlr.gov/analysis/grid-forming-2026",
            published_date="2026-12-10",
            content_type="report",
        )
        scored = score_candidate(cand, topics, rules)
        assert scored.priority in {"P0", "P1"}, title


def test_load_config_works_from_non_repo_cwd(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    institutions, topics, priorities = _load_config()
    assert len(institutions) >= 98
    assert topics and priorities


def test_strict_sti_boundary_comfort_zone_and_counterexamples(tmp_path):
    profile = load_cognitive_profile(ROOT / "config/reader_cognitive_profile.yaml")
    interests = load_research_interests(ROOT / "config/research_interests.yaml")
    topics = load_topics(ROOT / "config/topics.yaml")
    rules = load_priority_rules(ROOT / "config/priorities.yaml")

    # 5 个真实反例必须全部拦截（不得误入视野之外）
    bad_cases = [
        ArticleCandidate("ukri", "UKRI", "official", "Statement on trade union rights",
                         "https://www.ukri.org/statement-union", summary="UK Research and Innovation statement."),
        ArticleCandidate("brookings-cti", "Brookings", "think_tank", "Consumer spending on groceries for the holidays",
                         "https://example.org/groceries", summary="Household retail food spending survey."),
        ArticleCandidate("nesta", "Nesta", "think_tank", "The learning curve of home cooking",
                         "https://example.org/cooking", summary="Everyday kitchen skills and recipe habits."),
        ArticleCandidate("bis-research", "BIS", "think_tank", "Credit risk calibration for mortgage portfolios",
                         "https://example.org/mortgage", summary="Bank loan provisioning calibration."),
        ArticleCandidate("oecd-sti", "OECD", "intergovernmental", "AI adoption rates among office workers",
                         "https://example.org/ai-office", summary="Survey of how workers use AI chatbots at work."),
        ArticleCandidate("cset", "CSET", "think_tank", "Large language models for software engineering",
                         "https://example.org/llm-se", summary="Benchmarking LLMs on coding tasks."),
        ArticleCandidate("nber", "NBER", "think_tank", "Corporate basic research and university labs",
                         "https://example.org/cbr", summary="Firm investment in fundamental corporate basic research."),
        ArticleCandidate("nlr", "NLR", "national_laboratory", "Missing URL candidate",
                         "", summary="Grid-forming inverters."),
        ArticleCandidate("nlr", "NLR", "national_laboratory", "None fields safe check",
                         "not-a-url", summary=None, keywords=None, topic_tags=None),  # type: ignore[arg-type]
    ]
    for cand in bad_cases:
        scored = score_candidate(cand, topics, rules) if cand.summary is not None and cand.keywords is not None else cand
        match = evaluate_beyond_horizon_candidate(scored, profile, interests)
        assert not match.eligible, f"Should reject: {cand.title} -> {match.reason}"

    # 硬科技报告摘要偶提 pilot-scale / commercialization 不应被误杀
    good_hardtech = score_candidate(
        ArticleCandidate(
            "nlr", "NLR", "national_laboratory",
            "Grid-Forming Inverters and Long-Duration Energy Storage",
            "https://www.nlr.gov/analysis/grid-forming-2026",
            published_date="2026-12-15", content_type="report",
            summary="Engineering assessment of power electronics, pilot-scale demonstration and commercialization barriers.",
        ),
        topics, rules,
    )
    match_good = evaluate_beyond_horizon_candidate(good_hardtech, profile, interests)
    assert match_good.eligible and match_good.zpd_score >= 8


def test_tracking_params_sqlite_dedupe_calendar_window_and_bad_log(tmp_path):
    profile = load_cognitive_profile(ROOT / "config/reader_cognitive_profile.yaml")
    interests = load_research_interests(ROOT / "config/research_interests.yaml")
    topics = load_topics(ROOT / "config/topics.yaml")
    rules = load_priority_rules(ROOT / "config/priorities.yaml")

    # 畸形台账应显式报错，不能静默当空历史
    bad_log = tmp_path / "bad_log.yaml"
    bad_log.write_text("version: 1\nentries: {not: a_list}\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_learning_log(bad_log)

    # 合法台账：含动态难度反馈 + utm 跟踪参数去重 + 4 刊期冷却
    log_path = tmp_path / "log.yaml"
    log_path.write_text(
        yaml.safe_dump(
            {
                "version": 1,
                "current_difficulty": "L2",
                "entries": [
                    {
                        "date": "2026-12-17",
                        "title": "旧太空报告",
                        "url": "https://www.espi.eu/reports/already-covered/",
                        "domain_id": "space_earth_observation",
                        "difficulty": "L2",
                        "reader_feedback": "偏浅",
                    }
                ],
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    log = load_learning_log(log_path)
    assert log.recommended_difficulty("L2") == "L3"

    # SQLite 归档库去重
    db_path = tmp_path / "articles.sqlite"
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE articles (url TEXT, updated_at TEXT, published_date TEXT)")
    conn.execute("INSERT INTO articles VALUES ('https://en.acatech.de/publication/db-covered/', '2026-12-10', '2026-12-08')")
    conn.commit()
    conn.close()
    archived = load_archived_urls(db_path)

    cands = [
        # 带 utm 参数的已推 URL，应被去重
        ArticleCandidate("espi", "ESPI", "think_tank", "Already Covered With UTM",
                         "https://www.espi.eu/reports/already-covered?utm_campaign=news",
                         published_date="2026-12-15", content_type="report", summary="Earth observation study."),
        # SQLite 已收录 URL，应被去重
        ArticleCandidate("acatech", "acatech", "academy_of_engineering", "DB Covered Hydrogen",
                         "https://en.acatech.de/publication/db-covered/?fbclid=123",
                         published_date="2026-12-08", content_type="report", summary="Electrocatalysis and solid electrolyte."),
        # 超过自然 12 个月（2025-12-17 早于 2025-12-23），应被排除
        ArticleCandidate("acatech", "acatech", "academy_of_engineering", "Over 12 Months Old",
                         "https://en.acatech.de/publication/too-old/",
                         published_date="2025-12-17", content_type="report", summary="Superconductor materials."),
        # 正常近 30 天未冷却新报告
        ArticleCandidate("nlr", "NLR", "national_laboratory", "Grid-Forming Inverters 2026",
                         "https://www.nlr.gov/analysis/fresh-2026",
                         published_date="2026-12-18", content_type="report", summary="Power electronics and grid inertia."),
    ]
    scored = [score_candidate(c, topics, rules) for c in cands]
    csv_path, count = write_beyond_horizon_queue(
        tmp_path / "bh.csv", scored, "2026-12-23", profile,
        interests=interests, learning_log=log, archived_urls=archived,
    )
    assert count == 1
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows[0]["机构slug"] == "nlr"
    assert rows[0]["建议难度"] == "L3"


def test_render_beyond_horizon_hardened_guards(issue_dir):
    # 正例（包括带书名号标题 `# 《视野之外》` 也能识别，且带二选一条件的“你认为”不被误杀）
    empty_log = issue_dir / "empty_log.yaml"
    empty_log.write_text("version: 1\ncurrent_difficulty: L2\nentries: []\n", encoding="utf-8")
    empty_db = issue_dir / "empty.sqlite"
    _, html = render_issue.build(
        make_horizon_md(doc_title="# 《视野之外》"),
        issue_dir,
        issue_date="2026-12-23",
        src_name="2026-12-23_视野之外.md",
        log_path=empty_log,
        sqlite_path=empty_db,
    )
    assert "BEYOND THE HORIZON" in html and 'class="quiz-answers"' in html

    # 1) 同一地址 + #p1 / 末尾斜杠不能冒充两条独立来源
    dup_refs = (
        "#### 参考来源\n\n"
        "- [报告A（NLR，2026-12-10）](https://www.nlr.gov/analysis/grid-forming(2026)-report)\n"
        "- [报告A第1节（NLR，2026-12-10）](https://www.nlr.gov/analysis/grid-forming(2026)-report/#p1)\n"
    )
    with pytest.raises(SystemExit) as e:
        render_issue.build(make_horizon_md(refs=dup_refs), issue_dir, log_path=empty_log, sqlite_path=empty_db)
    assert "独立可核实参考来源链接不足" in str(e.value)

    # 2) 无效 URL (https:///abc) 被拦截
    bad_url_refs = GOOD_REFS + "- [坏链接（机构，2026）](https:///abc)\n"
    with pytest.raises(SystemExit) as e:
        render_issue.build(make_horizon_md(refs=bad_url_refs), issue_dir, log_path=empty_log, sqlite_path=empty_db)
    assert "无效 URL" in str(e.value)

    # 3) <details open> 默认展开被拦截
    open_quiz = GOOD_QUIZ.replace('<details class="quiz-answers">', '<details class="quiz-answers" open>')
    with pytest.raises(SystemExit) as e:
        render_issue.build(make_horizon_md(quiz=open_quiz), issue_dir, log_path=empty_log, sqlite_path=empty_db)
    assert "默认展开" in str(e.value)

    # 4) 空答案被拦截
    empty_ans = GOOD_QUIZ.replace(
        "<li>跟网型依赖锁相环追踪既有电网电压相位，频率突变时易滞后甚至脱网；构网型自主维持内部电压源相位与频率，可瞬时释放有功支撑惯量响应。</li>",
        "<li> </li>",
    )
    with pytest.raises(SystemExit) as e:
        render_issue.build(make_horizon_md(quiz=empty_ans), issue_dir, log_path=empty_log, sqlite_path=empty_db)
    assert "参考核对要点为空" in str(e.value)

    # 5) 检验区后跟正文被拦截
    with pytest.raises(SystemExit) as e:
        render_issue.build(make_horizon_md(trailing="多出来的一段正文。\n\n"), issue_dir, log_path=empty_log, sqlite_path=empty_db)
    assert "置于正文末尾" in str(e.value)

    # 6) 规程禁止的开放式问法全部拦截
    for open_q in [
        "未来我国新能源技术应该如何发展？",
        "请结合自身经验提出三条政策建议。",
        "试谈你对构网型逆变器发展前景的看法。",
    ]:
        bad_q = GOOD_QUIZ.replace(
            "当电网突发大型火电机组跳闸导致频率骤降时，跟网型逆变器与构网型逆变器在最初数十毫秒内的控制响应有何本质区别？",
            open_q,
        )
        with pytest.raises(SystemExit) as e:
            render_issue.build(make_horizon_md(quiz=bad_q), issue_dir, log_path=empty_log, sqlite_path=empty_db)
        assert "开放式空泛提问" in str(e.value), open_q

    # 7) 本地图片越界路径被拦截
    outside = issue_dir.parent / "secret.jpg"
    Image.new("RGB", (20, 20), "white").save(outside)
    traversal_md = make_horizon_md(explain=GOOD_EXPLAIN.replace("explain/bh01.jpg", "../secret.jpg"))
    with pytest.raises(SystemExit) as e:
        render_issue.build(traversal_md, issue_dir, log_path=empty_log, sqlite_path=empty_db)
    assert "目录之外" in str(e.value)

    # 8) 历史台账仅比对更早日期（未来期次不误杀旧刊重渲）；SQLite 历史记录同样拦截
    hist_log = issue_dir / "hist_log.yaml"
    hist_log.write_text(
        yaml.safe_dump(
            {
                "version": 1,
                "current_difficulty": "L2",
                "entries": [
                    {
                        "date": "2026-12-27",
                        "title": "未来一期",
                        "url": "https://www.nlr.gov/analysis/grid-forming(2026)-report?utm_source=x",
                        "domain_id": "grid_energy_storage",
                        "difficulty": "L2",
                    }
                ],
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    # 渲染 2026-12-23 不应被 2026-12-27 未来条目误拦
    render_issue.build(make_horizon_md(), issue_dir, issue_date="2026-12-23", log_path=hist_log, sqlite_path=empty_db)
    # 渲染 2026-12-30 则必须被 2026-12-27 拦下
    with pytest.raises(SystemExit) as e:
        render_issue.build(make_horizon_md(), issue_dir, issue_date="2026-12-30", log_path=hist_log, sqlite_path=empty_db)
    assert "历史学习记录重复" in str(e.value)

    # SQLite 已收录拦截
    hist_db = issue_dir / "hist.sqlite"
    conn = sqlite3.connect(hist_db)
    conn.execute("CREATE TABLE articles (url TEXT, updated_at TEXT, published_date TEXT)")
    conn.execute("INSERT INTO articles VALUES ('https://www.nlr.gov/analysis/grid-forming(2026)-report', '2026-12-20 14:00:00', '2026-12-10')")
    conn.commit()
    conn.close()
    with pytest.raises(SystemExit) as e:
        render_issue.build(make_horizon_md(), issue_dir, issue_date="2026-12-23", log_path=empty_log, sqlite_path=hist_db)
    assert "历史文章库" in str(e.value)


def test_desktop_toc_exact_date_isolation_and_wechat_stage_contract(issue_dir):
    feat_explain = GOOD_EXPLAIN.replace("explain/bh01.jpg", "explain/f01.jpg")
    sp_explain = GOOD_EXPLAIN.replace("explain/bh01.jpg", "explain/s01.jpg")
    main_md = (
        "# 国际科技智库周报\n\n"
        "2026年12月20日—12月23日 · 重点解读1篇 · 简讯1则 · 另有专报1篇 · 压轴《视野之外》1篇\n\n"
        '<div class="lead"><p class="lead-title">导语</p><p>本期概述。</p></div>\n\n'
        "## 本期要点\n\n- **重点结论**：关键数据。[详见](#f01)\n\n"
        "## 重点解读\n\n"
        "### 中美算力路线图测算 {#f01}\n\n"
        '<p class="meta">科技与治国方略中心（CTS） · 2026-12-21 · 研究报告</p>\n\n'
        f"{feat_explain}\n\n正文内容。\n\n"
        "原文：[CTS报告](https://techstatecraft.org/research/compute-2026)\n\n"
        "## 简讯 {#briefs}\n\n### 科技政策\n\n"
        "**欧盟发布聚变路线图**\n"
        '<span class="meta">欧盟JRC · 2026-12-21</span>\n'
        "简讯正文。[原文](https://joint-research-centre.ec.europa.eu/fusion-2026)\n"
    )
    special_md = (
        "# 企业基础研究专报\n\n2026年12月20日—12月23日 · 企业基础研究专报 · 1篇\n\n"
        "## 重点解读\n\n### 某企业实验室基础研究布局 {#s01}\n\n"
        '<p class="meta">研究机构 · 2026-12-21 · 研究报告</p>\n\n'
        f"{sp_explain}\n\n专报正文。\n\n"
        "原文：[专报原文](https://example.org/basic-research-2026)\n"
    )
    # 故意放入一个旧日期 2026-12-20 的同目录文件，确认不会串期
    (issue_dir / "2026-12-20_视野之外.md").write_text(
        make_horizon_md(title="旧期不该串入目录的标题"), encoding="utf-8",
    )
    issue_md_path = issue_dir / "2026-12-23_国际科技智库周报.md"
    special_md_path = issue_dir / "2026-12-23_企业基础研究专报.md"
    horizon_md_path = issue_dir / "2026-12-23_视野之外.md"
    issue_md_path.write_text(main_md, encoding="utf-8")
    special_md_path.write_text(special_md, encoding="utf-8")

    # 1) 缺失当期《视野之外》时，build_wechat 必须拒绝生成草稿清单
    proc_missing = subprocess.run(
        [sys.executable, str(ROOT / "scripts/weekly/build_wechat.py"), str(issue_md_path), str(issue_dir / "wechat_fail")],
        capture_output=True, text=True, check=False,
    )
    assert proc_missing.returncode != 0
    assert not (issue_dir / "wechat_fail" / "manifest.json").exists()

    # 2) 《视野之外》不合格时（如缺检验题），build_wechat 复用桌面守卫拦截，不得生成清单
    horizon_md_path.write_text(make_horizon_md(quiz=""), encoding="utf-8")
    proc_invalid = subprocess.run(
        [sys.executable, str(ROOT / "scripts/weekly/build_wechat.py"), str(issue_md_path), str(issue_dir / "wechat_bad")],
        capture_output=True, text=True, check=False,
    )
    assert proc_invalid.returncode != 0
    assert not (issue_dir / "wechat_bad" / "manifest.json").exists()

    # 3) 写入合规当期《视野之外》，检验精准日期匹配与完整公众号编排
    horizon_md_path.write_text(make_horizon_md(), encoding="utf-8")
    _, main_html = render_issue.build(main_md, issue_dir, issue_date="2026-12-23", src_name=issue_md_path.name)
    assert "2026-12-23_视野之外.html" in main_html
    assert "旧期不该串入目录的标题" not in main_html

    wechat_out = issue_dir / "wechat"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts/weekly/build_wechat.py"), str(issue_md_path), str(wechat_out)],
        capture_output=True, text=True, check=False,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    manifest = json.loads((wechat_out / "manifest.json").read_text(encoding="utf-8"))
    assert [a["slug"] for a in manifest["articles"]] == ["guide", "feature-02", "basic-research", "beyond-horizon"]

    bh_art = manifest["articles"][-1]
    assert bh_art["content_source_url"] == "https://www.nlr.gov/analysis/grid-forming(2026)-report"
    bh_html = (wechat_out / bh_art["content_html_file"]).read_text(encoding="utf-8")
    assert "<details" not in bh_html
    assert "先合上屏幕独立作答，再向下滑核对极简要点" in bh_html

    # 4) 离线直调真实 wechat_stage_issue.py 校验契约（validate_link_policy + prepare_body_links）
    stage_path = Path(r"C:\Users\WINDOWS\.codex\automations\automation-4\helpers\wechat_stage_issue.py")
    if stage_path.exists():
        import types
        helper_dir = str(stage_path.parent)
        sys.path.insert(0, helper_dir)
        injected_requests = "requests" not in sys.modules
        if injected_requests:
            fake_req = types.ModuleType("requests")
            fake_req.RequestException = Exception
            fake_req.Session = object
            sys.modules["requests"] = fake_req
        try:
            st_spec = importlib.util.spec_from_file_location("wechat_stage_issue", stage_path)
            st_mod = importlib.util.module_from_spec(st_spec)
            st_spec.loader.exec_module(st_mod)
            st_mod.validate_link_policy(manifest)
            bh_soup = BeautifulSoup(bh_html, "html.parser")
            refs = st_mod.prepare_body_links(bh_soup, bh_art, manifest["link_policy"])
            assert len(refs) >= 2
            assert "阅读原文" in bh_soup.get_text()
            assert "EASAC" in bh_soup.get_text()
        finally:
            if injected_requests:
                sys.modules.pop("requests", None)
            if helper_dir in sys.path:
                sys.path.remove(helper_dir)
