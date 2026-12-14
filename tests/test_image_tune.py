import numpy as np

from image_tune import adjust


def test_zero_adjustment_returns_the_same_array():
    image = np.random.default_rng(0).integers(0, 256, (8, 8, 3), dtype=np.uint8)
    assert adjust(image) is image


def test_hue_180_turns_red_into_cyan():
    assert adjust(np.array([[[255, 0, 0]]], dtype=np.uint8), hue=180)[0, 0].tolist() == [0, 255, 255]


def test_saturation_minus_100_is_grey():
    image = np.random.default_rng(1).integers(0, 256, (8, 8, 3), dtype=np.uint8)
    grey = adjust(image, saturation=-100)
    assert (grey[..., 0] == grey[..., 1]).all() and (grey[..., 1] == grey[..., 2]).all()


def test_contrast_minus_100_is_mid_grey_and_brightness_lifts():
    image = np.random.default_rng(2).integers(0, 256, (8, 8, 3), dtype=np.uint8)
    assert np.unique(adjust(image, contrast=-100)).tolist() == [128]
    assert adjust(image, brightness=100).mean() > image.mean()
    assert adjust(image, brightness=-100).mean() < image.mean()


def test_values_stay_in_range_and_shape_is_kept():
    image = np.random.default_rng(3).integers(0, 256, (5, 7, 3), dtype=np.uint8)
    result = adjust(image, brightness=100, contrast=100, saturation=100, hue=-180)
    assert result.shape == image.shape and result.dtype == np.uint8
