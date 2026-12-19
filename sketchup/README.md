# sketchup/

Owned by the builder. A SketchUp extension that reads a scene file and
creates native geometry: one named group or component per feature, tags by
class, shared component definitions for trees, and a `survey_source`
attribute dictionary on every feature (REQ-050 to REQ-055).

Nothing is implemented yet. Constraints from the research:

- Expose a small set of typed tools (load scene, build terrain, build
  features, report statistics, capture view, save). Keep arbitrary Ruby
  evaluation disabled (REQ-062).
- Build bulk geometry with a polygon mesh filled into an empty group, inside
  a single undoable operation.
- Pin the SketchUp version the extension is tested on; the embedded Ruby
  version changed in 2027.0.
- SketchUp must be running as a desktop application. There is no headless
  mode.
