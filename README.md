# Vision RPA

Production-oriented, cross-platform, vision-only RPA system using screen capture, OpenCV template matching, and OS-level input automation.

## Constraints

- No Selenium, WebDriver, Playwright, Puppeteer, DOM access, selectors, or browser internals.
- All interaction is vision-driven.
- Cross-platform browser/window control is abstracted per operating system.

## Quick start

1. Create a virtual environment and install dependencies:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. Generate demo image assets:

   ```powershell
   python scripts/generate_demo_assets.py
   ```

3. Start the dashboard/server:

   ```powershell
   python main.py
   ```

4. Open `http://127.0.0.1:8000`, upload `examples/input/demo_input.csv`, select a browser, and start the demo workflow.

## Notes

- The included demo uses a locally served form page rendered in a real installed browser and controlled only through vision matching plus OS mouse/keyboard events.
- For Linux window focus, `xdotool` must be installed.
- For macOS window focus, AppleScript is used via `osascript`.
