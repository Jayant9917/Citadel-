import re
from base64 import b64decode
from binascii import Error as Base64Error
from datetime import datetime, timedelta, timezone
from xml.etree.ElementTree import ParseError
import zlib

from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from saml2 import BINDING_HTTP_POST, VERSION, create_class_from_element_tree, saml, samlp
from saml2.validate import NotValid, OutsideCardinality, valid_instance


REQUEST_LIFETIME = timedelta(minutes=5)
MAX_REQUEST_SIZE = 16_384
ISSUER = f"{{{saml.NAMESPACE}}}Issuer"
NAME_ID_POLICY = f"{{{samlp.NAMESPACE}}}NameIDPolicy"
REQUEST_ID = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]{0,127}")


class InvalidAuthnRequest(ValueError):
    pass


def parse_authn_request(encoded: str, destination: str) -> tuple[samlp.AuthnRequest, datetime]:
    if len(encoded) > MAX_REQUEST_SIZE:
        raise InvalidAuthnRequest("SAML request is too large.")

    try:
        decoder = zlib.decompressobj(wbits=-zlib.MAX_WBITS)
        xml = decoder.decompress(b64decode(encoded, validate=True), MAX_REQUEST_SIZE + 1)
        if len(xml) > MAX_REQUEST_SIZE or not decoder.eof or decoder.unused_data:
            raise InvalidAuthnRequest("Invalid SAML request encoding.")
        root = fromstring(xml, forbid_dtd=True)
        if [child.tag for child in root] not in ([ISSUER], [ISSUER, NAME_ID_POLICY]):
            raise InvalidAuthnRequest("Unsupported SAML request options.")
        if len(root[0]) or (len(root) == 2 and len(root[1])):
            raise InvalidAuthnRequest("Invalid SAML request element.")
        request = create_class_from_element_tree(samlp.AuthnRequest, root)
        if request is None:
            raise InvalidAuthnRequest("Expected a SAML AuthnRequest.")
        valid_instance(request)
        issued_at = datetime.fromisoformat(request.issue_instant)
    except (Base64Error, zlib.error, ParseError, DefusedXmlException, NotValid, OutsideCardinality, ValueError) as error:
        if isinstance(error, InvalidAuthnRequest):
            raise
        raise InvalidAuthnRequest("Invalid SAML authentication request.") from None

    issuer = request.issuer.text
    if not issuer or len(issuer) > 1024 or not REQUEST_ID.fullmatch(request.id):
        raise InvalidAuthnRequest("Invalid SAML request ID or issuer.")
    if request.version != VERSION or request.destination != destination:
        raise InvalidAuthnRequest("Invalid SAML version or destination.")

    if (
        request.extension_attributes
        or request.force_authn not in (None, "false", "0")
        or request.is_passive not in (None, "false", "0")
        or request.protocol_binding not in (None, BINDING_HTTP_POST)
        or request.assertion_consumer_service_index is not None
        or request.attribute_consuming_service_index is not None
    ):
        raise InvalidAuthnRequest("Unsupported SAML request options.")
    policy = request.name_id_policy
    if policy is not None and (
        policy.format not in (None, saml.NAMEID_FORMAT_UNSPECIFIED) or policy.sp_name_qualifier is not None
    ):
        raise InvalidAuthnRequest("Unsupported SAML NameID policy.")

    now = datetime.now(timezone.utc)
    if issued_at.tzinfo is None or not now - REQUEST_LIFETIME < issued_at <= now + timedelta(seconds=30):
        raise InvalidAuthnRequest("SAML authentication request has expired or is too far in the future.")
    return request, issued_at + REQUEST_LIFETIME
