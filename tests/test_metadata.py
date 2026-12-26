from base64 import b64decode
from pathlib import Path
from xml.etree import ElementTree as ET

from cryptography import x509
from cryptography.hazmat.primitives.serialization import Encoding
from pydantic import AnyHttpUrl
import pytest

from scripts.generate_saml_certificate import generate_signing_files


NS = {
    "md": "urn:oasis:names:tc:SAML:2.0:metadata",
    "ds": "http://www.w3.org/2000/09/xmldsig#",
}


def test_metadata_publishes_idp_configuration(auth_api, monkeypatch, tmp_path):
    from app.database.connection import settings

    client, _ = auth_api
    certificate = generate_signing_files(tmp_path, b"metadata-test-only")
    (tmp_path / "citadel-signing.key").unlink()
    entity_id = "urn:citadel:idp:test"
    login_url = "https://login.example.test/api/iam/login"
    monkeypatch.setattr(settings, "CITADEL_SAML_ENTITY_ID", entity_id)
    monkeypatch.setattr(settings, "CITADEL_SAML_SSO_URL", AnyHttpUrl(login_url))
    monkeypatch.setattr(settings, "CITADEL_SAML_CERTIFICATE_PATH", tmp_path / "citadel-signing.crt")

    response = client.get("/api/iam/metadata")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/xml")
    entity = ET.fromstring(response.content)
    assert entity.tag == f"{{{NS['md']}}}EntityDescriptor"
    assert entity.get("entityID") == entity_id
    descriptor = entity.find("md:IDPSSODescriptor", NS)
    assert descriptor is not None
    assert descriptor.get("protocolSupportEnumeration") == "urn:oasis:names:tc:SAML:2.0:protocol"
    sso_service = descriptor.find("md:SingleSignOnService", NS)
    assert sso_service is not None
    assert sso_service.attrib == {
        "Binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect",
        "Location": login_url,
    }
    certificate_text = descriptor.findtext(
        "md:KeyDescriptor[@use='signing']/ds:KeyInfo/ds:X509Data/ds:X509Certificate", namespaces=NS
    )
    assert certificate_text
    published_certificate = x509.load_der_x509_certificate(b64decode(certificate_text, validate=True))
    assert published_certificate.public_bytes(Encoding.DER) == certificate.public_bytes(Encoding.DER)
    assert descriptor.find("md:SingleLogoutService", NS) is None


@pytest.mark.parametrize("contents", [None, b"invalid certificate"])
def test_metadata_reports_unavailable_certificate(auth_api, monkeypatch, tmp_path, contents):
    from app.database.connection import settings

    client, _ = auth_api
    path: Path = tmp_path / "certificate.crt"
    if contents is not None:
        path.write_bytes(contents)
    monkeypatch.setattr(settings, "CITADEL_SAML_CERTIFICATE_PATH", path)

    response = client.get("/api/iam/metadata")

    assert response.status_code == 503
    assert response.json() == {"detail": "SAML signing certificate is unavailable."}
