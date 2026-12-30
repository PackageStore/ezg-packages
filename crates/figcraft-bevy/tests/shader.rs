//! The shaders against `ImageFilterSpec` and against FigCraft, on the CPU.

#[path = "shader/arc.rs"]
mod arc;
#[path = "shader/inner_shadow.rs"]
mod inner_shadow;
#[path = "shader/stroke.rs"]
mod stroke;

use arc::ARC;
use figcraft_bevy::schema::{CornerRadii, ImageFilterSpec, veil_alpha_for_linear};
use inner_shadow::INNER_SHADOW;
use naga::ShaderStage;
use naga::back::glsl;
use naga::front::wgsl;
use naga::proc::BoundsCheckPolicies;
use naga::valid::{Capabilities, ValidationFlags, Validator};
use stroke::STROKE;
use wesl::syntax::{Expression, TranslationUnit};

const IMAGE_FILTER: &str = concat!(
    include_str!("../src/rounded_box.wgsl"),
    include_str!("../src/image_filter.wgsl")
);
const SHADOW: &str = concat!(
    include_str!("../src/rounded_box.wgsl"),
    include_str!("../src/soft_box.wgsl"),
    include_str!("../src/shadow.wgsl")
);
const LAYER: &str = concat!(
    include_str!("../src/rounded_box.wgsl"),
    include_str!("../src/layer.wgsl")
);

/// Also as the GLSL ES 3.00 that a browser with WebGL2 gets, which is where an array or a loop may be
/// one that it has not.
#[test]
fn the_shaders_are_valid() {
    for shader in [IMAGE_FILTER, SHADOW, INNER_SHADOW, LAYER, ARC, STROKE] {
        let module = wgsl::parse_str(shader);
        let module = module.unwrap_or_else(|e| panic!("{}", e.emit_to_string(shader)));
        let mut validator = Validator::new(ValidationFlags::all(), Capabilities::empty());
        let info = validator.validate(&module).expect("a valid shader");

        let version = glsl::Version::Embedded {
            version: 300,
            is_webgl: true,
        };
        let options = glsl::Options {
            version,
            ..Default::default()
        };
        let pipeline = glsl::PipelineOptions {
            shader_stage: ShaderStage::Fragment,
            entry_point: "fragment".into(),
            multiview: None,
        };
        let mut text = String::new();
        let bounds = BoundsCheckPolicies::default();
        let writer = glsl::Writer::new(&mut text, &module, &info, &options, &pipeline, bounds);
        let written = writer.and_then(|mut writer| writer.write());
        written.expect("a shader for WebGL2");
        assert!(text.starts_with("#version 300 es"), "{text}");
        assert!(!text.contains("buffer "), "WebGL2 has no storage buffers");
    }
}

/// Only functions with `@const` run on the CPU.
fn runnable(shader: &str) -> TranslationUnit {
    let shader = shader.replace("\nfn ", "\n@const fn ");
    shader.parse().expect("a shader")
}

fn run(shader: &TranslationUnit, expression: &str) -> String {
    let parsed: Expression = expression.parse().expect("an expression");
    let value = wesl::eval(&parsed, shader).0;
    let value = value.unwrap_or_else(|e| panic!("{expression}: {e}"));
    value.to_string()
}

/// `filtered` of the shader.
fn filter(shader: &TranslationUnit, filter: &ImageFilterSpec, rgb: [u8; 3]) -> [u8; 3] {
    let [r, g, b] = rgb.map(|c| f32::from(c) / 255.0);
    let f = filter;
    let call = format!(
        "filtered(vec3<f32>({r:?}, {g:?}, {b:?}), vec4<f32>({:?}, {:?}, {:?}, {:?}), \
         vec4<f32>({:?}, {:?}, {:?}, 0.0))",
        f.exposure, f.contrast, f.saturation, f.temperature, f.tint, f.highlights, f.shadows,
    );
    ["x", "y", "z"].map(|channel| {
        let value = run(shader, &format!("u32(round(255.0 * {call}.{channel}))"));
        value.trim_end_matches('u').parse().expect("a byte")
    })
}

#[test]
fn the_filter_works_as_the_one_of_the_exporter() {
    let shader = runnable(IMAGE_FILTER);
    let none = ImageFilterSpec::default();
    #[rustfmt::skip]
    let filters = [
        none,
        ImageFilterSpec { exposure: -0.2, saturation: -0.65, ..none },
        ImageFilterSpec { exposure: 0.45, contrast: 0.3, ..none },
        ImageFilterSpec { saturation: -1.0, ..none },
        ImageFilterSpec { temperature: 0.6, tint: -0.4, ..none },
        ImageFilterSpec { highlights: -0.5, shadows: 0.7, contrast: -0.3, ..none },
    ];
    let pixels = [
        [0, 0, 0],
        [255, 255, 255],
        [65, 65, 65],
        [209, 84, 115],
        [55, 151, 205],
        [0, 255, 0],
        [8, 3, 12],
    ];
    for spec in &filters {
        for [r, g, b] in pixels {
            let [x, y, z, _] = spec.apply_pixel_rgba8([r, g, b, 255]);
            let shaded = filter(&shader, spec, [r, g, b]);
            let mut pairs = shaded.into_iter().zip([x, y, z]);
            assert!(
                pairs.all(|(is, want)| is.abs_diff(want) <= 1),
                "{spec:?} of {:?}: {shaded:?}, not {:?}",
                [r, g, b],
                [x, y, z],
            );
        }
    }
}

/// `shade` of the shader for a box of 196 × 220 whose shadow has a blur of 16 and a spread of 6.
/// `point` is relative to its middle.
fn shadow(shader: &TranslationUnit, ring: f32, [x, y]: [f32; 2]) -> f32 {
    let value = run(
        shader,
        &format!(
            "shade(vec2<f32>({x:?}, {y:?}), vec2<f32>(196.0, 220.0), \
             vec4<f32>(98.0, 98.0, 10.0, 10.0), vec4<f32>(0.0, 0.0, 8.0, 6.0), {ring:?}, 1.0)"
        ),
    );
    value.trim_end_matches('f').parse().expect("a number")
}

/// Shares measured in a picture that FigCraft 0.21 exported.
#[test]
fn a_shadow_falls_as_figcraft_draws_it() {
    let shader = runnable(SHADOW);
    let ring = [
        ([-117.5, 0.5], 0.035),
        ([-107.5, 0.5], 0.332),
        ([-103.5, 0.5], 0.520),
        ([-79.5, 0.5], 0.475),
        ([-71.5, 0.5], 0.144),
        ([0.5, -124.5], 0.134),
        ([0.5, -117.5], 0.406),
        ([0.5, -87.5], 0.307),
        ([0.5, -79.5], 0.059),
        ([-77.5, -89.5], 0.218),
        ([-57.5, -57.5], 0.213),
        ([-75.5, 82.5], 0.376),
        ([-79.5, 88.5], 0.648),
        ([-67.5, 86.5], 0.292),
        ([-107.5, 112.5], 0.129),
        ([-104.5, 115.5], 0.144),
        ([0.5, 118.5], 0.376),
        ([-37.5, -49.5], 0.0),
        ([-92.5, 0.5], 0.0),
    ];
    let full = [
        ([-107.5, 0.5], 0.332),
        ([-85.5, -87.5], 0.089),
        ([0.5, 118.5], 0.376),
        ([-79.5, 0.5], 0.0),
    ];
    let ring = ring.map(|(point, share)| (12.0, point, share));
    let full = full.map(|(point, share)| (0.0, point, share));
    for (width, point, share) in ring.into_iter().chain(full) {
        let is = shadow(&shader, width, point);
        assert!(
            (is - share).abs() < 0.015,
            "ring of {width} at {point:?}: {is}, not {share}"
        );
    }
}

#[test]
fn a_group_is_as_dense_as_a_veil() {
    let shader = runnable(LAYER);
    let group = [(0.0, 0.5), (0.17, 0.5), (0.6, 0.3), (0.89, 0.6), (1.0, 1.0)];
    let on = |ground: f32| group.map(|(luma, alpha)| (luma, alpha, ground));
    for (luma, alpha, ground) in on(0.6).into_iter().chain(on(0.2)) {
        let drawn = run(
            &shader,
            &format!("alpha_in_linear({luma:?}, {alpha:?}, {ground:?})"),
        );
        let drawn: f32 = drawn.trim_end_matches('f').parse().expect("a number");
        let wanted = veil_alpha_for_linear(luma, alpha, ground);
        assert!((drawn - wanted).abs() < 1e-3, "{luma}: {drawn}, {wanted}");
    }
}

fn number(shader: &TranslationUnit, expression: &str) -> f32 {
    let value = run(shader, expression);
    value.trim_end_matches('f').parse().expect("a number")
}

#[test]
fn the_corners_of_a_shadow_fit_as_those_of_the_exporter() {
    let shader = runnable(SHADOW);
    for (radii, size) in [
        ([220.0, 220.0, 0.0, 0.0], [448.0, 316.0]),
        ([300.0, 300.0, 0.0, 0.0], [448.0, 316.0]),
        ([200.0, 0.0, 0.0, 200.0], [448.0, 300.0]),
        ([10.0, 80.0, 90.0, 0.0], [300.0, 100.0]),
        ([999.0; 4], [200.0, 60.0]),
        ([0.0; 4], [200.0, 60.0]),
    ] {
        let ([a, b, c, d], [width, height]) = (radii, size);
        let call = format!(
            "fitted(vec4<f32>({a:?}, {b:?}, {c:?}, {d:?}), vec2<f32>({width:?}, {height:?}))"
        );
        let wanted: [f32; 4] = CornerRadii::from(radii).fitted(size).into();
        for (corner, wanted) in ["x", "y", "z", "w"].into_iter().zip(wanted) {
            let is = number(&shader, &format!("{call}.{corner}"));
            assert!(
                (is - wanted).abs() < 1e-3,
                "{radii:?}.{corner}: {is}, {wanted}"
            );
        }
    }
}

/// The upper arcs of this box go on below the middle of its height.
#[test]
fn an_arc_longer_than_half_of_a_side_has_no_notch() {
    const BOX: &str = "vec2<f32>(448.0, 316.0)";
    const RADII: &str = "vec4<f32>(220.0, 220.0, 0.0, 0.0)";
    let shader = runnable(SHADOW);
    for row in [40.5, 120.5, 157.5, 158.5, 170.5, 190.5, 219.5, 300.5_f32] {
        let up = (220.0 - row).max(0.0);
        let end = 220.0 - (220.0_f32.powi(2) - up * up).sqrt() - 224.0;
        let y = row - 158.0;
        let left = number(&shader, &format!("ends({y:?}, {BOX}, {RADII}).x"));
        let right = number(&shader, &format!("ends({y:?}, {BOX}, {RADII}).y"));
        assert!((left - end).abs() < 1e-2, "left at {row}: {left}, {end}");
        assert!((right + end).abs() < 1e-2, "right at {row}: {right}, {end}");
        for side in [-1.0, 1.0] {
            let share = |x: f32| {
                let at = format!("vec2<f32>({:?}, {y:?})", -side * x);
                number(&shader, &format!("coverage({at}, {BOX}, {RADII}, {RADII})"))
            };
            assert_eq!(share(end + 2.0), 1.0, "inside at {row}");
            assert_eq!(share(end - 2.0), 0.0, "outside at {row}");
        }
    }
}
