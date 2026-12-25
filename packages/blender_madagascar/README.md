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
| 3 | leaves, fences, decals, terrain layers | alpha blended, with the material's alpha test |

Use *Material Preview* to see this. Solid mode cannot show additive blending,
so water looks black there. After updating the add-on, *Refresh Material
Previews* (Object > Madagascar BSP) rebuilds the materials of an existing .blend.

### Game Preview

*Game Preview* in the *Madagascar* sidebar tab shows colours like the game. It is
display only and does not change the export. It does two things:

- The game multiplies texture and vertex colour and **doubles** the result, so a
  vertex colour of 128 is full brightness and higher values brighten the texture.
- Blender's default view transform (AgX) mutes bright colours. *Standard* is used
  while the preview is on.

### What is where

| RW data | Blender |
|---|---|
| prelit colours | colour attribute `prelit` (byte colour, point domain) |
| UVs | UV map `UVMap`. The original values are also kept in `rw_uv_u`/`rw_uv_v`, so untouched UVs export bit-exact |
| render materials | one material slot per RW material, with editable *RenderWare Material* properties (colour, texture name, filtering and addressing, TFB blend mode, alpha test, UV animation, ...) |
| collision flags | materials `COL_<flags>`, one per combination, each with its own colour |
| TFB vertex-animation weights (0x800000FE) | float attributes `rw_weight_<i>`, where NaN means the vertex is not in that set |
| extra TFB sector flags | integer face attribute `rw_sector_flags` |
| everything else: world flags, stamp, material list, world plugins incl. TFB 0x800000B0, sector plugin settings | stored on the object as bytes and shown in *Object > Madagascar BSP* |

## Level islands

The game keeps the areas of a level far apart in one world. The *Madagascar* tab
in the 3D viewport sidebar (N) lists these islands, largest first, with their
face counts. The list is filled on import.

- Click an island to frame it and see only that one, in all BSPs (render and
  collision) at once. In Edit Mode the rest is hidden, so *Select All* only
  affects the island. *Show All* brings everything back.
- This is display only: nothing moves, and export always writes the whole level.
- *Find Islands* searches again after larger edits. *Min Gap* sets how far apart
  geometry must be to count as separate.
- Isolating and *Show All* replace what you hid yourself with H. Alt+H while
  isolated reveals the other islands in Edit Mode; click the island again to
  hide them.
- Do not apply the *Island View* modifier. It is what cuts the other islands
  away in Object Mode, and applying it deletes them.

If one zoom step jumps many metres, turn on *Precise Zoom (Auto Depth)* at the
top of the tab. Blender zooms relative to the view's pivot, which can be far from
the island you look at; with this on it uses the surface under the mouse. It is
Blender's own preference (*Preferences > Navigation > Auto Depth*), so it applies
to all files.

## Texture layers

The game blends terrain textures by stacking exact copies of the same faces: an
opaque base, then one or two copies with another texture, faded by vertex alpha.
In the original levels these are always neighbouring material slots that carry a
layer number (0, 1, 2), so they look like one layered material that the exporter
split up. *Texture Layers* in the *Madagascar* sidebar tab shows them that way.

In Blender the ground is **one mesh**: the import merges the copies and joins the
vertices, so you can move, extrude, subdivide or sculpt it like any other mesh. The
layers are stored on its faces, new faces take them over, and the export makes the
copies again.

- An older .blend file still has the separate copies. **Merge Layers into One Mesh** (in
  *Texture Layers*) converts all objects at once.
- To keep the copies on import, turn off *One Mesh for Layers*.
- Ground can still be spread over two BSP objects (*Opaque* and *NoShadow*). To move the
  border between them, select both and enter Edit Mode.
- Objects with vertex groups or shape keys are not merged. Do not add vertex groups to
  merged ground: the brush and the layer tools drop them.

The list shows the layers of the active material, the top one first. In Edit Mode,
click a face to see its layers.

- **Add Layer** blends another texture over the selected faces (Edit Mode) or over
  everything with that material (Object Mode). Faces, material and layer number are
  created for you. Original levels use up to
  three. The game's code has no such limit, so you can add up to eight, but each one
  draws the ground once more, and more than three are not tested in the game.
- **Paint** (on any layer but the base) opens the brush described below with that
  layer's texture. *Hide All* / *Show All* fill the active layer.
- **2nd / 3rd / ...** makes that layer active. In Edit Mode the UV Editor then shows its
  UVs. Every layer has its own.
- **X** removes a layer, from the selected faces or everywhere.

### Painting a texture

Choose a texture and click **Paint Texture**, then paint in the 3D view. One stroke
covers all visible maps, objects and materials under the brush. Where the ground has no
layer for the texture yet, it is added; what stays unpainted is removed again at the end.

- **Color** tints the texture where you paint and keeps the ground's shadows. White is
  the normal look, so painting with white also removes a tint. It multiplies the texture:
  it can darken and tint it, but not make it brighter.
- Hold Ctrl to erase. `[` `]` or Shift + mouse wheel change the size. Ctrl+Z undoes a
  stroke. Esc, Enter, right click or *Done* stop.
- A stroke paints textures that mostly lie flat (grass, sand, dirt), so it skips fences
  and tree trunks. To paint a wall or a rock, start the stroke on it.
- Opacity is stored per vertex, so big triangles give rough edges. **Add Geometry** splits
  the ground where the edge of a stroke needs it when you release the mouse; the inside of
  the stroke and the ground around it keep their triangles. *Low / Medium / High* set how
  finely, compared to the brush size. The panel shows how many more triangles the game has
  to draw after each stroke. Collision is not changed.
- Faces that have eight layers already are skipped, with a warning.
- Blender does not auto-save while the brush is open. Ctrl+S works.

### Separate copies

Only for objects that are not merged. The buttons choose what is visible in Edit Mode:

- **To change a texture, UVs or opacity**, pick *Base*, *2nd*, *3rd* and so on. The
  other layers are hidden and cannot be selected by accident. This combines with
  an isolated island. Faces that are not stacked count as *Base*.
- **To change the shape**, pick *All*, select, click *Select Stacked Copies* and
  then move: every layer moves along. It works on vertices, edges or faces, over
  all objects in Edit Mode.
- Layers are found by position. If you move one copy alone, the stack is broken:
  the game shows a gap or flicker there, and the moved copy counts as *Base*.

An object merged into the collision BSP is only solid once: its layers are left out there.

## Moving textures

*Moving Texture* (in *Material Properties > RenderWare Material* and in *Texture
Layers*) slides or sways a texture, like the game does for water, clouds and
waterfalls. The play button shows it in the 3D view, with the game's own formula.
The small picture shows the movement and the material colour all the time. The one next
to the brush also shows the brush colour, and moves if the active layer does.

| Setting | Meaning |
| --- | --- |
| Scroll | constant movement, in texture widths / heights per second. Positive: U moves the picture left, V down |
| Sway | how far it swings back and forth |
| Sway Time | seconds for one swing there and back |
| Sway Start | where in the swing it starts. 90 degrees between U and V give a circle |

*Presets* are movements taken from the original levels.

## Editing

- **Change materials in *Material Properties > RenderWare Material*, not in the
  Shader Editor.** The nodes of imported materials are only a preview and are not
  exported.
- Edit geometry freely. Moving or rotating the object is applied on export.
- For a new material, either enable *Use RW Settings* on it, or just give it an
  Image Texture node: the image name becomes the RW texture name. Plugin chunks
  are copied from a material of the original world.
- Collision: in Edit Mode use *Assign Flags to Selection* (Object properties)
  to set the [collision flags](#collision-flags) of faces.
- For a mesh that was not imported, use *Mark as Madagascar BSP*. It needs a
  BSP of the same variant in the file to borrow world settings from.

## Several objects, one BSP

New objects do not have to be joined into the level mesh. Select one and pick its
BSPs under *Merge on Export* in the *Madagascar* sidebar tab:

- *Render*: the BSP it is drawn in, e.g. Opaque
- *Collision*: the Col BSP, to make it solid. The [flags](#collision-flags) below
  it apply to the whole object

With several objects selected, changing one of these settings changes it on all of
them (BSPs in the selection are left alone). Or select the objects together with the BSP(s) and click *Add
Selected*. They stay separate in Blender and are merged only in the exported files:

- position, rotation, scale and modifiers count as you see them
- their materials are added to the BSP's list, shared ones are reused
- exporting a selected object exports the whole BSPs it belongs to
- without a `prelit` colour attribute (or another one) an object is fully bright
- **flags for single faces**: select the object, go into Edit Mode, select faces and tick
  the flags under *Merge on Export*. The texture of the faces stays. The other faces
  use the flags of the whole object. *Reset* gives the selected faces those again,
  *Select Custom* finds the faces with their own
- faces with a `COL_<flags>` material keep those flags

This also works for pieces split off with *Separate* (P). Blender copies the BSP mark to
them: click **Not a BSP Anymore** (in *Merge on Export* or *Object Properties >
Madagascar BSP*) to make the selected pieces normal objects. The BSP they came from stays
one, even if it is selected too. A piece that is not merged into a BSP is not exported.

## Collision flags

Each collision face stores a number made of independent flags. 0 is plain solid
ground or wall. `COL_17` is 16 + 1: a trigger the camera passes through.

| Flag | Value | Effect in the game |
|---|---|---|
| Face Trigger | 1 | actors moving into the face get the script message *hit face trigger* |
| Actors Pass Through | 4 | not solid for actors, and sends no messages; the camera still collides |
| Camera Passes Through | 16 | not solid for the camera; actors still collide |
| Ledge | 32 | a falling actor touching this wall can get *ledge nearby*, if there is a flat top above |

This comes from the PC version's code. No shipped level uses *Actors Pass Through*,
so that one is untested in the game. The *hit wall*, *wall normal* and *bounce normal*
messages do not depend on these flags.

## Custom textures

*Import TXD* in the *Madagascar* sidebar tab (or *File > Import > Madagascar
Textures*) loads all textures of a dictionary:

- textures already in the file are updated, on every material that uses them
- new ones can be picked in *Material Properties > RenderWare Material > Texture*,
  which suggests all loaded names
- the arrow button loads the same TXD again after you changed it

Only the .blend changes. The game needs the same textures in the level's TXD.

## Vertex colours

*Vertex Colors* in the *Madagascar* sidebar tab sets one colour on every vertex
of the selected objects, or only on the selected vertices in Edit Mode. It
creates the `prelit` attribute if the object has none. *Set Opacity* is off by
default, because the vertex alpha fades terrain layers into each other. On a level
mesh this replaces the baked lighting.

## Export

*File > Export > Madagascar BSP*. By default every selected BSP object is
written to its original file name in the chosen folder.

Export rebuilds everything that is computed from the geometry:

- the plane/atomic sector tree. *Max Triangles* is *Recommended* by default, which
  uses the right limit per type, matched to the shipped files: 1600 for render
  BSPs, 4096 for Col, one sector for Sky. *Custom* has separate limits for render
  and collision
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
BLENDER_USER_RESOURCES=/tmp/bl blender -b --factory-startup --python tests/blender/run_islands.py -- \
    --zip dist/madagascar_bsp-0.1.0.zip --level Levels/golf --islands 11 --out /tmp/bl/out
```
