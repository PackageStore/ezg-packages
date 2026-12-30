//! A preload of some documents of an export that holds more.

use super::*;

/// The documents with the sets they hold, each with a picture of its own. `Btn` and `Badge` hold
/// each other. The files of `Shop` and `Sheet` are not there, though the manifest lists them.
const DOCUMENTS: [(&str, &[&str]); 5] = [
    ("Home", &["btn"]),
    ("Btn", &["badge", "btn"]),
    ("Badge", &["btn"]),
    ("Shop", &["btn", "sheet"]),
    ("Sheet", &[]),
];
/// What `Home` reaches, the manifest included.
const REACHED: [&str; 7] = [
    "ui/badge.ui.json",
    "ui/btn.ui.json",
    "ui/home.ui.json",
    "ui/img/badge.png",
    "ui/img/btn.png",
    "ui/img/home.png",
    "ui/manifest.ui.json",
];
const NOT_REACHED: [&str; 4] = [
    "ui/shop.ui.json",
    "ui/sheet.ui.json",
    "ui/img/shop.png",
    "ui/img/sheet.png",
];

fn document(name: &str, sets: &[&str]) -> UiTree {
    let host = |set: &&str| {
        let mut host = frame("Host", [0.0, 0.0, 200.0, 80.0]);
        host.node_kind = UiNodeKind::ComponentVariantHost;
        host.component_set_path = Some(format!("{set}.ui.json"));
        host
    };
    let mut root = frame(name, [0.0, 0.0, 400.0, 100.0]);
    root.fills = vec![image(&picture_of(name), default())];
    root.children = sets.iter().map(host).collect();
    component(root)
}

fn picture_of(name: &str) -> String {
    format!("img/{}.png", name.to_lowercase())
}

fn whole_manifest() -> BridgeManifest {
    let mut manifest = BridgeManifest::new("design/ui.figcraft");
    for (name, sets) in DOCUMENTS {
        manifest.component_sets.push(DocumentEntry {
            id: name.into(),
            name: name.into(),
            path: format!("{}.ui.json", name.to_lowercase()),
            content_hash: "0".into(),
            deps: DocumentDeps::of_tree(&document(name, sets)),
        });
        manifest.assets.push(AssetEntry {
            image: ImageAsset {
                sha256: "0".into(),
                path: picture_of(name),
                pixel_size: [1, 1],
                baked_filters: None,
            },
            nine_slice: None,
        });
    }
    manifest
}

fn add(app: &App, file: &str) {
    let tree = |(name, sets): &(&str, &[&str])| {
        let is_it = file == format!("ui/{}.ui.json", name.to_lowercase());
        is_it.then(|| json(&document(name, sets)))
    };
    let bytes = match file {
        "ui/manifest.ui.json" => serde_json::to_vec(&whole_manifest()).expect("a manifest"),
        _ => DOCUMENTS.iter().find_map(tree).unwrap_or(PNG.to_vec()),
    };
    embed(app, file, bytes);
}

/// An app with the files of [`REACHED`] but `lost`.
fn app_without(lost: Option<&str>) -> App {
    let app = app(1080, 2400);
    for file in REACHED {
        if Some(file) != lost {
            add(&app, file);
        }
    }
    app
}

fn load_roots(app: &App, roots: &[&str]) -> UiPreloadHandles {
    let server = app.world().resource::<AssetServer>();
    let roots = roots.iter().copied();
    UiPreloadHandles::load_roots(server, "embedded://ui/manifest.ui.json", roots)
}

/// Files the preload tracks, sorted.
fn tracked(app: &App, handles: &UiPreloadHandles) -> Vec<String> {
    let handles = handles.handles(manifests(app));
    let paths = handles.iter().filter_map(|handle| handle.path());
    let mut paths: Vec<_> = paths.map(|it| it.path().display().to_string()).collect();
    paths.sort();
    paths
}

/// Whether the server was ever asked for `file` by what is loaded now.
fn is_asked_for(app: &App, file: &str) -> bool {
    let server = app.world().resource::<AssetServer>();
    !server.get_path_ids(format!("embedded://{file}")).is_empty()
}

#[test]
fn a_root_loads_what_it_reaches_and_no_more() {
    let mut app = app_without(None);
    let handles = load_roots(&app, &["Home"]);
    assert_eq!(settle(&mut app, &handles), [7, 0, 7]);
    assert!(is_ready(&app, &handles));
    assert_eq!(tracked(&app, &handles), REACHED);
    assert!(REACHED.iter().all(|file| is_asked_for(&app, file)));
    assert!(!NOT_REACHED.iter().any(|file| is_asked_for(&app, file)));

    let export = manifests(&app).get(&handles.manifest);
    let export = export.expect("the manifest");
    assert_eq!(export.manifest, whole_manifest());
    assert!(export.trees.contains_key("Badge") && !export.trees.contains_key("Shop"));
}

#[test]
fn without_roots_every_file_counts() {
    let mut app = app_without(None);
    let server = app.world().resource::<AssetServer>();
    let handles = UiPreloadHandles::load(server, "embedded://ui/manifest.ui.json");
    assert_eq!(settle(&mut app, &handles), [7, 4, 11]);
    assert!(!is_ready(&app, &handles));
    assert!(NOT_REACHED.iter().all(|file| is_asked_for(&app, file)));
}

#[test]
fn sets_that_hold_each_other_load_once() {
    let mut app = app_without(None);
    let handles = load_roots(&app, &["badge.ui.json", "Btn", "Badge"]);
    assert_eq!(settle(&mut app, &handles), [5, 0, 5]);
    assert!(is_ready(&app, &handles));
    assert!(!is_asked_for(&app, "ui/home.ui.json"));
}

#[test]
fn a_retry_keeps_the_roots() {
    let lost = [
        ("ui/manifest.ui.json", [0, 1, 1]),
        ("ui/badge.ui.json", [6, 1, 7]),
        ("ui/img/badge.png", [6, 1, 7]),
    ];
    for (lost, counts) in lost {
        let mut app = app_without(Some(lost));
        let handles = load_roots(&app, &["Home"]);
        assert_eq!(settle(&mut app, &handles), counts, "without {lost}");
        assert!(!is_ready(&app, &handles));

        assert_eq!(retry(&app, &handles), 1);
        assert_eq!(settle(&mut app, &handles), counts, "still without {lost}");

        add(&app, lost);
        assert_eq!(retry(&app, &handles), 1);
        assert_eq!(settle(&mut app, &handles), [7, 0, 7], "with {lost}");
        assert!(is_ready(&app, &handles));
        assert_eq!(tracked(&app, &handles), REACHED);
        assert!(!NOT_REACHED.iter().any(|file| is_asked_for(&app, file)));
        assert_eq!(retry(&app, &handles), 0);
    }
}

#[test]
fn a_root_that_is_not_there_fails_the_manifest() {
    let mut app = app_without(None);
    let handles = load_roots(&app, &["Home", "Hme"]);
    assert_eq!(settle(&mut app, &handles), [0, 1, 1]);
    assert!(!is_ready(&app, &handles));
    let server = app.world().resource::<AssetServer>();
    let LoadState::Failed(error) = server.load_state(&handles.manifest) else {
        panic!("a manifest without its root");
    };
    assert!(error.to_string().contains("\"Hme\""), "{error}");
    assert!(!is_asked_for(&app, "ui/home.ui.json"));
}
