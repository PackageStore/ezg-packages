//! Box and auto layout of a layer.

use anyhow::{Result, bail};
use figcraft_bevy_schema::{
    AxisSizing, Constraints, FlexDir, HConstraint, LayoutSpec, Pin, Rect, SafeAreaAnchor,
    SizeLimits, TransformSpec, VConstraint,
};

use super::{named, named_or_default};
use crate::geometry::Affine;
use crate::raw::{RawLayout, RawNode};
use crate::resolve::Layer;

/// What holds a layer, and so says who places it.
#[derive(Debug, Clone, Copy)]
pub enum Parent<'a> {
    /// The layer is a component: the game places it.
    Game,
    /// The layer is a screen, which fills the safe area.
    SafeArea,
    /// A screen of this height without auto layout, with these layers on it.
    Screen {
        height: f32,
        layers: &'a [Layer],
    },
    /// A box without auto layout.
    Box,
    AutoLayout,
}

impl RawNode {
    /// The auto layout that places the children in a row or a column.
    pub fn flow(&self) -> Option<(FlexDir, &RawLayout)> {
        let layout = self.layout.as_ref()?;
        match layout.mode.as_str() {
            "horizontal" => Some((FlexDir::Row, layout)),
            "vertical" => Some((FlexDir::Column, layout)),
            _ => None,
        }
    }
}

pub fn layout_of(node: &RawNode, parent: Parent) -> Result<LayoutSpec> {
    let rect = rect_of(node, parent);
    let child = node.child_layout.clone().unwrap_or_default();
    let width_sizing = sizing(&child.sizing_h, rect.width)?;
    let height_sizing = sizing(&child.sizing_v, rect.height)?;
    let limits = SizeLimits {
        min_width: child.min_w,
        max_width: child.max_w,
        min_height: child.min_h,
        max_height: child.max_h,
    };
    let flows = matches!(parent, Parent::AutoLayout) && !child.absolute;
    let pin = if flows {
        None
    } else {
        Some(pin_of(node, rect, parent)?)
    };
    if let Some((direction, layout)) = node.flow() {
        return Ok(LayoutSpec::Flex {
            direction,
            wrap: layout.wrap,
            gap: layout.gap,
            cross_gap: layout.cross_gap,
            padding: layout.padding.into(),
            strokes_included: layout.strokes_included,
            main_align: named_or_default(&layout.main_align)?,
            cross_align: named_or_default(&layout.cross_align)?,
            width_sizing,
            height_sizing,
            limits,
            rect,
            pin,
        });
    }
    Ok(match pin {
        Some(Pin {
            constraints,
            safe_area_anchor,
        }) => LayoutSpec::Absolute {
            rect,
            constraints,
            safe_area_anchor,
        },
        None => LayoutSpec::FlowItem {
            width_sizing,
            height_sizing,
            limits,
            rect,
        },
    })
}

/// A turned layer keeps its own size around its middle.
fn rect_of(node: &RawNode, parent: Parent) -> Rect {
    let [width, height] = node.size();
    let (x, y) = match parent {
        Parent::Game | Parent::SafeArea => (0.0, 0.0),
        _ => {
            let middle = node.local_matrix().apply(width / 2.0, height / 2.0);
            (middle.0 - width / 2.0, middle.1 - height / 2.0)
        }
    };
    let [x, y, width, height] = [x, y, width, height].map(|side| side as f32);
    Rect {
        x,
        y,
        width,
        height,
    }
}

/// `None` for a layer that is only moved. That of a component or a screen says how it lies on its page, no more.
pub fn transform_of(node: &RawNode, parent: Parent) -> Option<TransformSpec> {
    let matrix = node.local_matrix();
    if matches!(parent, Parent::Game | Parent::SafeArea) || matrix.is_plain_move() {
        return None;
    }
    let Affine([a, b, c, d, _, _]) = matrix;
    let width = a.hypot(b);
    let height = (a * d - b * c) / width;
    Some(TransformSpec {
        rotation: b.atan2(a) as f32,
        scale: [width as f32, height as f32],
    })
}

/// Turned and scaled boxes keep their right angles, slanted ones do not.
pub fn is_slanted(node: &RawNode) -> bool {
    let Affine([a, b, c, d, _, _]) = node.local_matrix();
    (a * c + b * d).abs() > 1e-6
}

/// FigCraft says nothing for a layer of a fixed size.
fn sizing(name: &str, length: f32) -> Result<AxisSizing> {
    Ok(match name {
        "" | "fixed" => AxisSizing::Fixed(length),
        "hug" => AxisSizing::Hug,
        "fill" => AxisSizing::Fill,
        _ => bail!("unknown sizing {name:?}"),
    })
}

fn pin_of(node: &RawNode, rect: Rect, parent: Parent) -> Result<Pin> {
    let constraints = match parent {
        Parent::Game => return Ok(Pin::default()),
        Parent::SafeArea => Constraints {
            horizontal: HConstraint::LeftRight,
            vertical: VConstraint::TopBottom,
        },
        _ => {
            let raw = node.constraints.clone().unwrap_or_default();
            Constraints {
                horizontal: named(&raw.horizontal)?,
                vertical: named(&raw.vertical)?,
            }
        }
    };
    let mut pin = Pin::from(constraints);
    if let Parent::Screen { height, layers } = parent
        && constraints.vertical == VConstraint::Top
    {
        pin.safe_area_anchor = free_anchor(rect, height, layers);
    }
    Ok(pin)
}

/// `top` is also what a layer has that nobody gave a constraint. On a screen it then holds on to the edges it reaches, or
/// else to that of the half of the design frame it starts in: what starts high goes on under what is above it.
fn free_anchor(rect: Rect, height: f32, layers: &[Layer]) -> SafeAreaAnchor {
    let is_at_foot = rect.y + rect.height >= height;
    if rect.y <= 0.0 && is_at_foot {
        return SafeAreaAnchor::Stretch;
    }
    if is_at_foot || list_top(rect, layers) > height / 2.0 {
        return SafeAreaAnchor::Bottom;
    }
    SafeAreaAnchor::Top
}

/// Where the list starts that a layer at `rect` belongs to, so that no screen tears it apart: layers of one size under each
/// other, with less than one of them between two.
fn list_top(rect: Rect, layers: &[Layer]) -> f32 {
    let is_same = |a: f32, b: f32| (a - b).abs() < 0.5;
    let is_above = |it: &Rect| {
        let is_like = is_same(it.width, rect.width) && is_same(it.height, rect.height);
        let step = rect.y - it.y;
        is_like && is_same(it.x, rect.x) && step > 0.0 && step < 2.0 * rect.height
    };
    let free = layers.iter().filter(|it| is_free(&it.node));
    let above = free.map(|it| rect_of(&it.node, Parent::Box)).find(is_above);
    above.map_or(rect.y, |above| list_top(above, layers))
}

fn is_free(node: &RawNode) -> bool {
    let constraints = node.constraints.as_ref();
    constraints.is_none_or(|it| it.vertical == "top")
}
