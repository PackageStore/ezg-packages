use std::collections::BTreeMap;

use figcraft_bevy_schema::BindSpec;

fn bind(tags: &[(&str, &str)]) -> Option<BindSpec> {
    let tags = tags.iter().map(|(k, v)| (k.to_string(), v.to_string()));
    BindSpec::from_plugin_data(&tags.collect::<BTreeMap<_, _>>())
}

#[test]
fn every_tag_lands_in_its_field() {
    let spec = bind(&[
        ("bind", "wallet.gold"),
        ("control", "button"),
        ("state", "surge"),
        ("role", "header"),
        ("rectOnly", "true"),
        ("noPaint", "1"),
        ("interactive", "1"),
        ("unityKeep", "Backdrop, Cheats"),
        ("bevyKeep", "Fx,"),
    ]);
    let wanted = BindSpec {
        bind_id: Some("wallet.gold".into()),
        control: Some("button".into()),
        state_group: Some("surge".into()),
        role: Some("header".into()),
        rect_only: true,
        no_paint: true,
        interactive: true,
        unity_or_bevy_keep: ["Backdrop", "Cheats", "Fx"].map(String::from).to_vec(),
    };
    assert_eq!(spec, Some(wanted));
}

#[test]
fn a_node_without_bridge_tags_binds_nothing() {
    assert_eq!(bind(&[]), None);
    let foreign = [("figcraft.named", "1"), ("bind", " "), ("interactive", "0")];
    assert_eq!(bind(&foreign), None);
}

#[test]
fn only_the_placeholder_role_is_skipped() {
    let skipped = |role| {
        bind(&[("role", role)])
            .expect("role")
            .is_placeholder_skipped()
    };
    assert!(skipped("placeholder-not-exported"));
    assert!(!skipped("header"));
}
