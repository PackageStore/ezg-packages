# Changelog

## [0.1.2] - 2026-12-11
### Added
- `LICENSE.md`: EZG Studio internal license. `package.json` `license` is `SEE LICENSE IN LICENSE.md`.
- `Third Party Notices.md`: UI Particle System (v1.34), with its license.

### Changed
- README: the original asset is credited to its real vendor, MODev (Marcin Olszewski), instead of "ABcat".

## [0.1.0] - 2026-06-20
### Added
- Initial release extracted from `Assets/_Project/3rdParty/UIParticleSystem`.
- Runtime assembly `Ezg.UIParticleSystem` with `UIParticleCanvas`,
  `UIParticleDepthObject`, `UIParticleDepthObjectInfo`, `UIParticleEnums`, and
  `UIParticleRectTransSizeFollower`.
- Shaders: `UIParticle`, `UIParticleWithDistortion`, and the `UIParticleMask`
  depth/cull render pair, plus the `UIDepthLib` include.
- Demo scene under `Samples~/Example/` and vendor documentation under `Documentation~/`.
