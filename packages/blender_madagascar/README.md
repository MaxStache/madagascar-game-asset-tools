# Madagascar BSP: Blender extension

Import and export the level worlds of *Madagascar* (2005, PC, RenderWare 3.7)
in Blender 4.2 or newer. It handles every BSP variant: `Opaque`, `Trans`,
`Sky`, `NoShadow`, `YonIgnore` and `Col` (collision).

## Build and install

```sh
uv run scripts/build_blender_ext.py            # writes dist/madagascar_bsp-<version>.zip
```

Install the zip in Blender under *Edit > Preferences > Get Extensions > Install from Disk*.
The `madformats` library is bundled as a wheel.

## Import

*File > Import > Madagascar BSP*. You can select one BSP or every BSP of a level.

- Each BSP becomes one mesh object, with all its sectors merged. Seam vertices
  are welded only where position, prelit colour, UV and weights are bit-identical.
- Objects go into a `<level>` collection with one `<level> <variant>` sub-collection
  per variant. On a full-level import, the Col and Sky collections are hidden.
- Axes: RW is Y-up and Blender is Z-up. The conversion is an exact rotation.
  The **Scale** option (default 0.01) is set as the object scale, not baked
  into the mesh.
- Textures are decoded from the level TXD (`*TD_LEVEL*.txd` next to the BSP),
  plus any *Extra TXDs* (also settable in the add-on preferences), and packed
  into the .blend. A missing texture becomes a magenta checker image with the
  texture's name.
- *Sector Bounds Overlay* adds a wire object with the original atomic sector
  boxes. It is for display only and is never exported.

### Preview materials

The materials are unlit, like the game: texture × prelit colour × material colour.
They are combined according to the TFB blend mode:

| mode | used for | preview |
|---|---|---|
| 0 | opaque surfaces | opaque, alpha ignored |
| 1 | water ripples, caustics, light halos, clouds, sky glow | additive: black adds nothing |
| 3 | leaves, fences, decals | alpha blended, with the material's alpha test |

Use *Material Preview* to see this. Solid mode cannot show additive blending,
so water looks black there. After updating the add-on, *Refresh Material
Previews* (Object > Madagascar BSP) rebuilds the materials of an existing .blend.

### What is where

| RW data | Blender |
|---|---|
| prelit colours | colour attribute `prelit` (byte colour, point domain) |
| UVs | UV map `UVMap`. The original values are also kept in `rw_uv_u`/`rw_uv_v`, so untouched UVs export bit-exact |
| render materials | one material slot per RW material, with editable *RenderWare Material* properties (colour, texture name, filtering and addressing, TFB blend mode, alpha test, UV animation, ...) |
| collision surface ids | materials `COL_<id>`, one per surface id, each with its own colour |
| TFB vertex-animation weights (0x800000FE) | float attributes `rw_weight_<i>`, where NaN means the vertex is not in that set |
| extra TFB sector flags | integer face attribute `rw_sector_flags` |
| everything else: world flags, stamp, material list, world plugins incl. TFB 0x800000B0, sector plugin settings | stored on the object as bytes and shown in *Object > Madagascar BSP* |

## Editing

- Edit geometry freely. Moving or rotating the object is applied on export.
- For a new material, either enable *Use RW Settings* on it, or just give it an
  Image Texture node: the image name becomes the RW texture name. Plugin chunks
  are copied from a material of the original world.
- Collision: in Edit Mode use *Assign Surface to Selection* (Object properties)
  to set a surface id on faces.
- For a mesh that was not imported, use *Mark as Madagascar BSP*. It needs a
  BSP of the same variant in the file to borrow world settings from.

## Export

*File > Export > Madagascar BSP*. By default every selected BSP object is
written to its original file name in the chosen folder.

Export rebuilds everything that is computed from the geometry:

- the plane/atomic sector tree. Per-variant defaults match the shipped files:
  render leaves up to 1600 triangles, Col up to 4096, Sky as one sector. Both
  limits can be changed in the options.
- per-sector vertex lists, material windows and bounding boxes
- triangle strips (bin mesh)
- MatFX sector chunks, TFB sector chunks, weight sets remapped to sector
  vertices
- collision trees for Col worlds (RW `USEMAP` layout, like the originals)

Before writing, every world is checked (sector bounds, strips, collision tree).
A world that fails the check is not written.

An untouched world exports with the same triangles, colours, UVs, materials and
plugin data as the original. The file is not byte-identical, because RW's own
sector and strip builders made different (equally valid) choices.

## Tests

```sh
uv run pytest tests/test_bsp_roundtrip.py tests/test_worldbuild.py
BLENDER_USER_RESOURCES=/tmp/bl blender -b --factory-startup --python tests/blender/run_roundtrip.py -- \
    --zip dist/madagascar_bsp-0.1.0.zip --level Levels/golf --out /tmp/bl/out
BLENDER_USER_RESOURCES=/tmp/bl blender -b --factory-startup --python tests/blender/run_edit.py -- \
    --zip dist/madagascar_bsp-0.1.0.zip --level Levels/golf --out /tmp/bl/out
```
