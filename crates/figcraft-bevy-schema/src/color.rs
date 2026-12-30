//! Colour math. Colours are sRGB in `0..=1` unless a name says linear.

/// Rec. 709 weights of red, green and blue.
const LUMA: [f32; 3] = [0.2126, 0.7152, 0.0722];

/// IEC 61966-2-1.
pub fn srgb_to_linear(c: f32) -> f32 {
    if c <= 0.04045 {
        return c / 12.92;
    }
    ((c + 0.055) / 1.055).powf(2.4)
}

/// IEC 61966-2-1.
pub fn linear_to_srgb(c: f32) -> f32 {
    if c <= 0.003_130_8 {
        return c * 12.92;
    }
    1.055 * c.powf(1.0 / 2.4) - 0.055
}

/// Rec. 709 luma of the encoded values, as FigCraft weighs them.
pub fn srgb_luma(rgb: [f32; 3]) -> f32 {
    rgb.iter().zip(LUMA).map(|(c, weight)| c * weight).sum()
}

/// Whether a colour is dark enough to be ink on a light ground.
pub fn is_ink(rgb: [f32; 3]) -> bool {
    srgb_luma(rgb) < 0.5
}

/// Contrast of two colours as WCAG 2.x measures it: 1 for the same colour, 21 for black on white.
pub fn contrast_ratio(one: [f32; 3], other: [f32; 3]) -> f32 {
    // The weights of the luma give the relative luminance when the values are linear.
    let [one, other] = [one, other].map(|rgb| srgb_luma(rgb.map(srgb_to_linear)));
    (one.max(other) + 0.05) / (one.min(other) + 0.05)
}

/// `#RRGGBBAA`.
pub fn srgb_to_hex(srgb: [f32; 4]) -> String {
    let [r, g, b, a] = srgb.map(unorm8);
    format!("#{r:02X}{g:02X}{b:02X}{a:02X}")
}

pub(crate) fn unorm8(c: f32) -> u8 {
    (c.clamp(0.0, 1.0) * 255.0).round() as u8
}

/// Alpha that makes ink look as dense in linear-light blending as `design_alpha` looks in FigCraft,
/// which blends in sRGB. Exact over a background of `mid_bg`.
pub fn veil_alpha_for_linear(ink_srgb_luma: f32, design_alpha: f32, mid_bg: f32) -> f32 {
    let background = srgb_to_linear(mid_bg);
    let reach = background - srgb_to_linear(ink_srgb_luma);
    if design_alpha >= 1.0 || reach.abs() < f32::EPSILON {
        return design_alpha;
    }
    let wanted = srgb_to_linear(mid_bg + (ink_srgb_luma - mid_bg) * design_alpha);
    ((background - wanted) / reach).clamp(0.0, 1.0)
}

/// Encoded grounds a veil is fitted to. They are evenly spread, as a design does not tell what a game
/// shows under it.
const GROUNDS: [f32; 5] = [0.1, 0.3, 0.5, 0.7, 0.9];

/// Linear colour and alpha of a veil that looks in linear-light blending as `srgb` at `design_alpha`
/// looks in FigCraft, which blends in sRGB.
///
/// It is not exact: FigCraft bends the light of the ground, and blending with one alpha for three
/// channels only scales it. This is the closest one over all grounds, by least squares of what the
/// eye sees.
pub fn veil_linear_rgba(srgb: [f32; 3], design_alpha: f32) -> [f32; 4] {
    let [r, g, b] = srgb.map(srgb_to_linear);
    let as_designed = [r, g, b, design_alpha.clamp(0.0, 1.0)];
    if design_alpha <= 0.0 || design_alpha >= 1.0 {
        return as_designed;
    }
    let fits = srgb.map(|ink| VeilFit::new(ink, design_alpha));
    let covariance: f32 = fits.iter().map(|fit| fit.covariance).sum();
    let variance: f32 = fits.iter().map(|fit| fit.variance).sum();
    // No channel can add more light than there is.
    let most = fits
        .iter()
        .map(|fit| (1.0 - fit.mixed) / (1.0 - fit.ground));
    let left = most.fold(covariance / variance, f32::min).max(0.0);
    let alpha = 1.0 - left;
    if alpha <= f32::EPSILON {
        return as_designed;
    }
    let [r, g, b] = fits.map(|fit| ((fit.mixed - left * fit.ground) / alpha).clamp(0.0, 1.0));
    [r, g, b, alpha]
}

/// Linear light of one channel over the `GROUNDS`: what is under a veil, and what FigCraft shows.
struct VeilFit {
    /// Means.
    ground: f32,
    mixed: f32,
    /// Of the ground, and of the two.
    variance: f32,
    covariance: f32,
}

impl VeilFit {
    fn new(ink: f32, alpha: f32) -> Self {
        let points = GROUNDS.map(|ground| {
            let mixed = ground + (ink - ground) * alpha;
            let weight = linear_slope(mixed).powi(-2);
            (srgb_to_linear(ground), srgb_to_linear(mixed), weight)
        });
        let total: f32 = points.iter().map(|(_, _, weight)| weight).sum();
        let mean = |value: &dyn Fn(f32, f32) -> f32| {
            let parts = points.iter().map(|(x, y, weight)| value(*x, *y) * weight);
            parts.sum::<f32>() / total
        };
        let ground = mean(&|x, _| x);
        let mixed = mean(&|_, y| y);
        Self {
            ground,
            mixed,
            variance: total * mean(&|x, _| (x - ground).powi(2)),
            covariance: total * mean(&|x, y| (x - ground) * (y - mixed)),
        }
    }
}

/// How much light a step of an encoded value adds: the eye sees the step, not the light.
fn linear_slope(c: f32) -> f32 {
    if c <= 0.04045 {
        return 1.0 / 12.92;
    }
    2.4 / 1.055 * ((c + 0.055) / 1.055).powf(1.4)
}

/// Linear multiplier that turns an icon drawn in `source_icon_srgb` into `target_srgb`. It exceeds
/// 1 where the target is brighter than the source. A channel the source lacks cannot be scaled and
/// stays 0.
pub fn linear_icon_tint(source_icon_srgb: [f32; 3], target_srgb: [f32; 3]) -> [f32; 3] {
    std::array::from_fn(|i| {
        let source = srgb_to_linear(source_icon_srgb[i]);
        if source <= 0.0 {
            return 0.0;
        }
        srgb_to_linear(target_srgb[i]) / source
    })
}
