from __future__ import annotations

import calendar
import csv
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

from .models import ArticleCandidate, Institution
from .interests import ResearchInterest, match_research_interests
from .beyond_horizon import (
    CognitiveProfile,
    LearningLog,
    evaluate_beyond_horizon_candidate,
)


AUDIT_FIELDS = [
    "机构slug",
    "机构",
    "来源分组",
    "候选状态",
    "候选数",
    "P0/P1数",
    "缺日期数",
    "缺摘要数",
    "缺作者数",
    "PDF线索数",
    "PDF可访问数",
    "详情成功数",
    "详情失败数",
    "近7日候选数",
    "近7日P0/P1数",
    "近7日可入选数",
]


def _within_window(value: str, run_date: date, lookback_days: int) -> bool:
    try:
        published = date.fromisoformat((value or "")[:10])
    except ValueError:
        return False
    return run_date - timedelta(days=max(1, lookback_days) - 1) <= published <= run_date


def audit_rows(
    candidates: list[ArticleCandidate],
    run_date: str | None = None,
    lookback_days: int = 7,
    institutions: list[Institution] | None = None,
) -> list[dict[str, str]]:
    current = date.fromisoformat(run_date) if run_date else date.today()
    grouped: dict[str, list[ArticleCandidate]] = defaultdict(list)
    for item in candidates:
        grouped[item.institution_slug].append(item)
    configured = {item.slug: item for item in institutions or []}
    for slug in configured:
        grouped.setdefault(slug, [])

    rows: list[dict[str, str]] = []
    for slug in sorted(grouped):
        items = grouped[slug]
        recent = [item for item in items if _within_window(item.published_date, current, lookback_days)]
        rows.append(
            {
                "机构slug": slug,
                "机构": configured[slug].name if slug in configured else items[0].institution_name,
                "来源分组": configured[slug].source_group if slug in configured else items[0].source_group,
                "候选状态": "有候选" if items else "零候选（需核验入口，不等于无发布）",
                "候选数": str(len(items)),
                "P0/P1数": str(sum(1 for item in items if item.priority in {"P0", "P1"})),
                "缺日期数": str(sum(1 for item in items if not item.published_date)),
                "缺摘要数": str(sum(1 for item in items if not item.summary and not item.chinese_summary)),
                "缺作者数": str(sum(1 for item in items if not item.authors)),
                "PDF线索数": str(sum(1 for item in items if item.pdf_url)),
                "PDF可访问数": str(sum(1 for item in items if item.pdf_status.startswith("200"))),
                "详情成功数": str(sum(1 for item in items if item.fetch_status == "detail_ok")),
                "详情失败数": str(sum(1 for item in items if item.fetch_status.startswith("detail_error"))),
                "近7日候选数": str(len(recent)),
                "近7日P0/P1数": str(sum(1 for item in recent if item.priority in {"P0", "P1"})),
                "近7日可入选数": str(
                    sum(
                        1
                        for item in recent
                        if item.priority in {"P0", "P1"}
                        and item.fetch_status == "detail_ok"
                    )
                ),
            }
        )
    return rows


def write_audit_report(
    path: str | Path,
    candidates: list[ArticleCandidate],
    run_date: str | None = None,
    lookback_days: int = 7,
    institutions: list[Institution] | None = None,
) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=AUDIT_FIELDS)
        writer.writeheader()
        writer.writerows(audit_rows(candidates, run_date=run_date, lookback_days=lookback_days, institutions=institutions))
    return path


def write_editorial_review_queue(
    path: str | Path, candidates: list[ArticleCandidate], run_date: str,
    lookback_days: int = 7, interests: list[ResearchInterest] | None = None,
) -> Path:
    """Keep dated and date-unverified candidates from every source before filters; never archive."""
    current = date.fromisoformat(run_date)
    fields = ["机构slug", "标题", "URL", "发布日期", "原始优先级", "原始得分", "详情状态", "公开摘要",
              "发现线索", "研究关注层级", "研究关注主题", "命中检索词", "复核状态", "采纳理由及原文定位"]
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for item in candidates:
            matches = match_research_interests(item, interests or [])
            broad_source = item.source_group in {"innovation_economy", "enterprise_research"}
            try:
                date.fromisoformat((item.published_date or "")[:10])
                precise_date = True
            except ValueError:
                precise_date = False
            if (
                item.fetch_status != "detail_error:antibot"
                and precise_date
                and not _within_window(item.published_date, current, lookback_days)
            ):
                continue
            writer.writerow(dict(zip(fields, [item.institution_slug, item.title, item.url, item.published_date,
                item.priority, item.score, item.fetch_status, item.summary[:800],
                "；".join((["经济与企业来源"] if broad_source else []) + (["研究关注词待复核"] if matches else ["开放发现：未命中现有关注词"])),
                "；".join(dict.fromkeys(interest.level for interest, _ in matches)),
                "；".join(interest.name for interest, _ in matches),
                "；".join(dict.fromkeys(alias for _, hits in matches for alias in hits)),
                "待原文复核" if precise_date else "待核首次发布日期", ""])))
    return path


def _subtract_months(current: date, months: int) -> date:
    total = current.year * 12 + (current.month - 1) - max(1, months)
    year, month_zero = divmod(total, 12)
    month = month_zero + 1
    day = min(current.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def write_beyond_horizon_queue(
    path: str | Path,
    candidates: list[ArticleCandidate],
    run_date: str,
    profile: CognitiveProfile,
    interests: list[ResearchInterest] | None = None,
    learning_log: LearningLog | None = None,
    archived_urls: set[str] | None = None,
    lookback_days: int | None = None,
) -> tuple[Path, int]:
    """Export S&T-related candidates outside the reader's comfort zone for ZPD selection."""
    current = date.fromisoformat(run_date)
    fallback_start = (
        current - timedelta(days=max(1, lookback_days) - 1)
        if lookback_days is not None
        else _subtract_months(current, profile.fallback_months)
    )
    target_diff = learning_log.recommended_difficulty(profile.default_difficulty) if learning_log else profile.default_difficulty
    fields = [
        "ZPD排序分",
        "建议难度",
        "窗口分档",
        "机构slug",
        "标题",
        "URL",
        "发布日期",
        "原始优先级",
        "所属ZPD拓展域",
        "命中ZPD词",
        "冷却状态",
        "详情状态",
        "PDF线索",
        "公开摘要",
        "推荐理由",
    ]
    ranked: list[tuple[tuple, list[str]]] = []
    for item in candidates:
        match = evaluate_beyond_horizon_candidate(
            item,
            profile,
            interests=interests,
            learning_log=learning_log,
            archived_urls=archived_urls,
        )
        if not match.eligible:
            continue
        pub_raw = item.published_date if isinstance(item.published_date, str) else ""
        try:
            published = date.fromisoformat(pub_raw[:10])
            precise_date = True
        except ValueError:
            published = None
            precise_date = False
        if precise_date and published is not None:
            if published > current or published < fallback_start:
                continue
            is_preferred = _within_window(pub_raw, current, profile.preferred_days)
            window_bucket = f"优先窗口（近{profile.preferred_days}天）" if is_preferred else f"回溯窗口（近{profile.fallback_months}个月）"
        else:
            is_preferred = False
            window_bucket = "待核首次发布日期"

        sort_key = (
            1 if not match.in_cooldown else 0,
            1 if is_preferred else 0,
            match.zpd_score,
            pub_raw,
            item.institution_slug,
            item.title or "",
        )
        summary_str = item.summary[:800] if isinstance(item.summary, str) else ""
        row = [
            str(match.zpd_score),
            target_diff,
            window_bucket,
            item.institution_slug,
            item.title or "",
            item.url or "",
            pub_raw,
            item.priority,
            "；".join(dom.name for dom in match.matched_domains),
            "；".join(match.matched_aliases[:6]),
            f"冷却期内（近{profile.domain_cooldown_issues}期已推同域）" if match.in_cooldown else "可选",
            item.fetch_status,
            item.pdf_url or "",
            summary_str,
            match.reason,
        ]
        ranked.append((sort_key, row))

    ranked.sort(key=lambda pair: pair[0], reverse=True)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(fields)
        for _, row in ranked:
            writer.writerow(row)
    return path, len(ranked)
