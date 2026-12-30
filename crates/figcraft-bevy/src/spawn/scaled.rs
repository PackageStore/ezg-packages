//! A node and all that is in it, drawn smaller or larger.

use figcraft_bevy_schema::{
    AxisSizing, CornerRadii, Edges, FillSpec, LayoutSpec, LetterSpacingSpec, LineHeightSpec, Rect,
    SizeLimits, TextSpec, UiNode,
};

pub(super) fn scaled(node: &UiNode, by: f32) -> UiNode {
    let mut node = node.clone();
    if by != 1.0 {
        scale(&mut node, by);
    }
    node
}

fn scale(node: &mut UiNode, by: f32) {
    scale_layout(&mut node.layout, by);
    node.radii = scaled_radii(node.radii, by);
    node.fills.iter_mut().for_each(|fill| scale_fill(fill, by));
    if let Some(stroke) = &mut node.stroke {
        stroke.weight *= by;
    }
    for shadow in &mut node.shadows {
        scale_shadow(&mut shadow.offset, &mut shadow.blur, &mut shadow.spread, by);
    }
    for shadow in &mut node.inner_shadows {
        scale_shadow(&mut shadow.offset, &mut shadow.blur, &mut shadow.spread, by);
    }
    if let Some(text) = &mut node.text {
        scale_text(text, by);
    }
    node.children.iter_mut().for_each(|child| scale(child, by));
}

fn scale_layout(layout: &mut LayoutSpec, by: f32) {
    match layout {
        LayoutSpec::Absolute { rect, .. } => *rect = scaled_rect(*rect, by),
        LayoutSpec::Flex {
            gap,
            cross_gap,
            padding,
            width_sizing,
            height_sizing,
            limits,
            rect,
            ..
        } => {
            *gap *= by;
            *cross_gap *= by;
            *padding = scaled_edges(*padding, by);
            scale_size([width_sizing, height_sizing], limits, rect, by);
        }
        LayoutSpec::FlowItem {
            width_sizing,
            height_sizing,
            limits,
            rect,
        } => scale_size([width_sizing, height_sizing], limits, rect, by),
    }
}

fn scale_size(sizings: [&mut AxisSizing; 2], limits: &mut SizeLimits, rect: &mut Rect, by: f32) {
    for sizing in sizings {
        if let AxisSizing::Fixed(size) = sizing {
            *size *= by;
        }
    }
    let scaled = |limit: Option<f32>| limit.map(|limit| limit * by);
    *limits = SizeLimits {
        min_width: scaled(limits.min_width),
        max_width: scaled(limits.max_width),
        min_height: scaled(limits.min_height),
        max_height: scaled(limits.max_height),
    };
    *rect = scaled_rect(*rect, by);
}

fn scaled_rect(rect: Rect, by: f32) -> Rect {
    Rect {
        x: rect.x * by,
        y: rect.y * by,
        width: rect.width * by,
        height: rect.height * by,
    }
}

fn scaled_edges(edges: Edges, by: f32) -> Edges {
    Edges {
        top: edges.top * by,
        right: edges.right * by,
        bottom: edges.bottom * by,
        left: edges.left * by,
    }
}

fn scaled_radii(radii: CornerRadii, by: f32) -> CornerRadii {
    CornerRadii {
        top_left: radii.top_left * by,
        top_right: radii.top_right * by,
        bottom_right: radii.bottom_right * by,
        bottom_left: radii.bottom_left * by,
    }
}

/// All but these are fractions of the box or of the texture.
fn scale_fill(fill: &mut FillSpec, by: f32) {
    match fill {
        FillSpec::Image { tile_scale, .. } => *tile_scale *= by,
        FillSpec::NineSlice { slice, .. } => slice.max_corner_scale *= by,
        FillSpec::Solid { .. } | FillSpec::LinearGradient { .. } | FillSpec::Arc { .. } => {}
    }
}

fn scale_shadow(offset: &mut [f32; 2], blur: &mut f32, spread: &mut f32, by: f32) {
    *offset = offset.map(|offset| offset * by);
    *blur *= by;
    *spread *= by;
}

/// Shares of the font size follow it.
fn scale_text(text: &mut TextSpec, by: f32) {
    let style = &mut text.style;
    style.font_size *= by;
    if let LineHeightSpec::Pixels(height) = &mut style.line_height {
        *height *= by;
    }
    if let LetterSpacingSpec::Pixels(spacing) = &mut style.letter_spacing {
        *spacing *= by;
    }
    if let Some(shadow) = &mut style.shadow {
        shadow.offset = shadow.offset.map(|offset| offset * by);
        shadow.blur *= by;
    }
    for outline in [&mut style.outline, &mut text.outline]
        .into_iter()
        .flatten()
    {
        outline.width_px *= by;
    }
}
