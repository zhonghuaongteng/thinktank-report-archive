"""“视野之外”最近发展区（ZPD）画像读取、学习台账去重与候选识别。

严格守住“跳出日常舒适区，但仍在科技创新相关领域内”的边界：
- 仅从命中严格科技创新核心信号或 ZPD 跨学科硬科技领域的候选中筛选（排除纯经济/民生/劳工/机构名误触）；
- 仅对明确属于舒适区的核心研究对象硬排除（企业基础研究全篇排除；其余“明确重点”与舒适区高频词按标题精确排除，避免摘要中偶提试点/商业化误杀硬科技报告）；
- 统一复用 fetch.canonical_url 去除跟踪参数后，对照 state/beyond_horizon_log.yaml 与 state/articles.sqlite 双重防重并追踪 4 刊期子域冷却与 ZPD 动态难度。
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlsplit

import yaml

from .fetch import canonical_url
from .interests import ResearchInterest, match_research_interests
from .models import ArticleCandidate


CORE_STI_TOPICS = {"科技创新", "先进制造", "半导体"}
REPORT_LIKE_TYPES = {
    "report",
    "rand_report",
    "research_report",
    "policy_report",
    "brief",
    "paper",
    "external_publication",
    "official_strategy",
}
NOISE_TITLE_RE = re.compile(
    r"\b(podcast|webinar|event|livestream|newsletter|book talk|book launch|in the news|"
    r"trade union|statement on|welcomes postdoctoral|postdoctoral fellow)\b|"
    r"活动预告|播客|研讨会通知|新闻简报",
    re.I,
)
USAGE_SURVEY_RE = re.compile(
    r"(?:AI|A\.I\.|人工智能|生成式|大模型|ChatGPT|GenAI|LLM).{0,40}"
    r"(?:使用率|普及率|使用习惯|公众调查|受访成年人|adoption rates?|adoption is widespread|"
    r"chatbot usage|workplace usage|usage survey|workers? use|adults? use)|"
    r"(?:use|using|adoption)\s+(?:of\s+)?(?:generative\s+)?(?:AI|GenAI|ChatGPT)\s+(?:among|by)\s+"
    r"(?:office workers?|workers?|adults?|consumers?|employees?|students?)",
    re.I,
)
# 当没有命中具体 ZPD 硬科技领域、仅依赖主刊宽泛“科技创新”标签时，排除仅因机构名称含 Innovation 造成的误触。
ORG_NAME_INNOVATION_RE = re.compile(
    r"\b(?:UK Research and Innovation|Information Technology and Innovation Foundation|"
    r"Center for Technology Innovation|Ministry of Science[, ]+Technology and Innovation|"
    r"Department for Science[, ]+Innovation and Technology)\b",
    re.I,
)
CONCRETE_STI_SIGNAL_RE = re.compile(
    r"\b(?:technology|technologies|scientific|engineering|quantum|semiconductor|photonics|"
    r"biotech|biomanufacturing|fusion|nuclear|battery|batteries|grid|satellite|orbital|space|"
    r"materials?|robotics?|laser|microelectronics|metrology|synchrotron|genome|genomics|"
    r"neurotechnology|aerospace|hydrogen|geothermal|superconductor|catalyst|catalysis|"
    r"R&D|research infrastructure|laboratory|laboratories|patent|patents|scientific research)\b|"
    r"技术|科学|工程|量子|半导体|芯片|生物制造|核能|聚变|储能|电网|航天|卫星|新材料|机器人|仪器|计量|研发|专利",
    re.I,
)
VALID_FEEDBACK = {"偏浅", "适中", "偏深", ""}
DIFFICULTY_ORDER = ("L1", "L2", "L3")


@dataclass(frozen=True)
class ZpdDomain:
    id: str
    name: str
    why_zpd: str
    aliases: tuple[str, ...]
    anchor_sources: tuple[str, ...]


@dataclass(frozen=True)
class CognitiveProfile:
    default_difficulty: str
    preferred_days: int
    fallback_months: int
    domain_cooldown_issues: int
    comfort_suppress_terms: tuple[str, ...]
    domains: tuple[ZpdDomain, ...]


@dataclass(frozen=True)
class LearningLogEntry:
    date: str
    title: str
    url: str
    domain_id: str
    difficulty: str
    core_principles: tuple[str, ...] = ()
    reader_feedback: str = ""
    quiz_mastery: str = ""


@dataclass(frozen=True)
class LearningLog:
    current_difficulty: str
    entries: tuple[LearningLogEntry, ...]

    @property
    def seen_urls(self) -> set[str]:
        return {normalize_url(entry.url) for entry in self.entries if is_valid_http_url(entry.url)}

    def cooldown_domain_ids(self, cooldown_issues: int) -> set[str]:
        if cooldown_issues <= 0:
            return set()
        distinct_dates = sorted({entry.date for entry in self.entries if entry.date})
        recent_dates = set(distinct_dates[-cooldown_issues:])
        if not recent_dates:
            return {entry.domain_id for entry in self.entries[-cooldown_issues:] if entry.domain_id}
        return {entry.domain_id for entry in self.entries if entry.date in recent_dates and entry.domain_id}

    def recommended_difficulty(self, default_level: str = "L2") -> str:
        base = self.current_difficulty if self.current_difficulty in DIFFICULTY_ORDER else default_level
        if not self.entries:
            return base
        idx = DIFFICULTY_ORDER.index(base)
        last = self.entries[-1]
        if last.reader_feedback == "偏深":
            return DIFFICULTY_ORDER[max(0, idx - 1)]
        if last.reader_feedback == "偏浅":
            return DIFFICULTY_ORDER[min(len(DIFFICULTY_ORDER) - 1, idx + 1)]
        if len(self.entries) >= 2 and all(e.quiz_mastery == "3/3" for e in self.entries[-2:]):
            return DIFFICULTY_ORDER[min(len(DIFFICULTY_ORDER) - 1, idx + 1)]
        return base


@dataclass(frozen=True)
class BeyondHorizonMatch:
    eligible: bool
    zpd_score: int
    matched_domains: tuple[ZpdDomain, ...]
    matched_aliases: tuple[str, ...]
    in_cooldown: bool
    already_covered: bool
    reason: str


def is_valid_http_url(url: object) -> bool:
    if not isinstance(url, str):
        return False
    raw = url.strip()
    if not raw or re.search(r"[\s\x00-\x1f\x7f]", raw):
        return False
    try:
        parsed = urlsplit(raw)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            return False
        if parsed.username is not None or parsed.password is not None:
            return False
        _ = parsed.port
        return True
    except ValueError:
        return False


def normalize_url(url: str) -> str:
    if not is_valid_http_url(url):
        return ""
    return canonical_url(url)


def load_cognitive_profile(path: str | Path) -> CognitiveProfile:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(raw, dict):
        raise ValueError(f"Invalid cognitive profile YAML (expected mapping): {path}")
    time_window = raw.get("time_window") or {}
    comfort = raw.get("comfort_zone") or {}
    difficulty = raw.get("difficulty") or {}
    raw_domains = raw.get("zpd_domains") or []
    if not isinstance(raw_domains, list):
        raise ValueError(f"Invalid zpd_domains in {path}: expected list")
    domains = tuple(
        ZpdDomain(
            id=str(item["id"]),
            name=str(item["name"]),
            why_zpd=str(item.get("why_zpd") or ""),
            aliases=tuple(str(alias) for alias in (item.get("aliases") or []) if alias),
            anchor_sources=tuple(str(src) for src in (item.get("anchor_sources") or []) if src),
        )
        for item in raw_domains
    )
    return CognitiveProfile(
        default_difficulty=str(difficulty.get("default_level") or "L2"),
        preferred_days=int(time_window.get("preferred_days", 30)),
        fallback_months=int(time_window.get("fallback_months", 12)),
        domain_cooldown_issues=int(time_window.get("domain_cooldown_issues", 4)),
        comfort_suppress_terms=tuple(str(term) for term in (comfort.get("soft_suppress_terms") or []) if term),
        domains=domains,
    )


def load_learning_log(path: str | Path | None) -> LearningLog:
    if not path or not Path(path).exists():
        return LearningLog(current_difficulty="L2", entries=())
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8-sig"))
    if raw is None:
        return LearningLog(current_difficulty="L2", entries=())
    if not isinstance(raw, dict):
        raise ValueError(f"Invalid beyond_horizon_log YAML (expected mapping): {path}")
    raw_entries = raw.get("entries")
    if raw_entries is None:
        raw_entries = []
    if not isinstance(raw_entries, list):
        raise ValueError(f"Invalid 'entries' in {path}: expected list")
    entries: list[LearningLogEntry] = []
    for idx, item in enumerate(raw_entries):
        if not isinstance(item, dict):
            raise ValueError(f"Invalid entry #{idx} in {path}: expected mapping")
        url_val = item.get("url")
        url_str = url_val.strip() if isinstance(url_val, str) else ""
        fb_val = str(item.get("reader_feedback") or "").strip()
        if fb_val and fb_val not in VALID_FEEDBACK:
            raise ValueError(f"Unsupported reader_feedback {fb_val!r} in {path} (allowed: 偏浅/适中/偏深)")
        principles = item.get("core_principles") or []
        if not isinstance(principles, list):
            principles = [str(principles)]
        entries.append(
            LearningLogEntry(
                date=str(item.get("date") or "").strip(),
                title=str(item.get("title") or "").strip(),
                url=url_str,
                domain_id=str(item.get("domain_id") or "").strip(),
                difficulty=str(item.get("difficulty") or "").strip(),
                core_principles=tuple(str(p) for p in principles if p),
                reader_feedback=fb_val,
                quiz_mastery=str(item.get("quiz_mastery") or "").strip(),
            )
        )
    current = str(raw.get("current_difficulty") or "L2").strip()
    if current not in DIFFICULTY_ORDER:
        raise ValueError(f"Invalid current_difficulty {current!r} in {path} (allowed: L1/L2/L3)")
    return LearningLog(current_difficulty=current, entries=tuple(entries))


def load_archived_urls(sqlite_path: str | Path | None) -> set[str]:
    if not sqlite_path or not Path(sqlite_path).exists():
        return set()
    conn = sqlite3.connect(str(sqlite_path))
    try:
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='articles'"
        ).fetchone()
        if not exists:
            return set()
        return {
            normalize_url(row[0])
            for row in conn.execute("SELECT url FROM articles WHERE url IS NOT NULL AND url != ''")
            if is_valid_http_url(row[0])
        }
    finally:
        conn.close()


def _contains_term(text: str, term: str) -> bool:
    needle = re.sub(r"[\u2010-\u2015\u2212]", "-", term).casefold().strip()
    if not needle:
        return False
    if re.search(r"[\u4e00-\u9fff]", needle):
        return needle in text
    phrase = r"[\s-]+".join(re.escape(part) for part in re.split(r"[\s-]+", needle))
    return re.search(rf"(?<![a-z0-9]){phrase}(?![a-z0-9])", text) is not None


def _safe_str(value: object) -> str:
    return value if isinstance(value, str) else ""


def _safe_seq(value: object) -> list[str]:
    if not value or isinstance(value, (str, bytes)):
        return []
    return [item for item in value if isinstance(item, str) and item]


def evaluate_beyond_horizon_candidate(
    candidate: ArticleCandidate,
    profile: CognitiveProfile,
    interests: list[ResearchInterest] | None = None,
    learning_log: LearningLog | None = None,
    archived_urls: set[str] | None = None,
) -> BeyondHorizonMatch:
    """判断单条候选是否符合“科技创新相关 + 跳出日常舒适区”的视野之外候选池条件。"""
    if not is_valid_http_url(candidate.url):
        return BeyondHorizonMatch(False, 0, (), (), False, False, "缺少有效 http/https 原文链接")

    title = _safe_str(candidate.title)
    chinese_title = _safe_str(candidate.chinese_title)
    summary = _safe_str(candidate.summary)
    chinese_summary = _safe_str(candidate.chinese_summary)
    keywords = _safe_seq(candidate.keywords)
    subjects = _safe_seq(candidate.subjects)
    topic_tags = _safe_seq(candidate.topic_tags)

    title_pair = f"{title} {chinese_title}".strip()
    if NOISE_TITLE_RE.search(title_pair):
        return BeyondHorizonMatch(False, 0, (), (), False, False, "排除活动/播客/声明/人事简讯类噪声")

    raw_text = "\n".join((title, chinese_title, summary, chinese_summary, " ".join(keywords), " ".join(subjects)))
    if USAGE_SURVEY_RE.search(raw_text):
        return BeyondHorizonMatch(False, 0, (), (), False, False, "排除大众或职场一般性AI使用率调查")

    cleaned_for_sti = ORG_NAME_INNOVATION_RE.sub("", raw_text)
    normalized = re.sub(r"[\u2010-\u2015\u2212]", "-", cleaned_for_sti).casefold()
    title_norm = re.sub(r"[\u2010-\u2015\u2212]", "-", title_pair).casefold()

    matched_domains: list[ZpdDomain] = []
    matched_aliases: list[str] = []
    anchor_hit = False
    for domain in profile.domains:
        hits = [alias for alias in domain.aliases if _contains_term(normalized, alias)]
        if hits:
            matched_domains.append(domain)
            matched_aliases.extend(hits)
            if candidate.institution_slug in domain.anchor_sources:
                anchor_hit = True

    # 严格守住“必须与科技创新相关”底线：
    # 1) 命中具体 ZPD 硬科技拓展域；或
    # 2) 命中核心科技主题标签（科技创新/先进制造/半导体）且正文/标题存在实质科技信号（排除机构名误触）。
    has_core_sti_topic = bool(set(topic_tags) & CORE_STI_TOPICS) and bool(CONCRETE_STI_SIGNAL_RE.search(cleaned_for_sti))
    if not matched_domains and not has_core_sti_topic:
        return BeyondHorizonMatch(False, 0, (), (), False, False, "未命中科技创新或ZPD硬科技领域信号")

    # 舒适区过滤：
    # - 企业基础研究（已有独立专报）：全篇（标题或摘要）命中均排除；
    # - 其余“明确重点”兴趣：仅标题命中时排除，避免摘要中顺带提及 pilot-scale / commercialization 误杀硬科技报告；
    # - 舒适区高频词（大模型/出口管制/基金评审等）：标题命中时排除。
    full_interest_matches = match_research_interests(candidate, interests or [])
    for interest, _ in full_interest_matches:
        if interest.name == "企业基础研究":
            return BeyondHorizonMatch(
                False, 0, tuple(matched_domains), tuple(dict.fromkeys(matched_aliases)),
                False, False, "涉及企业基础研究，应无条件归入《企业基础研究专报》",
            )
    title_only_candidate = ArticleCandidate(
        institution_slug=candidate.institution_slug,
        institution_name=candidate.institution_name,
        institution_type=candidate.institution_type,
        title=title,
        url=candidate.url,
        chinese_title=chinese_title,
    )
    title_focus_matches = [
        interest.name
        for interest, _ in match_research_interests(title_only_candidate, interests or [])
        if interest.level == "明确重点"
    ]
    if title_focus_matches:
        return BeyondHorizonMatch(
            False, 0, tuple(matched_domains), tuple(dict.fromkeys(matched_aliases)),
            False, False, f"标题直击日常明确重点关注区（{'、'.join(title_focus_matches[:2])}），归主刊处理",
        )

    comfort_hits = [term for term in profile.comfort_suppress_terms if _contains_term(title_norm, term)]
    if comfort_hits:
        return BeyondHorizonMatch(
            False, 0, tuple(matched_domains), tuple(dict.fromkeys(matched_aliases)),
            False, False, f"标题直击日常高频舒适区（{'、'.join(comfort_hits[:2])}）",
        )

    norm_url = normalize_url(candidate.url)
    log_seen = learning_log.seen_urls if learning_log else set()
    already_covered = bool(norm_url and (norm_url in log_seen or norm_url in (archived_urls or set())))
    cooldown_ids = learning_log.cooldown_domain_ids(profile.domain_cooldown_issues) if learning_log else set()
    # 主子域（首个命中子域）处于冷却期即视为冷却，避免靠次要跨界词绕过冷却期
    in_cooldown = bool(matched_domains) and (matched_domains[0].id in cooldown_ids)

    score = 0
    if matched_domains:
        score += 5 + min(len(set(matched_aliases)), 4)
    elif has_core_sti_topic:
        score += 3
    if anchor_hit:
        score += 2
    if candidate.content_type in REPORT_LIKE_TYPES:
        score += 2
    if _safe_str(candidate.pdf_url):
        score += 1
    if candidate.priority in {"P0", "P1"}:
        score += 2
    elif candidate.priority == "P2":
        score += 1
    if in_cooldown:
        score -= 3
    if already_covered:
        score = 0

    reason_parts: list[str] = []
    if matched_domains:
        reason_parts.append("命中ZPD硬科技拓展域：" + "、".join(d.name for d in matched_domains[:2]))
    else:
        reason_parts.append("科技创新开放发现（未命中熟悉关注词）")
    if anchor_hit:
        reason_parts.append("来自跨学科硬科技锚定机构")
    if in_cooldown:
        reason_parts.append(f"主子域处于近{profile.domain_cooldown_issues}期冷却期（非必要不选）")
    if already_covered:
        reason_parts.append("已收录于往期主刊或学习记录")

    return BeyondHorizonMatch(
        eligible=not already_covered,
        zpd_score=score,
        matched_domains=tuple(matched_domains),
        matched_aliases=tuple(dict.fromkeys(matched_aliases)),
        in_cooldown=in_cooldown,
        already_covered=already_covered,
        reason="；".join(reason_parts),
    )
