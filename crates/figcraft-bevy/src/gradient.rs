//! Linear gradients as the shaders read them.

use bevy::log::warn;
use bevy::prelude::*;
use bevy::render::render_resource::ShaderType;
use figcraft_bevy_schema::GradientStop;

use crate::color::color;

/// Length of `stops` in `gradient.wgsl`.
const MOST_STOPS: usize = 16;

#[derive(Debug, Clone)]
pub(crate) struct Gradient {
    /// Position and colour, in order.
    pub stops: Vec<(f32, Color)>,
    /// Its start and its slope, in parts of the box.
    run: Vec4,
}

impl Gradient {
    pub fn new([from, to]: [Vec2; 2], stops: &[GradientStop], opacity: f32) -> Self {
        let run = to - from;
        let slope = run / run.length_squared().max(f32::EPSILON);
        let mut sorted = stops.to_vec();
        sorted.sort_by(|a, b| a.position.total_cmp(&b.position));
        if sorted.len() > MOST_STOPS {
            warn!(
                "a gradient shows its first {MOST_STOPS} stops, not all {}",
                sorted.len()
            );
            sorted.truncate(MOST_STOPS);
        }
        let stops = sorted.iter();
        Self {
            stops: stops
                .map(|stop| (stop.position, color(stop.srgb, opacity)))
                .collect(),
            run: Vec4::from((from, slope)),
        }
    }

    pub fn plain(color: Color) -> Self {
        Self {
            stops: vec![(0.0, color)],
            run: Vec4::ZERO,
        }
    }
}

/// `Gradient` in `gradient.wgsl`.
#[derive(ShaderType, Debug, Clone, Copy)]
pub(crate) struct GradientUniform {
    run: Vec4,
    shape: Vec4,
    stops: [Stop; MOST_STOPS],
}

#[derive(ShaderType, Debug, Clone, Copy, Default)]
struct Stop {
    color: Vec4,
    place: Vec4,
}

impl From<&Gradient> for GradientUniform {
    fn from(gradient: &Gradient) -> Self {
        let mut stops = [Stop::default(); MOST_STOPS];
        for (stop, (position, color)) in stops.iter_mut().zip(&gradient.stops) {
            stop.color = color.to_srgba().to_vec4();
            stop.place.x = *position;
        }
        Self {
            run: gradient.run,
            shape: Vec4::X * gradient.stops.len() as f32,
            stops,
        }
    }
}
