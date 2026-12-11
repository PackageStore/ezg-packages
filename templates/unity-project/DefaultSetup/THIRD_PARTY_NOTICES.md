# Third Party Notices — EZG Unity Game Template

This file lists the third-party components that ship **directly** in this repository: files under `Assets/` and
the git / tarball packages declared in `Packages/manifest.json`. EZG Studio's own code is not covered here.

Not repeated here:
- Components vendored **inside** `com.ezg.*` packages. Each package documents them in its own `LICENSE.md` +
  `Third Party Notices.md` (Spine runtime, EnhancedScroller, Super ScrollView, Build
  Report Tool, Curve Master, Easy Event Manager, Taptic Feedback, UI Particle System, JumpIn JumpOut, Safe Area
  Helper, TMP essentials, Lucide icons, Be Vietnam Pro…).
- Unity packages (`com.unity.*`, including the embedded `Packages/com.unity.ugui`): Unity Companion License /
  Unity Terms of Service.
- Git packages that already carry their own LICENSE file in the installed path (`com.coffee.softmask-for-ugui`,
  `com.coffee.ui-effect`, `com.coffee.ui-particle`, `com.unity.uiextensions`, `com.google.external-dependency-manager`).

Last reviewed: 2026-12-11. Open items that still block a "license-clean" status are listed in §7.

---

## 1. Source code copied into `Assets/`

### 1.1 UnityScreenNavigator (partial copy)
- Source: Haruki Yano, https://github.com/Haruma-K/UnityScreenNavigator (namespace `UnityScreenNavigator.Runtime`).
- Files: `Assets/_Project/Visual/ArtAsset/Shared/Transition/` and
  `Assets/_Project/Features/_Shared/UI/Templates/tab_helper/Scripts/ScreenNavigator/` (except `Easings.cs`, see 1.2).
- License: MIT — `Copyright 2021 Haruki Yano`. Full text: Appendix A.

### 1.2 Easings
- Source: Antony Woods, https://github.com/acron0/Easings.
- Files: `Easings.cs` in both folders listed in 1.1.
- License: WTFPL, Version 2 — `Copyright (c) 2013, Antony Woods (teamwoods.org)`. No notice obligation.

### 1.3 TextMesh Pro examples
- Source: Unity Technologies, TextMesh Pro "Examples & Extras" (namespace `TMPro.Examples`).
- Files: `Assets/_Project/Visual/ArtAsset/Scripts/WarpTextExample.cs`.
- License: Unity Companion License.

### 1.4 Spine Runtimes shaders (copies)
- Source: Esoteric Software LLC, spine-unity 4.2.
- Files: `Assets/_Project/Visual/ArtAsset/Shared/3rdParty/SpineUnity/`, `Assets/_Project/Visual/ArtAsset/Shared/Shaders/Spine/`.
- License: Spine Runtimes License Agreement — same terms as `com.ezg.spine` (see its `Third Party Notices.md`).
  Every user of software that integrates the Spine Runtimes must hold their own Spine Editor license.

### 1.5 I2 Text Animation
- Source: Inter Illusion, Unity Asset Store (paid).
- Files: `Assets/Plugins/I2/Text Animation/`.
- License: Standard Unity Asset Store EULA — details in `Assets/Plugins/I2/Text Animation/LICENSE.md`.

### 1.6 DOTween (free version)
- Source: Daniele Giardini — Demigiant, http://dotween.demigiant.com.
- Files: `Assets/Plugins/Demigiant/DOTween/`.
- License: DOTween license, http://dotween.demigiant.com/license.php —
  `DOTween and DOTween Pro are copyright (c) 2014-2018 Daniele Giardini - Demigiant`.

### 1.7 UI Effect — v4 compatible components sample
- Source: mob-sakai, https://github.com/mob-sakai/UIEffect (sample imported from `com.coffee.ui-effect` 5.11.1).
- Files: `Assets/Samples/UI Effect/5.11.1/`.
- License: MIT — `Copyright 2017-2024 mob-sakai`. Full text: Appendix A.

---

## 2. Packages in `Packages/manifest.json` installed without a LICENSE file

These are git packages installed from a sub-path of their repository, so the repository's LICENSE file is not
copied into `Library/PackageCache`. Their terms are recorded here.

| Package | Source | License | Copyright |
|---|---|---|---|
| `appsflyer-unity-plugin` (v6.18.1) | https://github.com/AppsFlyerSDK/appsflyer-unity-plugin | MIT | `Copyright (c) 2019 AppsFlyerSDK` |
| `com.cysharp.unitask` | https://github.com/Cysharp/UniTask | MIT | `Copyright (c) 2019 Yoshifumi Kawai / Cysharp, Inc.` |
| `com.gindemit.rlottie` | https://github.com/gindemit/unity-rlottie | MIT | `Copyright (c) 2023 Gindemit Konstantin` |

`com.gindemit.rlottie` also ships native binaries of **rlottie** (Samsung, https://github.com/Samsung/rlottie) in
`Plugins/Android` and `Plugins/iOS`. rlottie is MIT (`Copyright 2020 (see AUTHORS)`) and contains third-party
code under its own licenses (see the repository's `COPYING` and `licenses/` folder): Skia-derived vector code
(`COPYING.SKIA`), FreeType (`COPYING.FTL`, FreeType License), pixman (`COPYING.PIX`), stb (`COPYING.STB`),
RapidJSON (`COPYING.RPD`). See §7 item 5.

MIT full text: Appendix A.

---

## 3. Packages with non-standard license terms

| Package | License | What it requires |
|---|---|---|
| `com.olegknyazev.softmask` (Soft Mask 1.7.0) | MIT + "Commons Clause" License Condition v1.0 — `Copyright (c) 2017-2023 Oleg Knyazev` | No selling of a product whose value derives entirely or substantially from Soft Mask; any attribution must also include the Commons Clause notice. Text: the package's `LICENSE.md`. |
| `com.anklebreaker.unity-mcp` | AnkleBreaker Open License v1.0 — `Copyright (c) 2024-2026 AnkleBreaker Consulting & AnkleBreaker Studio` | Editor-only tool. Its clause 2 asks any product that "integrates or is built using this Software" to show "Made with / Powered by AnkleBreaker MCP" + logo; clause 3 forbids reselling it. Text: the package's `LICENSE`. See §7 item 3. |

---

## 4. Platform SDKs (vendor terms)

| Component | Files | Terms |
|---|---|---|
| Firebase Unity SDK | `Assets/Firebase/`, `Assets/Plugins/iOS/Firebase/`, `Assets/Editor Default Resources/Firebase/` | Google / Firebase terms; open-source parts Apache-2.0 |
| Google Play plugins (Core, Common, Asset Delivery, Review, App Bundle) | `Assets/GooglePlayPlugins/` | Apache-2.0 — `LICENSE.md` in each package folder |
| Google Play Games plugin | `Assets/Public/GooglePlayGames/`, `Assets/Plugins/Android/GooglePlayGamesManifest.androidlib/` | Apache-2.0 |
| External Dependency Manager | `Assets/ExternalDependencyManager/` | Apache-2.0 — `Editor/LICENSE` |
| Apple Unity Plug-ins (Core 3.2.0, GameKit 4.0.1) | `Packages/com.apple.unityplugin.*.tgz`, `Assets/Apple Plug-In Support/` | Apache-2.0 — `LICENSE.txt` inside each tarball |
| Facebook SDK for Unity | `Assets/FacebookSDK/`, `Assets/Editor/DisableBitcode.cs` | Facebook Platform License (file headers) |
| AppLovin MAX Unity plugin | `Assets/MaxSdk/` | AppLovin SDK terms |

---

## 5. Fonts — SIL Open Font License 1.1

All fonts in `Assets/` are under the SIL Open Font License 1.1 (full text: Appendix B). TextMesh Pro font assets
generated from them (`*SDF*.asset`, `TMP_TiltWarp.asset`, `TiltWarp2-Num.asset`) are covered by the same license.

| File | Family | Copyright |
|---|---|---|
| `Assets/_Project/Visual/ArtAsset/Shared/Fonts/font.ttf` | Source Sans Pro Black | Copyright 2010, 2012, 2014 Adobe Systems Incorporated (http://www.adobe.com/), with Reserved Font Name 'Source'. |
| `Assets/_Project/Visual/ArtAsset/Shared/Fonts/PoetsenOne-Regular.ttf` | Poetsen One | Copyright (c) 2012, Pablo Impallari (www.impallari.com) and Rodrigo Fuenzalida (www.rfuenzalida.com), with Reserved Font Name Poetsen. |
| `Assets/_Project/Visual/ArtAsset/Shared/Resources/TiltWarp2.ttf`, `Assets/_Project/Visual/ArtAsset/Layer Lab/GUI Kit - Casual Fantasy/ResourcesData/Fonts/TiltWarp.ttf` | Tilt Warp | Copyright 2019 The Tilt Project Authors (https://github.com/googlefonts/Tilt-Fonts) |
| `Assets/_Project/Visual/ArtAsset/Shared/Resources/NotoSans/NotoSans_Normal.ttf` | Noto Sans Condensed | Copyright 2022 The Noto Project Authors (https://github.com/notofonts/latin-greek-cyrillic) |
| `Assets/_Project/Visual/ArtAsset/Shared/Resources/NotoSans/NotoSans_Thai.ttf` | Noto Sans Thai Condensed | Copyright 2022 The Noto Project Authors (https://github.com/notofonts/thai) |
| `Assets/_Project/Visual/ArtAsset/Layer Lab/GUI Pro-SuperCasual/ResourcesData/Fonts/Sen-ExtraBold.ttf` | Sen ExtraBold | Copyright 2015 The Sen Project Authors (https://github.com/philatype/Sen) |
| `Assets/_Project/Visual/ArtAsset/Layer Lab/SCI-FI UI Pack Pro/Common/Fonts/Play-Regular.ttf` | Play | Copyright (c) 2011, Jonas Hecksher, Playtypes, e-types AS, with Reserved Font Name 'Play', 'Playtype', 'Playtype Sans'. |

---

## 6. Art assets — Unity Asset Store (Standard EULA)

| Pack | Publisher | Files |
|---|---|---|
| GUI Pro - SuperCasual | Layer Lab | `Assets/_Project/Visual/ArtAsset/Layer Lab/GUI Pro-SuperCasual/` |
| GUI Pro - CasualGame | Layer Lab | `Assets/_Project/Visual/ArtAsset/Layer Lab/GUI Pro-CasualGame/` |
| GUI Kit - Casual Fantasy | Layer Lab | `Assets/_Project/Visual/ArtAsset/Layer Lab/GUI Kit - Casual Fantasy/` |
| SCI-FI UI Pack Pro | Layer Lab | `Assets/_Project/Visual/ArtAsset/Layer Lab/SCI-FI UI Pack Pro/` |
| Epic Toon FX | Archanor VFX | `Assets/_Project/Visual/ArtAsset/Layer Lab/Epic Toon FX/` (filed under the wrong publisher folder) |

Copies of Layer Lab sprites also live outside that folder, in
`Assets/_Project/Visual/ArtAsset/Shared/Textures/Common/` (`LayerLab/`, `CasualGame/`, `Slider_Basic04_Fill_Green_3.psd`,
`Title_Ribbon04_White1.psd`, `ItemFrame02_Demo_Navy.png`).

License: Standard Unity Asset Store EULA (https://unity.com/legal/as-terms). The assets may only ship as part of
games made by the licensee and must not be redistributed as source (no public repositories, no packages or
registries reachable by third parties). **Purchase not yet verified** — see §7 item 1.

---

## 7. Open items

1. **Layer Lab packs + Epic Toon FX** (§6): confirm they were bought on EZG Studio's Asset Store account and
   record the invoice / order reference here, or replace them. 109 of the 129 files are used by the template's
   shared UI prefabs.
2. **Origin unknown — find the source and license, or replace:**
   - `Assets/_Project/Visual/ArtAsset/Simple Toon/Shaders/` (no header).
   - `Assets/_Project/Editor/Shared/MissingReferencesHunter.cs` (original header removed).
   - `Assets/_Project/Visual/ArtAsset/Shared/Sounds/` — `sfx_button_select_1.mp3`, `sfx_ui_select.mp3`, `ui_button.ogg` (no metadata).
3. **`com.anklebreaker.unity-mcp`** (§3): the attribution clause is ambiguous for games built with the tool.
   Either remove it from the template's `manifest.json` (each developer installs it locally) or get written
   confirmation from the author (contact@anklebreaker-studio.com) that games do not need the attribution.
4. **`com.olegknyazev.softmask`** (§3): Commons Clause. Five assets use it; `com.coffee.softmask-for-ugui` (MIT)
   is already installed. Migrate those assets and drop the package.
5. **`com.gindemit.rlottie`** (§2): only `com.ezg.featurehub` (Editor) uses Lottie, but the native libraries are
   enabled for Android and iOS, so they ship in every game build. Either keep them out of player builds, or
   add the FreeType credit required by the FreeType License to each game's credits / documentation.
6. **Per-seat licenses:** Asset Store *Extension Assets* (I2 Text Animation and the Asset Store tools listed in
   the `com.ezg.*` notices) need one seat per person who works on a project made from this template; the Spine
   runtime needs a Spine Editor license per user.
7. `.claude/skills/game-vfx/docs/Previews~/` holds 68 preview images of a VFX library that includes purchased
   packs — internal use only, never publish it.
8. Rename `Shared/Fonts/font.ttf` to `SourceSansPro-Black.ttf` (keep its `.meta` so the GUID stays) for traceability.

### Removed during the 2026-12-11 review
- `Assets/_Project/Visual/ArtAsset/Shader/` (11 shaders): 9 of them carried the `//DummyShaderTextExporter`
  marker of an asset-extraction tool, i.e. they were extracted from a built application. No asset or code
  referenced them; the real shaders with the same names come from `com.ezg.tmp-essentials` and
  `Shared/Shaders/`. Removed from the template package `ezg.base.visuals` (`7c8f4111…` → `78722750…`) and from its Feature Hub
  catalog entry (`9b770f7a…` → `3140aa02…`).
- `Assets/StreamingAssets/meta-logo.png`, `Assets/StreamingAssets/meta.mp4`: Meta logo and logo animation that
  `facebook-unity-sdk-18.0.0` ships for its own example scenes (already stripped via `Assets/FacebookSDK/Examples`).
  Nothing else uses them, yet everything in `StreamingAssets/` ships in every build. The template now strips
  `Assets/StreamingAssets` right after extracting the SDK packages (`removePaths` in `unity-template.json`).

---

## Appendix A — MIT License

Applies to the MIT components above, each under the copyright line given for it.

```text
Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

## Appendix B — SIL Open Font License 1.1

Applies to every font in §5, each under the copyright line given for it.

```text
-----------------------------------------------------------
SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007
-----------------------------------------------------------

PREAMBLE
The goals of the Open Font License (OFL) are to stimulate worldwide
development of collaborative font projects, to support the font creation
efforts of academic and linguistic communities, and to provide a free and
open framework in which fonts may be shared and improved in partnership
with others.

The OFL allows the licensed fonts to be used, studied, modified and
redistributed freely as long as they are not sold by themselves. The
fonts, including any derivative works, can be bundled, embedded,
redistributed and/or sold with any software provided that any reserved
names are not used by derivative works. The fonts and derivatives,
however, cannot be released under any other type of license. The
requirement for fonts to remain under this license does not apply
to any document created using the fonts or their derivatives.

DEFINITIONS
"Font Software" refers to the set of files released by the Copyright
Holder(s) under this license and clearly marked as such. This may
include source files, build scripts and documentation.

"Reserved Font Name" refers to any names specified as such after the
copyright statement(s).

"Original Version" refers to the collection of Font Software components as
distributed by the Copyright Holder(s).

"Modified Version" refers to any derivative made by adding to, deleting,
or substituting -- in part or in whole -- any of the components of the
Original Version, by changing formats or by porting the Font Software to a
new environment.

"Author" refers to any designer, engineer, programmer, technical
writer or other person who contributed to the Font Software.

PERMISSION & CONDITIONS
Permission is hereby granted, free of charge, to any person obtaining
a copy of the Font Software, to use, study, copy, merge, embed, modify,
redistribute, and sell modified and unmodified copies of the Font
Software, subject to the following conditions:

1) Neither the Font Software nor any of its individual components,
in Original or Modified Versions, may be sold by itself.

2) Original or Modified Versions of the Font Software may be bundled,
redistributed and/or sold with any software, provided that each copy
contains the above copyright notice and this license. These can be
included either as stand-alone text files, human-readable headers or
in the appropriate machine-readable metadata fields within text or
binary files as long as those fields can be easily viewed by the user.

3) No Modified Version of the Font Software may use the Reserved Font
Name(s) unless explicit written permission is granted by the corresponding
Copyright Holder. This restriction only applies to the primary font name as
presented to the users.

4) The name(s) of the Copyright Holder(s) or the Author(s) of the Font
Software shall not be used to promote, endorse or advertise any
Modified Version, except to acknowledge the contribution(s) of the
Copyright Holder(s) and the Author(s) or with their explicit written
permission.

5) The Font Software, modified or unmodified, in part or in whole,
must be distributed entirely under this license, and must not be
distributed under any other license. The requirement for fonts to
remain under this license does not apply to any document created
using the Font Software.

TERMINATION
This license becomes null and void if any of the above conditions are
not met.

DISCLAIMER
THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO ANY WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT
OF COPYRIGHT, PATENT, TRADEMARK, OR OTHER RIGHT. IN NO EVENT SHALL THE
COPYRIGHT HOLDER BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY,
INCLUDING ANY GENERAL, SPECIAL, INDIRECT, INCIDENTAL, OR CONSEQUENTIAL
DAMAGES, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
FROM, OUT OF THE USE OR INABILITY TO USE THE FONT SOFTWARE OR FROM
OTHER DEALINGS IN THE FONT SOFTWARE.
```
