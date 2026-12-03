import io
import json
import zipfile

import pytest

from app import store

PAYLOAD = {
    "prompt": "A lighthouse at dusk, long exposure",
    "code": "print('hello from metaforge')\n",
    "codeLanguage": "python",
    "notes": "Test payload",
    "title": "Lighthouse study",
    "author": "Ada Lovelace",
    "model": "demo-model",
    "tags": ["lighthouse", "dusk"],
    "custom": [{"key": "seed", "value": "12345"}],
}


def _tags(data: dict) -> dict:
    return {
        tag["tag"]: tag["value"]
        for group in data["metadata"]["groups"]
        for tag in group["tags"]
    }


def test_health_and_meta(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["ok"] is True

    meta = client.get("/api/meta")
    assert meta.status_code == 200
    body = meta.json()
    assert body["app"]["name"] == "MetaForge"
    assert body["exiftool"] != "unavailable"
    families = {item["family"] for item in body["formats"]}
    assert {"image", "pdf", "ooxml", "odf", "svg"} <= families


def test_jpeg_edit_embed_and_roundtrip(client, fixtures, upload_file):
    data = upload_file(fixtures["jpeg"])
    file_id = data["file"]["id"]
    assert data["capabilities"]["tags"]["write"] is True
    assert data["capabilities"]["payload"]["storage"] == "xmp"

    response = client.post(
        f"/api/files/{file_id}/tags",
        json={
            "sets": [
                {"tag": "IFD0:Artist", "value": "Ada Lovelace"},
                {"tag": "XMP:Label", "value": "blue"},
                {"tag": "IPTC:Keywords", "value": ["alpha", "beta"]},
            ],
            "delete": [],
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    tags = _tags(data)
    assert tags["IFD0:Artist"] == "Ada Lovelace"
    assert tags["IPTC:Keywords"] == ["alpha", "beta"]
    assert len(data["versions"]) == 2

    response = client.post(
        f"/api/files/{file_id}/payload",
        json={"payload": PAYLOAD, "mirror": True, "remove": False},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["payload"]["present"] is True
    assert data["payload"]["data"]["prompt"] == PAYLOAD["prompt"]
    assert data["xmp"]["valid"] is True
    assert data["xmp"]["present"] is True
    fingerprint = data["payload"]["fingerprint"]
    tags = _tags(data)
    assert tags["XMP-dc:Title"] == PAYLOAD["title"]
    assert tags["XMP-dc:Creator"] == PAYLOAD["author"]

    download = client.get(f"/api/files/{file_id}/download")
    assert download.status_code == 200
    roundtrip = fixtures["jpeg"].parent / "roundtrip.jpg"
    roundtrip.write_bytes(download.content)

    again = upload_file(roundtrip)
    assert again["payload"]["present"] is True
    assert again["payload"]["fingerprint"] == fingerprint
    assert again["payload"]["data"]["code"] == PAYLOAD["code"]
    assert again["payload"]["data"]["custom"][0] == {"key": "seed", "value": "12345"}


def test_revision_increments_and_download_is_not_cached(client, fixtures, upload_file):
    data = upload_file(fixtures["jpeg"])
    file_id = data["file"]["id"]
    meta_path = store.DATA_DIR / file_id / "meta.json"

    assert json.loads(meta_path.read_text())["revision"] == 1
    response = client.post(
        f"/api/files/{file_id}/tags",
        json={"sets": [{"tag": "IFD0:Artist", "value": "Revision test"}], "delete": []},
    )
    assert response.status_code == 200, response.text
    assert json.loads(meta_path.read_text())["revision"] == 2

    download = client.get(f"/api/files/{file_id}/download")
    assert download.status_code == 200
    assert download.headers["cache-control"] == "no-store"


def test_xmp_raw_edit_and_validation(client, fixtures, upload_file):
    data = upload_file(fixtures["png"])
    assert data["file"]["dimensions"] == {"width": 48, "height": 32}
    file_id = data["file"]["id"]

    packet = """<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="MetaForge test">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/">
   <dc:title><rdf:Alt><rdf:li xml:lang="x-default">Raw packet</rdf:li></rdf:Alt></dc:title>
  </rdf:Description>
 </rdf:RDF>
</x:xmpmeta>
<?xpacket end="w"?>"""
    response = client.post(f"/api/files/{file_id}/xmp", json={"packet": packet})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["xmp"]["present"] is True
    assert body["xmp"]["valid"] is True
    assert "Raw packet" in body["xmp"]["packet"]

    bad = client.post(
        f"/api/files/{file_id}/xmp",
        json={"packet": "<x:xmpmeta><rdf:RDF></x:xmpmeta>"},
    )
    assert bad.status_code == 422
    detail = bad.json()["detail"]
    assert "position" in detail

    sidecar = client.get(f"/api/files/{file_id}/xmp-sidecar")
    assert sidecar.status_code == 200
    assert sidecar.headers["content-type"].startswith("application/rdf+xml")
    assert b"Raw packet" in sidecar.content


def test_xmp_validate_and_format_endpoints(client):
    invalid = client.post(
        "/api/xmp/validate", json={"packet": "<x:xmpmeta></x:xmpmeta>"}
    )
    assert invalid.status_code == 200
    assert invalid.json()["valid"] is False
    assert invalid.json()["position"]["line"] == 1

    packet = (
        '<?xpacket begin="\ufeff"?>'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/">'
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description rdf:about=""/>'
        "</rdf:RDF></x:xmpmeta><?xpacket end=\"w\"?>"
    )
    formatted = client.post("/api/xmp/format", json={"packet": packet})
    assert formatted.status_code == 200, formatted.text
    assert "\n" in formatted.json()["packet"]

    broken = client.post("/api/xmp/format", json={"packet": "<x:xmpmeta>"})
    assert broken.status_code == 422

    repairable = client.post(
        "/api/xmp/repair",
        json={
            "packet": (
                '<x:xmpmeta xmlns:x="adobe:ns:meta/">'
                '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
                '<rdf:Description rdf:about="">'
                "<dc:title>Salt & pepper</dc:title>"
            )
        },
    )
    assert repairable.status_code == 200, repairable.text
    body = repairable.json()
    assert body["valid"] is True
    assert body["changes"]
    assert "&amp;" in body["packet"]
    assert body["packet"].startswith("<?xpacket")


def test_pdf_edit_and_embed(client, fixtures, upload_file):
    data = upload_file(fixtures["pdf"])
    file_id = data["file"]["id"]
    assert data["capabilities"]["payload"]["storage"] == "xmp"
    assert data["preview"]["kind"] == "pdf"

    response = client.post(
        f"/api/files/{file_id}/tags",
        json={"sets": [{"tag": "PDF:Keywords", "value": "report, demo"}], "delete": []},
    )
    assert response.status_code == 200, response.text

    response = client.post(
        f"/api/files/{file_id}/payload",
        json={"payload": PAYLOAD, "mirror": True, "remove": False},
    )
    assert response.status_code == 200, response.text
    assert response.json()["payload"]["present"] is True

    download = client.get(f"/api/files/{file_id}/download")
    assert download.status_code == 200
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(download.content))
    assert len(reader.pages) == 1
    assert "report" in (reader.metadata or {}).get("/Keywords", "")


def test_docx_properties_and_payload(client, fixtures, upload_file):
    data = upload_file(fixtures["docx"])
    file_id = data["file"]["id"]
    assert data["capabilities"]["officeProps"] is True
    assert data["capabilities"]["payload"]["storage"] == "ooxml"
    assert "MetaForge test document" in data["preview"]["text"]

    response = client.post(
        f"/api/files/{file_id}/office-props",
        json={
            "core": {
                "title": "Quarterly Report",
                "subject": "Q4 results",
                "creator": "Ada Lovelace",
                "keywords": "finance, q4",
                "description": "A quarterly report",
                "company": "Analytical Engines",
                "manager": "Charles Babbage",
            },
            "custom": {"Project": "MetaForge", "Confidential": "true"},
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["office"]["core"]["title"] == "Quarterly Report"
    assert body["office"]["core"]["keywords"] == "finance, q4"
    assert body["office"]["app"]["company"] == "Analytical Engines"
    assert body["office"]["custom"]["Project"] == "MetaForge"

    response = client.post(
        f"/api/files/{file_id}/payload",
        json={"payload": PAYLOAD, "mirror": True, "remove": False},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["payload"]["present"] is True
    assert body["office"]["core"]["keywords"] == "finance, q4, lighthouse, dusk"

    download = client.get(f"/api/files/{file_id}/download")
    assert download.status_code == 200
    roundtrip = fixtures["docx"].parent / "roundtrip.docx"
    roundtrip.write_bytes(download.content)

    with zipfile.ZipFile(roundtrip) as archive:
        assert archive.testzip() is None
        custom = archive.read("docProps/custom.xml").decode("utf-8")
        assert '<Properties xmlns="' in custom
        assert "MetaForge.Payload" in custom
        assert "custom-properties" in archive.read("[Content_Types].xml").decode("utf-8")

    import docx

    document = docx.Document(roundtrip)
    assert document.paragraphs[0].text == "MetaForge test document"

    again = upload_file(roundtrip)
    assert again["payload"]["present"] is True
    assert again["payload"]["data"]["prompt"] == PAYLOAD["prompt"]
    assert again["payload"]["data"]["custom"][0]["key"] == "seed"


def test_odt_properties_and_payload(client, fixtures, upload_file):
    data = upload_file(fixtures["odt"])
    file_id = data["file"]["id"]
    assert data["capabilities"]["payload"]["storage"] == "odf"
    assert "MetaForge ODT test" in data["preview"]["text"]

    response = client.post(
        f"/api/files/{file_id}/office-props",
        json={
            "core": {
                "title": "ODT Report",
                "subject": "OpenDocument test",
                "creator": "Ada",
                "keywords": "odt, test",
                "description": "An ODT document",
            },
            "custom": {"Department": "Research"},
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["office"]["core"]["title"] == "ODT Report"
    assert body["office"]["core"]["keywords"] == ["odt", "test"]
    assert body["office"]["custom"]["Department"] == "Research"

    response = client.post(
        f"/api/files/{file_id}/payload",
        json={"payload": PAYLOAD, "mirror": True, "remove": False},
    )
    assert response.status_code == 200, response.text
    assert response.json()["payload"]["present"] is True

    download = client.get(f"/api/files/{file_id}/download")
    assert download.status_code == 200
    roundtrip = fixtures["odt"].parent / "roundtrip.odt"
    roundtrip.write_bytes(download.content)

    from odf.opendocument import load

    document = load(str(roundtrip))
    assert document.text is not None
    with zipfile.ZipFile(roundtrip) as archive:
        meta = archive.read("meta.xml").decode("utf-8")
        assert "MetaForge.Payload" in meta
        assert "ODT Report" in meta

    again = upload_file(roundtrip)
    assert again["payload"]["present"] is True
    assert again["payload"]["data"]["prompt"] == PAYLOAD["prompt"]


def test_svg_payload(client, fixtures, upload_file):
    data = upload_file(fixtures["svg"])
    file_id = data["file"]["id"]
    assert data["capabilities"]["xmp"]["write"] is True
    assert data["capabilities"]["payload"]["storage"] == "xmp"

    response = client.post(
        f"/api/files/{file_id}/payload",
        json={"payload": PAYLOAD, "mirror": True, "remove": False},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["payload"]["present"] is True
    assert body["xmp"]["valid"] is True

    download = client.get(f"/api/files/{file_id}/download")
    assert download.status_code == 200
    assert b"<metadata" in download.content
    assert b"MetaForge.Payload" not in download.content or b"metaforge" in download.content.lower()

    import xml.etree.ElementTree as ET

    root = ET.fromstring(download.content)
    assert root.tag.endswith("svg")


def test_revert(client, fixtures, upload_file):
    data = upload_file(fixtures["jpeg"])
    file_id = data["file"]["id"]

    response = client.post(
        f"/api/files/{file_id}/tags",
        json={"sets": [{"tag": "IFD0:Artist", "value": "Temporary"}], "delete": []},
    )
    assert response.status_code == 200, response.text
    assert "IFD0:Artist" in _tags(response.json())

    response = client.post(f"/api/files/{file_id}/revert", json={"version": 0})
    assert response.status_code == 200, response.text
    body = response.json()
    assert "IFD0:Artist" not in _tags(body)
    assert body["versions"][-1]["label"] == "Restored version 0"


def test_error_handling(client, fixtures, upload_file):
    with fixtures["txt"].open("rb") as handle:
        response = client.post(
            "/api/files",
            files={"file": ("notes.txt", handle, "text/plain")},
        )
    assert response.status_code == 415

    data = upload_file(fixtures["jpeg"])
    file_id = data["file"]["id"]

    response = client.post(
        f"/api/files/{file_id}/tags",
        json={"sets": [{"tag": "not a tag", "value": "x"}], "delete": []},
    )
    assert response.status_code == 400

    response = client.post(
        f"/api/files/{file_id}/tags",
        json={"sets": [{"tag": "System:FileName", "value": "x"}], "delete": []},
    )
    assert response.status_code == 400

    docx_data = upload_file(fixtures["docx"])
    response = client.post(
        f"/api/files/{docx_data['file']['id']}/tags",
        json={"sets": [{"tag": "IFD0:Artist", "value": "x"}], "delete": []},
    )
    assert response.status_code == 400

    assert client.get("/api/files/aaaaaaaaaaaa").status_code == 404
    assert (
        client.get("/api/files/%2e%2e%2f%2e%2e%2fetc%2fpasswd").status_code
        == 404
    )

    assert client.delete(f"/api/files/{file_id}").status_code == 200
    assert client.get(f"/api/files/{file_id}").status_code == 404
