//! `LayoutSpec` as a Bevy `Node`.

use bevy::prelude::*;
use figcraft_bevy_schema::{
    AxisSizing, Constraints, FillSpec, FlexDir, HConstraint, LayoutSpec, Pin, SafeAreaAnchor,
    StrokeAlign, TransformSpec, UiNode, UiNodeKind, VConstraint,
};

use crate::flow::{flowing, lay_out_children, limit, loosen, sizing};

/// The box that holds a node, as the design file draws it.
#[derive(Clone, Copy)]
pub(crate) struct Parent {
    size: Vec2,
    /// Its border: Bevy places absolute children inside it, FigCraft does not.
    inset: f32,
    flow: FlexDir,
    /// The box is the whole screen. The design frame stands in its middle, at the top edge for what
    /// is anchored to the top and at the bottom edge for what is anchored to the bottom.
    is_screen: bool,
    /// The box is as wide as every screen, so the design frame stands in its middle too.
    is_wide: bool,
}

impl Parent {
    pub fn of(node: &UiNode) -> Self {
        let rect = node.layout.rect();
        Self {
            size: Vec2::new(rect.width, rect.height),
            inset: border(node),
            flow: match node.layout {
                LayoutSpec::Flex { direction, .. } => direction,
                _ => FlexDir::Row,
            },
            is_screen: false,
            is_wide: false,
        }
    }

    /// The box of `node`, which is as wide as the screen where `is_wide`. An auto layout places its
    /// children itself.
    pub fn across(node: &UiNode, is_wide: bool) -> Self {
        let is_flex = matches!(node.layout, LayoutSpec::Flex { .. });
        Self {
            is_wide: is_wide && !is_flex,
            ..Self::of(node)
        }
    }

    /// A box of `size` with nothing around or in it.
    pub fn room(size: Vec2) -> Self {
        Self {
            size,
            inset: 0.0,
            flow: FlexDir::Row,
            is_screen: false,
            is_wide: false,
        }
    }

    pub fn screen(root: &UiNode, frame: [f32; 2]) -> Self {
        Self {
            size: frame.into(),
            is_screen: true,
            is_wide: true,
            ..Self::of(root)
        }
    }

    fn holds(&self, spec: &UiNode, pin: Pin) -> [Hold; 2] {
        let Constraints {
            horizontal,
            vertical,
        } = pin.constraints;
        let across = self.holds_across(spec, horizontal);
        if !self.is_screen {
            return [across, vertical.into()];
        }
        let along = match (pin.safe_area_anchor, vertical) {
            (SafeAreaAnchor::Top, _) => Hold::Start,
            (SafeAreaAnchor::Bottom, _) => Hold::End,
            (SafeAreaAnchor::Center, _) => Hold::Center,
            (SafeAreaAnchor::Stretch, VConstraint::Scale) => Hold::Scale,
            (SafeAreaAnchor::Stretch, _) => Hold::Both,
        };
        [across, along]
    }

    /// On a wider screen the design frame stays whole: only what spans it follows. `left` is also what
    /// a layer has that nobody gave a constraint.
    fn holds_across(&self, spec: &UiNode, horizontal: HConstraint) -> Hold {
        let [is_across, is_down] = self.covered_by(spec);
        let spans = is_flat(spec) && is_across && (is_down || !self.is_screen);
        match horizontal {
            HConstraint::Left if self.is_wide && spans => Hold::Both,
            HConstraint::Left if self.is_wide => Hold::Center,
            HConstraint::Right if self.is_screen => Hold::Center,
            _ => horizontal.into(),
        }
    }

    /// Whether `spec` reaches over the box from side to side, and from top to bottom.
    fn covered_by(&self, spec: &UiNode) -> [bool; 2] {
        let rect = spec.layout.rect();
        let covers = |at: f32, length: f32, room: f32| at <= 0.0 && at + length >= room;
        [
            covers(rect.x, rect.width, self.size.x),
            covers(rect.y, rect.height, self.size.y),
        ]
    }
}

/// Paint alone, such as a veil or the plate of a bar, which looks the same at any width. A picture would
/// lose its shape there, and a box would pull its children apart.
fn is_flat(spec: &UiNode) -> bool {
    let is_leaf = spec.children.is_empty()
        && spec.text.is_none()
        && spec.node_kind != UiNodeKind::ComponentVariantHost;
    let stretches = |fill: &FillSpec| {
        matches!(
            fill,
            FillSpec::Solid { .. } | FillSpec::LinearGradient { .. } | FillSpec::NineSlice { .. }
        )
    };
    is_leaf && !spec.fills.is_empty() && spec.fills.iter().all(stretches)
}

/// Width of the stroke inside the box. The others lie around it.
pub(crate) fn inside_stroke(node: &UiNode) -> f32 {
    match &node.stroke {
        Some(stroke) if stroke.align == StrokeAlign::Inside => stroke.weight,
        _ => 0.0,
    }
}

/// Width of the border: an inside stroke that takes room from the children, as in Bevy every border
/// does.
pub(crate) fn border(node: &UiNode) -> f32 {
    match node.layout {
        LayoutSpec::Flex {
            strokes_included: false,
            ..
        } => 0.0,
        _ => inside_stroke(node),
    }
}

/// Which edges of the parent a box keeps its distance to, along one axis.
#[derive(Clone, Copy)]
enum Hold {
    Start,
    End,
    Center,
    Both,
    Scale,
}

impl From<HConstraint> for Hold {
    fn from(horizontal: HConstraint) -> Self {
        match horizontal {
            HConstraint::Left => Self::Start,
            HConstraint::Right => Self::End,
            HConstraint::Center => Self::Center,
            HConstraint::LeftRight => Self::Both,
            HConstraint::Scale => Self::Scale,
        }
    }
}

impl From<VConstraint> for Hold {
    fn from(vertical: VConstraint) -> Self {
        match vertical {
            VConstraint::Top => Self::Start,
            VConstraint::Bottom => Self::End,
            VConstraint::Center => Self::Center,
            VConstraint::TopBottom => Self::Both,
            VConstraint::Scale => Self::Scale,
        }
    }
}

/// One axis of an absolute box.
struct Span {
    start: Val,
    end: Val,
    size: Val,
    margin: Val,
}

/// `size` is `Auto` for a box that hugs its content.
fn span(hold: Hold, at: f32, length: f32, size: Val, room: f32, inset: f32) -> Span {
    let start = px(at - inset);
    let end = px(room - at - length - inset);
    let free = Span {
        start: auto(),
        end: auto(),
        size,
        margin: Val::ZERO,
    };
    match hold {
        Hold::Start => Span { start, ..free },
        Hold::End => Span { end, ..free },
        Hold::Center => Span {
            start: percent(50),
            margin: px(at - room * 0.5),
            ..free
        },
        Hold::Both => Span {
            start,
            end,
            size: auto(),
            ..free
        },
        Hold::Scale => {
            let share = |length: f32| percent(100.0 * length / (room - 2.0 * inset));
            Span {
                start: share(at - inset),
                size: share(length),
                ..free
            }
        }
    }
}

fn absolute(layout: &LayoutSpec, holds: [Hold; 2], parent: Parent) -> Node {
    let (rect, room, inset) = (layout.rect(), parent.size, parent.inset);
    let [width, height] = drawn_size(layout);
    let x = span(holds[0], rect.x, rect.width, width, room.x, inset);
    let y = span(holds[1], rect.y, rect.height, height, room.y, inset);
    Node {
        position_type: PositionType::Absolute,
        left: x.start,
        right: x.end,
        top: y.start,
        bottom: y.end,
        width: x.size,
        height: y.size,
        margin: UiRect {
            left: x.margin,
            top: y.margin,
            ..default()
        },
        ..default()
    }
}

/// Fixed as drawn, unless the content sets the size.
fn drawn(sizing: AxisSizing, length: f32) -> Val {
    match sizing {
        AxisSizing::Fixed(size) => px(size),
        AxisSizing::Hug => auto(),
        AxisSizing::Fill => px(length),
    }
}

fn drawn_size(layout: &LayoutSpec) -> [Val; 2] {
    let rect = layout.rect();
    let (width, height) = sizing(layout);
    [drawn(width, rect.width), drawn(height, rect.height)]
}

/// Where `spec` stands in `parent`, and how it lays out its own children.
pub(crate) fn node_in(spec: &UiNode, parent: Parent) -> Node {
    let mut node = place_in(spec, parent);
    lay_out_children(&spec.layout, &mut node);
    node
}

/// Where `spec` stands in `parent`.
pub(crate) fn place_in(spec: &UiNode, parent: Parent) -> Node {
    let mut node = match spec.layout.pin() {
        Some(pin) => absolute(&spec.layout, parent.holds(spec, pin), parent),
        None => flowing(spec, parent.flow),
    };
    limit(&spec.layout, &mut node);
    loosen(&spec.layout, &mut node);
    node
}

/// Whether the parent, and not the content, sets the width and the height of `spec`.
pub(crate) fn stretched_in(spec: &UiNode, parent: Parent) -> [bool; 2] {
    if let Some(pin) = spec.layout.pin() {
        let holds = parent.holds(spec, pin);
        return holds.map(|hold| matches!(hold, Hold::Both | Hold::Scale));
    }
    let (width, height) = sizing(&spec.layout);
    [width, height].map(|sizing| sizing == AxisSizing::Fill)
}

/// Whether `spec` is as wide as every screen, as `parent` is.
pub(crate) fn is_wide_in(spec: &UiNode, parent: Parent) -> bool {
    parent.is_wide && parent.covered_by(spec)[0] && stretched_in(spec, parent)[0]
}

/// A tree of its own, which the game places: its place in the design file says nothing.
pub(crate) fn node_alone(layout: &LayoutSpec) -> Node {
    let mut node = box_alone(layout);
    lay_out_children(layout, &mut node);
    node
}

/// The box of a tree of its own.
pub(crate) fn box_alone(layout: &LayoutSpec) -> Node {
    let [width, height] = drawn_size(layout);
    let mut node = Node {
        width,
        height,
        flex_shrink: 0.0,
        ..default()
    };
    limit(layout, &mut node);
    loosen(layout, &mut node);
    node
}

/// A variant in its host, which it fills where the host is `stretched`.
pub(crate) fn node_in_host(layout: &LayoutSpec, stretched: [bool; 2]) -> Node {
    let mut node = node_alone(layout);
    let [is_wide, is_high] = stretched;
    if is_wide {
        node.width = percent(100);
    }
    if is_high {
        node.height = percent(100);
    }
    node
}

/// A box over the whole parent.
pub(crate) fn node_over_all(layout: &LayoutSpec) -> Node {
    let mut node = Node {
        position_type: PositionType::Absolute,
        width: percent(100),
        height: percent(100),
        ..default()
    };
    lay_out_children(layout, &mut node);
    node
}

pub(crate) fn ui_transform(spec: TransformSpec) -> UiTransform {
    UiTransform {
        rotation: Rot2::radians(spec.rotation),
        scale: spec.scale.into(),
        ..default()
    }
}
