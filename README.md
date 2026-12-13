# ShutdownTimer 2.0.0-alpha.18

Recursive music search: no drive/share roots, no reparse points, depth 16, 3000 directories, 100000 entries, 10000 tracks. Background scan with cancellation on source changes.

## 2.0.0-beta.2
- Close hides to tray; minimize uses the taskbar. Tray Exit closes the application. Second launch activates existing window in the same Windows session.
- Tray menu opens window, cancels manual system timer, exits.
- Music cache valid for 12 hours; Settings > Diagnostics > Refresh music library forces scan. New files may require manual refresh.
- Background metadata loading, bounded brush cache, atomic preferences replacement and 30-second playback checkpoints.
- Windows compilation and runtime testing pending; no performance measurements yet.
