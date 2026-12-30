mod common;
#[path = "concentric/pictures.rs"]
mod pictures;

use common::{Picture, layer, open, picture, plate_pixels, radius, slices, solid};
use figcraft_bevy_cli::concentric::{Options, Report, check};
use serde_json::{Value, json};

fn rounded(corner: f64) -> Value {
    json!({"fills": solid(), "corners": radius(corner)})
}

/// A screen of 200 x 200 with these layers in it.
fn screen(mut inside: Vec<Value>, pictures: &[&Picture], options: &Options) -> Report {
    let top = |layer: &&mut Value| layer.get("parent").is_none();
    let children: Vec<Value> = inside
        .iter_mut()
        .filter(top)
        .map(|layer| {
            layer["parent"] = json!(2);
            layer["id"].clone()
        })
        .collect();
    inside.push(layer(
        2,
        "frame",
        "Screen",
        [0.0, 0.0, 200.0, 200.0],
        json!({"children": children}),
    ));
    check(&open(inside, pictures), options).unwrap()
}

/// An outer box with radius 24 and one inside it, 8 px in.
fn nested(inner: Value) -> Vec<Value> {
    vec![
        layer(
            3,
            "rectangle",
            "Outer",
            [20.0, 20.0, 160.0, 160.0],
            rounded(24.0),
        ),
        layer(4, "rectangle", "Inner", [28.0, 28.0, 144.0, 144.0], inner),
    ]
}

#[test]
fn a_concentric_pair_passes() {
    let report = screen(nested(rounded(16.0)), &[], &Options::default());
    assert_eq!((report.screens, report.pairs, report.skipped), (1, 1, 0));
    assert_eq!(report.violations, []);
}

#[test]
fn a_wrong_inner_radius_is_named_with_its_numbers() {
    let report = screen(nested(rounded(24.0)), &[], &Options::default());
    let [found] = report.violations.as_slice() else {
        panic!("one violation")
    };
    assert_eq!(found.screen, "Screen");
    assert_eq!(
        (found.outer_path.as_str(), found.inner_path.as_str()),
        ("Screen / Outer", "Screen / Inner")
    );
    assert_eq!(
        (
            found.outer_radius,
            found.inner_radius,
            found.gap,
            found.miss
        ),
        (24.0, 24.0, [8.0, 8.0], 8.0)
    );
}

#[test]
fn the_tolerance_decides() {
    let with = |tolerance| Options {
        tolerance,
        ..Options::default()
    };
    assert_eq!(
        screen(nested(rounded(18.0)), &[], &with(2.0)).violations,
        []
    );
    assert_eq!(
        screen(nested(rounded(18.0)), &[], &with(1.5))
            .violations
            .len(),
        1
    );
}

#[test]
fn an_outside_stroke_belongs_to_the_shape() {
    let mut inner = rounded(12.0);
    common::merge(
        &mut inner,
        json!({"strokes": solid(), "stroke": {"weight": 4.0, "align": "outside"}}),
    );
    // Drawn 4 px in with a radius of 16, where 20 is concentric.
    assert_eq!(
        screen(nested(inner), &[], &Options::default()).violations[0].miss,
        -4.0
    );
}

#[test]
fn what_is_not_drawn_or_not_exported_is_not_checked() {
    let hide = [
        json!({"visible": false}),
        json!({"opacity": 0.0}),
        json!({"plugin_data": {"role": "placeholder-not-exported"}}),
    ];
    for more in hide {
        let mut inner = rounded(24.0);
        common::merge(&mut inner, more.clone());
        assert_eq!(
            screen(nested(inner), &[], &Options::default()).pairs,
            0,
            "{more}"
        );
    }
}

#[test]
fn a_circle_has_no_arc_to_compare() {
    let inside = vec![
        layer(
            3,
            "rectangle",
            "Outer",
            [20.0, 20.0, 160.0, 160.0],
            rounded(24.0),
        ),
        layer(
            4,
            "ellipse",
            "Coin",
            [22.0, 22.0, 60.0, 60.0],
            json!({"fills": solid()}),
        ),
    ];
    let report = screen(inside, &[], &Options::default());
    assert_eq!(
        (report.pairs, report.skipped, report.violations.len()),
        (1, 1, 0)
    );
}

#[test]
fn a_named_screen_and_a_picture_prefix_narrow_the_check() {
    let other = Options {
        screen: Some("Other".into()),
        ..Options::default()
    };
    assert_eq!(screen(nested(rounded(24.0)), &[], &other).screens, 0);
    let pictures = Options {
        picture_prefixes: vec!["Scr".into()],
        ..Options::default()
    };
    assert_eq!(screen(nested(rounded(24.0)), &[], &pictures).screens, 0);
}

/// A plate drawn 160 x 160 from a picture with a corner of 16 and a frame of 4, and a box 10 px in.
fn on_plate(inner: f64) -> Report {
    let art = picture(&plate_pixels(48, 16.0, 4));
    let children: Vec<u64> = (10..19).collect();
    let mut inside = vec![layer(
        3,
        "frame",
        "Plate",
        [20.0, 20.0, 160.0, 160.0],
        json!({"children": children}),
    )];
    inside.extend(slices(10, 3, &art, 20.0, 120.0));
    inside.push(layer(
        4,
        "rectangle",
        "Inner",
        [30.0, 30.0, 140.0, 140.0],
        rounded(inner),
    ));
    screen(inside, &[&art], &Options::default())
}

#[test]
fn the_window_of_a_plate_is_measured_in_its_picture() {
    // The window stands 4 px in with a radius of 12, so 6 px further in a radius of 6 is concentric.
    let report = on_plate(6.0);
    assert_eq!((report.pairs, report.violations.len()), (1, 0));
    let report = on_plate(14.0);
    let [found] = report.violations.as_slice() else {
        panic!("one violation")
    };
    assert!((found.outer_radius - 12.0).abs() < 1.0, "{found}");
    assert!((found.miss - 8.0).abs() < 1.0, "{found}");
}

#[test]
fn plates_that_share_only_a_corner_picture_are_measured_apart() {
    let framed = picture(&plate_pixels(48, 16.0, 4));
    let bare = picture(&plate_pixels(48, 16.0, 0));
    let plate = |id: u64, first: u64, x: f64, rest: &Picture| {
        let children: Vec<u64> = (first..first + 9).collect();
        let bounds = [x, 0.0, 90.0, 90.0];
        let mut layers = vec![layer(
            id,
            "frame",
            "Plate",
            bounds,
            json!({"children": children}),
        )];
        layers.extend(slices(first, id, rest, 20.0, 50.0));
        layers[1]["fills"] = slices(first, id, &framed, 20.0, 50.0)[0]["fills"].clone();
        let inner = [x + 10.0, 10.0, 70.0, 70.0];
        layers.push(layer(id + 1, "rectangle", "Inner", inner, rounded(14.0)));
        layers
    };
    let mut inside = plate(3, 10, 0.0, &framed);
    inside.extend(plate(5, 30, 100.0, &bare));
    let report = screen(inside, &[&framed, &bare], &Options::default());
    // The first box follows the window in the frame, the second the silhouette.
    let outer = report
        .violations
        .iter()
        .map(|found| found.outer_radius.round());
    assert_eq!(outer.collect::<Vec<_>>(), [12.0, 16.0], "{report:?}");
}

/// Two round corners of `corner` over two sharp ones, on boxes that are lower than twice as much.
fn arches(corner: f64) -> Vec<Value> {
    let arch = |corner: f64| json!({"fills": solid(), "corners": [corner, corner, 0.0, 0.0]});
    vec![
        layer(
            3,
            "rectangle",
            "Gate",
            [20.0, 20.0, 160.0, 120.0],
            arch(80.0),
        ),
        layer(
            4,
            "rectangle",
            "Hole",
            [30.0, 30.0, 140.0, 110.0],
            arch(corner),
        ),
    ]
}

#[test]
fn an_arch_in_an_arch_is_concentric() {
    let report = screen(arches(70.0), &[], &Options::default());
    assert_eq!((report.pairs, report.violations), (1, vec![]));

    let report = screen(arches(55.0), &[], &Options::default());
    let [flat] = &report.violations[..] else {
        panic!("half of the height is too little: {report:?}");
    };
    assert_eq!((flat.outer_radius, flat.inner_radius), (80.0, 55.0));
    assert_eq!(flat.miss, -15.0);
}
