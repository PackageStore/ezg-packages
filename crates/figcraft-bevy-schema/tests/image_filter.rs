//! Expected pixels are renders of `figcraft-cli` 0.21.0.

use figcraft_bevy_schema::ImageFilterSpec;

type Rgb = [u8; 3];

const NONE: ImageFilterSpec = ImageFilterSpec {
    exposure: 0.0,
    contrast: 0.0,
    saturation: 0.0,
    temperature: 0.0,
    tint: 0.0,
    highlights: 0.0,
    shadows: 0.0,
};

fn assert_renders(filter: ImageFilterSpec, pixels: &[(Rgb, Rgb)]) {
    for &([r, g, b], wanted) in pixels {
        let [x, y, z, alpha] = filter.apply_pixel_rgba8([r, g, b, 77]);
        let far = [x, y, z]
            .iter()
            .zip(wanted)
            .any(|(is, want)| is.abs_diff(want) > 1);
        assert!(
            !far,
            "{filter:?}: {:?} is {:?}, not {wanted:?}",
            [r, g, b],
            [x, y, z]
        );
        assert_eq!(alpha, 77);
    }
}

#[test]
fn dimmed_and_washed_out() {
    let filter = ImageFilterSpec {
        exposure: -0.2,
        saturation: -0.65,
        ..NONE
    };
    assert_renders(
        filter,
        &[
            ([65, 65, 65], [42, 42, 42]),
            ([209, 84, 115], [104, 66, 76]),
            ([55, 151, 205], [69, 98, 117]),
            ([255, 0, 0], [98, 28, 28]),
            ([0, 255, 0], [104, 182, 104]),
            ([0, 0, 255], [31, 16, 90]),
            ([255, 246, 224], [241, 233, 218]),
        ],
    );
}

#[test]
fn exposure_raises_and_lowers() {
    let exposed = |exposure| ImageFilterSpec { exposure, ..NONE };
    assert_renders(
        exposed(0.45),
        &[
            ([0, 0, 0], [0, 0, 0]),
            ([65, 65, 65], [145, 145, 145]),
            ([130, 130, 130], [217, 217, 217]),
            ([255, 255, 255], [255, 255, 255]),
            ([209, 84, 115], [255, 196, 206]),
            ([255, 0, 0], [255, 195, 131]),
            ([0, 0, 255], [0, 197, 255]),
        ],
    );
    assert_renders(
        exposed(1.0),
        &[
            ([65, 65, 65], [236, 236, 236]),
            ([42, 33, 64], [210, 202, 241]),
        ],
    );
    assert_renders(
        exposed(-1.0),
        &[
            ([130, 130, 130], [13, 13, 13]),
            ([255, 246, 224], [137, 76, 23]),
            ([0, 255, 0], [0, 60, 0]),
        ],
    );
}

#[test]
fn single_tone_filters() {
    let contrast = |contrast| ImageFilterSpec { contrast, ..NONE };
    assert_renders(contrast(-1.0), &[([10, 190, 255], [128, 128, 128])]);
    assert_renders(contrast(0.5), &[([50, 100, 225], [11, 86, 255])]);
    let highlights = ImageFilterSpec {
        highlights: -1.0,
        ..NONE
    };
    assert_renders(
        highlights,
        &[
            ([255; 3], [179; 3]),
            ([130; 3], [110; 3]),
            ([10; 3], [10; 3]),
        ],
    );
    let shadows = ImageFilterSpec {
        shadows: 1.0,
        ..NONE
    };
    assert_renders(
        shadows,
        &[
            ([0; 3], [77; 3]),
            ([100; 3], [128; 3]),
            ([255; 3], [255; 3]),
        ],
    );
}

#[test]
fn balance_filters() {
    let temperature = ImageFilterSpec {
        temperature: 1.0,
        ..NONE
    };
    assert_renders(temperature, &[([100, 100, 100], [138, 100, 62])]);
    let tint = ImageFilterSpec { tint: -0.5, ..NONE };
    assert_renders(tint, &[([100, 100, 100], [100, 81, 100])]);
}

#[test]
fn all_filters_together_keep_the_order_of_figcraft() {
    let filter = ImageFilterSpec {
        exposure: 0.3,
        contrast: -0.3,
        saturation: 0.4,
        temperature: 0.3,
        tint: -0.2,
        highlights: -0.4,
        shadows: 0.4,
    };
    assert_renders(
        filter,
        &[
            ([65, 65, 65], [133, 114, 110]),
            ([209, 84, 115], [241, 129, 142]),
            ([255, 0, 0], [247, 125, 57]),
            ([0, 255, 0], [156, 197, 110]),
            ([0, 0, 255], [16, 143, 243]),
            ([42, 33, 64], [117, 85, 128]),
        ],
    );
}

#[test]
fn saturation_moves_a_colour_towards_its_luma() {
    let washed = |saturation| ImageFilterSpec { saturation, ..NONE };
    assert_renders(washed(-0.65), &[([255, 0, 0], [124, 35, 35])]);
    assert_renders(washed(-1.0), &[([255, 0, 0], [54, 54, 54])]);
}

#[test]
fn the_identity_keeps_every_value() {
    assert!(NONE.is_identity());
    for c in 0..=255 {
        let pixel = [c, 255 - c, c / 2, c];
        assert_eq!(NONE.apply_pixel_rgba8(pixel), pixel);
    }
}

#[test]
fn the_suffix_names_the_active_filters() {
    let dimmed = ImageFilterSpec {
        exposure: -0.2,
        saturation: -0.65,
        ..NONE
    };
    assert_eq!(dimmed.cache_suffix(), "exp-20_sat-65");
    let exposed = |exposure| ImageFilterSpec { exposure, ..NONE }.cache_suffix();
    assert_eq!(exposed(0.45), "exp45");
    assert_ne!(exposed(0.451), exposed(0.45));
    assert_eq!(NONE.cache_suffix(), "");
}
