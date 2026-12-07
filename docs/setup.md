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
   - Install the [ArtCraft Launcher](https://getartcraft.com/), then install **FilmCraft** from it. It installs to `C:\Program Files\FilmCraft\`.
   - No Launcher setting is needed. This repo's `.mcp.json` runs `filmcraft-cli.exe mcp` (headless) directly. Claude Code asks you to approve the `filmcraft` server the first time you open a session in this folder.
   - If FilmCraft is installed somewhere else, edit the path in `.mcp.json`.
