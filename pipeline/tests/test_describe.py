"""The describe and tiles commands: one way to read every file in a job."""

from __future__ import annotations

import json

import pytest

from survey2scene.cli import main
from survey2scene.describe import describe, tiles


def run(capsys, *argv) -> dict:
    capsys.readouterr()
    assert main(list(argv)) == 0
    return json.loads(capsys.readouterr().out)


def test_describe_survey_drawing_matches_inspect(make_job, capsys):
    job = make_job(confirm=False)
    report = run(capsys, "describe", str(job.path / "input" / "survey.dxf"))
    assert report["drawing_units"] == "m" and "V-TOPO-SPOT" in report["layers"]


def test_describe_tree_schedule(make_job, capsys):
    job = make_job(confirm=False)
    report = run(capsys, "describe", str(job.path / "input" / "trees.csv"))
    sheet = report["sheets"]["csv"]
    assert sheet["rows"] == 1 and sheet["columns"][:2] == ["tree", "height_m"]


def test_describe_spreadsheet(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.Workbook()
    book.active.title = "Trees"
    book.active.append(["tree", "height_m"])
    book.active.append(["T1", 12.5])
    book.save(tmp_path / "trees.xlsx")
    assert describe(tmp_path / "trees.xlsx")["sheets"]["Trees"] == {
        "rows": 1, "columns": ["tree", "height_m"], "first_rows": [["T1", "12.5"]]}


def test_describe_mesh_reports_closed_and_open_objects(tmp_path):
    pytest.importorskip("trimesh")
    cube = "\n".join(
        ["o box"] + [f"v {x} {y} {z}" for z in (0, 1) for y in (0, 1) for x in (0, 1)]
        + ["f 1 3 4 2", "f 5 6 8 7", "f 1 2 6 5", "f 2 4 8 6", "f 4 3 7 8", "f 3 1 5 7"])
    (tmp_path / "box.obj").write_text(cube + "\n")
    (tmp_path / "open.obj").write_text("\n".join(cube.split("\n")[:-1]) + "\n")
    closed = describe(tmp_path / "box.obj")["objects"][0]
    assert closed["watertight"] is True and closed["faces"] == 12
    assert describe(tmp_path / "open.obj")["objects"][0]["watertight"] is False


def test_describe_landxml(tmp_path):
    (tmp_path / "site.xml").write_text(
        '<LandXML xmlns="http://www.landxml.org/schema/LandXML-1.2" version="1.2">'
        '<Units><Metric linearUnit="meter"/></Units>'
        '<CgPoints><CgPoint name="1">10 20 50.5</CgPoint></CgPoints>'
        '<Surfaces><Surface name="EG"><Definition surfType="TIN"><Pnts><P id="1">0 0 1</P><P id="2">1 0 1</P>'
        '<P id="3">0 1 2</P></Pnts><Faces><F>1 2 3</F></Faces></Definition></Surface></Surfaces></LandXML>')
    report = describe(tmp_path / "site.xml")
    assert report["type"] == "landxml" and report["linear_unit"] == "meter" and report["cg_points"] == 1
    assert report["surfaces"] == [{"name": "EG", "points": 3, "faces": 1}]


def test_describe_sketchup_model_says_it_cannot_be_read(tmp_path):
    (tmp_path / "model.skp").write_bytes(b"\xff\xfe\xff\x0eSketchUp Model")
    report = describe(tmp_path / "model.skp")
    assert report["readable_here"] is False and "unknown" in report["how_to_read"]


def test_pdf_sheet_is_classified_and_tiled(tmp_path):
    pytest.importorskip("pdfplumber")
    pytest.importorskip("pypdfium2")
    # one A1 landscape page with a grid of 80 lines: a vector drawing
    w, h = 2384, 1684
    ops = "".join(f"{50 + i * 28} 50 m {50 + i * 28} {h - 50} l S\n" for i in range(80)).encode()
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {w} {h}] /Contents 4 0 R >>".encode(),
            b"<< /Length %d >>\nstream\n" % len(ops) + ops + b"endstream"]
    body, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, start=1):
        offsets.append(len(body))
        body += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(body)
    body += b"xref\n0 5\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % o for o in offsets)
    body += b"trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % xref
    pdf = tmp_path / "sheet.pdf"
    pdf.write_bytes(body)
    page = describe(pdf)["pages"][0]
    assert page["kind"] == "vector drawing" and page["size_mm"] == [841, 594]
    assert page["whole_page_view_dpi"] < 100          # why a whole sheet cannot be read for levels
    written = tiles(pdf, tmp_path / "tiles", dpi=200)
    assert len(written) == 6 and all(t.exists() for t in written)
    from PIL import Image
    assert max(Image.open(written[0]).size) <= 2400
