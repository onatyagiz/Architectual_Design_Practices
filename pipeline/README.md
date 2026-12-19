# pipeline/

Owned by the builder. Deterministic pre-processing that runs without
SketchUp: DWG to DXF conversion, DXF parsing, classification against a
layer-map profile, contour conditioning, terrain triangulation, feature
lifting, stitching, and writing a scene file that validates against
`contracts/schemas/scene.schema.json`.

Nothing is implemented yet. Stages and their requirements:

| Stage | Requirements |
|---|---|
| Intake | REQ-001 to REQ-005 |
| Classification | REQ-010 to REQ-012 |
| Conditioning and terrain | REQ-020 to REQ-025 |
| Features and stitching | REQ-030 to REQ-041 |

Licensing to settle before choosing libraries: the free DWG converter may not
be bundled in a commercial product, and the two best-known constrained
triangulation libraries are GPL or non-commercial. See the report's section on
the parsing toolchain.
