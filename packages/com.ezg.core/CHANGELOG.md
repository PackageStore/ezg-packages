# Changelog

All notable changes to `com.ezg.core` will be documented in this file.

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/). Versioning follows [Semantic Versioning](https://semver.org/).

## [0.1.8] - 2026-12-31

Play Asset Delivery only (`USE_PAD`, Android player). Resources and `USE_BUNDLE` modes are unchanged.

### Fixed
- `USE_PAD` did not compile in an Android player: `Ezg.Core.asmdef` did not reference `Google.Play.AssetDelivery` / `Google.Play.Common`. Projects without the plugin, and iOS, still compile.
- `AssetBundleManager.LoadBundleAsync` returned false for a bundle that downloaded and loaded fine, and never registered it: it waited for status `Available`, but a finished `PlayAssetBundleRequest` is `Loaded`.
- A download could hang forever and hold the splash screen. No progress on any pack for `PadStallSeconds` (60 s, time in background not counted) now cancels the request and sends it again; `NetworkError`, `InternalError`, `AccessDenied` and `Canceled` are retried too. After `PadMaxAttempts` (3) `LoadBundleAsync` returns false.
- `RequiresUserConfirmation` was ignored and hung. Play's `ShowConfirmationDialog` now covers it and `WaitingForWifi`; parallel loads share one dialog. If the player declines, `LoadBundleAsync` returns false (before: waited forever) and the next call asks again.
- After `CancelAllTasks` / a cancelled token, loading the same bundle again threw "There is already an active request": the Play request is now cancelled as well.

### Added
- `AssetBundleManager.PadStallSeconds`, `PadMaxAttempts`, `PadRetryDelaySeconds` to tune the above.

## [0.1.7] - 2026-12-11

### Added
- `LICENSE.md`: EZG Studio internal license. `package.json` `license` is `SEE LICENSE IN LICENSE.md`.
- `Third Party Notices.md`: JumpIn JumpOut - UI Animation with Ease, Safe Area Helper, with their licenses.

## [0.1.6] - 2026-11-02

### Fixed
- `JumpInJumpOut.Show` no longer calls `StartCoroutine` on an inactive GameObject. Unity logged an ERROR ("Coroutine couldn't be started because the game object … is inactive"), which analytics counted as an error event; nothing ever animated in that case, so visible behaviour is unchanged.
- `JumpInJumpOut` kills its tweens in `OnDestroy` (only if it ever tweened), and the `UI_ButtonExtensions` press / release `DOScale` tweens use `SetLink(gameObject)`, so tweens no longer run on destroyed Transforms (DOTween "Target or field is missing/null … set_localScale").

## [0.1.5] - 2026-10-24

### Fixed
- `SceneBackupGuard` made every scene enter Play Mode empty (0 roots, black Game view, no `Start`/boot ran). Unity loads the Play scenes FROM `Temp/__Backupscenes` after the domain reload, and the guard parked that folder in its static constructor during that very reload. The backup is now parked only at `EnteredPlayMode` (scenes already loaded), with or without domain reload.
- `SceneBackupGuard` no longer runs in Asset Import Worker processes. They run `[InitializeOnLoad]` too, never play, and share the project's `Temp/`, so a worker started during Play deleted the parked backup → the edit-mode scene came back empty after Play and could then be saved over the real scene file. Projects that worked around 0.1.4 with `EZG_KEEP_SCENE_BACKUPS` can drop the define.

## [0.1.4] - 2026-10-19

### Added
- `SceneBackupGuard` (editor-only assembly `Ezg.Core.SceneBackupGuard.Editor`): Unity's "Recovering Scene Backups" dialog never shows on Editor startup. Unity keeps `Temp/__Backupscenes` on disk during Play Mode and, after exiting Play, for as long as the scene stays dirty; if the Editor dies meanwhile (crash, force-quit of a hung game), the next start asks to copy it into `Assets/_Recovery/` — natively, before any C# loads, so it cannot be answered from code. The guard parks the backup under another name while playing, moves it back right before Unity restores the scene on exit (restore after Play is unchanged), and deletes it once back in Edit Mode. After a crash the result equals answering "No": unsaved scene edits are discarded, nothing is written to `Assets/_Recovery/`. Define `EZG_KEEP_SCENE_BACKUPS` to opt out.

## [0.1.3] - 2026-08-03

### Fixed
- `AssetBundleExtractor` and `PrePlaySceneReloader` closed their `#if UNITY_EDITOR` guard *before* the namespace's closing brace, so every non-Editor build stripped the `#endif` block and left a dangling `}` → the package failed to compile in player builds. Moved `#endif` after the namespace brace in both files.

## [0.1.2] - 2026-06-25

### Removed
- Moved the game-specific `EnumBase` enum collection out of the package into the consuming game project (`Assets/_Project/Features/_Shared/Systems/EnumBase.Shared.cs`, namespace `Ezg.Feature.Shared.Systems`). These enums were not referenced by any core package code. `Runtime/Utils/EnumBase.cs` remains as a comment-only placeholder to preserve its import path.

### Changed
- Dropped the now-removed `enum` utilities mention from the package description.

## [0.1.0] - 2026-06-16

### Added
- Initial release extracted from `Assets/_Project/Core`.
- Asset-loading adapter: `ResLoader`, `AssetRef`, `AssetBundleManager` (Resources / AssetBundle / Play Asset Delivery, gated behind `USE_PAD` / `USE_BUNDLE`).
- UI helper components: `SafeArea`, `UILayoutAdjuster`, `UI_GridLayoutGroup`, `UI_CircleLayoutGroup`, `UI_ScrollViewSnap`, `UI_TweenMove`, `UI_TransformRandom`, `UI_CanvasGroupFade`, `UI_CloseWithFade`, `UI_FadeImageOnScroll`, `CurvedTextLegacy`, `CinemachineLockCamera`, `DragDropController`, `PropogateDrag`, button extensions, and the `JumpInJumpOut` animation component.
- Extensions/utilities: `MonoBehaviourHelper`, `BezierMove`, `AutoHideGameObject`, `RebuildUILayoutHelper`, `ClearTrailRedererWhenDisable`, `ColorUtils`, `CoreUtils`, `UpdateManager`/`IUpdateManager`, `BundleNameAttribute`, plus editor-only helpers guarded by `#if UNITY_EDITOR`.
- Device/security helpers: `SecuritySystems`, `SecuredServiceBase`, `DetectDevice`.
- Shared `EnumBase` enum collection and `Resource` model.
- `Ezg.Core` runtime asmdef (+ `Ezg.Core.JumpInJumpOut.Editor`) targeting Unity 6000.2+.
- All Odin Inspector attributes guarded behind `#if ODIN_INSPECTOR` so the package compiles without Odin installed.
