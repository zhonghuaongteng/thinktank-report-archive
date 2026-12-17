"""周报重点解读的守卫：每篇一个图解块、正文插画不超过四幅、不再用摘要导读，成品不做手机适配。"""
import importlib.util
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("render_issue", ROOT / "scripts/weekly/render_issue.py")
render_issue = importlib.util.module_from_spec(spec)
spec.loader.exec_module(render_issue)

GOOD = ('<div class="explain"><p class="explain-say">专业越容易被AI替代，第一年工资越低</p>'
        '<figure><img src="explain/a.jpg" alt="台阶上的毕业生"></figure>'
        '<ul><li class="no"><strong>读研没有补上。</strong>新硕士的工资同样受影响。</li>'
        '<li class="yes"><strong>换课有用。</strong>损失少约四分之一。</li>'
        '<li><strong>新生转向。</strong>高暴露专业新生少了7%。</li></ul>'
        '<p class="explain-src">达拉斯联邦储备银行 · 2026-11-24</p></div>')
SCENE = '<figure class="scene"><img src="explain/a.jpg" alt="两组企业对比"></figure>'
THIRD = '<li><strong>新生转向。</strong>高暴露专业新生少了7%。</li>'


def issue(block: str, body: str = "正文。") -> str:
    return ("# 国际科技智库周报\n\n2026年11月23日—29日 · 重点解读1篇\n\n## 重点解读\n\n"
            f"### 报告题目 {{#a}}\n\n{block}\n\n{body}\n")


@pytest.fixture()
def base(tmp_path):
    (tmp_path / "explain").mkdir()
    Image.new("RGB", (30, 20), "white").save(tmp_path / "explain" / "a.jpg")
    return tmp_path


def test_valid_feature_renders_without_mobile_adaptation(base):
    _, html = render_issue.build(issue(GOOD, SCENE * 4), base)
    assert 'class="explain"' in html and html.count('class="scene"') == 4
    assert "data:image/jpeg;base64," in html
    assert "@media" not in html and "viewport" not in html


@pytest.mark.parametrize("block, reason", [
    ('<div class="comic"><p class="comic-title">旧四格</p></div>', "四格插画"),
    ("", "有且只有一个"),
    (GOOD + GOOD, "有且只有一个"),
    (GOOD.replace("专业越容易被AI替代，第一年工资越低", "字" * 31), "超过 30 字"),
    (GOOD.replace(THIRD, ""), "三至五条"),
    (GOOD.replace("<ul>", "<ul><li>甲。</li><li>乙。</li><li>丙。</li>"), "三至五条"),
    (GOOD.replace("损失少约四分之一。", "损" * 60), "超过 60 字"),
    (GOOD.replace("</figure>", '<img src="explain/a.jpg" alt=""></figure>'), "只配一张"),
    (GOOD + '<div class="abstract"><span>摘要导读</span><p>旧写法。</p></div>', "摘要导读"),
])
def test_bad_explainer_stops_with_instructions(base, block, reason):
    with pytest.raises(SystemExit) as err:
        render_issue.build(issue(block), base)
    assert reason in str(err.value) and "写法：" in str(err.value)


@pytest.mark.parametrize("body, reason", [
    (SCENE * 5, "最多 4 幅"),
    ('<figure class="scene"><img src="explain/a.jpg" alt=""></figure>', "画面说明"),
])
def test_bad_scene_illustrations_stop(base, body, reason):
    with pytest.raises(SystemExit) as err:
        render_issue.build(issue(GOOD, body), base)
    assert reason in str(err.value)


@pytest.mark.parametrize("body", [
    "#### 先补背景：这件事从哪说起\n\n正文。",
    "#### 这篇论文没有证明什么\n\n正文。",
    "**局限。** 作者承认样本有限。",
])
def test_signpost_and_boundary_sections_stop(base, body):
    with pytest.raises(SystemExit) as err:
        render_issue.build(issue(GOOD, body), base)
    assert "提示性或边界性" in str(err.value)


def test_sample_issue_follows_the_feature_format():
    sample = ROOT / "briefs/weekly/样刊/样刊.md"
    _, html = render_issue.build(sample.read_text(encoding="utf-8"), sample.parent)
    assert html.count('class="explain"') == 1 and html.count('class="scene"') == 4


def academic_issue(title: str, n_feat: int, n_brief: int) -> str:
    feats = "".join(
        f"### 论文{i} {{#p{i}}}\n\n<p class=\"meta\">美国国家经济研究局工作论文3600{i} · 2026-11-30</p>\n\n{GOOD}\n\n正文。\n\n"
        for i in range(n_feat))
    briefs = "".join(
        f"**论文简讯{i}**\n<span class=\"meta\">美国国家经济研究局工作论文3601{i}</span>\n正文。[原文](https://www.nber.org/papers/w3601{i})\n\n"
        for i in range(n_brief))
    return f"# {title}\n\n2026年11月30日—12月6日\n\n## 重点解读\n\n{feats}## 简讯\n\n### 组\n\n{briefs}"


@pytest.mark.parametrize("n_feat, n_brief", [(2, 0), (0, 2)])
def test_too_many_academic_papers_stop(base, n_feat, n_brief):
    with pytest.raises(SystemExit) as err:
        render_issue.build(academic_issue("国际科技智库周报", n_feat, n_brief), base)
    assert "学术论文收得太多" in str(err.value)


def test_academic_limits_allow_few_and_exempt_basic_research_report(base):
    render_issue.build(academic_issue("国际科技智库周报", 1, 1), base)
    render_issue.build(academic_issue("企业基础研究专报", 3, 0), base)


def multi_feature_issue(title: str, specs: list[tuple[str, str, str]]) -> str:
    feats = "".join(
        f"### {ftitle} {{#f{i}}}\n\n<p class=\"meta\">{meta}</p>\n\n{GOOD}\n\n正文。{extra}\n\n"
        for i, (ftitle, meta, extra) in enumerate(specs, 1)
    )
    return f"# {title}\n\n2026年12月14日—17日 · 重点解读{len(specs)}篇\n\n## 本期要点\n\n- **要点**：摘要。[详见](#f1)\n\n## 重点解读\n\n{feats}"


def test_feature_count_cap_stops_over_three_and_exempts_special(base):
    four = [(f"报告{i}", f"机构{i} · 2026-12-17 · 研究报告", "") for i in range(1, 5)]
    with pytest.raises(SystemExit) as err:
        render_issue.build(multi_feature_issue("国际科技智库周报", four), base)
    assert "重点解读篇数过多" in str(err.value)
    render_issue.build(multi_feature_issue("企业基础研究专报", four), base)


def test_same_institution_allows_two_and_blocks_three(base):
    two = [
        ("八经济体产业政策支出比较", "美国战略与国际问题研究中心（CSIS） · 2026-12-08 · 研究报告", ""),
        ("中国生物技术创新提速与西方互依", "美国战略与国际问题研究中心（CSIS） · 2026-12-11 · 专题研究报告", ""),
    ]
    _, html = render_issue.build(multi_feature_issue("国际科技智库周报", two), base)
    assert "值得细读的发现" in html
    three = two + [("第三篇报告", "CSIS · 2026-12-12 · 报告", "")]
    with pytest.raises(SystemExit) as err:
        render_issue.build(multi_feature_issue("国际科技智库周报", three), base)
    assert "同一机构重点解读超过上限" in str(err.value)


@pytest.mark.parametrize("pub", ["Anthropic", "美国Anthropic", "OpenAI", "NVIDIA", "微软", "谷歌DeepMind"])
def test_single_company_self_report_blocked_from_features(base, pub):
    specs = [("研发提速越过两倍线，推迟下一代主预训练", f"{pub} · 2026-12-10 · 专项风险评估", "")]
    with pytest.raises(SystemExit) as err:
        render_issue.build(multi_feature_issue("国际科技智库周报", specs), base)
    assert "单一商业企业" in str(err.value)
    render_issue.build(multi_feature_issue("企业基础研究专报", specs), base)


def test_general_ai_usage_survey_blocked_while_strategic_ai_allowed(base):
    usage = [("经合组织62国调查：AI用得广，但仍用得浅", "经合组织（OECD） · 2026-12-11 · 政策调查报告", "")]
    with pytest.raises(SystemExit) as err:
        render_issue.build(multi_feature_issue("国际科技智库周报", usage), base)
    assert "使用率或普及率调查" in str(err.value)

    strategic = [
        ("中美AI算力净评估：量化全球算力分布", "科技与治国方略中心（CTS） · 2026-12-03 · 深度评估报告", ""),
        ("生成式AI时代，基金评审还能区分科学卓越吗", "研究之研究研究所（RoRI） · 2026-12-08 · 科技政策实证研究",
         " [原文](https://doi.org/10.1073/pnas.2623433123)"),
        ("另有一篇重磅工作论文", "美国国家经济研究局（NBER） · 2026-12-10 · 工作论文36099",
         " [原文](https://www.nber.org/papers/w36099)"),
    ]
    render_issue.build(multi_feature_issue("国际科技智库周报", strategic), base)


def test_build_wechat_parses_cross_year_and_both_point_headings():
    bw_spec = importlib.util.spec_from_file_location("build_wechat", ROOT / "scripts/weekly/build_wechat.py")
    build_wechat = importlib.util.module_from_spec(bw_spec)
    bw_spec.loader.exec_module(build_wechat)
    assert build_wechat.parse_window_label("2026年12月14日—17日 · 重点解读2篇") == ("2026-12-14", "12月14日—17日")
    assert build_wechat.parse_window_label("2026年11月30日—12月6日 · 重点解读3篇") == ("2026-11-30", "11月30日—12月6日")
    assert build_wechat.parse_window_label("2026年12月31日—2027年1月3日 · 重点解读2篇") == ("2026-12-31", "12月31日—2027年1月3日")
    parsed = build_wechat.split_issue("# 国际科技智库周报\n\n2026年12月14日—17日\n\n## 本期要点\n\n- 要点一\n\n## 简讯\n\n内容")
    assert "要点一" in parsed["points"]
    toc = build_wechat.build_toc_html(
        [{"title": "中美AI算力净评估", "body": '<p class="meta">CTS · 2026-12-03</p>'}],
        "\n### 算力与政策\n\n**欧盟聚变专利领先**\n<span class=\"meta\">JRC · 2026-12-03</span>\n正文。\n",
        [{"title": "美企基础研究下降", "body": ""}],
    )
    assert "本期目录" in toc and "中美AI算力净评估" in toc and "欧盟聚变专利领先" in toc and "末篇" in toc


def test_desktop_toc_lists_features_briefs_and_special(base):
    (base / "2026-12-17_企业基础研究专报.md").write_text(
        "# 企业基础研究专报\n\n2026年12月14日—17日\n\n## 重点解读\n\n### 企业基础研究样题 {#s1}\n\n正文。\n",
        encoding="utf-8",
    )
    md = (
        "# 国际科技智库周报\n\n2026年12月14日—17日 · 重点解读1篇\n\n"
        "<div class=\"lead\"><p class=\"lead-title\">导语</p><p>概述。</p></div>\n\n"
        "## 本期要点\n\n- **要点**：内容。[详见](#f1)\n\n"
        f"## 重点解读\n\n### 中美AI算力净评估 {{#f1}}\n\n<p class=\"meta\">CTS · 2026-12-03 · 研究报告</p>\n\n{GOOD}\n\n正文。\n\n"
        "## 简讯 {#briefs}\n\n### 科技政策\n\n**欧盟聚变生态报告**\n<span class=\"meta\">欧盟JRC · 2026-12-03</span>\n正文。\n"
    )
    _, html = render_issue.build(md, base)
    assert "本期目录" in html and "欧盟聚变生态报告" in html and "企业基础研究样题" in html
