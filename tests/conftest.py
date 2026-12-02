import io
import os
import tempfile
from pathlib import Path

os.environ["METAFORGE_DATA_DIR"] = tempfile.mkdtemp(prefix="metaforge-tests-")

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


def _write(path: Path, data: bytes) -> Path:
    path.write_bytes(data)
    return path


@pytest.fixture(scope="session")
def fixtures(tmp_path_factory) -> dict[str, Path]:
    from PIL import Image
    from pypdf import PdfWriter

    directory = tmp_path_factory.mktemp("fixtures")
    files: dict[str, Path] = {}

    image = Image.new("RGB", (48, 32), (18, 84, 122))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=90)
    files["jpeg"] = _write(directory / "sample.jpg", buffer.getvalue())

    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    files["png"] = _write(directory / "sample.png", buffer.getvalue())

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = io.BytesIO()
    writer.write(buffer)
    files["pdf"] = _write(directory / "sample.pdf", buffer.getvalue())

    import docx

    document = docx.Document()
    document.add_paragraph("MetaForge test document")
    docx_path = directory / "sample.docx"
    document.save(docx_path)
    files["docx"] = docx_path

    from odf.opendocument import OpenDocumentText
    from odf.text import P

    odt = OpenDocumentText()
    odt.text.addElement(P(text="MetaForge ODT test"))
    odt_path = directory / "sample.odt"
    odt.save(odt_path)
    files["odt"] = odt_path

    files["svg"] = _write(
        directory / "sample.svg",
        b'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="32">'
        b'<rect width="48" height="32" fill="#123456"/></svg>',
    )
    files["txt"] = _write(directory / "notes.txt", b"plain text is not a metadata format")
    return files


def upload(client: TestClient, path: Path) -> dict:
    with path.open("rb") as handle:
        response = client.post(
            "/api/files",
            files={"file": (path.name, handle, "application/octet-stream")},
        )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def upload_file(client):
    def _upload(path: Path) -> dict:
        return upload(client, path)

    return _upload
