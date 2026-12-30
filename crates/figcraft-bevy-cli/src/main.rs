mod args;

use std::path::Path;
use std::process::ExitCode;
use std::time::Instant;

use anyhow::{Context, Result, bail, ensure};
use clap::Parser;
use figcraft_bevy_cli::codegen::{Listing, tokens_rs};
use figcraft_bevy_cli::concentric;
use figcraft_bevy_cli::export::{self, Exported, export};
use figcraft_bevy_cli::files::write_if_changed;
use figcraft_bevy_cli::images::{NINE_SLICE_SUMMARY, extract_images, referenced_images};
use figcraft_bevy_cli::parity::{self, DesignLayer};
use figcraft_bevy_cli::raw::RawNode;
use figcraft_bevy_cli::ui_checks::{self, Report};

use args::{Cli, Command, ConcentricArgs, ExportArgs, ParityArgs, Source, UiArgs};

fn main() -> ExitCode {
    let result = match Cli::parse().command {
        Command::Info { source } => info(&source),
        Command::CheckConcentric(args) => check_concentric(&args),
        Command::CheckUi(args) => check_ui(&args),
        Command::ExtractImages { source, out } => extract(&source, &out),
        Command::Export(args) => export_design(args),
        Command::CodegenTokens {
            source,
            out,
            manifest,
        } => codegen_tokens(&source, &out, manifest.as_deref()),
        Command::CheckParity(args) => check_parity(&args),
    };
    result.unwrap_or_else(|error| {
        eprintln!("error: {error:#}");
        ExitCode::from(2)
    })
}

fn info(source: &Source) -> Result<ExitCode> {
    let archive = source.open()?;
    let document = &archive.document;
    println!(
        "{}: {} layers, {} pages",
        document.name,
        document.nodes.len(),
        document.pages.len()
    );
    let mut place = None;
    for root in document.roots()? {
        let here = (root.page, root.section);
        if place.as_ref() != Some(&here) {
            println!(
                "{} / {}",
                here.0,
                here.1.as_deref().unwrap_or("(no section)")
            );
            place = Some(here);
        }
        println!("  {}", root.name);
    }
    let mut sets: Vec<&RawNode> = document.nodes_of_type("componentSet").collect();
    sets.sort_by_key(|set| set.name());
    println!("{} component sets", sets.len());
    for set in sets {
        println!("  {} ({} variants)", set.name(), set.children.len());
    }
    let filtered_fills = document
        .image_fills()
        .filter(|fill| fill.filters.is_some_and(|f| !f.is_identity()));
    let variants = referenced_images(&archive)
        .values()
        .filter(|image| !image.filters.is_identity())
        .count();
    println!(
        "{} variables, {} styles",
        document.variables.variables.len(),
        document.styles.len()
    );
    println!(
        "{} images, {} fills with a filter in {variants} variants",
        document.image_index.len(),
        filtered_fills.count(),
    );
    Ok(ExitCode::SUCCESS)
}

fn check_concentric(args: &ConcentricArgs) -> Result<ExitCode> {
    let report = concentric::check(&args.source.open()?, &args.options())?;
    ensure!(
        report.screens > 0,
        "no screen or component to check: is the name right?"
    );
    for violation in &report.violations {
        println!("{violation}");
    }
    println!(
        "{} nested corner pairs in {} screens and components, {} circles or studs skipped, {} violations",
        report.pairs,
        report.screens,
        report.skipped,
        report.violations.len(),
    );
    Ok(if report.violations.is_empty() {
        ExitCode::SUCCESS
    } else {
        ExitCode::from(1)
    })
}

fn check_ui(args: &UiArgs) -> Result<ExitCode> {
    let archive = args.source.open()?;
    let reports = ui_checks::check(&archive.document, &args.options())?;
    for report in &reports {
        println!("{report}");
    }
    let passes = reports.iter().all(Report::passes);
    Ok(ExitCode::from(u8::from(!passes)))
}

fn extract(source: &Source, out: &Path) -> Result<ExitCode> {
    let extraction = extract_images(&source.open()?, out)?;
    println!(
        "{} PNGs ({} filtered) and {} 9-slice plates in {NINE_SLICE_SUMMARY}, written to {}",
        extraction.files.len(),
        extraction.filtered,
        extraction.nine_slices.len(),
        out.display(),
    );
    Ok(ExitCode::SUCCESS)
}

fn export_design(args: ExportArgs) -> Result<ExitCode> {
    let start = Instant::now();
    let archive = args.source.open()?;
    let options = export::Options {
        out_layout: args.out_layout,
        out_assets: args.out_assets,
        frame: args.frame.0,
        screens: args.screens,
        components: args.components,
        exclude_layers: args.exclude_layers,
        force: args.force,
    };
    let exported = export(&archive, &args.source.name(), &options)?;
    report(&exported);
    println!("{} ms", start.elapsed().as_millis());
    Ok(ExitCode::SUCCESS)
}

fn report(exported: &Exported) {
    println!(
        "{} screens, {} components and component sets, {} PNGs: {} files and {} PNGs written",
        exported.screens,
        exported.components,
        exported.images,
        exported.written.len(),
        exported.images_written,
    );
    if !exported.notes.is_empty() {
        print!(
            "where the export differs from the design:\n{}",
            exported.notes
        );
    }
    if !exported.other_frames.is_empty() {
        let frames = exported.other_frames.join(", ");
        println!("frames of another size, no screens: {frames}");
    }
    if !exported.left_over.is_empty() {
        println!("files of the last export that nothing uses any more:");
        for path in &exported.left_over {
            println!("  {path}");
        }
    }
}

fn codegen_tokens(source: &Source, out: &Path, manifest: Option<&Path>) -> Result<ExitCode> {
    let start = Instant::now();
    let tokens = source.open()?.document.token_set()?;
    let listing = manifest.map(Listing::read).transpose()?;
    let code = tokens_rs(&source.name(), &tokens, listing.as_ref())?;
    let is_new = write_if_changed(out, code.as_bytes())?;
    println!(
        "{} {}",
        out.display(),
        if is_new { "written" } else { "is up to date" }
    );
    println!("{} ms", start.elapsed().as_millis());
    Ok(ExitCode::SUCCESS)
}

fn check_parity(args: &ParityArgs) -> Result<ExitCode> {
    let open = |path: &Path| image::open(path).with_context(|| format!("{}", path.display()));
    let game = open(&args.capture)?.into_rgb8();
    let layer = args.design.as_ref().zip(args.layer.as_ref());
    let layer = layer.map(|(file, layer)| DesignLayer::open(file, layer));
    let layer = layer.transpose()?;
    // Behind a part over a 3D view stands that view, not the rest of the design.
    let alone = args.sublayer.as_ref().filter(|_| args.ignore_transparent);
    let (width, is_bare) = (game.width(), args.ignore_root_paint);
    let picture = match (&args.reference, &layer, alone) {
        (Some(reference), ..) => open(reference)?.into_rgba8(),
        (None, Some(layer), Some(part)) => layer.draw_alone(part, width, is_bare)?,
        (None, Some(layer), None) => layer.draw(width, is_bare)?,
        _ => bail!("nothing to compare with: give --reference, or --design and --layer"),
    };
    let part = layer.as_ref().zip(args.sublayer.as_ref());
    let part = part.map(|(layer, name)| layer.region_of(name, width));
    let part = part.transpose()?;

    let design = if alone.is_some() {
        parity::over_linear_game(&picture, &game)?
    } else if args.ignore_transparent {
        parity::over_game(&picture, &game)?
    } else {
        parity::flatten(&picture, args.background)
    };
    let parity = parity::compare_where(&design, &game, args.tile, |tile| {
        part.is_none_or(|part| part.meets(tile))
            && (!args.ignore_transparent || parity::is_covered(&picture, tile))
    })?;
    let sheet = parity::sheet([&design, &game], &parity, args.min_ssim, &args.zooms)?;
    parity::write_webp(&args.out, &sheet)?;

    println!("{}: {}", parity.report(args.min_ssim), args.out.display());
    let passes = parity.passes(args.min_ssim, args.max_bad_tiles);
    Ok(ExitCode::from(u8::from(!passes)))
}
