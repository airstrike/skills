"""Capture real shadcn preview panels, their geometry, typography and state in Chromium."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright


MEASURE = """el => {
  const origin = el.getBoundingClientRect();
  const nodes = [el, ...el.querySelectorAll('[data-slot], button, [role], input, img, svg, a, h1, h2, h3, p')];
  return nodes.filter(n => n.getClientRects().length).map(n => {
    const r = n.getBoundingClientRect(), css = getComputedStyle(n);
    return {tag:n.localName, slot:n.dataset.slot, role:n.getAttribute('role'), state:n.dataset.state,
      text:(n.innerText || n.getAttribute('aria-label') || '').trim().slice(0,120),
      bounds:[r.x-origin.x,r.y-origin.y,r.width,r.height], font:css.font, color:css.color,
      background:css.backgroundColor, border:css.border, radius:css.borderRadius,
      shadow:css.boxShadow, padding:css.padding, gap:css.gap};
  });
}"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="Official docs URL or locally rendered pinned reference")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--width", type=int, default=1440)
    parser.add_argument("--height", type=int, default=1000)
    parser.add_argument("--selector", default='[data-slot="component-preview"] > [data-slot="preview"]')
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for theme in ["light", "dark"]:
            page = browser.new_page(viewport={"width": args.width, "height": args.height},
                                    device_scale_factor=1, color_scheme=theme)
            page.add_init_script(f"localStorage.setItem('theme', '{theme}')")
            page.goto(args.url, wait_until="domcontentloaded")
            panels = page.locator(args.selector)
            panels.first.wait_for(state="attached")
            page.evaluate("""mode => {document.documentElement.classList.toggle('dark', mode==='dark');
              document.documentElement.style.colorScheme=mode;}""", theme)
            page.evaluate("document.fonts.ready")
            inventory = []
            for index, panel in enumerate(panels.all()):
                panel.scroll_into_view_if_needed()
                panel.evaluate("""async n => {await document.fonts.ready; await Promise.all(
                  [...n.querySelectorAll('img')].map(async i=>{try {await i.decode()} catch {}}));
                  await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));}""")
                file = f"{index:02}-{theme}.png"
                panel.screenshot(path=args.out / file)
                inventory.append({"file": file, "direction": panel.evaluate("n=>getComputedStyle(n).direction"),
                                  "elements": panel.evaluate(MEASURE)})
            (args.out / f"{theme}.json").write_text(json.dumps({
                "requested": args.url, "resolved": page.url, "theme": theme,
                "viewport": page.viewport_size, "previews": inventory}, indent=2))
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
