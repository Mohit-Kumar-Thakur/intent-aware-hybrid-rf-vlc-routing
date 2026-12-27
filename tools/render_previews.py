"""Build the linked README previews with Playwright and FFmpeg."""
from pathlib import Path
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
        for section in ["compare", "pairs", "sweep", "language"]:
            page.locator(f"#{section} .panel").screenshot(path=DOCS / f"{section}.png")

        # Show all three route choices. The moving markers indicate order only.
        page.add_style_tag(content="#animate { visibility:hidden } .stage { border-radius:0 }")
        stage = page.locator(".stage")
        stage.scroll_into_view_if_needed()
        clip = stage.bounding_box()
        for frame in range(90):
            page.evaluate("""frame => {
                document.querySelectorAll('#path button')[Math.floor(frame/30)].click()
                scene.seek((frame%30)*5600/30)
            }""", frame)
            page.screenshot(path=Path(folder) / f"{frame:03}.png", clip=clip)
        browser.close()
        subprocess.run([
            "ffmpeg", "-v", "error", "-y", "-framerate", "10",
            "-i", str(Path(folder) / "%03d.png"),
            "-filter_complex", "split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse=dither=bayer",
            "-loop", "0", str(DOCS / "routes.gif")
        ], check=True)


if __name__ == "__main__":
    main()
