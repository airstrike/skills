use std::{borrow::Cow, env, fs, path::Path};

use browser::{component, icon, page::{Block, Page}};
use iced::{Color, Event, Font, Renderer, Size, mouse, window};
use iced::time::{Duration, Instant};
use iced_test::core::Renderer as _;
use iced_test::core::renderer::{Headless, Scale, Settings, Style};
use iced_test::core::shell::{Bus, Waker};
use iced_test::futures::futures::executor::block_on;
use iced_test::runtime::UserInterface;
use iced_widget::graphics::text::font_system;
use icedxdy::Theme;

fn ids(blocks: &[Block], output: &mut Vec<&'static str>) {
    for block in blocks {
        match block {
            Block::Example { id, .. } | Block::Inline { id } => output.push(id),
            Block::Group { children, .. } => ids(children, output),
            Block::Md(_) => {}
        }
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = env::args().collect();
    let mut page: Box<dyn Page> = match args[1].as_str() {
        /* PAGE_CONSTRUCTORS */
        name => return Err(format!("Unknown component: {name}").into()),
    };
    let mut examples = Vec::new();
    ids(page.blocks(), &mut examples);
    if args[2] == "--list" {
        for id in examples { println!("{id}"); }
        return Ok(());
    }
    if args[2] != "*" {
        examples.retain(|&id| id == args[2]);
        if examples.is_empty() { return Err("Unknown preview ID; use --list".into()); }
    }
    if let Some(window_width) = args.get(7) {
        page.window_width(window_width.parse()?);
    }
    let width: u32 = args[3].parse()?;
    let height: u32 = args[4].parse()?;
    let output = Path::new(&args[5]);
    let fonts = Path::new(&args[6]);
    let mut font_system = font_system().write()?;
    font_system.load_font(Cow::Borrowed(icon::FONT));
    for file in fs::read_dir(fonts)? {
        let path = file?.path();
        if path.extension().is_some_and(|e| e == "ttf") {
            font_system.load_font(fs::read(path)?.into());
        }
    }
    drop(font_system);
    let settings = Settings { font: Font::new("Geist"), text_size: 14.into(), ..Default::default() };
    let mut renderer = block_on(Renderer::new(settings, Some("wgpu"))).ok_or("Headless wgpu unavailable")?;
    renderer.hint(Scale { window: 1., application: 1. });
    for (mode, theme) in [("light", Theme::light()), ("dark", Theme::dark())] {
        for id in &examples {
            let size = Size::new(width as f32, height as f32);
            let cursor = mouse::Cursor::Unavailable;
            let mut ui = UserInterface::build(page.themed_preview(id, &theme), size, Default::default(), &mut renderer);
            let now = Instant::now();
            let mut bus = Bus::new();
            for millis in [0, 16, 100, 300, 600] {
                let event = Event::Window(window::Event::RedrawRequested(now + Duration::from_millis(millis)));
                ui.update(&window::Headless, &Waker::noop(), &[event], cursor, &mut renderer, &mut bus);
            }
            let style = Style { text_color: theme.neutral.foreground.into() };
            ui.draw(&mut renderer, &theme, &style, cursor);
            let pixels = renderer.screenshot(Size::new(width, height), 1., Color::from(theme.neutral.base));
            fs::write(output.join(format!("{id}-{mode}.rgba")), pixels)?;
        }
    }
    Ok(())
}
