use figcraft_bevy_schema::*;

const INK: [f32; 3] = [0.164_705_89, 0.129_411_77, 0.250_980_4];
const CREAM: [f32; 3] = [1.0, 0.964_705_9, 0.878_431_4];
const GOLD: [f32; 3] = [1.0, 0.772_549, 0.188_235_3];
const NAVY: [f32; 3] = [0.168_627_46, 0.247_058_82, 0.431_372_55];

fn close(a: f32, b: f32) -> bool {
    (a - b).abs() < 1e-4
}

#[test]
fn transfer_functions_match_the_standard_and_invert_each_other() {
    assert!(close(srgb_to_linear(0.5), 0.214_041));
    assert!(close(srgb_to_linear(0.04), 0.04 / 12.92));
    assert!(close(linear_to_srgb(0.214_041), 0.5));
    for step in 0..=255 {
        let c = step as f32 / 255.0;
        assert!(close(linear_to_srgb(srgb_to_linear(c)), c), "{c}");
    }
}

#[test]
fn hex_holds_the_alpha() {
    let [r, g, b] = INK;
    assert_eq!(srgb_to_hex([r, g, b, 1.0]), "#2A2140FF");
    assert_eq!(srgb_to_hex([1.0, 0.0, 0.0, 0.5]), "#FF000080");
}

#[test]
fn contrast_is_measured_as_wcag_does() {
    assert!(close(contrast_ratio([0.0; 3], [1.0; 3]), 21.0));
    assert!(close(contrast_ratio(GOLD, GOLD), 1.0));
    let grey = [f32::from(0x76_u8) / 255.0; 3];
    let on_white = contrast_ratio([1.0; 3], grey);
    assert!((on_white - 4.54).abs() < 0.01, "{on_white}");
    assert_eq!(contrast_ratio(grey, [1.0; 3]), on_white);
}

#[test]
fn a_veil_keeps_its_ends_and_is_denser_between_them() {
    let ink = srgb_luma(INK);
    assert!(close(veil_alpha_for_linear(ink, 0.0, 0.6), 0.0));
    assert_eq!(veil_alpha_for_linear(ink, 1.0, 0.6), 1.0);
    for alpha in [0.25, 0.6, 0.9] {
        assert!(veil_alpha_for_linear(ink, alpha, 0.6) > alpha);
    }
}

#[test]
fn a_veil_shows_the_design_colour_over_its_background() {
    let (ink, background, alpha) = (0.14, 0.6, 0.55);
    let veil = veil_alpha_for_linear(ink, alpha, background);
    let mixed = srgb_to_linear(ink) * veil + srgb_to_linear(background) * (1.0 - veil);
    let design = ink * alpha + background * (1.0 - alpha);
    assert!(close(linear_to_srgb(mixed), design));
}

#[test]
fn a_veil_of_the_colour_of_its_background_keeps_the_design_alpha() {
    assert_eq!(veil_alpha_for_linear(0.6, 0.4, 0.6), 0.4);
}

/// How far a channel is from what FigCraft shows of `ink` at `design_alpha` over `ground`, of 255.
/// `veil` is what Bevy blends in linear light.
fn miss(veil: [f32; 4], ink: [f32; 3], design_alpha: f32, ground: [f32; 3]) -> [f32; 3] {
    let alpha = veil[3];
    std::array::from_fn(|i| {
        let mixed = veil[i] * alpha + srgb_to_linear(ground[i]) * (1.0 - alpha);
        let design = ink[i] * design_alpha + ground[i] * (1.0 - design_alpha);
        255.0 * (linear_to_srgb(mixed) - design)
    })
}

/// The root of the mean square of `miss` over grounds from black to white.
fn mean_miss(veil: [f32; 4], ink: [f32; 3], design_alpha: f32) -> f32 {
    let grounds = (0..=20).map(|step| step as f32 / 20.0);
    let misses = grounds.flat_map(|ground| miss(veil, ink, design_alpha, [ground; 3]));
    (misses.map(|it| it * it).sum::<f32>() / 63.0).sqrt()
}

/// The veil that keeps its own colour and is only denser.
fn denser(ink: [f32; 3], design_alpha: f32) -> [f32; 4] {
    let alpha = veil_alpha_for_linear(srgb_luma(ink), design_alpha, 0.6);
    let [r, g, b] = ink.map(srgb_to_linear);
    [r, g, b, alpha]
}

#[test]
fn a_fitted_veil_keeps_its_ends() {
    for ink in [NAVY, INK, GOLD, [0.0; 3], [1.0; 3]] {
        let [r, g, b] = ink.map(srgb_to_linear);
        assert_eq!(veil_linear_rgba(ink, 0.0), [r, g, b, 0.0]);
        assert_eq!(veil_linear_rgba(ink, 1.0), [r, g, b, 1.0]);
    }
}

#[test]
fn a_fitted_veil_is_a_colour_that_grows_denser() {
    for ink in [NAVY, INK, GOLD, [0.0; 3], [1.0; 3], [1.0, 0.0, 0.0]] {
        let mut last = 0.0;
        for step in 1..=1000 {
            let veil = veil_linear_rgba(ink, step as f32 / 1000.0);
            assert!(veil.iter().all(|c| (0.0..=1.0).contains(c)), "{veil:?}");
            assert!(veil[3] >= last, "{ink:?} at {step}: {veil:?} after {last}");
            last = veil[3];
        }
    }
    let faintest = veil_linear_rgba(NAVY, f32::MIN_POSITIVE);
    assert!(faintest.iter().all(|c| c.is_finite()), "{faintest:?}");
}

#[test]
fn a_fitted_veil_without_a_hue_gets_none() {
    for grey in [0.0, 0.3, 1.0] {
        for alpha in [0.1, 0.5, 0.9] {
            let [r, g, b, _] = veil_linear_rgba([grey; 3], alpha);
            assert!(r == g && g == b, "{grey} at {alpha}: {r}, {g}, {b}");
        }
    }
}

#[test]
fn a_fitted_veil_is_closer_to_the_design_than_a_denser_one() {
    let inks = [
        (NAVY, 0.42, 0.85),
        (NAVY, 0.55, 0.9),
        (INK, 0.6, 1.0),
        ([0.8, 0.1, 0.1], 0.5, 0.75),
        (GOLD, 0.5, 0.8),
        ([0.0; 3], 0.5, 0.75),
    ];
    for (ink, alpha, most) in inks {
        let was = mean_miss(denser(ink, alpha), ink, alpha);
        let is = mean_miss(veil_linear_rgba(ink, alpha), ink, alpha);
        assert!(is < most * was, "{ink:?} at {alpha}: {is}, it was {was}");
    }
}

#[test]
fn a_fitted_veil_does_not_flood_a_channel_its_ground_lacks() {
    let emblem = [1.0, 0.803_921_6, 0.039_215_69];
    let [was_red, _, was_blue] = miss(denser(NAVY, 0.55), NAVY, 0.55, emblem);
    let [red, green, blue] = miss(veil_linear_rgba(NAVY, 0.55), NAVY, 0.55, emblem);
    assert!(blue < was_blue - 8.0, "blue: {blue}, it was {was_blue}");
    assert!(red < was_red - 3.0, "red: {red}, it was {was_red}");
    assert!(green.abs() < 3.0, "green: {green}");
}

#[test]
fn a_tinted_icon_shows_exactly_the_target() {
    let tint = linear_icon_tint(CREAM, GOLD);
    for i in 0..3 {
        let shown = linear_to_srgb(srgb_to_linear(CREAM[i]) * tint[i]);
        assert!(close(shown, GOLD[i]), "channel {i}");
    }
}

#[test]
fn a_tint_stays_finite_where_the_icon_has_no_light() {
    assert_eq!(linear_icon_tint([0.0; 3], [1.0; 3]), [0.0; 3]);
}

#[test]
fn dark_colours_are_ink() {
    assert!(is_ink(INK) && is_ink([0.0; 3]));
    assert!(!is_ink(CREAM) && !is_ink(GOLD));
}
