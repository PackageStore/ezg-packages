use std::collections::BTreeMap;
use std::fmt::Debug;

use figcraft_bevy_schema::*;
use serde::Serialize;
use serde::de::DeserializeOwned;
use serde_json::{Value, json};

const WHITE: [f32; 4] = [1.0; 4];

fn round_trip<T: Serialize + DeserializeOwned + PartialEq + Debug>(value: &T) -> Value {
    let text = serde_json::to_string(value).expect("serialize");
    let parsed: T = serde_json::from_str(&text).expect("deserialize");
    assert_eq!(&parsed, value);
    serde_json::from_str(&text).expect("json")
}

fn title() -> TextStyleToken {
    TextStyleToken {
        id: "S:1".into(),
        name: "Text/Title".into(),
        font_family: "Baloo 2".into(),
        font_style: "ExtraBold".into(),
        font_size: 44.0,
        line_height: LineHeightSpec::Percent(100.0),
        letter_spacing: LetterSpacingSpec::Pixels(5.0),
        case: TextCase::Upper,
        kern_enabled: true,
        outline: None,
        shadow: Some(TextShadowSpec {
            offset: [0.0, 4.0],
            blur: 0.0,
            color_srgb: WHITE,
        }),
    }
}

fn bar() -> LayoutSpec {
    LayoutSpec::Flex {
        direction: FlexDir::Row,
        wrap: false,
        gap: 12.0,
        cross_gap: 0.0,
        padding: [8.0, 16.0, 8.0, 16.0].into(),
        strokes_included: false,
        main_align: MainAlign::SpaceBetween,
        cross_align: CrossAlign::Center,
        width_sizing: AxisSizing::Fixed(1080.0),
        height_sizing: AxisSizing::Hug,
        limits: SizeLimits {
            max_width: Some(1200.0),
            ..SizeLimits::default()
        },
        rect: Rect {
            y: 2200.0,
            width: 1080.0,
            height: 200.0,
            ..Rect::default()
        },
        pin: Some(
            Constraints {
                horizontal: HConstraint::LeftRight,
                vertical: VConstraint::Bottom,
            }
            .into(),
        ),
    }
}

fn plate() -> UiNode {
    let layout = LayoutSpec::FlowItem {
        width_sizing: AxisSizing::Fill,
        height_sizing: AxisSizing::Fixed(96.0),
        limits: SizeLimits::default(),
        rect: Rect::default(),
    };
    let mut node = UiNode::new("2", "Plate", UiNodeKind::NineSlice, layout);
    node.opacity = 0.5;
    node.visible = false;
    node.radii = CornerRadii::all(24.0);
    node.fills = vec![
        FillSpec::NineSlice {
            asset_path: "plate.png".into(),
            slice: NineSliceSpec::axes(23.0, 22.0),
            tint_srgb: None,
            filters: ImageFilterSpec {
                exposure: 0.45,
                ..Default::default()
            },
        },
        FillSpec::Image {
            asset_path: "coin.png".into(),
            image_hash: "6c65".into(),
            scale_mode: ImageScaleMode::Crop,
            crop_transform: Some([1.0, 0.0, 0.0, 1.0, 0.0, 0.0]),
            tile_scale: 1.0,
            tint_srgb: Some(WHITE),
            filters: ImageFilterSpec::default(),
        },
        FillSpec::LinearGradient {
            from: [0.5, 0.0],
            to: [0.5, 1.0],
            stops: vec![GradientStop {
                position: 0.24,
                srgb: WHITE,
            }],
        },
        FillSpec::Solid {
            srgb: WHITE,
            linear_veil_ink: true,
        },
    ];
    node.stroke = Some(StrokeSpec::solid(4.0, StrokeAlign::Outside, WHITE));
    node
}

fn label() -> UiNode {
    let layout = LayoutSpec::absolute(Rect::default(), Constraints::default());
    let mut node = UiNode::new("3", "Label", UiNodeKind::Text, layout);
    node.text = Some(TextSpec {
        characters: "×2".into(),
        style: title(),
        align_h: TextAlignH::Center,
        align_v: TextAlignV::Middle,
        leading_trim: LeadingTrim::CapHeight,
        auto_resize: TextAutoResize::WidthAndHeight,
        color_srgb: WHITE,
        outline: Some(TextOutlineSpec {
            width_px: 5.0,
            color_srgb: WHITE,
        }),
    });
    node.bind = Some(BindSpec {
        bind_id: Some("wallet.gold".into()),
        ..Default::default()
    });
    node
}

#[test]
fn a_component_set_round_trips() {
    let mut root = UiNode::new("1", "Btn", UiNodeKind::ComponentVariantHost, bar());
    root.clip_children = true;
    root.component_set_path = Some("btn.ui.json".into());
    root.transform = Some(TransformSpec {
        rotation: 0.5,
        scale: [1.0, -1.0],
    });
    root.shadows = vec![BoxShadowSpec {
        offset: [0.0, 4.0],
        blur: 16.0,
        spread: 6.0,
        color_srgb: WHITE,
        linear_veil_ink: false,
    }];
    root.inner_shadows = [[0.0, 6.0], [0.0, -8.0]]
        .map(|offset| InnerShadowSpec {
            offset,
            blur: 12.0,
            spread: -2.0,
            color_srgb: WHITE,
        })
        .into();
    root.children = vec![plate(), label()];
    let variant = UiVariant {
        id: "4".into(),
        name: "State=Ready".into(),
        props: BTreeMap::from([("State".into(), "Ready".into())]),
        root: root.clone(),
    };
    let json = round_trip(&UiTree {
        id: "1".into(),
        name: "Btn".into(),
        kind: UiTreeKind::ComponentSet,
        design_size: DESIGN_FRAME,
        root,
        variants: vec![variant],
    });
    assert_eq!(json["kind"], "componentSet");
    assert_eq!(json["variants"][0]["props"]["State"], "Ready");
    let layout = &json["root"]["layout"];
    assert_eq!(layout["mode"], "flex");
    assert_eq!(layout["width_sizing"], json!({"fixed": 1080.0}));
    assert_eq!(layout["height_sizing"], "hug");
    assert_eq!(layout["pin"]["safe_area_anchor"], "bottom");
    assert_eq!(layout["limits"], json!({"max_width": 1200.0}));
    assert_eq!(layout["strokes_included"], false);
    let shadows = &json["root"]["inner_shadows"];
    assert_eq!(shadows[1]["offset"], json!([0.0, -8.0]), "bottom first");
}

#[test]
fn what_an_older_export_does_not_name_is_as_it_was() {
    let mut json = serde_json::to_value(bar()).expect("json");
    let layout = json.as_object_mut().expect("object");
    layout.remove("limits");
    layout.remove("strokes_included");
    let layout: LayoutSpec = serde_json::from_value(json).expect("a layout");
    assert_eq!(layout.limits(), SizeLimits::default());
    assert!(matches!(
        layout,
        LayoutSpec::Flex {
            strokes_included: true,
            ..
        }
    ));

    let host = UiNode {
        resized: [true, false],
        ..plate()
    };
    let mut json = round_trip(&host);
    assert_eq!(json["resized"], json!([true, false]));
    json.as_object_mut().expect("object").remove("resized");
    let host: UiNode = serde_json::from_value(json).expect("a node");
    assert_eq!(host.resized, [false; 2]);
}

#[test]
fn a_variant_is_known_by_its_properties() {
    let props = variant_props("State = Ready, Type=Ally, odd");
    let wanted = [("State", "Ready"), ("Type", "Ally")];
    assert_eq!(props, wanted.map(|(a, b)| (a.into(), b.into())).into());
    let parts: Vec<_> = variant_parts("HP=Low, Ally,").collect();
    assert_eq!(parts, [(Some("HP"), "Low"), (None, "Ally")]);
}

#[test]
fn a_plain_node_writes_only_what_it_has() {
    let layout = LayoutSpec::absolute(Rect::default(), Constraints::default());
    let json = round_trip(&UiNode::new("7", "Group", UiNodeKind::Group, layout));
    let keys: Vec<&String> = json.as_object().expect("object").keys().collect();
    assert_eq!(keys, ["id", "layout", "name", "node_kind"]);
}

#[test]
fn values_of_a_figcraft_document_parse_as_they_are() {
    let constraints: Constraints =
        serde_json::from_value(json!({"horizontal": "leftRight", "vertical": "topBottom"}))
            .expect("constraints");
    assert_eq!(
        Pin::from(constraints).safe_area_anchor,
        SafeAreaAnchor::Stretch
    );
    let auto: LineHeightSpec = serde_json::from_value(json!({"unit": "auto"})).expect("auto");
    assert_eq!(auto, LineHeightSpec::Auto);
    let spacing: LetterSpacingSpec =
        serde_json::from_value(json!({"unit": "percent", "value": 2.0})).expect("spacing");
    assert_eq!(spacing, LetterSpacingSpec::Percent(2.0));
    let filters: ImageFilterSpec =
        serde_json::from_value(json!({"exposure": -0.2, "contrast": 0.0, "saturation": -0.65}))
            .expect("filters");
    assert_eq!(filters.cache_suffix(), "exp-20_sat-65");
}

#[test]
fn every_layout_tells_its_rect_and_its_pin() {
    let rect = Rect {
        x: 3.0,
        ..Rect::default()
    };
    let centred = Constraints {
        horizontal: HConstraint::Center,
        vertical: VConstraint::Center,
    };
    let absolute = LayoutSpec::absolute(rect, centred);
    assert_eq!(absolute.rect(), rect);
    assert_eq!(absolute.pin(), Some(centred.into()));
    assert_eq!(bar().rect().y, 2200.0);
    assert!(bar().pin().is_some());
    assert_eq!(plate().layout.pin(), None);
}

#[test]
fn tokens_round_trip_with_their_modes() {
    let mut ink = ColorToken::new("color/ink", [0.164_705_89, 0.129_411_77, 0.250_980_4, 1.0]);
    ink.modes.insert("Night".into(), WHITE);
    assert_eq!(
        (ink.rust_ident.as_str(), ink.hex.as_str()),
        ("INK", "#2A2140FF")
    );
    let mut greeting = StringToken::new("copy/greeting", "Hi".to_string());
    greeting.description = "Home".into();
    round_trip(&TokenSet {
        collections: vec![TokenCollection {
            name: "Semantic".into(),
            modes: vec!["Value".into(), "Night".into()],
            colors: vec![ink],
            floats: vec![FloatToken::new("radius/bar-fill", 12.0)],
            strings: vec![greeting],
        }],
        text_styles: vec![title()],
    });
}

#[test]
fn a_token_name_becomes_a_rust_constant() {
    for (name, ident) in [
        ("color/ally/base", "ALLY_BASE"),
        ("radius/bar-fill", "RADIUS_BAR_FILL"),
        ("Text/Number-L", "TEXT_NUMBER_L"),
        ("2xl", "_2XL"),
    ] {
        assert_eq!(rust_ident(name), ident);
    }
}

#[test]
fn a_manifest_round_trips() {
    let mut manifest = BridgeManifest::new("design/ui.figcraft");
    manifest.fonts = vec!["Baloo 2 ExtraBold".into()];
    manifest.screens.push(DocumentEntry {
        id: "10".into(),
        name: "Screen-Home".into(),
        path: "screen-home.ui.json".into(),
        content_hash: "ab12".into(),
        deps: DocumentDeps {
            trees: vec!["btn.ui.json".into()],
            images: vec!["images/plate.png".into()],
        },
    });
    manifest.assets.push(AssetEntry {
        image: ImageAsset {
            sha256: "6c65".into(),
            path: "images/plate.png".into(),
            pixel_size: [128, 96],
            baked_filters: Some(ImageFilterSpec {
                saturation: -1.0,
                ..Default::default()
            }),
        },
        nine_slice: Some(NineSliceSpec {
            border: [1.0, 2.0, 3.0, 4.0],
            max_corner_scale: 2.0,
        }),
    });
    round_trip(&manifest);
}

#[test]
fn a_manifest_without_a_frame_takes_the_portrait_one() {
    let manifest: BridgeManifest =
        serde_json::from_value(json!({"schema_version": SCHEMA_VERSION, "source_file": "a"}))
            .expect("manifest");
    assert_eq!(manifest, BridgeManifest::new("a"));
    assert_eq!(manifest.design_frame, [1080.0, 2400.0]);
}
