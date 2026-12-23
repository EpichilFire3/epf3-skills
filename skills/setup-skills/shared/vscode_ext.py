"""Install-time helpers for tools that ship a helper VS Code extension: packing a .vsix without
Node or vsce, and finding each editor's WSL server. Session hooks never import this."""
import glob
import os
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
