Version 0.35: Windows release automation (native window capture deferred).
Upload all files including .github/workflows/windows.yml to a GitHub repository.
Open Actions > Windows installer > Run workflow. After a successful run, download
DisasterStudio-Windows-Installer from Artifacts, extract and run the setup EXE.
No local compilation required. The installer is unsigned; verify the artifact
comes from your own trusted workflow. The workflow also emits a SHA256 checksum.
The existing DXGI display capture and GDI window capture remain unchanged.
The workflow has not been executed in this Linux environment.
