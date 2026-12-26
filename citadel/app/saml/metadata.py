from base64 import b64encode
from xml.etree import ElementTree as ET

from cryptography import x509
from cryptography.hazmat.primitives.serialization import Encoding


METADATA_NS = "urn:oasis:names:tc:SAML:2.0:metadata"
SIGNATURE_NS = "http://www.w3.org/2000/09/xmldsig#"
SAML_PROTOCOL = "urn:oasis:names:tc:SAML:2.0:protocol"
HTTP_REDIRECT = "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect"

ET.register_namespace("", METADATA_NS)
ET.register_namespace("ds", SIGNATURE_NS)


def build_idp_metadata(entity_id: str, sso_url: str, certificate_pem: bytes) -> bytes:
    certificate = x509.load_pem_x509_certificate(certificate_pem)
    certificate_text = b64encode(certificate.public_bytes(Encoding.DER)).decode("ascii")

    entity = ET.Element(f"{{{METADATA_NS}}}EntityDescriptor", {"entityID": entity_id})
    descriptor = ET.SubElement(
        entity,
        f"{{{METADATA_NS}}}IDPSSODescriptor",
        {"protocolSupportEnumeration": SAML_PROTOCOL},
    )
    signing_key = ET.SubElement(descriptor, f"{{{METADATA_NS}}}KeyDescriptor", {"use": "signing"})
    key_info = ET.SubElement(signing_key, f"{{{SIGNATURE_NS}}}KeyInfo")
    certificate_data = ET.SubElement(key_info, f"{{{SIGNATURE_NS}}}X509Data")
    ET.SubElement(certificate_data, f"{{{SIGNATURE_NS}}}X509Certificate").text = certificate_text

    ET.SubElement(
        descriptor,
        f"{{{METADATA_NS}}}SingleSignOnService",
        {"Binding": HTTP_REDIRECT, "Location": sso_url},
    )
    ET.indent(entity)
    return ET.tostring(entity, encoding="utf-8", xml_declaration=True)
