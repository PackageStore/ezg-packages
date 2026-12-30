mod common;

use std::fs;

use common::{Picture, image_fill, layer, open, picture, plate_pixels, slices};
use figcraft_bevy_cli::images::{NINE_SLICE_SUMMARY, extract_images};
use image::{Rgba, RgbaImage};
use serde_json::{Value, json};
use tempfile::tempdir;

fn stripes() -> RgbaImage {
    RgbaImage::from_fn(4, 2, |x, y| {
        if y == 0 {
            Rgba([170, 85, 34, 255])
        } else {
            Rgba([255, 0, 0, 40 * x as u8])
        }
    })
}

fn shown(id: u64, picture: &Picture, filters: Value) -> Value {
    let fills = image_fill(picture, Value::Null, filters);
    layer(
        id,
        "rectangle",
        "Art",
        [0.0, 0.0, 4.0, 2.0],
        json!({"fills": fills}),
    )
}

#[test]
fn pictures_and_filtered_variants_are_written_once() {
    let art = picture(&stripes());
    let cold = json!({"exposure": -0.2, "saturation": -0.65});
    let layers = vec![
        shown(2, &art, json!({})),
        shown(3, &art, cold.clone()),
        shown(4, &art, cold),
    ];
    let out = tempdir().unwrap();
    let extraction = extract_images(&open(layers, &[&art]), out.path()).unwrap();

    let baked = format!("{}_exp-20_sat-65.png", art.hash);
    assert_eq!(
        extraction.files,
        [format!("{}.png", art.hash), baked.clone()]
    );
    assert_eq!(extraction.filtered, 1);
    assert_eq!(
        fs::read(out.path().join(&extraction.files[0])).unwrap(),
        art.png,
        "the stored PNG is untouched"
    );

    let pixels = image::open(out.path().join(baked)).unwrap().into_rgba8();
    // What FigCraft 0.21 renders for these colours.
    assert_eq!(pixels.get_pixel(0, 0).0, [87, 63, 49, 255]);
    assert_eq!(pixels.get_pixel(3, 1).0, [98, 28, 28, 120], "alpha stays");
}

#[test]
fn extraction_is_deterministic() {
    let art = picture(&stripes());
    let archive = open(vec![shown(2, &art, json!({"contrast": 0.3}))], &[&art]);
    let read = || {
        let out = tempdir().unwrap();
        let files = extract_images(&archive, out.path()).unwrap().files;
        files
            .iter()
            .map(|file| (file.clone(), fs::read(out.path().join(file)).unwrap()))
            .collect::<Vec<_>>()
    };
    assert_eq!(read(), read());
}

#[test]
fn a_plate_cut_from_one_picture_is_that_picture() {
    let art = picture(&plate_pixels(40, 12.0, 4));
    let children: Vec<u64> = (10..19).collect();
    let mut layers = vec![layer(
        2,
        "component",
        "Plate",
        [0.0, 0.0, 124.0, 124.0],
        json!({"children": children}),
    )];
    layers.extend(slices(10, 2, &art, 14.0, 96.0));
    let out = tempdir().unwrap();
    let extraction = extract_images(&open(layers, &[&art]), out.path()).unwrap();

    let [plate] = extraction.nine_slices.as_slice() else {
        panic!("one plate")
    };
    assert_eq!(
        (plate.name.as_str(), plate.image.clone()),
        ("Plate", format!("{}.png", art.hash))
    );
    assert_eq!(
        (plate.size, plate.border, plate.corner_scale),
        ([40, 40], [14; 4], 1.0)
    );
    let summary: Value =
        serde_json::from_slice(&fs::read(out.path().join(NINE_SLICE_SUMMARY)).unwrap()).unwrap();
    assert_eq!(summary[0]["border"], json!([14, 14, 14, 14]));
}

/// Nine pictures: 3 px corners, a middle of 2 px, each cell in its own colour.
fn loose_slices(middle: u32) -> (Vec<Value>, Vec<Picture>) {
    let side = |at: u32| if at == 1 { middle } else { 3 };
    let mut layers = Vec::new();
    let mut pictures = Vec::new();
    for cell in 0..9 {
        let (row, column) = (cell / 3, cell % 3);
        let colour = Rgba([20 * cell as u8, 200, 10, 255]);
        let art = picture(&RgbaImage::from_pixel(side(column), side(row), colour));
        let more = json!({"parent": 2, "fills": image_fill(&art, Value::Null, json!({}))});
        let name = format!("slice_{row}_{column}");
        layers.push(layer(
            10 + u64::from(cell),
            "rectangle",
            &name,
            [0.0, 0.0, 6.0, 6.0],
            more,
        ));
        pictures.push(art);
    }
    (layers, pictures)
}

#[test]
fn slices_with_pictures_of_their_own_are_stitched() {
    let (mut layers, pictures) = loose_slices(2);
    let children: Vec<u64> = (10..19).collect();
    layers.push(layer(
        2,
        "component",
        "Plate",
        [0.0, 0.0, 18.0, 18.0],
        json!({"children": children}),
    ));
    let out = tempdir().unwrap();
    let archive = open(layers, &pictures.iter().collect::<Vec<_>>());
    let extraction = extract_images(&archive, out.path()).unwrap();

    let plate = &extraction.nine_slices[0];
    assert_eq!(
        (plate.size, plate.border, plate.corner_scale),
        ([8, 8], [3; 4], 2.0)
    );
    let stitched = image::open(out.path().join(&plate.image))
        .unwrap()
        .into_rgba8();
    let reds = [(0, 0), (3, 0), (7, 0), (0, 4), (4, 4), (5, 7)]
        .map(|(x, y)| stitched.get_pixel(x, y).0[0]);
    assert_eq!(reds, [0, 20, 40, 60, 80, 160]);
}

#[test]
fn a_plate_without_all_nine_slices_is_an_error() {
    let (mut layers, pictures) = loose_slices(2);
    layers.push(layer(
        2,
        "component",
        "Plate-Broken",
        [0.0, 0.0, 18.0, 18.0],
        json!({"children": [10, 11, 12]}),
    ));
    let archive = open(layers, &pictures.iter().collect::<Vec<_>>());
    let error = extract_images(&archive, tempdir().unwrap().path()).unwrap_err();
    assert!(format!("{error:#}").contains("Plate-Broken"), "{error:#}");
}
