from cwt_marketing.apify_service import ApifyService


def test_youtube_normalization_deduplicates_channels() -> None:
    items = [
        {
            "channelName": "Market Teacher",
            "channelUrl": "https://youtube.com/@marketteacher",
            "numberOfSubscribers": 450000,
            "channelDescription": "Stock market education",
        },
        {
            "channelName": "Market Teacher",
            "channelUrl": "https://youtube.com/@marketteacher",
            "numberOfSubscribers": 450000,
        },
    ]

    result = ApifyService._normalize_youtube(items)

    assert len(result) == 1
    assert result[0].followers == 450000
    assert result[0].platform == "youtube"


def test_platform_normalizers_extract_public_audience_metrics() -> None:
    instagram = ApifyService._normalize_instagram(
        [{"username": "trader", "followersCount": 300000, "biography": "day trading"}]
    )[0]
    tiktok = ApifyService._normalize_tiktok(
        [{"authorMeta": {"name": "charttok", "fans": 800000, "signature": "markets"}}]
    )[0]
    x_user = ApifyService._normalize_x(
        [{"author": {"userName": "stockvoice", "followers": 210000, "description": "stocks"}}]
    )[0]

    assert instagram.profile_url == "https://instagram.com/trader"
    assert tiktok.followers == 800000
    assert x_user.followers == 210000
