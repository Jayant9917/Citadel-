from base64 import b64decode, b64encode
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4
import zlib

from lxml import etree
from pydantic import SecretStr
import pytest
from saml2 import BINDING_HTTP_POST, saml, samlp
from signxml import SignatureConfiguration, XMLVerifier
from sqlalchemy.orm import Session

from scripts.generate_saml_certificate import generate_signing_files


SP_ID = "urn:citadel:app-c"
ACS_URL = "http://localhost:4000/api/iam/callback"


class SamlPostForm(HTMLParser):
    def __init__(self, document):
        super().__init__()
        self.action = None
        self.fields = {}
        self.feed(document)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form":
            self.action = attrs["action"]
        elif tag == "input" and attrs.get("type") == "hidden":
            self.fields[attrs["name"]] = attrs["value"]


@pytest.fixture
def service_provider(auth_api):
    from app.models.application import Application

    _, engine = auth_api
    with Session(engine) as db:
        db.add(Application(name="App C", entity_id=SP_ID, acs_url=ACS_URL))
        db.commit()


@pytest.fixture
def signing_certificate(monkeypatch, tmp_path):
    from app.database.connection import settings

    passphrase = "saml-signing-test-only"
    generate_signing_files(tmp_path, passphrase.encode())
    certificate = tmp_path / "citadel-signing.crt"
    monkeypatch.setattr(settings, "CITADEL_SAML_CERTIFICATE_PATH", certificate)
    monkeypatch.setattr(settings, "CITADEL_SAML_PRIVATE_KEY_PATH", tmp_path / "citadel-signing.key")
    monkeypatch.setattr(settings, "CITADEL_SAML_PRIVATE_KEY_PASSPHRASE", SecretStr(passphrase))
    return certificate.read_bytes()


def authn_request(**overrides):
    from app.database.connection import settings

    values = {
        "id": f"_{uuid4().hex}",
        "version": "2.0",
        "issue_instant": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "destination": str(settings.CITADEL_SAML_SSO_URL),
        "assertion_consumer_service_url": ACS_URL,
        "protocol_binding": BINDING_HTTP_POST,
        "issuer": saml.Issuer(text=SP_ID),
    }
    values.update(overrides)
    request = samlp.AuthnRequest(**values)
    compressor = zlib.compressobj(wbits=-zlib.MAX_WBITS)
    payload = compressor.compress(request.to_string()) + compressor.flush()
    return request, b64encode(payload).decode()


def test_saml_login_resumes_after_password_login(auth_api, registered_user, service_provider, signing_certificate):
    from app.database.connection import settings

    client, _ = auth_api
    request, encoded = authn_request()
    params = {"SAMLRequest": encoded, "RelayState": "state-from-app-c"}
    redirect = client.get("/api/iam/login", params=params, follow_redirects=False)
    assert redirect.status_code == 307, redirect.text
    login_url = urlsplit(redirect.headers["location"])
    assert login_url.path == "/login"
    assert parse_qs(login_url.fragment) == {key: [value] for key, value in params.items()}

    assert client.post("/auth/login", json=registered_user).status_code == 200
    response = client.get("/api/iam/login", params=params, follow_redirects=False)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    form = SamlPostForm(response.text)
    assert form.action == ACS_URL
    assert form.fields["RelayState"] == params["RelayState"]

    root = etree.fromstring(b64decode(form.fields["SAMLResponse"]))
    assert root.get("InResponseTo") == request.id
    assert root.get("Destination") == ACS_URL
    assertion = root.find(f"{{{saml.NAMESPACE}}}Assertion")
    assert assertion is not None
    verified = XMLVerifier().verify(
        root,
        x509_cert=signing_certificate,
        id_attribute="ID",
        expect_config=SignatureConfiguration(location=f"./{{{saml.NAMESPACE}}}Assertion/", expect_references=1),
    ).signed_xml
    namespace = {"saml": saml.NAMESPACE}
    assert verified.findtext("saml:Issuer", namespaces=namespace) == settings.CITADEL_SAML_ENTITY_ID
    assert verified.findtext("saml:Conditions/saml:AudienceRestriction/saml:Audience", namespaces=namespace) == SP_ID
    confirmation = verified.find("saml:Subject/saml:SubjectConfirmation/saml:SubjectConfirmationData", namespace)
    assert confirmation is not None and confirmation.get("InResponseTo") == request.id
    assert confirmation.get("Recipient") == ACS_URL
    assert verified.findtext("saml:AttributeStatement/saml:Attribute[@Name='email']/saml:AttributeValue", namespaces=namespace) == "jay@example.com"

    replay = client.get("/api/iam/login", params=params, follow_redirects=False)
    assert replay.status_code == 409


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({"issuer": saml.Issuer(text="urn:unknown")}, 403),
        ({"destination": "https://wrong.example.test/login"}, 400),
        ({"assertion_consumer_service_url": "https://wrong.example.test/callback"}, 400),
        ({"force_authn": "true"}, 400),
        ({"issue_instant": (datetime.now(timezone.utc) - timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ")}, 400),
    ],
)
def test_saml_login_rejects_invalid_request(auth_api, service_provider, overrides, expected):
    client, _ = auth_api
    _, encoded = authn_request(**overrides)
    response = client.get("/api/iam/login", params={"SAMLRequest": encoded}, follow_redirects=False)
    assert response.status_code == expected, response.text


def test_saml_login_fails_closed_without_signing_passphrase(auth_api, registered_user, service_provider, monkeypatch):
    from app.database.connection import settings

    client, _ = auth_api
    monkeypatch.setattr(settings, "CITADEL_SAML_PRIVATE_KEY_PASSPHRASE", None)
    assert client.post("/auth/login", json=registered_user).status_code == 200
    _, encoded = authn_request()

    response = client.get("/api/iam/login", params={"SAMLRequest": encoded})

    assert response.status_code == 503, response.text
    assert "SAMLResponse" not in response.text
