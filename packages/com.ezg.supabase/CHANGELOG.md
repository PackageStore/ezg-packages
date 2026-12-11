# Changelog

## [0.1.2] - 2026-12-11

- `LICENSE.md`: EZG Studio internal license. `package.json` `license` is `SEE LICENSE IN LICENSE.md`.
- `Third Party Notices.md`: supabase-csharp 0.16.2, supabase-core 0.0.3, gotrue-csharp 4.2.1, postgrest-csharp 3.5.1, realtime-csharp 6.0.4, supabase-storage-csharp 1.4.0, functions-csharp 1.3.2, Websocket.Client 4.6.1, System.Reactive 5.0.0, JWTDecoder 0.9.2, MimeMapping 2.0.0, with their licenses.

## [0.1.0] - 2026-06-15

- Initial publish. Vendors the Supabase C# client (0.16.2) and its transitive
  dependencies as a self-contained DLL bundle (15 `netstandard2.0` assemblies).
- Stripped NuGet-restore artifacts (`*.nupkg`, `*.signature.p7s`) — runtime DLLs and
  their Unity `.meta` files preserved verbatim.
- Added empty `Ezg.Supabase` marker asmdef to satisfy registry validation.
- Newtonsoft.Json 13.x is documented as a peer requirement (not bundled).
