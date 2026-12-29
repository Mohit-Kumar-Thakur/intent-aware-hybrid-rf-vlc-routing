"""Build the linked README previews with Playwright and FFmpeg."""
from pathlib import Path
import shutil
import subprocess
import tempfile
from playwright.sync_api import sync_playwright

DOCS = Path(__file__).resolve().parents[1] / "docs"


def main():
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch()
        except Exception:
            browser = playwright.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1240, "height": 960}, reduced_motion="reduce")
        page.goto((DOCS / "index.html").as_uri())
        page.wait_for_selector(".square")
        # Let the README background show through rounded corners in either theme.
        page.add_style_tag(content="""
            body { background:transparent }
            .panel, .stage { box-shadow:none; border-radius:40px }
            #animate { visibility:hidden }
        """)
        for section in ["compare", "pairs", "sweep", "language"]:
            page.locator(f"#{section} .panel").screenshot(
                path=DOCS / f"{section}.png", omit_background=True)

        # Show all three route choices. The moving markers indicate order only.
        stage = page.locator(".stage")
        stage.scroll_into_view_if_needed()
        clip = stage.bounding_box()
        for frame in range(90):
            page.evaluate("""frame => {
                document.querySelectorAll('#path button')[Math.floor(frame/30)].click()
                scene.seek((frame%30)*5600/30)
            }""", frame)
            page.screenshot(path=Path(folder) / f"{frame:03}.png", clip=clip,
                            omit_background=True)
        # Render the desktop screenshot in a matching frame, preserving the original.
        page.set_content("""<style>
            body { margin:0; background:transparent }
            a { display:block; width:1120px; border-radius:40px; overflow:hidden;
                border:2px solid #061730; box-sizing:border-box }
            img { display:block; width:100% }
            </style><a><img src="reviewed.png" alt="Request review"></a>""")
        page.locator("img").evaluate("img => img.decode()")
        page.locator("a").screenshot(path=DOCS / "review-card.png", omit_background=True)
        browser.close()
        gif = DOCS / "routes.gif"
        optimizer = shutil.which("gifsicle")
        frames = Path(folder) / "frames.gif" if optimizer else gif
        subprocess.run([
            "ffmpeg", "-v", "error", "-y", "-framerate", "10",
            "-i", str(Path(folder) / "%03d.png"),
            "-filter_complex", "split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse=dither=bayer",
            "-loop", "0", str(frames)
        ], check=True)
        if optimizer:
            subprocess.run([optimizer, "-O3", "--careful", "--output", str(gif),
                            str(frames)], check=True)


if __name__ == "__main__":
    main()
