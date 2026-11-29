# 4. Materials and textures

## How it's built

- Scanned surfaces come from Poly Haven (CC0): `https://api.polyhaven.com/assets?t=textures` (the catalogue), `/files/<id>` (download URLs), `/info/<id>` (real-world `dimensions`, authors). Files go to `Art/Textures/PolyHaven/<id>/<id>_{diff,nor_gl,rough,ao}_2k.jpg`.
- `AtriumTextures.ImportScan(id)` sets the import settings and builds a URP mask map (smoothness = 1 - roughness). `AtriumTextures.Greyscale(id, tex, contrast)` makes a neutral copy for tinting.
- Builder UVs are world-scaled: `tile` is metres per repeat (`AtriumBuilder.TileFor`); scanned materials tile at their real size.
- Colors come from `Palette.cs` (the art bible), never literals.

## Rules of thumb

- **Pick by eye:** download the thumbnails (`cdn.polyhaven.com/asset_img/thumbs/<id>.png?width=256`) and look; names mislead.
- **Tile at the scan's real size** (from `/info`): planks, tiles, and weave come out true to scale.
- **Log every scan** with its authors in the asset registry.

## Lessons

### A tint can't fix a dyed scan
- **Symptom:** The linen came out blue-grey, the velvet red-brown, the limestone tan, the plaster brown.
- **Cause:** A tint multiplies: it can darken or shift, never lighten or remove a dye.
- **Fix:** A greyscale copy on import (luminance normalized to a light mid grey, 0.78), then a palette tint (`StLinen`, `StVelvet`, `StLimestone`, `StBathTile`, `StPlaster`). Lower the contrast for finished surfaces (plaster 0.3).
- **Check:** The material's base map average is grey (equal channels), and the tint carries the color.

### Is it the texture or the light?
- **Symptom:** A surface looks wrong and it's unclear why.
- **Cause:** Either the albedo, the tint, the AO map, or the lighting.
- **Fix:** Probe the material: base map average color, tint, AO average. Then decide.
- **Check:** `mat_probe` style eval on `Art/Materials/Atrium/M_<key>.mat`.

### Downloads that aren't images
- **Symptom:** A texture fails to import.
- **Cause:** An error page saved as `.jpg`.
- **Fix:** Check every download's first bytes (`ffd8ff` for JPEG) and size.
- **Check:** The import log, and the file's magic bytes.

### An emissive material that won't glow
- **Symptom:** The lamp shades rendered dark grey.
- **Cause:** The material's global illumination flags were `None`; URP's validation then dropped the `_EMISSION` keyword.
- **Fix:** Use `RealtimeEmissive` (or `BakedEmissive` when its glow should bake: not for things that switch off).
- **Check:** Probe `IsKeywordEnabled("_EMISSION")` on the material asset after an import.

### Materials from a model's own textures
- **How:** a slot named `Tex_<Name>` ships with `Textures/T_<Name>.png` (and `_Normal`) beside the FBX; `HeroModel` builds the material. Plant slots `M_Plant_*` come from `FoliageAssets` (build them before placing plants: building them mid-placement re-imports the models being placed and left a slot empty).
