"""Generate an encrypted RSA key and self-signed certificate for local SAML."""

from datetime import datetime, timedelta, timezone
from getpass import getpass
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


def generate_signing_files(directory: Path, passphrase: bytes) -> x509.Certificate:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "AuthBridge Local SAML Signing")])
    now = datetime.now(timezone.utc)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(private_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now)
        .not_valid_after(now + timedelta(days=365))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(private_key, hashes.SHA256())
    )
    files = {
        directory / "authbridge-signing.key": private_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.BestAvailableEncryption(passphrase),
        ),
        directory / "authbridge-signing.crt": certificate.public_bytes(serialization.Encoding.PEM),
    }
    directory.mkdir(parents=True, exist_ok=True)
    created = []
    try:
        for path, contents in files.items():
            with path.open("xb") as output:
                created.append(path)
                output.write(contents)
    except OSError:
        for path in created:
            path.unlink()
        raise
    return certificate


def main() -> None:
    directory = Path(__file__).resolve().parents[1] / "keys"
    if any((directory / name).exists() for name in ("authbridge-signing.key", "authbridge-signing.crt")):
        raise SystemExit("Signing files already exist. No files were changed.")

    passphrase = getpass("Choose a private-key passphrase: ")
    if not passphrase or passphrase != getpass("Confirm the passphrase: "):
        raise SystemExit("Enter a non-empty passphrase that matches the confirmation.")

    certificate = generate_signing_files(directory, passphrase.encode("utf-8"))
    print(f"Encrypted private key: {directory / 'authbridge-signing.key'}")
    print(f"Public certificate:    {directory / 'authbridge-signing.crt'}")
    print(f"SHA-256 fingerprint:   {certificate.fingerprint(hashes.SHA256()).hex(':')}")


if __name__ == "__main__":
    main()
