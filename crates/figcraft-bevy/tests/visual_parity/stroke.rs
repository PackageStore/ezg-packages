//! Inside strokes over the fill of their box.

use bevy::prelude::*;
use figcraft_bevy::schema::*;

use super::common::{RED, component, frame, image, rect, solid};
use super::{GREEN, draw, gold};

const CELL: f32 = 140.0;
/// Off the pixels, so the straight edges cover parts of them too.
const CARD: [f32; 4] = [10.3, 10.7, 120.0, 90.0];
const ROUND: f32 = 40.0;
const WEIGHT: f32 = 4.0;
/// More than a rounding of the colours.
const SEEN: f32 = 0.002;

/// A fill of green below a stroke of red, on the blue ground.
fn stroked(fill: FillSpec, radius: f32) -> UiNode {
    let mut card = frame("Card", CARD);
    card.radii = CornerRadii::all(radius);
    card.fills = vec![fill];
    card.stroke = Some(StrokeSpec::solid(WEIGHT, StrokeAlign::Inside, RED));
    card
}

/// `card` with its stroke in a gradient, from one red to the same.
fn graded(mut card: UiNode) -> UiNode {
    let stroke = card.stroke.as_mut().expect("a stroke");
    stroke.paint = StrokePaint::LinearGradient {
        from: [0.5, 0.0],
        to: [0.5, 1.0],
        stops: [0.0, 1.0].map(red).into(),
    };
    card
}

fn red(position: f32) -> GradientStop {
    let srgb = RED;
    GradientStop { position, srgb }
}

/// The stroke of `card` takes no room from its children.
fn free(mut card: UiNode) -> UiNode {
    card.layout = LayoutSpec::Flex {
        direction: FlexDir::Row,
        wrap: false,
        gap: 0.0,
        cross_gap: 0.0,
        padding: default(),
        strokes_included: false,
        main_align: MainAlign::Min,
        cross_align: CrossAlign::Min,
        width_sizing: AxisSizing::Fixed(CARD[2]),
        height_sizing: AxisSizing::Fixed(CARD[3]),
        limits: default(),
        rect: rect(CARD),
        pin: Some(Pin::default()),
    };
    card
}

/// `card` in a box that clips with round corners.
fn clipped(card: UiNode) -> UiNode {
    let mut window = frame("Window", [0.0, 0.0, CELL, CELL]);
    window.radii = CornerRadii::all(2.0);
    window.clip_children = true;
    window.children = vec![card];
    window
}

fn green(scale_mode: ImageScaleMode) -> FillSpec {
    let mut green = image("green.png", default());
    if let FillSpec::Image { scale_mode: it, .. } = &mut green {
        *it = scale_mode;
    }
    green
}

fn gradient() -> FillSpec {
    let stop = |position| GradientStop {
        position,
        srgb: GREEN,
    };
    FillSpec::LinearGradient {
        from: [0.5, 0.0],
        to: [0.5, 1.0],
        stops: vec![stop(0.0), stop(1.0)],
    }
}

type Card = (&'static str, UiNode);

/// Boxes whose fill and stroke are nodes of their own.
fn piles() -> Vec<Card> {
    let plate = FillSpec::NineSlice {
        asset_path: "green.png".into(),
        slice: NineSliceSpec {
            border: [2.0; 4],
            max_corner_scale: 1.0,
        },
        tint_srgb: None,
        filters: default(),
    };
    let round = |fill| free(stroked(fill, ROUND));
    let square = |fill| free(stroked(fill, 0.0));
    let picture = || green(ImageScaleMode::Fill);
    vec![
        ("colour", round(solid(GREEN))),
        ("clipped colour", clipped(round(solid(GREEN)))),
        ("gradient", round(gradient())),
        ("picture", round(picture())),
        ("clipped picture", clipped(round(picture()))),
        ("plate", square(plate)),
        ("tiles", square(green(ImageScaleMode::Tile))),
        ("colour in a gradient", graded(round(solid(GREEN)))),
        ("picture in a gradient", graded(round(picture()))),
        ("clipped in a gradient", clipped(graded(round(picture())))),
    ]
}

fn green_texels() -> Image {
    let mut texels = gold();
    for at in 0..64 {
        let green = Color::srgb(0.0, 1.0, 0.0);
        let texel = texels.set_color_at(at % 8, at / 8, green);
        texel.expect("a texel");
    }
    texels
}

/// How far the middle of a pixel is inside the edge of a round box at `rect`, in pixels.
pub fn depth([x, y]: [u32; 2], rect: [f32; 4], radius: f32) -> f32 {
    let [left, top, width, height] = rect;
    let half = 0.5 * Vec2::new(width, height);
    let at = UVec2::new(x, y).as_vec2() + 0.5 - Vec2::new(left, top) - half;
    let out = at.abs() - half + radius;
    radius - out.max(Vec2::ZERO).length() - out.max_element().min(0.0)
}

/// The largest linear share of the fill on the outer half of the stroke and around it, and of the
/// ground within, for each of `cards`.
fn leaks(cards: &[Card], scale: f32) -> Vec<[f32; 2]> {
    let mut row = frame("Row", [0.0, 0.0, CELL * cards.len() as f32, CELL]);
    let cells = cards.iter().zip(0u8..).map(|((_, card), at)| {
        let mut cell = frame("Cell", [CELL * f32::from(at), 0.0, CELL, CELL]);
        cell.children = vec![card.clone()];
        cell
    });
    row.children = cells.collect();
    let pixel = draw(component(row), scale, vec![("green.png", green_texels())]);

    let side = (CELL * scale).round() as u32;
    let middle = 0.5 * (WEIGHT * scale).floor().max(1.0);
    let leak = |((name, card), cell): (&Card, u32)| {
        let card = card.children.first().unwrap_or(card);
        let (mut leak, mut most) = ([0.0_f32; 2], Vec3::ZERO);
        for (x, y) in (0..side).flat_map(|x| (0..side).map(move |y| (x, y))) {
            let [r, g, b, _] = pixel(cell * side + x, y);
            let shares = Color::srgb_u8(r, g, b).to_linear().to_vec3();
            most = most.max(shares);
            if depth(
                [x, y],
                CARD.map(|it| it * scale),
                card.radii.top_left * scale,
            ) < middle
            {
                leak[0] = leak[0].max(shares.y);
            } else {
                leak[1] = leak[1].max(shares.z);
            }
        }
        let is_drawn = most.min_element() > 0.5;
        assert!(is_drawn, "{name}: stroke, fill and ground are {most:?}");
        leak
    };
    cards.iter().zip(0..).map(leak).collect()
}

#[track_caller]
fn assert_hides_its_edge(cards: &[Card], scales: &[f32]) {
    for scale in scales {
        for ((name, _), [fill, _]) in cards.iter().zip(leaks(cards, *scale)) {
            assert!(fill < SEEN, "{name} at {scale}: {fill} of the fill");
        }
    }
}

#[test]
fn no_fill_shows_around_a_stroke() {
    assert_hides_its_edge(&piles(), &[1.0, 0.75, 0.5, 0.45]);
}

#[test]
fn no_fill_shows_around_a_stroke_that_takes_room() {
    let cards = [
        ("one node", stroked(solid(GREEN), ROUND)),
        ("gradient", stroked(gradient(), ROUND)),
    ];
    assert_hides_its_edge(&cards, &[1.0, 0.75, 0.5]);
}

/// Bevy draws a border of whole pixels. One of a single pixel has no middle to hide an edge under.
#[test]
fn no_ground_shows_between_a_stroke_and_its_fill() {
    let cards = piles();
    for scale in [1.0, 0.75, 0.5] {
        for ((name, _), [_, ground]) in cards.iter().zip(leaks(&cards, scale)) {
            assert!(ground < SEEN, "{name} at {scale}: {ground} of the ground");
        }
    }
}
