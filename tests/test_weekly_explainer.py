"""周报图解的守卫：每篇重点必须有一个让人一眼看懂的图解，成品不做手机适配。"""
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
        '<li class="yes"><strong>换课有用。</strong>损失少约四分之一。</li></ul>'
        '<p class="explain-src">达拉斯联邦储备银行 · 2026-11-24</p></div>')


def issue(block: str) -> str:
    return f"# 国际科技智库周报\n\n2026年11月23日—29日 · 重点解读1篇\n\n## 重点解读\n\n### 报告题目 {{#a}}\n\n{block}\n\n正文。\n"


@pytest.fixture()
def base(tmp_path):
    (tmp_path / "explain").mkdir()
    Image.new("RGB", (30, 20), "white").save(tmp_path / "explain" / "a.jpg")
    return tmp_path


def test_valid_explainer_renders_without_mobile_adaptation(base):
    _, html = render_issue.build(issue(GOOD), base)
    assert 'class="explain"' in html and "data:image/jpeg;base64," in html
    assert "@media" not in html and "viewport" not in html


@pytest.mark.parametrize("block, reason", [
    ('<div class="comic"><p class="comic-title">旧四格</p></div>', "四格插画"),
    ("", "有且只有一个"),
    (GOOD + GOOD, "有且只有一个"),
    (GOOD.replace("专业越容易被AI替代，第一年工资越低", "字" * 31), "超过 30 字"),
    (GOOD.replace("<ul>", "<ul><li>甲。</li><li>乙。</li>"), "两至三条"),
    (GOOD.replace("损失少约四分之一。", "损" * 50), "超过 50 字"),
    (GOOD.replace("</figure>", '<img src="explain/a.jpg" alt=""></figure>'), "只配一张"),
])
def test_bad_explainer_stops_with_instructions(base, block, reason):
    with pytest.raises(SystemExit) as err:
        render_issue.build(issue(block), base)
    assert reason in str(err.value) and "写法：" in str(err.value)


def test_sample_issue_follows_the_explainer_format():
    sample = ROOT / "briefs/weekly/2026/2026-11-29/2026-11-29_国际科技智库周报.md"
    _, html = render_issue.build(sample.read_text(encoding="utf-8"), sample.parent)
    assert html.count('class="explain"') == 5
