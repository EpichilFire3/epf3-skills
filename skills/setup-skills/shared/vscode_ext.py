"""Install-time helpers for tools that ship a helper VS Code extension: packing a .vsix without
Node or vsce, finding each editor's WSL server, and installing into or removing from every one.
Session hooks never import this."""
import glob
import os
import subprocess
import tempfile
import zipfile
from xml.sax.saxutils import escape

from settings_file import load_json

# VS Code-family editors that run a server inside WSL.
EDITOR_SERVERS = [
    {"name": "VS Code", "server": ".vscode-server"},
    {"name": "VS Code Insiders", "server": ".vscode-server-insiders"},
    {"name": "Cursor", "server": ".cursor-server"},
    {"name": "Windsurf", "server": ".windsurf-server"},
]

CONTENT_TYPES = """<?xml version="1.0" encoding="utf-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension=".json" ContentType="application/json" />
  <Default Extension=".js" ContentType="application/javascript" />
  <Default Extension=".vsixmanifest" ContentType="text/xml" />
</Types>
"""


def build_vsix(src_dir: str, out_dir: str) -> str:
    """Pack package.json and the top-level .js files of `src_dir` into <out_dir>/<name>-<version>.vsix."""
    pkg_path = os.path.join(src_dir, "package.json")
    pkg = load_json(pkg_path, strict=True)
    if pkg is None:
        raise FileNotFoundError(pkg_path)
    kind = ",".join(pkg.get("extensionKind", ["workspace"]))
    manifest = f"""<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011" xmlns:d="http://schemas.microsoft.com/developer/vsx-schema-design/2011">
  <Metadata>
    <Identity Language="en-US" Id="{pkg['name']}" Version="{pkg['version']}" Publisher="{pkg['publisher']}" />
    <DisplayName>{escape(pkg['displayName'])}</DisplayName>
    <Description xml:space="preserve">{escape(pkg['description'])}</Description>
    <Properties>
      <Property Id="Microsoft.VisualStudio.Code.Engine" Value="{pkg['engines']['vscode']}" />
      <Property Id="Microsoft.VisualStudio.Code.ExtensionKind" Value="{kind}" />
    </Properties>
  </Metadata>
  <Installation><InstallationTarget Id="Microsoft.VisualStudio.Code" /></Installation>
  <Dependencies />
  <Assets><Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true" /></Assets>
</PackageManifest>
"""
    out = os.path.join(out_dir, f"{pkg['name']}-{pkg['version']}.vsix")
    scripts = sorted(n for n in os.listdir(src_dir) if n.endswith(".js") and os.path.isfile(os.path.join(src_dir, n)))
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.writestr("extension.vsixmanifest", manifest)
        for name in ["package.json"] + scripts:
            z.write(os.path.join(src_dir, name), f"extension/{name}")
    return out


def editor_server_cli(server_dir: str) -> str:
    """Newest <server>/bin/<commit>/bin/<x>-server binary; installs extensions without an editor window."""
    bins = sorted(glob.glob(os.path.join(server_dir, "bin", "*", "bin", "*-server")), key=os.path.getmtime)
    return bins[-1] if bins else ""


def claude_extension_dir(server_dir: str) -> str:
    dirs = sorted(glob.glob(os.path.join(server_dir, "extensions", "anthropic.claude-code-*")), key=os.path.getmtime)
    return dirs[-1] if dirs else ""


def eligible_editors(home: str) -> list:
    """(name, cli) of each editor server under `home` that has both a CLI and the Claude Code extension."""
    found = []
    for ed in EDITOR_SERVERS:
        server = os.path.join(home, ed["server"])
        cli = editor_server_cli(server)
        if cli and claude_extension_dir(server):
            found.append((ed["name"], cli))
    return found


def install_into_editors(src_dir: str, ext_id: str, targets: list, dry: bool, say) -> int:
    """Pack `src_dir` and install `ext_id` into each (name, cli) of `targets`; returns how many succeeded.
    `say(msg)` reports each target. A dry run says so and packs and installs nothing."""
    installed = 0
    with tempfile.TemporaryDirectory() as tmp:
        vsix = "" if dry else build_vsix(src_dir, tmp)
        for name, cli in targets:
            say(f"install {ext_id} into {name} ({cli})")
            if dry:
                continue
            res = subprocess.run([cli, "--install-extension", vsix, "--force"], capture_output=True, text=True)
            if res.returncode == 0:
                installed += 1
            else:
                print(f"  warning: install failed: {(res.stderr or res.stdout).strip()}")
    return installed


def uninstall_from_editors(ext_id: str, home: str, dry: bool, say) -> None:
    """Uninstall `ext_id` through every editor server CLI under `home`; `say(msg)` reports each."""
    for ed in EDITOR_SERVERS:
        cli = editor_server_cli(os.path.join(home, ed["server"]))
        if cli:
            say(f"uninstall {ext_id} from {ed['name']}")
            if not dry:
                subprocess.run([cli, "--uninstall-extension", ext_id], capture_output=True, text=True)
