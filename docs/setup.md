# Setup (Windows)

1. **ffmpeg**
   ```powershell
   winget install --id Gyan.FFmpeg -e
   ```
   Then open a new terminal and check that `ffmpeg -version` works.

2. **Python deps** (Python 3.10+)
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. **FilmCraft + MCP**
   - Install the [ArtCraft Launcher](https://getartcraft.com/), then install **FilmCraft** from it.
   - In the Launcher, go to **Settings › AI agents** and turn on **Let AI agents use Craft apps**. The Launcher then writes an `ArtCraft` MCP entry into supported clients, including Claude Code.
   - Restart Claude Code. The ArtCraft/FilmCraft tools should now be listed.
   - Optional: in FilmCraft, **Settings › AI Integrations › When FilmCraft Is Closed** → *launch*.

   Manual fallback, if the Launcher doesn't add the server:
   ```powershell
   claude mcp add filmcraft -- "$env:LOCALAPPDATA\Programs\ArtCraft\FilmCraft\filmcraft-cli.exe" mcp
   ```
   The path may differ. Find `filmcraft-cli.exe` under `%LOCALAPPDATA%\Programs`.
