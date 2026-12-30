//! Auto layout as flex.

use bevy::prelude::*;
use figcraft_bevy_schema::{AxisSizing, CrossAlign, FlexDir, LayoutSpec, MainAlign, UiNode};

/// What a line that wraps has to spare, in units of the design file. Bevy scales every length on its
/// own in `f32`, so children that just fill a line may add up to a hair more than it, and the last one
/// would wrap.
const SPARE: f32 = 1.0 / 16.0;

pub(crate) fn sizing(layout: &LayoutSpec) -> (AxisSizing, AxisSizing) {
    match *layout {
        LayoutSpec::Absolute { rect, .. } => (
            AxisSizing::Fixed(rect.width),
            AxisSizing::Fixed(rect.height),
        ),
        LayoutSpec::Flex {
            width_sizing,
            height_sizing,
            ..
        }
        | LayoutSpec::FlowItem {
            width_sizing,
            height_sizing,
            ..
        } => (width_sizing, height_sizing),
    }
}

/// A box in the auto layout of its parent. FigCraft never shrinks one that does not fill.
pub(crate) fn flowing(spec: &UiNode, flow: FlexDir) -> Node {
    let (width, height) = sizing(&spec.layout);
    let (main, cross) = match flow {
        FlexDir::Row => (width, height),
        FlexDir::Column => (height, width),
    };
    let [width, height] = [width, height].map(|sizing| match sizing {
        AxisSizing::Fixed(size) => px(size),
        AxisSizing::Hug | AxisSizing::Fill => auto(),
    });
    let mut node = Node {
        width,
        height,
        margin: turned_room(spec),
        flex_shrink: 0.0,
        ..default()
    };
    if main == AxisSizing::Fill {
        node.flex_grow = 1.0;
        node.flex_shrink = 1.0;
        node.flex_basis = px(0);
        match flow {
            FlexDir::Row => node.min_width = px(0),
            FlexDir::Column => node.min_height = px(0),
        }
    }
    if cross == AxisSizing::Fill {
        node.align_self = AlignSelf::Stretch;
    }
    node
}

/// A turned or scaled box takes the room of the upright box around it, where Bevy goes by the box
/// before the turn.
fn turned_room(spec: &UiNode) -> UiRect {
    let Some(transform) = spec.transform else {
        return UiRect::ZERO;
    };
    let rect = spec.layout.rect();
    let size = Vec2::new(rect.width, rect.height);
    let (sin, cos) = transform.rotation.sin_cos();
    let scaled = size * Vec2::from(transform.scale).abs();
    let around = scaled * cos.abs() + scaled.yx() * sin.abs();
    let room = (around - size) * 0.5;
    UiRect::axes(px(room.x), px(room.y))
}

/// Applies the smallest and the largest size.
pub(crate) fn limit(layout: &LayoutSpec, node: &mut Node) {
    let limits = layout.limits();
    let sides = [
        (&mut node.min_width, limits.min_width),
        (&mut node.max_width, limits.max_width),
        (&mut node.min_height, limits.min_height),
        (&mut node.max_height, limits.max_height),
    ];
    for (side, limit) in sides {
        if let Some(limit) = limit {
            *side = px(limit);
        }
    }
}

/// Gives the lines of a box that wraps something to spare, once its size and its limits are set.
pub(crate) fn loosen(layout: &LayoutSpec, node: &mut Node) {
    let LayoutSpec::Flex {
        direction,
        wrap: true,
        ..
    } = *layout
    else {
        return;
    };
    let lengths = match direction {
        FlexDir::Row => [&mut node.width, &mut node.max_width],
        FlexDir::Column => [&mut node.height, &mut node.max_height],
    };
    for length in lengths {
        if let Val::Px(length) = length {
            *length += SPARE;
        }
    }
}

pub(crate) fn lay_out_children(layout: &LayoutSpec, node: &mut Node) {
    let LayoutSpec::Flex {
        direction,
        wrap,
        gap,
        cross_gap,
        padding,
        main_align,
        cross_align,
        ..
    } = *layout
    else {
        return;
    };
    let (justify, spread) = match main_align {
        MainAlign::Min => (JustifyContent::FlexStart, false),
        MainAlign::Center => (JustifyContent::Center, false),
        MainAlign::Max => (JustifyContent::FlexEnd, false),
        MainAlign::SpaceBetween => (JustifyContent::SpaceBetween, true),
        MainAlign::SpaceAround => (JustifyContent::SpaceAround, true),
        MainAlign::SpaceEvenly => (JustifyContent::SpaceEvenly, true),
    };
    // FigCraft leaves the gap out where it spreads the children.
    let gap = if spread { 0.0 } else { gap };
    let (align, lines) = match cross_align {
        CrossAlign::Min => (AlignItems::FlexStart, AlignContent::FlexStart),
        CrossAlign::Center => (AlignItems::Center, AlignContent::Center),
        CrossAlign::Max => (AlignItems::FlexEnd, AlignContent::FlexEnd),
        CrossAlign::Baseline => (AlignItems::Baseline, AlignContent::FlexStart),
    };
    (node.flex_direction, node.column_gap, node.row_gap) = match direction {
        FlexDir::Row => (FlexDirection::Row, px(gap), px(cross_gap)),
        FlexDir::Column => (FlexDirection::Column, px(cross_gap), px(gap)),
    };
    if wrap {
        node.flex_wrap = FlexWrap::Wrap;
        node.align_content = lines;
    }
    node.justify_content = justify;
    node.align_items = align;
    node.padding = UiRect {
        left: px(padding.left),
        right: px(padding.right),
        top: px(padding.top),
        bottom: px(padding.bottom),
    };
}
