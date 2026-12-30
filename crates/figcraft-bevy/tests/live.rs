//! Pictures and states that a game gives a tree while it shows.

mod common;

use bevy::asset::RenderAssetUsages;
use bevy::math::Rect as Part;
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};
use common::sets::*;
use common::*;
use figcraft_bevy::schema::*;
use figcraft_bevy::{
    Filtered, SpawnedUi, UiDress, UiPictures, UiText, UiTreeAsset, UiVariantState, spawn_ui_tree,
    spawn_ui_tree_with,
};

fn texture(app: &mut App, width: u32, height: u32) -> Handle<Image> {
    let size = Extent3d {
        width,
        height,
        depth_or_array_layers: 1,
    };
    let texture = Image::new_fill(
        size,
        TextureDimension::D2,
        &[255; 4],
        TextureFormat::Rgba8UnormSrgb,
        RenderAssetUsages::default(),
    );
    app.world_mut().resource_mut::<Assets<Image>>().add(texture)
}

/// A picture that covers its box, at `y`.
fn art(name: &str, y: f32, filters: ImageFilterSpec) -> UiNode {
    let mut node = frame(name, [0.0, y, 100.0, 100.0]);
    let mut fill = image("old.png", filters);
    if let FillSpec::Image { scale_mode, .. } = &mut fill {
        *scale_mode = ImageScaleMode::Fill;
    }
    node.fills = vec![fill];
    node
}

/// The picture that `entity` draws, by Bevy or by the material.
fn picture(app: &App, entity: Entity) -> &ImageNode {
    let filtered = app.world().get::<Filtered>(entity);
    let filtered = filtered.map(|filtered| &filtered.0);
    let plain = app.world().get::<ImageNode>(entity);
    plain.or(filtered).expect("a picture")
}

#[test]
fn a_picture_changes_where_it_is_drawn() {
    let mut app = app(1080, 2400);
    let [old, new] = [[200, 100], [100, 200]].map(|[x, y]| texture(&mut app, x, y));
    let mut pile = art("Pile", 100.0, default());
    pile.fills.insert(0, solid(RED));
    pile.children = vec![text("Label", "1")];
    let mut cut = art("Cut", 0.0, default());
    cut.fills.insert(0, solid(RED));
    let mut window = frame("Window", [0.0, 300.0, 100.0, 100.0]);
    window.clip_children = true;
    window.radii = CornerRadii::all(20.0);
    window.fills = vec![solid(INK)];
    window.children = vec![cut];
    let grey = ImageFilterSpec {
        saturation: -1.0,
        ..default()
    };
    let tree = screen(vec![
        art("Plain", 0.0, default()),
        pile,
        art("Grey", 200.0, grey),
        window,
    ]);
    let ui = spawn_with(&mut app, tree, [("old.png", old.clone())]);
    let mut game = Game {
        app,
        screen: UiTreeAsset {
            tree: screen(vec![]),
            images: default(),
            sets: default(),
        },
        sets: vec![],
    };

    let (late, picture_of) = (ui.clone(), new.clone());
    let give = move |mut pictures: UiPictures,
                     mut nodes: Query<&mut Node>,
                     mut texts: Query<&mut UiText>,
                     mut states: Query<&mut UiVariantState>| {
        late.set_bound_visible("Label", true, &mut nodes);
        late.set_bound_text("Label", "2", &mut texts);
        late.set_bound_state("Label", "B", &mut states);
        let keys = ["Plain", "Pile", "Grey", "Cut", "Window", "Nothing"];
        keys.map(|key| late.set_bound_picture(key, &picture_of, &mut pictures))
    };
    assert_eq!(game.run(give), [true, true, true, true, false, false]);
    game.app.update();

    let app = &game.app;
    let layers = |name: &str| get::<Children>(app, ui.by_name[name]);
    let drawn = [
        ui.by_name["Plain"],
        layers("Pile")[1],
        ui.by_name["Grey"],
        layers("Cut")[1],
    ];
    for node in drawn {
        let picture = picture(app, node);
        assert_eq!(picture.image, new);
        let part = Part::new(0.0, 50.0, 100.0, 150.0);
        assert_eq!(picture.rect, Some(part), "the middle of the new one");
    }
    let ground = picture(app, layers("Cut")[0]);
    assert_eq!(ground.image, Handle::default(), "a colour stays one");
}

#[test]
fn a_picture_shows_in_later_variants_and_from_the_first_frame() {
    let roots = |state: &str| variant(state, vec![art("Art", 0.0, default())]);
    let sets = vec![("card.ui.json", set("Card", vec![roots("A"), roots("B")]))];
    let mut game = Game::new(vec![host("Card", "card.ui.json", roots("A"))], sets);
    let new = texture(&mut game.app, 10, 10);
    let mut dress = UiDress::default();
    dress.picture("Card/Art", &new);
    let screen = game.screen.clone();
    let ui = game.run(
        move |mut commands: Commands, trees: Res<Assets<UiTreeAsset>>| {
            spawn_ui_tree_with(&mut commands, &screen, &trees, &dress)
        },
    );
    let art = ui.get("Art").expect("a picture");
    assert_eq!(picture(&game.app, art).image, new, "before any frame");
    let late = ui.clone();
    game.run(move |mut states: Query<&mut UiVariantState>| {
        late.set_bound_state("Card", "B", &mut states)
    });
    game.app.update();
    let late = ui.get("State=B/Art").expect("a picture");
    assert_eq!(picture(&game.app, late).image, new);
}

#[test]
fn a_contained_picture_stands_whole_in_later_variants_and_from_the_first_frame() {
    let mut art = art("Art", 0.0, default());
    art.layout = LayoutSpec::absolute(rect([20.0, 10.0, 44.0, 44.0]), default());
    let roots = |state: &str| variant(state, vec![art.clone()]);
    let sets = vec![("card.ui.json", set("Card", vec![roots("A"), roots("B")]))];
    let mut game = Game::new(vec![host("Card", "card.ui.json", roots("A"))], sets);
    let [high, wide] = [[40, 80], [80, 40]].map(|[x, y]| texture(&mut game.app, x, y));
    let mut dress = UiDress::default();
    dress.picture_contained("Card/Art", &high);
    let screen = game.screen.clone();
    let ui = game.run(
        move |mut commands: Commands, trees: Res<Assets<UiTreeAsset>>| {
            spawn_ui_tree_with(&mut commands, &screen, &trees, &dress)
        },
    );
    game.app.update();
    let shown = |app: &App, key: &str| {
        let node = ui.get(key).expect("a picture");
        let ImageNode { image, rect, .. } = picture(app, node);
        assert_eq!(*rect, None, "all of it shows");
        (image.clone(), exact_place(app, node))
    };
    let is_high = (high.clone(), [131.0, 210.0, 22.0, 44.0]);
    let is_wide = (wide.clone(), [120.0, 221.0, 44.0, 22.0]);
    assert_eq!(shown(&game.app, "State=A/Art"), is_high);

    let state = |game: &mut Game, state: &'static str| {
        let late = ui.clone();
        game.run(move |mut states: Query<&mut UiVariantState>| {
            late.set_bound_state("Card", state, &mut states)
        });
        game.app.update();
    };
    state(&mut game, "B");
    assert_eq!(shown(&game.app, "State=B/Art"), is_high);

    let late = ui.clone();
    let give = move |mut pictures: UiPictures,
                     _nodes: Query<&mut Node>,
                     _texts: Query<&mut UiText>,
                     _states: Query<&mut UiVariantState>| {
        late.set_bound_picture_contained("Card/Art", &wide, &mut pictures)
    };
    assert!(game.run(give));
    game.app.update();
    assert_eq!(shown(&game.app, "State=B/Art"), is_wide);
    state(&mut game, "A");
    assert_eq!(shown(&game.app, "State=A/Art"), is_wide, "it came before");
}

/// `Level-1` in a screen; the `B` of each level holds a host of the next.
fn levels() -> Game {
    let sample = || variant("A", vec![]);
    let next = |name: &str, file: &str| variant("B", vec![host(name, file, sample())]);
    let deep = variant("B", vec![text("Deep", "1")]);
    let one = set(
        "Level-1",
        vec![sample(), next("Level-2", "level-2.ui.json")],
    );
    let two = set(
        "Level-2",
        vec![sample(), next("Level-3", "level-3.ui.json")],
    );
    let sets = vec![
        ("level-1.ui.json", one),
        ("level-2.ui.json", two),
        ("level-3.ui.json", set("Level-3", vec![sample(), deep])),
    ];
    Game::new(vec![host("Level-1", "level-1.ui.json", sample())], sets)
}

fn spawn_plain(game: &mut Game) -> SpawnedUi {
    let screen = game.screen.clone();
    let ui = game.run(move |mut commands: Commands| spawn_ui_tree(&mut commands, &screen));
    game.app.update();
    ui
}

#[test]
fn hosts_in_hosts_settle_in_one_frame() {
    let mut game = levels();
    let ui = spawn_plain(&mut game);
    let late = ui.clone();
    let give = move |mut states: Query<&mut UiVariantState>, mut texts: Query<&mut UiText>| {
        late.set_bound_text("Deep", "3", &mut texts);
        ["Level-3", "Level-2", "Level-1"].map(|key| late.set_bound_state(key, "B", &mut states))
    };
    assert_eq!(
        game.run(give),
        [false, false, true],
        "only the first is here"
    );
    game.app.update();
    for key in ["Level-1", "Level-1/Level-2", "Level-1/Level-2/Level-3"] {
        let host = ui.get(key).expect("a host");
        assert_eq!(game.shown(host), "State=B", "{key}");
    }
    let deep = ui.get("Deep").expect("a text");
    assert_eq!(get::<UiText>(&game.app, deep).value, "3");
    assert!(get::<InheritedVisibility>(&game.app, deep).get());
}

#[test]
fn a_state_given_again_writes_nothing() {
    let mut game = levels();
    let ui = spawn_plain(&mut game);
    let host = ui.get("Level-1").expect("a host");
    let ticks = [(); 2].map(|()| {
        let late = ui.clone();
        game.run(move |mut states: Query<&mut UiVariantState>| {
            late.set_bound_state("Level-1", "B", &mut states)
        });
        game.app.update();
        let host = game.app.world().entity(host);
        let ticks = host.get_change_ticks::<UiVariantState>();
        ticks.expect("a state").changed
    });
    assert_eq!(ticks[0], ticks[1]);
    assert_eq!(game.count("State=B"), 1);
    assert_eq!(game.shown(host), "State=B");
}
