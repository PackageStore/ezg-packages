//! What `check-ui` takes.

use anyhow::{Context, Result, ensure};
use clap::{Args, ValueEnum};
use figcraft_bevy_cli::ui_checks::{
    ButtonOptions, Check, DEFAULT_BUTTON_PREFIX, DEFAULT_CARD_PREFIX, DEFAULT_CONTRAST,
    DEFAULT_MIN_FONT_SIZE, DEFAULT_PART_TOLERANCE, DEFAULT_PORTRAIT_PREFIX, DEFAULT_PRESSED_DIP,
    DEFAULT_PRESSED_STATE, Options, PlateOptions, PortraitOptions, TextColor, TextContrast,
};

use super::{Source, names, parse_rgb};

#[derive(Args)]
pub struct UiArgs {
    #[command(flatten)]
    pub source: Source,
    /// Only these checks. Else all but no-box-stroke, and text-on-plate when --text-contrast or --forbid-on is given
    #[arg(long = "check", value_name = "NAME", value_delimiter = ',')]
    checks: Vec<Check>,
    /// Check only the pages of these names
    #[arg(long = "page", value_name = "PAGE", value_delimiter = ',')]
    pages: Vec<String>,
    /// Check only the screens or components of this name
    #[arg(long)]
    screen: Option<String>,
    /// Leave out the screens and components whose name starts with one of these, such as reference sheets
    #[arg(long, value_name = "PREFIX", value_delimiter = ',')]
    skip_root_prefix: Vec<String>,

    /// font-size: the smallest size that passes, in design pixels
    #[arg(long, value_name = "PX", default_value_t = DEFAULT_MIN_FONT_SIZE)]
    min_font_size: f32,

    /// button-parts: component sets whose name starts with one of these are buttons
    #[arg(long, value_name = "PREFIX", value_delimiter = ',', default_value = DEFAULT_BUTTON_PREFIX)]
    button_prefix: Vec<String>,
    /// button-parts: how far a part may stand from its place in the first state, in design pixels
    #[arg(long, value_name = "PX", default_value_t = DEFAULT_PART_TOLERANCE)]
    part_tolerance: f64,
    /// button-parts: the value of the property State that means pressed
    #[arg(long, value_name = "NAME", default_value = DEFAULT_PRESSED_STATE)]
    pressed_state: String,
    /// button-parts: how much lower a pressed button may stand, in design pixels
    #[arg(long, value_name = "PX", default_value_t = DEFAULT_PRESSED_DIP)]
    pressed_dip: f64,
    /// button-parts: parts that may move, such as the knob of a toggle
    #[arg(long, value_name = "SET:PART", value_delimiter = ',', value_parser = parse_pair)]
    allow_move: Vec<(String, String)>,
    /// button-parts, no-box-stroke: components whose name starts with one of these are pictures. A state may swap or resize one, and nothing in it is checked
    #[arg(long, value_name = "PREFIX", value_delimiter = ',')]
    picture_prefix: Vec<String>,

    /// portrait-size: components whose name starts with one of these are portraits
    #[arg(long, value_name = "PREFIX", value_delimiter = ',', default_value = DEFAULT_PORTRAIT_PREFIX)]
    portrait_prefix: Vec<String>,
    /// portrait-size: components whose name starts with one of these are cards
    #[arg(long, value_name = "PREFIX", value_delimiter = ',', default_value = DEFAULT_CARD_PREFIX)]
    card_prefix: Vec<String>,

    /// text-on-plate: texts of this colour, a variable or #RRGGBB, need this contrast with what they stand on; 4.5 when not given
    #[arg(long, value_name = "COLOR[:RATIO]", value_delimiter = ',', value_parser = parse_contrast)]
    text_contrast: Vec<TextContrast>,
    /// text-on-plate: components drawn as a picture or a 9-slice that are dark enough for the texts of --text-contrast
    #[arg(
        long,
        value_name = "NAME",
        value_delimiter = ',',
        requires = "text_contrast"
    )]
    dark_plate: Vec<String>,
    /// text-on-plate: components that may not stand on another one
    #[arg(long, value_name = "LAYER:GROUND", value_delimiter = ',', value_parser = parse_pair)]
    forbid_on: Vec<(String, String)>,
}

impl UiArgs {
    pub fn options(&self) -> Options {
        Options {
            checks: self.checks(),
            pages: names(&self.pages),
            screen: self.screen.clone(),
            skip_root_prefixes: names(&self.skip_root_prefix),
            min_font_size: self.min_font_size,
            buttons: ButtonOptions {
                button_prefixes: names(&self.button_prefix),
                tolerance: self.part_tolerance,
                pressed_state: self.pressed_state.clone(),
                pressed_dip: self.pressed_dip,
                allowed_moves: self.allow_move.clone(),
                picture_prefixes: names(&self.picture_prefix),
            },
            portraits: PortraitOptions {
                portrait_prefixes: names(&self.portrait_prefix),
                card_prefixes: names(&self.card_prefix),
            },
            plates: PlateOptions {
                contrasts: self.text_contrast.clone(),
                dark_plates: names(&self.dark_plate),
                forbidden: self.forbid_on.clone(),
            },
        }
    }

    /// Each one once, in the order the help lists them.
    fn checks(&self) -> Vec<Check> {
        let has_plate_rule = !self.text_contrast.is_empty() || !self.forbid_on.is_empty();
        let is_active = |check: &Check| match self.checks.as_slice() {
            [] => match check {
                Check::TextOnPlate => has_plate_rule,
                Check::NoBoxStroke => false,
                _ => true,
            },
            asked => asked.contains(check),
        };
        let all = Check::value_variants().iter().copied();
        all.filter(is_active).collect()
    }
}

fn parse_pair(pair: &str) -> Result<(String, String)> {
    let (one, other) = pair.split_once(':').unwrap_or_default();
    let (one, other) = (one.trim(), other.trim());
    ensure!(
        !one.is_empty() && !other.is_empty(),
        "two names with a colon between them, as in A:B"
    );
    Ok((one.into(), other.into()))
}

fn parse_contrast(rule: &str) -> Result<TextContrast> {
    let (color, min_ratio) = match rule.rsplit_once(':') {
        Some((color, ratio)) => {
            let ratio = ratio.trim().parse();
            (color, ratio.context("the contrast is a number")?)
        }
        None => (rule, DEFAULT_CONTRAST),
    };
    let color = color.trim();
    ensure!(!color.is_empty(), "a colour is missing");
    ensure!(
        (1.0..=21.0).contains(&min_ratio),
        "a contrast is from 1 to 21"
    );
    let color = if color.starts_with('#') {
        TextColor::Rgb(parse_rgb(color)?)
    } else {
        TextColor::Variable(color.into())
    };
    Ok(TextContrast { color, min_ratio })
}

#[cfg(test)]
mod tests {
    use clap::Parser;

    use super::super::{Cli, Command};
    use super::*;

    fn options(more: &[&str]) -> Result<Options, clap::Error> {
        let line = [&["figcraft-bevy", "check-ui", "ui.figcraft"], more].concat();
        match Cli::try_parse_from(line)?.command {
            Command::CheckUi(args) => Ok(args.options()),
            _ => panic!("another command"),
        }
    }

    fn checks(more: &[&str]) -> Vec<Check> {
        options(more).unwrap().checks
    }

    fn pair(one: &str, other: &str) -> (String, String) {
        (one.into(), other.into())
    }

    #[test]
    fn what_texts_stand_on_is_checked_when_there_is_a_rule_for_it() {
        let usual = [Check::FontSize, Check::ButtonParts, Check::PortraitSize];
        assert_eq!(checks(&[]), usual);
        let all = [&usual[..], &[Check::TextOnPlate]].concat();
        assert_eq!(checks(&["--text-contrast", "#FF8000"]), all);
        assert_eq!(checks(&["--forbid-on", "Art-Gem:Plate-Green"]), all);
    }

    #[test]
    fn asked_checks_run_alone_and_once() {
        let asked = ["--check", "button-parts,font-size", "--check=font-size"];
        assert_eq!(checks(&asked), [Check::FontSize, Check::ButtonParts]);
        let with_rule = ["--check", "font-size", "--text-contrast", "#FF8000"];
        assert_eq!(checks(&with_rule), [Check::FontSize]);
        assert_eq!(checks(&["--check", "text-on-plate"]), [Check::TextOnPlate]);
        assert_eq!(checks(&["--check", "no-box-stroke"]), [Check::NoBoxStroke]);
        assert!(options(&["--check", "font"]).is_err());
    }

    #[test]
    fn given_prefixes_take_the_place_of_the_usual_ones() {
        let usual = options(&[]).unwrap();
        assert_eq!(usual.buttons.button_prefixes, ["Btn-"]);
        assert_eq!(usual.portraits.portrait_prefixes, ["Portrait-"]);
        assert_eq!(usual.portraits.card_prefixes, ["Card-"]);
        assert!(usual.buttons.picture_prefixes.is_empty());

        let given = ["--button-prefix", "Key-, Hud-Mill,", "--card-prefix=Tile-"];
        let given = options(&given).unwrap();
        assert_eq!(given.buttons.button_prefixes, ["Key-", "Hud-Mill"]);
        assert_eq!(given.portraits.card_prefixes, ["Tile-"]);
    }

    #[test]
    fn pairs_need_both_names() {
        let moves = ["--allow-move", "Btn-Toggle:Knob, Btn-Tab : Mark"];
        let moves = options(&moves).unwrap().buttons.allowed_moves;
        assert_eq!(moves, [pair("Btn-Toggle", "Knob"), pair("Btn-Tab", "Mark")]);
        for wrong in ["Knob", "Btn-Toggle:", ":Knob", ""] {
            assert!(options(&["--allow-move", wrong]).is_err(), "{wrong:?}");
        }
    }

    #[test]
    fn a_contrast_is_a_colour_and_the_lowest_ratio() {
        let given = ["--text-contrast", "color/text/alert:4.4,#FF8000"];
        let contrasts = options(&given).unwrap().plates.contrasts;
        let [named, plain] = contrasts.as_slice() else {
            panic!("two contrasts")
        };
        assert_eq!(named.color, TextColor::Variable("color/text/alert".into()));
        assert_eq!(named.min_ratio, 4.4);
        assert_eq!(plain.color, TextColor::Rgb([0xFF, 0x80, 0x00]));
        assert_eq!(plain.min_ratio, DEFAULT_CONTRAST);
        for wrong in ["", ":4.4", "#FF80:3", "color/text/alert:low", "#FF8000:0.5"] {
            assert!(options(&["--text-contrast", wrong]).is_err(), "{wrong:?}");
        }
    }

    #[test]
    fn a_dark_plate_needs_a_text_to_stand_on_it() {
        assert!(options(&["--dark-plate", "Plate-Dark"]).is_err());
        let rule = ["--dark-plate", "Plate-Dark", "--text-contrast", "#FF8000"];
        assert_eq!(options(&rule).unwrap().plates.dark_plates, ["Plate-Dark"]);
    }
}
