//! Variables and text styles of a design as a `TokenSet`.

use std::collections::BTreeMap;

use anyhow::{Context, Result, bail};
use figcraft_bevy_schema::{
    ColorToken, FloatToken, StringToken, TextStyleToken, TokenCollection, TokenSet,
};
use serde::Deserialize;
use serde_json::Value;

use crate::convert::style_token;
use crate::raw::{RawColor, RawDocument, RawVariable, RawVariableCollection, RawVariableValue};

/// Variables name each other. More steps than this are a loop.
const MAX_ALIAS_DEPTH: usize = 64;

impl RawDocument {
    pub fn token_set(&self) -> Result<TokenSet> {
        let collections = self.variables.collections.iter();
        Ok(TokenSet {
            collections: collections
                .map(|collection| self.collection(collection))
                .collect::<Result<_>>()?,
            text_styles: self.text_styles()?,
        })
    }

    fn text_styles(&self) -> Result<Vec<TextStyleToken>> {
        let styles = self
            .styles
            .iter()
            .filter(|entry| entry.style_type == "text");
        styles
            .filter_map(|entry| Some((entry, entry.style.as_ref()?)))
            .map(|(entry, style)| {
                style_token(&entry.id, &entry.name, style)
                    .with_context(|| format!("text style {}", entry.name))
            })
            .collect()
    }

    fn collection(&self, raw: &RawVariableCollection) -> Result<TokenCollection> {
        let mut collection = TokenCollection {
            name: raw.name.clone(),
            modes: raw.modes.iter().map(|mode| mode.name.clone()).collect(),
            ..TokenCollection::default()
        };
        let variables = self.variables.variables.iter();
        for variable in variables.filter(|variable| variable.collection == raw.id) {
            self.add_token(raw, variable, &mut collection)
                .with_context(|| format!("variable {}", variable.name))?;
        }
        Ok(collection)
    }

    fn add_token(
        &self,
        raw: &RawVariableCollection,
        variable: &RawVariable,
        collection: &mut TokenCollection,
    ) -> Result<()> {
        match variable.resolved_type.as_str() {
            "color" => {
                let (first, modes) = self.values::<RawColor>(raw, variable)?;
                let mut token = ColorToken::new(&variable.name, first.srgb(1.0));
                token.description.clone_from(&variable.description);
                let modes = modes.into_iter();
                token.modes = modes.map(|(mode, color)| (mode, color.srgb(1.0))).collect();
                collection.colors.push(token);
            }
            "number" => {
                let (first, modes) = self.values(raw, variable)?;
                let mut token = FloatToken::new(&variable.name, first);
                token.description.clone_from(&variable.description);
                token.modes = modes;
                collection.floats.push(token);
            }
            "string" => {
                let (first, modes) = self.values(raw, variable)?;
                let mut token = StringToken::new(&variable.name, first);
                token.description.clone_from(&variable.description);
                token.modes = modes;
                collection.strings.push(token);
            }
            "boolean" => {}
            other => bail!("unknown type {other:?}"),
        }
        Ok(())
    }

    /// The value of the first mode, and those of the others by the name of their mode.
    fn values<T: for<'de> Deserialize<'de>>(
        &self,
        collection: &RawVariableCollection,
        variable: &RawVariable,
    ) -> Result<(T, BTreeMap<String, T>)> {
        let mut values = collection.modes.iter().map(|mode| {
            let value = self.value_of(variable, &mode.id)?.clone();
            let value = T::deserialize(value).with_context(|| format!("mode {}", mode.name))?;
            Ok((mode.name.clone(), value))
        });
        let first: Result<_> = values.next().context("its collection has no mode")?;
        Ok((first?.1, values.collect::<Result<_>>()?))
    }

    /// Follows aliases. A collection without the mode answers with its first one.
    fn value_of(&self, variable: &RawVariable, mode: &str) -> Result<&Value> {
        let mut variable = self.variable(&variable.id)?;
        for _ in 0..MAX_ALIAS_DEPTH {
            let value = self.in_mode(variable, mode)?;
            if value.value_type != "alias" {
                return Ok(&value.value);
            }
            let next = value.value.as_str().context("an alias without a target")?;
            variable = self.variable(next)?;
        }
        bail!("its aliases form a loop")
    }

    fn variable(&self, id: &str) -> Result<&RawVariable> {
        let mut variables = self.variables.variables.iter();
        variables
            .find(|variable| variable.id == id)
            .with_context(|| format!("variable {id} is not in the document"))
    }

    fn in_mode<'a>(
        &'a self,
        variable: &'a RawVariable,
        mode: &str,
    ) -> Result<&'a RawVariableValue> {
        if let Some(value) = variable.values.get(mode) {
            return Ok(value);
        }
        let mut collections = self.variables.collections.iter();
        let first = collections
            .find(|collection| collection.id == variable.collection)
            .and_then(|collection| collection.modes.first());
        first
            .and_then(|mode| variable.values.get(&mode.id))
            .with_context(|| format!("{} has no value", variable.name))
    }
}
