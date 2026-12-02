from app import payload as payload_mod, xmp

PAYLOAD = {
    "id": "abc123",
    "prompt": "A lighthouse at dusk",
    "code": "print('hi')\n",
    "codeLanguage": "python",
    "notes": "Notes",
    "title": "Lighthouse",
    "author": "Ada",
    "model": "demo",
    "tags": ["one", "two"],
    "custom": [{"key": "seed", "value": "7"}],
    "createdAt": "2026-01-01T00:00:00+00:00",
    "app": "MetaForge",
}


def test_merge_extract_roundtrip():
    packet = xmp.merge_payload("", PAYLOAD, mirror=True)
    valid, error, _position = xmp.validate(packet)
    assert valid, error

    extracted = xmp.extract_payload(packet)
    assert extracted is not None
    assert extracted["prompt"] == PAYLOAD["prompt"]
    assert extracted["code"] == PAYLOAD["code"]
    assert extracted["tags"] == ["one", "two"]
    assert extracted["custom"] == [{"key": "seed", "value": "7"}]

    prefixes = {item["prefix"] for item in xmp.namespaces(packet)}
    assert {"x", "rdf", "dc", "mf"} <= prefixes


def test_merge_preserves_existing_metadata():
    existing = xmp.build_packet(None, {"title": "Existing title", "creator": "Grace"})
    merged = xmp.merge_payload(existing, PAYLOAD, mirror=False)
    assert "Existing title" in merged
    assert "Grace" in merged
    assert xmp.extract_payload(merged)["prompt"] == PAYLOAD["prompt"]

    cleaned = xmp.remove_payload(merged)
    assert "mf:Payload" not in cleaned
    assert "Existing title" in cleaned
    assert xmp.extract_payload(cleaned) is None


def test_mirror_does_not_overwrite_existing_fields():
    existing = xmp.build_packet(
        None, {"title": "Existing title", "description": "Existing description"}
    )
    merged = xmp.merge_payload(existing, PAYLOAD, mirror=True)
    root = xmp.parse(merged)
    description = next(root.iter(f"{{{xmp.DC_NS}}}description"), None)
    assert description is not None
    values = [li.text for li in description.iter(f"{{{xmp.RDF_NS}}}li")]
    assert values == ["Existing description"]
    title = next(root.iter(f"{{{xmp.DC_NS}}}title"), None)
    assert [li.text for li in title.iter(f"{{{xmp.RDF_NS}}}li")] == ["Existing title"]


def test_validate_rejects_broken_xml():
    valid, error, position = xmp.validate("<x:xmpmeta>")
    assert valid is False
    assert error
    assert position

    valid, error, _position = xmp.validate("")
    assert valid is False
    assert error


def test_pretty_output_is_valid():
    packet = xmp.merge_payload("", PAYLOAD)
    pretty = xmp.pretty(packet)
    assert "x:xmpmeta" in pretty
    valid, error, _position = xmp.validate(pretty)
    assert valid, error


def test_repair_escapes_bare_ampersands():
    packet = xmp.build_packet(None, {"title": "Lighthouse & pier"}).replace("&amp;", "&")
    repaired, changes, error, _position = xmp.repair(packet)
    assert error is None
    assert repaired is not None
    assert any("ampersand" in change.lower() for change in changes)
    valid, _error, _position = xmp.validate(repaired)
    assert valid
    assert "Lighthouse &amp; pier" in repaired


def test_repair_closes_unbalanced_tags():
    packet = (
        '<x:xmpmeta xmlns:x="adobe:ns:meta/">'
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description rdf:about="">'
    )
    repaired, changes, error, _position = xmp.repair(packet)
    assert error is None
    assert repaired is not None
    assert any("unbalanced" in change.lower() for change in changes)
    valid, _error, _position = xmp.validate(repaired)
    assert valid


def test_repair_wraps_bare_description_fragment():
    fragment = (
        '<rdf:Description xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        "<dc:title>Fragment</dc:title></rdf:Description>"
    )
    repaired, changes, error, _position = xmp.repair(fragment)
    assert error is None
    assert repaired is not None
    assert any("wrapped" in change.lower() for change in changes)
    valid, _error, _position = xmp.validate(repaired)
    assert valid
    assert "Fragment" in repaired


def test_repair_reports_unrecoverable_input():
    repaired, _changes, error, _position = xmp.repair("<not xml")
    assert repaired is None
    assert error


def test_payload_fingerprint_is_stable():
    assert payload_mod.fingerprint(PAYLOAD) == payload_mod.fingerprint(dict(PAYLOAD))
    changed = dict(PAYLOAD)
    changed["prompt"] = "different"
    assert payload_mod.fingerprint(PAYLOAD) != payload_mod.fingerprint(changed)
