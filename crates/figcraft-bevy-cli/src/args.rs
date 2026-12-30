//! What the command line takes.

use std::path::PathBuf;

use anyhow::{Context, Result, ensure};
use clap::{Args, Parser, Subcommand};
use figcraft_bevy_cli::archive::FigCraftArchive;
use figcraft_bevy_cli::concentric::{DEFAULT_TOLERANCE, Options};
use figcraft_bevy_cli::mcp::FigCraftMcpClient;
use figcraft_bevy_cli::parity::Region;

mod ui;

pub use ui::UiArgs;

/// Exports and checks FigCraft designs for Bevy UI.
#[derive(Parser)]
#[command(name = "figcraft-bevy", version)]
pub struct Cli {
    #[command(subcommand)]
    pub command: Command,
}

#[derive(Subcommand)]
pub enum Command {
    /// Print what a design holds
    Info {
        #[command(flatten)]
        source: Source,
    },
    /// Check R_outer = R_inner + padding on nested rounded shapes; exits 1 on a violation, 2 on an error
    CheckConcentric(ConcentricArgs),
    /// Check text sizes, the parts of buttons, the portraits on cards and what texts stand on; exits 1 on a violation or when a check finds nothing to look at, 2 on an error
    ///
    /// Separate several values of an option with commas, or repeat the option.
    CheckUi(Box<UiArgs>),
    /// Write every used picture, its filtered variants and the 9-slice summary
    ExtractImages {
        #[command(flatten)]
        source: Source,
        #[arg(long)]
        out: PathBuf,
    },
    /// Write the screens as *.ui.json with their PNGs, the tokens and the manifest; what is as it should be stays
    Export(ExportArgs),
    /// Write the variables of the collection Semantic and the styles Text/* as Rust constants
    CodegenTokens {
        #[command(flatten)]
        source: Source,
        #[arg(long)]
        out: PathBuf,
        /// List the files of this export too, for a game that cannot read a folder
        #[arg(long)]
        manifest: Option<PathBuf>,
    },
    /// Compare a capture of the game with the design and write both side by side with their difference; exits 1 below --min-ssim or above --max-bad-tiles, 2 on an error
    CheckParity(ParityArgs),
}

/// The design as it is saved, or as it is open in the app.
#[derive(Args)]
pub struct Source {
    file: PathBuf,
    /// Read the document as it is open in the app started with `figcraft --control <PORT>`, unsaved edits included
    #[arg(long, value_name = "PORT")]
    attach: Option<u16>,
    /// The open tab to read: its id, its name or a part of the name only it has. Else the tab of FILE, by path or name
    #[arg(long, value_name = "ID|NAME", requires = "attach")]
    document: Option<String>,
}

impl Source {
    pub fn open(&self) -> Result<FigCraftArchive> {
        let Some(port) = self.attach else {
            return FigCraftArchive::open(&self.file);
        };
        let mut client = FigCraftMcpClient::attach(port, &self.file, self.document.as_deref())?;
        if let Some(tab) = client.tab() {
            println!("reading the open tab {tab}");
        }
        FigCraftArchive::from_bytes(client.archive_bytes()?)
    }

    pub fn name(&self) -> String {
        let name = self.file.file_name().unwrap_or(self.file.as_os_str());
        name.to_string_lossy().into_owned()
    }
}

#[derive(Args)]
pub struct ConcentricArgs {
    #[command(flatten)]
    pub source: Source,
    /// Check only the screens or components of this name
    #[arg(long)]
    screen: Option<String>,
    /// Largest difference that passes, in design pixels
    #[arg(long, default_value_t = DEFAULT_TOLERANCE)]
    tolerance: f64,
    /// Treat layers and components whose name starts with one of these as pictures and check nothing in them; separated by commas, repeatable
    #[arg(long = "picture-prefix", value_name = "PREFIX", value_delimiter = ',')]
    picture_prefixes: Vec<String>,
}

impl ConcentricArgs {
    pub fn options(&self) -> Options {
        Options {
            screen: self.screen.clone(),
            tolerance: self.tolerance,
            picture_prefixes: names(&self.picture_prefixes),
        }
    }
}

/// Without the empty ones. Every name starts with an empty prefix: one left by a comma at the end would match them all.
fn names(given: &[String]) -> Vec<String> {
    let names = given.iter().map(|name| name.trim());
    names
        .filter(|name| !name.is_empty())
        .map(String::from)
        .collect()
}

#[derive(Args)]
pub struct ParityArgs {
    /// Picture of the game: a whole screen, or one component alone
    pub capture: PathBuf,
    /// The sheet to write, a .webp
    #[arg(long)]
    pub out: PathBuf,
    /// The design file; figcraft-cli draws --layer of it as large as the capture
    #[arg(long, requires = "layer", required_unless_present = "reference")]
    pub design: Option<PathBuf>,
    /// Id of the layer, or its name when no other layer has it
    #[arg(long, value_name = "ID|NAME")]
    pub layer: Option<String>,
    /// Score only the tiles that this layer of --layer stands on, by its id or name; the sheet still shows all.
    /// With --ignore-transparent it is drawn alone, for a popup over a 3D view: the rest of --layer is left out, also
    /// what stands in front of it. To keep that, name the layer that holds both
    #[arg(long, value_name = "ID|NAME", requires = "design")]
    pub sublayer: Option<String>,
    /// Leave out the paint of --layer itself, as `spawn_ui_overlay` does. Layers tagged `noPaint` never have theirs
    #[arg(long, requires = "design")]
    pub ignore_root_paint: bool,
    /// A picture of the design, instead of --design
    #[arg(long, conflicts_with = "design")]
    pub reference: Option<PathBuf>,
    /// Colour behind a design that is not opaque, as RRGGBB: the one behind the UI in the capture
    #[arg(long, default_value = "000000", value_parser = parse_rgb)]
    pub background: [u8; 3],
    /// Take what the game shows, a 3D view, for the ground of a design that is not opaque, instead of --background.
    /// Tiles without any UI get no score. A translucent pixel fails only when no ground gives its colour
    #[arg(long, conflicts_with = "background")]
    pub ignore_transparent: bool,
    /// Side of the tiles that get a score of their own, in pixels
    #[arg(long, default_value_t = 120)]
    pub tile: u32,
    /// Lowest SSIM that passes; the sheet marks the tiles below it
    #[arg(long, default_value_t = 0.95)]
    pub min_ssim: f64,
    /// How many tiles may be below --min-ssim; any number when not given
    #[arg(long, value_name = "N")]
    pub max_bad_tiles: Option<usize>,
    /// Show this part twice as large below, X,Y,WIDTH,HEIGHT (repeatable)
    #[arg(long = "zoom", value_name = "REGION")]
    pub zooms: Vec<Region>,
}

#[derive(Args)]
pub struct ExportArgs {
    #[command(flatten)]
    pub source: Source,
    /// Folder of the *.ui.json files and of the manifest
    #[arg(long)]
    pub out_layout: PathBuf,
    /// Folder of the PNGs
    #[arg(long)]
    pub out_assets: PathBuf,
    /// Size of the screens, WIDTHxHEIGHT; the manifest says it too
    #[arg(long, default_value = "1080x2400", value_parser = parse_frame)]
    pub frame: Frame,
    /// Only the screens of these names, separated by commas; the others stay as they were exported
    #[arg(long, value_delimiter = ',')]
    pub screens: Vec<String>,
    /// Components and component sets too; with --screens only the sets that their files point to
    #[arg(long)]
    pub components: bool,
    /// Layer names to omit from exported trees and assets, separated by commas
    #[arg(long, value_delimiter = ',')]
    pub exclude_layers: Vec<String>,
    /// Write every file again
    #[arg(long)]
    pub force: bool,
}

/// A type of its own, for clap takes an array for a list of values.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Frame(pub [f32; 2]);

fn parse_frame(text: &str) -> Result<Frame> {
    let sides = text.split_once('x').context("a frame is WIDTHxHEIGHT")?;
    let (width, height): (u32, u32) = (sides.0.trim().parse()?, sides.1.trim().parse()?);
    ensure!(width > 0 && height > 0, "the frame is empty");
    Ok(Frame([width as f32, height as f32]))
}

fn parse_rgb(hex: &str) -> Result<[u8; 3]> {
    let hex = hex.trim_start_matches('#');
    ensure!(hex.len() == 6, "a colour is RRGGBB");
    let [_, r, g, b] = u32::from_str_radix(hex, 16)?.to_be_bytes();
    Ok([r, g, b])
}

#[cfg(test)]
mod tests {
    use super::*;

    fn concentric(more: &[&str]) -> Result<ConcentricArgs, clap::Error> {
        let line = [&["figcraft-bevy", "check-concentric"], more].concat();
        match Cli::try_parse_from(line)?.command {
            Command::CheckConcentric(args) => Ok(args),
            _ => panic!("another command"),
        }
    }

    fn prefixes(more: &[&str]) -> Vec<String> {
        let args = concentric(&[&["ui.figcraft"], more].concat()).unwrap();
        args.options().picture_prefixes
    }

    #[test]
    fn no_layer_is_a_picture_unless_asked() {
        assert!(prefixes(&[]).is_empty());
    }

    #[test]
    fn picture_prefixes_are_split_at_commas_or_repeated() {
        let all = ["Icon-", "Art-", "Bg-"];
        let repeated = ["Icon-", "Art-", "Bg-"].map(|prefix| ["--picture-prefix", prefix]);
        assert_eq!(prefixes(&["--picture-prefix", "Icon-,Art-,Bg-"]), all);
        assert_eq!(prefixes(repeated.as_flattened()), all);
        let mixed = ["--picture-prefix", "Icon-,Art-", "--picture-prefix=Bg-"];
        assert_eq!(prefixes(&mixed), all);
    }

    #[test]
    fn an_empty_picture_prefix_is_ignored() {
        assert_eq!(
            prefixes(&["--picture-prefix", " Icon- ,, Art-,"]),
            ["Icon-", "Art-"]
        );
        assert!(prefixes(&["--picture-prefix", ""]).is_empty());
    }

    #[test]
    fn the_file_may_stand_after_the_picture_prefixes() {
        let args = concentric(&["--picture-prefix", "Icon-,Art-", "ui.figcraft"]).unwrap();
        assert_eq!(args.source.file, PathBuf::from("ui.figcraft"));
        assert_eq!((args.source.attach, args.source.document), (None, None));
    }

    #[test]
    fn the_frame_of_an_export_is_upright_unless_asked() {
        let frame = |more: &[&str]| {
            let folders = ["--out-layout", "ui", "--out-assets", "ui/img"];
            let line = [
                &["figcraft-bevy", "export", "ui.figcraft"],
                &folders[..],
                more,
            ]
            .concat();
            match Cli::try_parse_from(line).ok()?.command {
                Command::Export(args) => Some(args.frame.0),
                _ => None,
            }
        };
        assert_eq!(frame(&[]), Some(figcraft_bevy_schema::DESIGN_FRAME));
        assert_eq!(frame(&["--frame", "2400x1080"]), Some([2400.0, 1080.0]));
        for wrong in ["2400", "2400x", "0x1080", "wide"] {
            assert_eq!(frame(&["--frame", wrong]), None, "{wrong}");
        }
    }

    #[test]
    fn a_check_names_the_app_and_its_tab() {
        let app = ["ui.figcraft", "--attach", "7980", "--document", "Shop"];
        let source = concentric(&app).unwrap().source;
        assert_eq!(source.attach, Some(7980));
        assert_eq!(source.document.as_deref(), Some("Shop"));
        assert!(concentric(&["ui.figcraft", "--document", "Shop"]).is_err());
        assert!(concentric(&["--attach", "7980"]).is_err(), "no file");
    }
}
