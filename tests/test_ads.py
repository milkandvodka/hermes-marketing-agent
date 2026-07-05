from datetime import UTC, datetime, timedelta

from cwt_marketing.apify_service import (
    ad_niche_terms,
    is_in_lookback,
    normalize_meta_ad,
    score_ad,
)
from cwt_marketing.config import Settings


def test_normalizes_nested_meta_actor_schema() -> None:
    raw = {
        "metadata": {"ad_archive_id": "ad-123", "page_name": "Example Broker"},
        "ad_content": {
            "body": "Stop guessing where to enter.",
            "title": "A clearer trading plan",
            "cta_text": "Learn More",
            "link_url": "https://example.com",
            "images": ["https://cdn.example/ad.jpg"],
            "videos": [],
        },
        "timing": {"start_date": "2026-06-20T00:00:00Z", "end_date": None},
        "performance": {"impressions": 250000, "spend": 12000},
        "distribution": {"publisher_platform": ["FACEBOOK", "INSTAGRAM"]},
        "status": {"is_active": True},
        "collation_count": 3,
    }

    ad = normalize_meta_ad(raw)

    assert ad.ad_id == "ad-123"
    assert ad.advertiser == "Example Broker"
    assert ad.is_active is True
    assert ad.impressions == 250000
    assert ad.platforms == ["FACEBOOK", "INSTAGRAM"]
    assert ad.creative_urls == ["https://cdn.example/ad.jpg"]


def test_ad_score_has_auditable_evidence_and_is_bounded() -> None:
    now = datetime(2026, 7, 5, tzinfo=UTC)
    ad = normalize_meta_ad(
        {
            "adArchiveId": "1",
            "body": "Body",
            "title": "Title",
            "ctaText": "Learn",
            "startDateFormatted": (now - timedelta(days=20)).isoformat(),
            "isActive": True,
            "collationCount": 5,
        }
    )

    result = score_ad(ad, Settings().project.marketing.ad_scoring, now=now)

    assert 0 < result.success_score <= 100
    assert any("currently active" in evidence for evidence in result.score_evidence)
    assert any("creative completeness" in evidence for evidence in result.score_evidence)


def test_normalizes_curious_coder_actor_schema() -> None:
    raw = {
        "ad_archive_id": "curious-1",
        "page_name": "Trading Educator",
        "start_date": 1782864000,
        "is_active": True,
        "publisher_platform": ["FACEBOOK", "INSTAGRAM"],
        "collation_count": 2,
        "snapshot": {
            "body": {"text": "A structured market briefing."},
            "cta_text": "LEARN_MORE",
            "link_url": "https://example.com/briefing",
            "images": [{"original_image_url": "https://cdn.example/creative.jpg"}],
            "videos": [],
        },
    }

    ad = normalize_meta_ad(raw)

    assert ad.advertiser == "Trading Educator"
    assert ad.started_at is not None
    assert ad.is_active is True
    assert ad.cta == "LEARN_MORE"
    assert ad.creative_urls == ["https://cdn.example/creative.jpg"]


def test_active_old_ad_is_in_lookback_but_inactive_old_ad_is_not() -> None:
    now = datetime(2026, 7, 5, tzinfo=UTC)
    active = normalize_meta_ad(
        {
            "adArchiveId": "active",
            "startDate": int((now - timedelta(days=90)).timestamp()),
            "isActive": True,
        }
    )
    inactive = normalize_meta_ad(
        {
            "adArchiveId": "inactive",
            "startDate": int((now - timedelta(days=90)).timestamp()),
            "isActive": False,
        }
    )

    assert is_in_lookback(active, 30, now=now)
    assert not is_in_lookback(inactive, 30, now=now)


def test_ad_niche_terms_reject_unrelated_trade_show_matches() -> None:
    relevant = normalize_meta_ad({"adArchiveId": "1", "body": "Market analysis for stock traders"})
    irrelevant = normalize_meta_ad(
        {"adArchiveId": "2", "body": "Meet our team at the annual trade show"}
    )

    terms = Settings().project.marketing.trading_niche_terms
    matches = ad_niche_terms(relevant, terms)
    assert "stock trader" in matches
    assert "market analysis" in matches
    assert ad_niche_terms(irrelevant, terms) == []
