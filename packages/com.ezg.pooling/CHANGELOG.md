## [0.1.4] - 2026-12-11

### Added
- `LICENSE.md`: EZG Studio internal license. `package.json` `license` is `SEE LICENSE IN LICENSE.md`.

## [0.1.3] - 2026-10-14

### Fixed
- `PoolingManager.ReturnPool` no longer throws `KeyNotFoundException` when the prefab has no pool yet
  (e.g. an instance created outside the pool is returned): the queue is created on demand.

## [0.1.1] - 2026-06-14

- Add missing .meta files for README.md, CHANGELOG.md, package.json to fix Unity "immutable folder" import errors


# Changelog

All notable changes to **com.ezg.pooling** are documented here.

## [0.1.0] - 2026-06-11

### Added
- Initial extraction of the pooling module from the game project into a standalone UPM package.
- `PoolService` static facade, `PoolingManager`, `SpawnerManager`, `PoolingComponent`,
  `PoolingDataModel<T>`, and `IPoolingModule`.
- Vendored `Singleton<T>` and a `PoolResources` prefab-resolver hook so the package is self-contained
  (no host `Core` assembly dependency). `PoolResources.Loader` defaults to `Resources` and is overridable.