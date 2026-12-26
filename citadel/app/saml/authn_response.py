from base64 import b64encode
from datetime import datetime, timedelta, timezone
from html import escape
from secrets import token_urlsafe
from uuid import uuid4

from cryptography import x509
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey, RSAPublicKey
from lxml import etree
from saml2 import VERSION, saml, samlp
from signxml import XMLSigner

from app.models.application import Application
from app.models.idp_session import IdpSession
from app.models.user import User


def saml_timestamp(value: datetime) -> str:
    utc = value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
    return utc.isoformat(timespec="seconds").replace("+00:00", "Z")


def create_signed_response(
    request: samlp.AuthnRequest,
    app: Application,
    user: User,
    session: IdpSession,
    entity_id: str,
    key_pem: bytes,
    certificate_pem: bytes,
    passphrase: bytes,
) -> str:
    key = load_pem_private_key(key_pem, password=passphrase)
    certificate = x509.load_pem_x509_certificate(certificate_pem)
    public_key = certificate.public_key()
    now = datetime.now(timezone.utc)
    if (
        not isinstance(key, RSAPrivateKey)
        or not isinstance(public_key, RSAPublicKey)
        or key.public_key().public_numbers() != public_key.public_numbers()
        or not certificate.not_valid_before_utc <= now < certificate.not_valid_after_utc
    ):
        raise ValueError("Invalid signing configuration.")

    end = session.expires_at
    if end.tzinfo is None:
        end = end.replace(tzinfo=timezone.utc)
    expires = saml_timestamp(min(now + timedelta(minutes=2), end))
    instant = saml_timestamp(now)
    assertion_id = f"_{uuid4().hex}"
    assertion = saml.Assertion(
        id=assertion_id,
        version=VERSION,
        issue_instant=instant,
        issuer=saml.Issuer(text=entity_id),
        subject=saml.Subject(
            name_id=saml.NameID(text=str(user.id), format=saml.NAMEID_FORMAT_UNSPECIFIED),
            subject_confirmation=[
                saml.SubjectConfirmation(
                    method=saml.SCM_BEARER,
                    subject_confirmation_data=saml.SubjectConfirmationData(
                        recipient=app.acs_url,
                        not_on_or_after=expires,
                        in_response_to=request.id,
                    ),
                )
            ],
        ),
        conditions=saml.Conditions(
            not_before=saml_timestamp(now - timedelta(seconds=30)),
            not_on_or_after=expires,
            audience_restriction=[saml.AudienceRestriction(audience=[saml.Audience(text=app.entity_id)])],
        ),
        authn_statement=[
            saml.AuthnStatement(
                authn_instant=saml_timestamp(session.created_at),
                session_index=str(session.id),
                session_not_on_or_after=saml_timestamp(end),
                authn_context=saml.AuthnContext(
                    authn_context_class_ref=saml.AuthnContextClassRef(
                        text="urn:oasis:names:tc:SAML:2.0:ac:classes:Password"
                    )
                ),
            )
        ],
        attribute_statement=[
            saml.AttributeStatement(
                attribute=[
                    saml.Attribute(name=name, attribute_value=[saml.AttributeValue(text=value)])
                    for name, value in (("user_id", str(user.id)), ("email", user.email), ("name", user.name))
                ]
            )
        ],
    )
    response = samlp.Response(
        id=f"_{uuid4().hex}",
        version=VERSION,
        issue_instant=instant,
        in_response_to=request.id,
        destination=app.acs_url,
        issuer=saml.Issuer(text=entity_id),
        status=samlp.Status(status_code=samlp.StatusCode(value=samlp.STATUS_SUCCESS)),
        assertion=[assertion],
    )
    # SAML places the signature immediately after the assertion's Issuer.
    root = etree.fromstring(response.to_string())
    assertion_element = root.find(f"{{{saml.NAMESPACE}}}Assertion")
    signature_element = etree.Element("{http://www.w3.org/2000/09/xmldsig#}Signature", Id="placeholder")
    assertion_element.insert(1, signature_element)
    signed_response = XMLSigner(
        signature_algorithm="rsa-sha256",
        digest_algorithm="sha256",
        c14n_algorithm="http://www.w3.org/2001/10/xml-exc-c14n#",
    ).sign(root, key=key, cert=certificate_pem, reference_uri=f"#{assertion_id}", id_attribute="ID")
    return b64encode(etree.tostring(signed_response, encoding="UTF-8")).decode("ascii")


def build_post_form(acs_url: str, response: str, relay_state: str | None) -> tuple[str, str]:
    nonce = token_urlsafe(16)
    relay_input = ""
    if relay_state is not None:
        relay_input = f'<input type="hidden" name="RelayState" value="{escape(relay_state, quote=True)}">'
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Continue to application</title></head>
<body>
  <form id="saml-response" method="post" action="{escape(acs_url, quote=True)}">
    <input type="hidden" name="SAMLResponse" value="{escape(response, quote=True)}">
    {relay_input}
    <button type="submit">Continue to application</button>
  </form>
  <script nonce="{nonce}">document.getElementById("saml-response").submit();</script>
</body></html>"""
    return html, nonce
