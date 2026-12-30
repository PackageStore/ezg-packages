//! No plate shows a picture that is larger than its box: Bevy would shrink its corners.

use std::collections::HashMap;

use figcraft_bevy_cli::assets::Assets;
use figcraft_bevy_cli::convert::Converter;
use figcraft_bevy_schema::{FillSpec, UiNode, UiTreeKind};

use super::design;

/// Plates that are drawn smaller than the picture of the design: component set, name and side of the box.
const SMALL: [(&str, &str, f32); 3] = [
    ("Btn-Toggle", "Knob", 56.0),
    ("Badge-Tier", "Plate", 34.0),
    ("Badge-Tier", "Plate", 40.0),
];
/// Parts of a design unit that are noise of the numbers.
const NOISE: f32 = 0.02;

/// A plate with the file of its picture and the design units per pixel of its corners.
struct Plate {
    set: String,
    name: String,
    size: [f32; 2],
    file: String,
    corner_scale: f32,
}

fn plates(set: &str, node: &UiNode, found: &mut Vec<Plate>) {
    for fill in &node.fills {
        let FillSpec::NineSlice {
            asset_path, slice, ..
        } = fill
        else {
            continue;
        };
        let rect = node.layout.rect();
        found.push(Plate {
            set: set.to_string(),
            name: node.name.clone(),
            size: [rect.width, rect.height],
            file: asset_path.clone(),
            corner_scale: slice.max_corner_scale,
        });
    }
    let below = node.children.iter();
    below.for_each(|child| plates(set, child, found));
}

#[test]
fn no_plate_has_a_picture_larger_than_its_box() {
    let Some(design) = design() else {
        return;
    };
    let document = &design.archive.document;
    let mut converter = Converter::new(&design.archive, Assets::new(String::new()));
    let mut found = Vec::new();
    for root in document.roots().unwrap() {
        let kind = match document.resolve(root.id).unwrap().type_name() {
            "componentSet" => UiTreeKind::ComponentSet,
            _ => UiTreeKind::Component,
        };
        let Some(tree) = converter.tree(root.id, kind).unwrap() else {
            continue;
        };
        let variants = tree.variants.iter().map(|variant| &variant.root);
        let roots = variants.chain([&tree.root]);
        roots.for_each(|root| plates(&tree.name, root, &mut found));
    }
    let entries = converter.assets.entries();
    let pictures: HashMap<&str, [u32; 2]> = entries
        .map(|entry| (&*entry.image.path, entry.image.pixel_size))
        .collect();
    let drawn = |plate: &Plate| pictures[&*plate.file].map(|side| side as f32 * plate.corner_scale);
    for plate in &found {
        let ([width, height], [wide, high]) = (plate.size, drawn(plate));
        assert!(
            wide <= width + NOISE && high <= height + NOISE,
            "{} in {}: {wide} x {high} in a box of {width} x {height}",
            plate.name,
            plate.set
        );
    }
    for (set, name, side) in SMALL {
        let mut small = found
            .iter()
            .filter(|it| it.set == set && it.name == name && it.size == [side; 2])
            .peekable();
        assert!(small.peek().is_some(), "no {name} of {side} in {set}");
        assert!(small.all(|plate| drawn(plate) == [side; 2]));
    }
}
