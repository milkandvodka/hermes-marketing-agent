from __future__ import annotations

import math
import re
import time
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

from apify_client import ApifyClient

from .config import AdScoringConfig, InfluencerScoringConfig, Settings
from .models import AdRecord, InfluencerRecord


def _first(data: Mapping[str, Any], *paths: str, default: Any = None) -> Any:
    for path in paths:
        value: Any = data
        for part in path.split("."):
            if isinstance(value, Mapping) and part in value:
                value = value[part]
            elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
                value = value[int(part)]
            else:
                value = None
                break
        if value not in (None, "", []):
            return value
    return default


def _number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    match = re.search(r"-?[\d,.]+", str(value))
    if not match:
        return None
    try:
        return float(match.group().replace(",", ""))
    except ValueError:
        return None


def _integer(value: Any) -> int:
    parsed = _number(value)
    return int(parsed or 0)


def _date(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=UTC)
    text = str(value).replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    except ValueError:
        return None


def _unique(values: Iterable[Any]) -> list[str]:
    return list(dict.fromkeys(str(value) for value in values if value))


def normalize_meta_ad(item: Mapping[str, Any]) -> AdRecord:
    content = item.get("ad_content") if isinstance(item.get("ad_content"), Mapping) else {}

    images = _first(content, "images", default=[]) or _first(item, "snapshot.images", default=[])
    videos = _first(content, "videos", default=[]) or _first(item, "snapshot.videos", default=[])
    creative_urls: list[str] = []
    for entry in (
        [*images, *videos] if isinstance(images, list) and isinstance(videos, list) else []
    ):
        if isinstance(entry, Mapping):
            url = _first(
                entry,
                "url",
                "original_image_url",
                "resized_image_url",
                "video_hd_url",
                "video_sd_url",
            )
        else:
            url = entry
        if url:
            creative_urls.append(str(url))

    ad_id = str(
        _first(
            item,
            "metadata.ad_archive_id",
            "ad_archive_id",
            "adArchiveID",
            "adArchiveId",
            "ad_id",
            default="unknown",
        )
    )
    active_value = _first(item, "status.is_active", "isActive", "is_active", default=False)
    platforms = _first(
        item,
        "distribution.publisher_platform",
        "publisherPlatform",
        "publisher_platform",
        default=[],
    )
    if isinstance(platforms, str):
        platforms = [platforms]

    return AdRecord(
        ad_id=ad_id,
        advertiser=str(
            _first(
                item,
                "metadata.page_name",
                "pageName",
                "page_name",
                "snapshot.page_name",
                "advertiser",
                default="Unknown",
            )
        ),
        body=str(_first(item, "ad_content.body", "body", "snapshot.body.text", default="")),
        headline=str(_first(item, "ad_content.title", "title", "snapshot.title", default="")),
        cta=str(
            _first(
                item,
                "ad_content.cta_text",
                "ctaText",
                "snapshot.cta_text",
                "callToAction",
                default="",
            )
        ),
        landing_url=str(
            _first(item, "ad_content.link_url", "linkUrl", "snapshot.link_url", default="")
        ),
        creative_urls=_unique(creative_urls),
        platforms=_unique(platforms),
        started_at=_date(
            _first(item, "timing.start_date", "startDateFormatted", "startDate", "start_date")
        ),
        ended_at=_date(_first(item, "timing.end_date", "endDateFormatted", "endDate", "end_date")),
        is_active=bool(active_value),
        impressions=_number(
            _first(
                item,
                "performance.impressions",
                "performance.total_impressions",
                "impressions_with_index.impressions_text",
            )
        ),
        spend=_number(_first(item, "performance.spend", "performance.total_spend", "spend")),
        reach=_number(
            _first(item, "performance.reach_estimate", "performance.reach", "reach_estimate")
        ),
        variant_count=max(
            1, _integer(_first(item, "collation_count", "collationCount", default=1))
        ),
        source_url=str(_first(item, "adLibraryUrl", "inputUrl", "source_url", default="")),
        raw=dict(item),
    )


def score_ad(
    ad: AdRecord,
    scoring: AdScoringConfig,
    now: datetime | None = None,
) -> AdRecord:
    """Rank ads using only observable proxies, never invented conversion data."""
    now = now or datetime.now(UTC)
    score = 0.0
    evidence: list[str] = []

    if ad.is_active:
        score += scoring.active_points
        evidence.append(f"currently active (+{scoring.active_points:g})")
    if ad.niche_terms:
        niche_points = min(
            scoring.niche_points_cap,
            len(ad.niche_terms) * scoring.niche_term_points,
        )
        score += niche_points
        evidence.append(
            f"configured niche relevance: {', '.join(ad.niche_terms)} (+{niche_points:g})"
        )
    if ad.started_at:
        age_days = max(0, (now - ad.started_at).days)
        longevity = (
            min(age_days, scoring.longevity_days_cap)
            / scoring.longevity_days_cap
            * scoring.longevity_points_cap
        )
        score += longevity
        evidence.append(f"active-history proxy: {age_days} days (+{longevity:.1f})")
    if ad.impressions and ad.impressions > 0:
        points = min(
            scoring.impressions_points_cap,
            math.log10(ad.impressions + 1) * scoring.impressions_multiplier,
        )
        score += points
        evidence.append(f"reported impressions {ad.impressions:g} (+{points:.1f})")
    if ad.spend and ad.spend > 0:
        points = min(
            scoring.spend_points_cap,
            math.log10(ad.spend + 1) * scoring.spend_multiplier,
        )
        score += points
        evidence.append(f"reported spend {ad.spend:g} (+{points:.1f})")
    variant_points = min(
        scoring.variant_points_cap,
        max(0, ad.variant_count - 1) * scoring.variant_points,
    )
    if variant_points:
        score += variant_points
        evidence.append(f"{ad.variant_count} creative variants (+{variant_points:.1f})")
    completeness = sum(bool(value) for value in (ad.body, ad.headline, ad.cta, ad.creative_urls))
    completeness_points = completeness * scoring.completeness_points
    score += completeness_points
    evidence.append(f"creative completeness {completeness}/4 (+{completeness_points:.1f})")

    ad.success_score = round(min(score, scoring.total_points_cap), 2)
    ad.score_evidence = evidence
    return ad


def is_in_lookback(ad: AdRecord, days: int, now: datetime | None = None) -> bool:
    now = now or datetime.now(UTC)
    cutoff = now - timedelta(days=days)
    if ad.started_at and ad.started_at >= cutoff:
        return True
    if ad.ended_at and ad.ended_at >= cutoff:
        return True
    return ad.is_active and (not ad.started_at or ad.started_at <= now)


def ad_niche_terms(ad: AdRecord, terms: list[str]) -> list[str]:
    text = f"{ad.advertiser} {ad.headline} {ad.body} {ad.landing_url}".lower()
    return [term for term in terms if re.search(rf"\b{re.escape(term.lower())}", text)]


class ApifyService:
    def __init__(self, settings: Settings, client: ApifyClient | None = None):
        self.settings = settings
        self.client = client or ApifyClient(settings.require_apify_token())

    def run_actor(self, actor_id: str, run_input: dict[str, Any]) -> list[dict[str, Any]]:
        run = self.client.actor(actor_id).start(run_input=run_input)
        run_id = run["id"]
        deadline = time.monotonic() + self.settings.project.apify.run_timeout_seconds
        terminal_statuses = {"SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"}
        while run.get("status") not in terminal_statuses and time.monotonic() < deadline:
            time.sleep(self.settings.project.apify.poll_interval_seconds)
            run = self.client.run(run_id).get()
        if run.get("status") not in terminal_statuses:
            raise TimeoutError(
                f"Apify actor {actor_id} is still running after the configured timeout; "
                f"run id: {run_id}"
            )
        if run.get("status") != "SUCCEEDED":
            raise RuntimeError(
                f"Apify actor {actor_id} ended with status {run.get('status')}; run id: {run_id}"
            )
        dataset_id = run.get("defaultDatasetId")
        if not dataset_id:
            raise RuntimeError(f"Apify actor {actor_id} completed without a dataset")
        items = [dict(item) for item in self.client.dataset(dataset_id).iterate_items()]
        if items and len(items) == 1 and set(items[0]) == {"error"}:
            raise RuntimeError(f"Apify actor {actor_id} returned an error: {items[0]['error']}")
        if items:
            return items
        store_id = run.get("defaultKeyValueStoreId")
        if not store_id:
            return []
        output = self.client.key_value_store(store_id).get_record("OUTPUT")
        value = (output or {}).get("value", {})
        data = value.get("data", {}) if isinstance(value, Mapping) else {}
        ads = data.get("ads", []) if isinstance(data, Mapping) else []
        return [dict(item) for item in ads if isinstance(item, Mapping)]

    def search_meta_ads(
        self, keywords: list[str], max_results: int | None = None
    ) -> list[AdRecord]:
        limit = max_results or self.settings.project.marketing.max_results_per_query
        ads: dict[str, AdRecord] = {}
        actor = self.settings.project.apify.meta_ads
        actor_id = actor.actor_id
        if actor.adapter == "facebook_ads_library_urls":
            options = actor.options
            minimum_batch_size = int(options["minimum_batch_size"])
            actor_limit = max(minimum_batch_size, limit)
            urls = []
            for keyword in keywords:
                query = urlencode(
                    {
                        "active_status": options["active_status"],
                        "ad_type": options["ad_type"],
                        "country": self.settings.project.marketing.default_country,
                        "q": keyword,
                        "search_type": options["search_type"],
                        "media_type": options["media_type"],
                    }
                )
                urls.append({"url": f"https://www.facebook.com/ads/library/?{query}"})
            batches = [
                self.run_actor(
                    actor_id,
                    {
                        "urls": urls,
                        "count": max(minimum_batch_size, limit * len(urls)),
                        "limitPerSource": actor_limit,
                        "scrapeAdDetails": options["scrape_ad_details"],
                        "scrapePageAds.period": options["period"],
                        "scrapePageAds.activeStatus": options["active_status"],
                        "scrapePageAds.sortBy": options["sort_by"],
                        "scrapePageAds.countryCode": (
                            self.settings.project.marketing.default_country
                        ),
                    },
                )
            ]
        else:
            batches = [
                self.run_actor(
                    actor_id,
                    {
                        "keyword": keyword,
                        "pageId": None,
                        "adLibraryUrl": None,
                        "maxResults": limit,
                        "sortBy": "total_impressions",
                    },
                )
                for keyword in keywords
            ]
        for items in batches:
            for item in items:
                candidates = (
                    item.get("data", {}).get("ads")
                    if isinstance(item.get("data"), Mapping)
                    else None
                )
                for raw in candidates if isinstance(candidates, list) else [item]:
                    ad = normalize_meta_ad(raw)
                    ad.niche_terms = ad_niche_terms(
                        ad, self.settings.project.marketing.trading_niche_terms
                    )
                    if not ad.niche_terms:
                        continue
                    ad = score_ad(ad, self.settings.project.marketing.ad_scoring)
                    if is_in_lookback(ad, self.settings.project.marketing.ad_lookback_days):
                        ads[ad.ad_id] = ad
        result_limit = limit * len(keywords)
        return sorted(ads.values(), key=lambda record: record.success_score, reverse=True)[
            :result_limit
        ]

    def discover_influencers(
        self, queries: list[str], max_results: int | None = None
    ) -> list[InfluencerRecord]:
        limit = max_results or self.settings.project.marketing.max_results_per_query
        records: list[InfluencerRecord] = []

        youtube = self.run_actor(
            self.settings.project.apify.youtube.actor_id,
            {
                "searchQueries": queries,
                "maxResults": limit,
                "maxResultsShorts": 0,
                "maxResultStreams": 0,
            },
        )
        records.extend(self._normalize_youtube(youtube))

        for query in queries:
            instagram = self.run_actor(
                self.settings.project.apify.instagram.actor_id,
                {
                    "search": query,
                    "searchType": "profile",
                    "searchLimit": limit,
                    "resultsType": "details",
                },
            )
            records.extend(self._normalize_instagram(instagram))

        tiktok = self.run_actor(
            self.settings.project.apify.tiktok.actor_id,
            {
                "searchQueries": queries,
                "searchSection": "/user",
                "maxProfilesPerQuery": limit,
                "resultsPerPage": 1,
            },
        )
        records.extend(self._normalize_tiktok(tiktok))

        x_items = self.run_actor(
            self.settings.project.apify.x.actor_id,
            {
                "searchTerms": queries,
                "maxItems": limit * len(queries),
                "sort": "Top",
                "tweetLanguage": "en",
            },
        )
        records.extend(self._normalize_x(x_items))

        minimum = self.settings.project.marketing.influencer_min_followers
        unique: dict[tuple[str, str], InfluencerRecord] = {}
        for record in records:
            if record.followers >= minimum:
                record.niche_relevance = self._niche_relevance(
                    record,
                    queries,
                    self.settings.project.marketing.trading_niche_terms,
                    self.settings.project.marketing.influencer_scoring,
                )
                record.outreach_score = self._outreach_score(
                    record, self.settings.project.marketing.influencer_scoring
                )
                unique[(record.platform, record.handle.lower())] = record
        return sorted(unique.values(), key=lambda value: value.outreach_score, reverse=True)

    @staticmethod
    def _niche_relevance(
        record: InfluencerRecord,
        queries: list[str],
        configured_terms: list[str],
        scoring: InfluencerScoringConfig,
    ) -> float:
        text = f"{record.display_name} {record.bio}".lower()
        trading_terms = {
            word
            for term in configured_terms
            for word in term.lower().split()
            if len(word) > 3
        }
        query_terms = {word for query in queries for word in query.lower().split() if len(word) > 3}
        matches = sum(term in text for term in trading_terms | query_terms)
        return round(min(1.0, matches / scoring.relevance_match_target), 3)

    @staticmethod
    def _outreach_score(
        record: InfluencerRecord,
        scoring: InfluencerScoringConfig,
    ) -> float:
        audience = min(
            scoring.audience_points_cap,
            math.log10(record.followers + 1) * scoring.audience_multiplier,
        )
        relevance = record.niche_relevance * scoring.relevance_points
        contactability = scoring.contactability_points if (record.email or record.website) else 0
        verification = scoring.verification_points if record.verified else 0
        return round(audience + relevance + contactability + verification, 2)

    @staticmethod
    def _normalize_youtube(items: list[dict[str, Any]]) -> list[InfluencerRecord]:
        result: dict[str, InfluencerRecord] = {}
        for item in items:
            handle = str(_first(item, "channelName", "channelTitle", default="")).strip()
            url = str(_first(item, "channelUrl", "inputChannelUrl", default=""))
            followers = _integer(_first(item, "numberOfSubscribers", "subscriberCount", default=0))
            if handle and url:
                result[url] = InfluencerRecord(
                    platform="youtube",
                    handle=handle,
                    display_name=handle,
                    profile_url=url,
                    followers=followers,
                    bio=str(item.get("channelDescription", "")),
                    location=str(item.get("channelLocation", "")),
                    website=str(_first(item, "channelDescriptionLinks.0.url", default="")),
                    verified=bool(item.get("isVerified", False)),
                    raw=item,
                    evidence=[f"YouTube subscribers: {followers:,}"],
                )
        return list(result.values())

    @staticmethod
    def _normalize_instagram(items: list[dict[str, Any]]) -> list[InfluencerRecord]:
        result = []
        for item in items:
            handle = str(_first(item, "username", "ownerUsername", default="")).lstrip("@")
            followers = _integer(_first(item, "followersCount", "followers", default=0))
            if handle:
                result.append(
                    InfluencerRecord(
                        platform="instagram",
                        handle=handle,
                        display_name=str(_first(item, "fullName", "ownerFullName", default=handle)),
                        profile_url=str(
                            _first(item, "url", default=f"https://instagram.com/{handle}")
                        ),
                        followers=followers,
                        bio=str(_first(item, "biography", "bio", default="")),
                        website=str(_first(item, "externalUrl", default="")),
                        verified=bool(_first(item, "verified", "isVerified", default=False)),
                        raw=item,
                        evidence=[f"Instagram followers: {followers:,}"],
                    )
                )
        return result

    @staticmethod
    def _normalize_tiktok(items: list[dict[str, Any]]) -> list[InfluencerRecord]:
        result: dict[str, InfluencerRecord] = {}
        for item in items:
            author = item.get("authorMeta") if isinstance(item.get("authorMeta"), Mapping) else item
            handle = str(_first(author, "name", "uniqueId", "username", default="")).lstrip("@")
            followers = _integer(_first(author, "fans", "fansCount", "followers", default=0))
            if handle:
                result[handle] = InfluencerRecord(
                    platform="tiktok",
                    handle=handle,
                    display_name=str(_first(author, "nickName", "nickname", default=handle)),
                    profile_url=f"https://www.tiktok.com/@{handle}",
                    followers=followers,
                    bio=str(_first(author, "signature", "bio", default="")),
                    verified=bool(_first(author, "verified", default=False)),
                    raw=item,
                    evidence=[f"TikTok followers: {followers:,}"],
                )
        return list(result.values())

    @staticmethod
    def _normalize_x(items: list[dict[str, Any]]) -> list[InfluencerRecord]:
        result: dict[str, InfluencerRecord] = {}
        for item in items:
            author = item.get("author") if isinstance(item.get("author"), Mapping) else item
            handle = str(_first(author, "userName", "username", "screen_name", default="")).lstrip(
                "@"
            )
            followers = _integer(
                _first(author, "followers", "followersCount", "followers_count", default=0)
            )
            if handle:
                result[handle] = InfluencerRecord(
                    platform="x",
                    handle=handle,
                    display_name=str(_first(author, "name", "displayName", default=handle)),
                    profile_url=f"https://x.com/{handle}",
                    followers=followers,
                    bio=str(_first(author, "description", "bio", default="")),
                    location=str(_first(author, "location", default="")),
                    website=str(_first(author, "url", "website", default="")),
                    verified=bool(
                        _first(author, "isVerified", "verified", "isBlueVerified", default=False)
                    ),
                    raw=item,
                    evidence=[f"X followers: {followers:,}"],
                )
        return list(result.values())
