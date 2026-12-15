# OpenAzrael offline DEV session

Use a trusted DEV checkout, a reviewed build of Studio and a trusted, instrumented
Windows Candidate 6 pack. The regular desktop package and static web build retain
file review only. The session opens a separate offline Chromium profile with two
local actions on Projects. There is no HTTP listener or shell command field.

Build with npm run build. Make Playwright available to Node (or set
STUDIO_PLAYWRIGHT to its absolute entry point). Set STUDIO_BROWSER to an approved
Chromium executable and STUDIO_PYTHON to the Python interpreter if needed.
Pass the following foreground command to the project's admitted single-writer
runner. Keep the lease until the window closes. Use a private, existing output
directory outside the snapshot.

    node tools/project-session.mjs SNAPSHOT GODOT GODOT_SHA256 PCK PCK_SHA256 OUTPUT

Run GLCA reads the snapshot through inspect_openazrael.py. Run Godot route
executes the pinned engine on the separately pinned PCK at 60 fixed FPS.
Supply expected SHA-256 values from a trusted source. Check that the snapshot
and pack correspond to the same build. The session does not attest that link.
Godot runs project code with the operator's permissions. Browser offline mode
does not sandbox the engine. Never select untrusted packs.

The pack must include res://verify_route.gd as a SceneTree probe. Start once
at R34, traverse using movement inputs and the game's own portal triggers, and
require a standing arrival over 60 consecutive grounded physics frames in R35.
The local test build uses retail transition bindings, synchronized portal
placement and crouch in the low tunnel. The trace contract is exercised in
tests/route-result.test.mjs. Exit zero alone does not count as arrival.
The session directory stores each run log. Missing music bindings are reported
separately. A blocked route is a valid diagnostic result.

Append --check for a headless UI test that presses both buttons and saves
studio.png. Check the printed outcome for traversal success. This is DEV
diagnostic evidence only, with no release or signing authority.

## Windows desktop

Build Studio with npm run build followed by the following Cargo command.

    cargo build --manifest-path src-tauri/Cargo.toml --locked --features custom-protocol,dev-worker

Use the approved single-writer runner with the same six arguments as above
and the native executable. This mode needs Node and Python and uses the
installed WebView2 runtime. It does not require Playwright or Chromium.

    node tools/project-session.mjs SNAPSHOT GODOT GODOT_SHA256 PCK PCK_SHA256 OUTPUT --desktop STUDIO_EXE

The launcher owns the desktop child and the fixed GLCA and Godot operations.
Projects opens at startup. The main local WebView can request the predefined
actions over Tauri IPC. Each operation runs synchronously in the supervisor
with its own timeout. Closing Studio ends the session once any running operation
finishes. Keep the supervisor in the foreground. Ordinary standalone launches
and the portable build cannot dispatch these operations.

For a debug build only, replace --desktop with --desktop-check to click
both controls in the actual WebView and close the test window. The check
requires the instrumented music probe for R34, R36 and R35 plus the clean
audio shutdown marker. Older packs can still report a route in interactive
mode without claiming audio coverage. Review the saved engine log alongside
the result. Runtime warnings about leaked objects invalidate the check.
