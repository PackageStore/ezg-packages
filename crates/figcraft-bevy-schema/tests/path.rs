//! Which layer a key means, and where it stands.

use figcraft_bevy_schema::*;

fn at([x, y, width, height]: [f32; 4]) -> Rect {
    Rect {
        x,
        y,
        width,
        height,
    }
}

fn layer(name: &str, rect: [f32; 4], children: Vec<UiNode>) -> UiNode {
    let layout = LayoutSpec::absolute(at(rect), Constraints::default());
    let mut layer = UiNode::new(name, name, UiNodeKind::Frame, layout);
    layer.children = children;
    layer
}

fn host(name: &str, rect: [f32; 4], sample: UiNode) -> UiNode {
    let mut host = layer(name, rect, vec![sample]);
    host.node_kind = UiNodeKind::ComponentVariantHost;
    host
}

fn bound(mut layer: UiNode, id: &str) -> UiNode {
    layer.bind = Some(BindSpec {
        bind_id: Some(id.into()),
        ..BindSpec::default()
    });
    layer
}

fn placeholder(mut layer: UiNode) -> UiNode {
    layer.bind = Some(BindSpec {
        role: Some(BindSpec::ROLE_PLACEHOLDER.into()),
        ..BindSpec::default()
    });
    layer
}

fn tree(root: UiNode, variants: Vec<UiNode>) -> UiTree {
    let variants = variants.into_iter().map(|root| UiVariant {
        id: root.id.clone(),
        name: root.name.clone(),
        props: variant_props(&root.name),
        root,
    });
    let variants: Vec<_> = variants.collect();
    UiTree {
        id: "1:1".into(),
        name: root.name.clone(),
        kind: if variants.is_empty() {
            UiTreeKind::Screen
        } else {
            UiTreeKind::ComponentSet
        },
        design_size: [1080.0, 2400.0],
        root,
        variants,
    }
}

/// A bar in its open state, a row of cards and a popover whose button is deeper.
fn screen() -> UiTree {
    let hit = || layer("Hit", [0.0, -10.0, 238.0, 121.0], vec![]);
    let open = layer("State=Open", [0.0, 0.0, 238.0, 92.0], vec![hit()]);
    let card = |name: &str, x: f32| layer(name, [x, 5.0, 90.0, 120.0], vec![]);
    let cards = vec![
        placeholder(card("Card-Sample", 0.0)),
        card("Card-1", 10.0),
        bound(card("Card-2", 110.0), "second"),
    ];
    let button = layer("Btn-Close", [20.0, 30.0, 60.0, 60.0], vec![hit()]);
    let head = layer("Head", [4.0, 4.0, 300.0, 100.0], vec![button]);
    let children = vec![
        placeholder(layer(
            "Note",
            [0.0; 4],
            vec![layer("InNote", [0.0; 4], vec![])],
        )),
        host("Bar", [6.0, 10.0, 238.0, 92.0], open),
        layer("Row", [100.0, 2000.0, 880.0, 130.0], cards),
        layer("Popover", [50.0, 300.0, 400.0, 400.0], vec![head]),
        layer("second", [1.0, 1.0, 1.0, 1.0], vec![]),
    ];
    tree(
        layer("Screen", [0.0, 0.0, 1080.0, 2400.0], children),
        vec![],
    )
}

#[test]
fn a_layer_stands_where_the_design_frame_has_it() {
    let screen = screen();
    for (key, wanted) in [
        ("Screen", [0.0, 0.0, 1080.0, 2400.0]),
        ("Bar", [6.0, 10.0, 238.0, 92.0]),
        ("Bar/Hit", [6.0, 0.0, 238.0, 121.0]),
        ("Bar/State=Open/Hit", [6.0, 0.0, 238.0, 121.0]),
        ("Screen/Bar/Hit", [6.0, 0.0, 238.0, 121.0]),
        ("Btn-Close/Hit", [74.0, 324.0, 238.0, 121.0]),
        ("Head/Btn-Close", [74.0, 334.0, 60.0, 60.0]),
        ("Row/Card-1", [110.0, 2005.0, 90.0, 120.0]),
    ] {
        assert_eq!(screen.area(key), Some(at(wanted)), "{key}");
    }
}

#[test]
fn a_bind_goes_before_a_name() {
    let area = screen().area("second").expect("a card");
    assert_eq!(area, at([210.0, 2005.0, 90.0, 120.0]));
}

#[test]
fn a_path_leaves_out_variants_alone() {
    let screen = screen();
    for key in [
        "Popover/Hit",
        "Popover/Btn-Close",
        "Bar/State=Closed/Hit",
        "lose/Hit",
        "",
        "Card-Sample",
        "Note",
        "InNote",
    ] {
        assert_eq!(screen.area(key), None, "{key}");
        assert!(screen.child_areas(key).is_empty(), "{key}");
    }
}

#[test]
fn a_container_names_what_stands_right_in_it() {
    let screen = screen();
    let cards = screen.child_areas("Row");
    let wanted = [
        ("Card-1", at([110.0, 2005.0, 90.0, 120.0])),
        ("Card-2", at([210.0, 2005.0, 90.0, 120.0])),
    ];
    assert_eq!(cards, wanted, "no placeholder");
    let open = [("State=Open", at([6.0, 10.0, 238.0, 92.0]))];
    assert_eq!(screen.child_areas("Bar"), open);
    let hit = [("Hit", at([6.0, 0.0, 238.0, 121.0]))];
    assert_eq!(screen.child_areas("Bar/State=Open"), hit);
    assert!(screen.child_areas("Bar/Hit").is_empty());
}

#[test]
fn the_variants_of_a_set_stand_in_its_root() {
    let one = layer(
        "Skills=One",
        [0.0, 0.0, 912.0, 268.0],
        vec![layer("Title", [20.0, 10.0, 200.0, 40.0], vec![])],
    );
    let two = layer(
        "Skills=Two",
        [0.0, 0.0, 912.0, 420.0],
        vec![
            layer("Title", [20.0, 12.0, 200.0, 40.0], vec![]),
            bound(layer("Second", [20.0, 90.0, 80.0, 80.0], vec![]), "skill"),
        ],
    );
    let root = host(
        "Popover-Scout",
        [0.0, 0.0, 912.0, 268.0],
        layer("Stale", [0.0; 4], vec![]),
    );
    let set = tree(root, vec![one, two]);
    for (key, wanted) in [
        ("Popover-Scout/Skills=Two", [0.0, 0.0, 912.0, 420.0]),
        ("Popover-Scout/Title", [20.0, 10.0, 200.0, 40.0]),
        ("Skills=Two/Title", [20.0, 12.0, 200.0, 40.0]),
        ("skill", [20.0, 90.0, 80.0, 80.0]),
    ] {
        assert_eq!(set.area(key), Some(at(wanted)), "{key}");
    }
    assert_eq!(set.area("Stale"), None, "the variants take its place");
    let children = set.child_areas("Popover-Scout");
    let names: Vec<&str> = children.iter().map(|(name, _)| *name).collect();
    assert_eq!(names, ["Skills=One", "Skills=Two"]);
}
