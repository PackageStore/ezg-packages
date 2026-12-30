//! Names of the variants of a component set.

use std::collections::BTreeMap;

/// Values by property: `State=Ready, Type=Ally` is `{"State": "Ready", "Type": "Ally"}`.
pub type VariantProps = BTreeMap<String, String>;

/// Parts of a state that may leave the property out: `A=1, 2` is `(A, 1)` and `(None, 2)`.
pub fn variant_parts(state: &str) -> impl Iterator<Item = (Option<&str>, &str)> {
    let parts = state.split(',').map(str::trim).filter(|it| !it.is_empty());
    parts.map(|part| match part.split_once('=') {
        Some((name, value)) => (Some(name.trim()), value.trim()),
        None => (None, part),
    })
}

/// Properties in the name of a variant.
pub fn variant_props(name: &str) -> VariantProps {
    let named = variant_parts(name).filter_map(|(name, value)| Some((name?.into(), value.into())));
    named.collect()
}
