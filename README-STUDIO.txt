Disaster Studio v0.5 experimental Windows build. Run BUILD.bat, then dist\DisasterStudio.exe. Existing bot settings remain in the same location. Select Display + Webcam, monitor 1 and camera 0; start preview. Drag on preview to position inset; size slider adjusts width. Select microphone and/or desktop audio before recording. Audio uses default Windows devices, mixed into stereo AAC after recording stops. Meter works during audio recording only. Wait for finalization before starting another recording. Raw temporary files are retained on mux failure. Audio/video synchronization is approximate; capture frame rate may vary. Scene definitions are still metadata. No live streaming or libobs runtime yet. Windows hardware testing required.

v0.6: Start preview, then Live streaming settings. Choose destination, enter stream key and optional server override (required for Kick/custom), select encoder and bitrate, then Start streaming. Use libx264 first. Stop streaming before recording. Queue drops are local frame queue replacements, not network drops. Keys are optionally stored via keyring; FFmpeg receives the destination URL in its process arguments, visible to local process inspection. No automatic reconnect. Windows and live service testing required. Do not enter a stream key in the server override field.

v0.7: Sources are composited bottom to top (later list entries appear above earlier entries). Add Capture, Image, Video or Text. Select a source to drag it in the preview or edit normalized bounds. Video overlays are silent and advance one frame per output frame. Existing legacy source labels are replaced with a live capture source. Back up settings before upgrading. Browser sources, transitions and studio mode are not implemented.

v0.8: Advanced audio mixer supports independent device selection, gain, mute,
block noise gate, static 4:1 compression and peak clipping ceiling for both
recording and streaming. Settings persist. Meters run only during output.
Device selection applies on next output start. No monitoring, noise suppression,
per-source sync or named profiles yet. Windows audio hardware remains untested.
