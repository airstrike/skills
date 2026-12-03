"""Chart page helper for research-pages: a matplotlib figure with the title, subtitle, rule, footnote and date at fixed
positions, so every chart page (and the HTML text pages, which use these positions x1.375) lines up.

    from chart_page import setup, page, panel_label, style_axes
    setup()                                   # fonts, vector-friendly rcParams
    fig = page("Supply cycles", "Peaked at 31 months in 2017; 17.8 now.", "Method... Sources: ...", date="2026-10-12")
    ax = fig.add_axes([0.62 / 8, 1.12 / 4.8, 7.0 / 8, 2.45 / 4.8]); style_axes(ax); panel_label(ax, "Months of supply")
    fig.savefig("charts/x.pdf"); fig.savefig("charts/x.png", dpi=200)
Two panels: [(0.62 + j * 3.75) / 8, 1.12 / 4.8, 3.15 / 8, 2.45 / 4.8] for j in 0, 1.
"""
import textwrap
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

# Every chart saved as .pdf also gets a sibling .svg with text kept as text (svg.fonttype none), so a page can be
# rebuilt as source HTML (Andy, 2026-10-13: "always make svg and pdf").
from matplotlib.figure import Figure as _Figure
_orig_savefig = _Figure.savefig

def _savefig_pdf_and_svg(self, fname, *a, **k):
    r = _orig_savefig(self, fname, *a, **k)
    if isinstance(fname, (str, Path)) and str(fname).endswith(".pdf"):
        with matplotlib.rc_context({"svg.fonttype": "none"}):
            _orig_savefig(self, str(fname)[:-4] + ".svg", *a, **{x: v for x, v in k.items() if x not in ("format", "dpi")})
    return r

_Figure.savefig = _savefig_pdf_and_svg

W, H = 8.0, 4.8                      # inches; the deck page is this x1.375 (11 x 6.6)
K, TXT2, MID, HAIR, BAND = "#111111", "#555555", "#9a9a9a", "#d6d6d6", "#ececec"
FS = 7.2
BOLD = "Arial"

def setup(regular="Akkurat.ttf", bold="Akkurat-Bold.ttf", fallback="Arial"):
    """Register the house font if present, else fall back; embed fonts as TrueType so PDF text stays text."""
    global BOLD
    d = Path.home() / "Library/Fonts"
    family = fallback
    if (d / regular).exists():
        for f in (regular, bold):
            if (d / f).exists():
                font_manager.fontManager.addfont(str(d / f))
        family = font_manager.FontProperties(fname=str(d / regular)).get_name()
        BOLD = font_manager.FontProperties(fname=str(d / bold)).get_name() if (d / bold).exists() else family
    else:
        BOLD = fallback
    plt.rcParams.update({"text.parse_math": False, "font.family": family, "pdf.fonttype": 42, "axes.unicode_minus": False,
                         "axes.edgecolor": K, "axes.linewidth": 0.6, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
                         "xtick.color": K, "ytick.color": K})

def page(title, subtitle, foot, date=""):
    """Title = a title (2-6 words). Subtitle = the takeaway, one line. Foot = method, definitions, sources."""
    fig = plt.figure(figsize=(W, H))
    fig.text(0.45 / W, 1 - 0.28 / H, title, fontsize=12.0, fontfamily=BOLD, color=K, va="top")
    fig.text(0.45 / W, 1 - 0.58 / H, subtitle, fontsize=7.2, color=TXT2, va="top")
    fig.add_artist(plt.Line2D([0.45 / W, (W - 0.45) / W], [1 - 0.80 / H] * 2, color=K, lw=0.8))
    fig.text(0.45 / W, 0.62 / H, "\n".join(textwrap.wrap(foot, 165)), fontsize=6.0, color=TXT2, va="top")
    if date:
        fig.text((W - 0.45) / W, 0.12 / H, date, fontsize=6.0, color=TXT2, ha="right", va="bottom")
    return fig

def style_axes(ax, fs=FS):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(labelsize=fs, length=2.5, pad=2)
    ax.grid(axis="y", color=HAIR, lw=0.4); ax.set_axisbelow(True)

def panel_label(ax, s, fs=FS):
    ax.text(0.0, 1.03, s, transform=ax.transAxes, fontsize=fs, color=TXT2, ha="left", va="bottom")
