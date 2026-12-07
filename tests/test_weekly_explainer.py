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
