//! Corners as FigCraft draws them.

use figcraft_bevy_schema::{CornerRadii, fitted_radii};

#[test]
fn a_corner_may_take_more_than_half_of_a_side() {
    let arch = [220.0, 220.0, 0.0, 0.0];
    assert_eq!(fitted_radii(arch, [448.0, 316.0]), arch);
    let leaf = [100.0, 0.0, 0.0, 0.0];
    assert_eq!(fitted_radii(leaf, [100.0, 100.0]), leaf, "a whole side");
}

#[test]
fn corners_that_do_not_fit_shrink_alike() {
    for (radii, size, fit) in [
        ([300.0, 300.0, 0.0, 0.0], [448.0, 316.0], 448.0 / 600.0),
        ([200.0, 0.0, 0.0, 200.0], [448.0, 300.0], 0.75),
        ([10.0, 200.0, 200.0, 0.0], [448.0, 300.0], 0.75),
        ([10.0, 0.0, 60.0, 60.0], [60.0, 300.0], 0.5),
        ([50.0; 4], [200.0, 60.0], 0.6),
        ([90.0, 90.0, 10.0, 10.0], [120.0, 50.0], 0.5),
    ] {
        let wanted = radii.map(|radius| radius * fit);
        let fitted = fitted_radii(radii, size);
        let mut pairs = fitted.into_iter().zip(wanted);
        assert!(
            pairs.all(|(is, want)| (is - want).abs() < 1e-9),
            "{radii:?} on {size:?}: {fitted:?}, not {wanted:?}"
        );
    }
}

#[test]
fn what_is_no_corner_or_no_box_is_sharp() {
    let odd = [-5.0, f64::NAN, 10.0, 0.0];
    assert_eq!(fitted_radii(odd, [100.0, 100.0]), [0.0, 0.0, 10.0, 0.0]);
    for size in [[0.0, 50.0], [50.0, 0.0], [-10.0, 50.0], [0.0, 0.0]] {
        assert_eq!(fitted_radii([8.0; 4], size), [0.0; 4], "{size:?}");
    }
    assert_eq!(fitted_radii([0.0; 4], [50.0, 50.0]), [0.0; 4]);
}

#[test]
fn the_radii_of_a_node_fit_the_same_way() {
    let pill = CornerRadii::all(999.0).fitted([200.0, 60.0]);
    assert_eq!(pill, CornerRadii::all(30.0));
    let radii = [1.0, 2.0, 3.0, 4.0];
    assert_eq!(<[f32; 4]>::from(CornerRadii::from(radii)), radii);
}
