from src.thumbnail_service import thumbnail_size


def test_marketplace_thumbnail_preserves_ratio_and_caps_long_edge():
    assert thumbnail_size(1600, 1200) == (640, 480)
    assert thumbnail_size(400, 300) == (400, 300)
