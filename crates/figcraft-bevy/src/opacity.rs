//! Fades a tree. Bevy has no opacity for a UI node and what is in it.

use bevy::ecs::query::QueryData;
use bevy::prelude::*;
use bevy::ui::{BackgroundGradient, Gradient};

use crate::arc::UiArc;
use crate::filter::Filtered;
use crate::inner_shadow::InnerShadows;
use crate::layer::Layer;
use crate::shadow::CutShadow;
use crate::stroke::GradientStroke;

/// Opacity of a node and all below it, from 0 to 1. Those of nested nodes multiply.
///
/// It fades every colour on its own, so what a node covers shows through while it fades. Only what the
/// design file fades does so as one picture: a group, or a text with an outline or a shadow. A node
/// added below a faded one takes its opacity at the next change.
#[derive(Component, Debug, Clone, Copy, PartialEq, Deref, DerefMut)]
pub struct UiOpacity(pub f32);

impl Default for UiOpacity {
    fn default() -> Self {
        Self(1.0)
    }
}

/// Alphas of a faded node from before the fade, in the order of [`InksItem::each`].
#[derive(Component)]
pub(crate) struct Faded(Vec<f32>);

/// Every colour a node draws with. One with a layer draws that in the end, which fades all the others.
#[derive(QueryData)]
#[query_data(mutable)]
pub(crate) struct Inks {
    layer: Option<&'static mut Layer>,
    fill: Option<&'static mut BackgroundColor>,
    gradient: Option<&'static mut BackgroundGradient>,
    border: Option<&'static mut BorderColor>,
    outline: Option<&'static mut Outline>,
    picture: Option<&'static mut ImageNode>,
    filtered: Option<&'static mut Filtered>,
    arc: Option<&'static mut UiArc>,
    stroke: Option<&'static mut GradientStroke>,
    text: Option<&'static mut TextColor>,
    text_shadow: Option<&'static mut TextShadow>,
    shadow: Option<&'static mut BoxShadow>,
    cut_shadow: Option<&'static mut CutShadow>,
    inner_shadows: Option<&'static mut InnerShadows>,
}

impl InksItem<'_, '_> {
    fn each(&mut self, mut visit: impl FnMut(&mut Color)) {
        if let Some(layer) = &mut self.layer {
            visit(&mut layer.ink);
            return;
        }
        if let Some(fill) = &mut self.fill {
            visit(&mut fill.0);
        }
        for gradient in self.gradient.iter_mut().flat_map(|it| &mut it.0) {
            if let Gradient::Linear(gradient) = gradient {
                gradient
                    .stops
                    .iter_mut()
                    .for_each(|stop| visit(&mut stop.color));
            }
        }
        if let Some(border) = &mut self.border {
            let BorderColor {
                top,
                right,
                bottom,
                left,
            } = &mut **border;
            [top, right, bottom, left].into_iter().for_each(&mut visit);
        }
        if let Some(outline) = &mut self.outline {
            visit(&mut outline.color);
        }
        if let Some(picture) = &mut self.picture {
            visit(&mut picture.color);
        }
        if let Some(filtered) = &mut self.filtered {
            visit(&mut filtered.0.color);
        }
        if let Some(arc) = &mut self.arc {
            visit(&mut arc.color);
        }
        for (_, color) in self.stroke.iter_mut().flat_map(|it| &mut it.gradient.stops) {
            visit(color);
        }
        if let Some(text) = &mut self.text {
            visit(&mut text.0);
        }
        if let Some(shadow) = &mut self.text_shadow {
            visit(&mut shadow.color);
        }
        for shadow in self.shadow.iter_mut().flat_map(|it| &mut it.0) {
            visit(&mut shadow.color);
        }
        if let Some(shadow) = &mut self.cut_shadow {
            visit(&mut shadow.color);
        }
        for shadow in self.inner_shadows.iter_mut().flat_map(|it| &mut it.shadows) {
            visit(&mut shadow.color);
        }
    }
}

pub(crate) fn fade(
    mut commands: Commands,
    changed: Query<Entity, Changed<UiOpacity>>,
    opacities: Query<&UiOpacity>,
    layers: Query<(), With<Layer>>,
    parents: Query<&ChildOf>,
    children: Query<&Children>,
    mut inks: Query<(Inks, Option<&Faded>)>,
) {
    for root in &changed {
        let above = || parents.iter_ancestors(root);
        if above().any(|it| changed.contains(it)) {
            continue;
        }
        let above = above().take_while(|it| !layers.contains(*it));
        let above = above.filter_map(|it| opacities.get(it).ok());
        let mut open = vec![(root, above.map(|it| it.0).product::<f32>())];
        while let Some((entity, above)) = open.pop() {
            let opacity = above * opacities.get(entity).map_or(1.0, |it| it.0.clamp(0.0, 1.0));
            if let Ok((mut inks, faded)) = inks.get_mut(entity) {
                apply(&mut commands.entity(entity), &mut inks, faded, opacity);
            }
            let below = if layers.contains(entity) {
                1.0
            } else {
                opacity
            };
            let children = children.get(entity).into_iter().flatten();
            open.extend(children.map(|child| (*child, below)));
        }
    }
}

fn apply(entity: &mut EntityCommands, inks: &mut InksItem, faded: Option<&Faded>, opacity: f32) {
    let write = |inks: &mut InksItem, alphas: &[f32]| {
        let mut alphas = alphas.iter();
        inks.each(|ink| {
            if let Some(alpha) = alphas.next() {
                ink.set_alpha(alpha * opacity);
            }
        });
    };
    match faded {
        Some(Faded(alphas)) => {
            write(inks, alphas);
            if opacity == 1.0 {
                entity.remove::<Faded>();
            }
        }
        None if opacity < 1.0 => {
            let mut alphas = Vec::new();
            inks.each(|ink| alphas.push(ink.alpha()));
            write(inks, &alphas);
            entity.insert(Faded(alphas));
        }
        None => {}
    }
}
