from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
import datetime
import os

# All certs go here (Docker will mount this)
CERT_DIR = "certs"
os.makedirs(CERT_DIR, exist_ok=True)

# ─────────────────────────────────────────────
# 1. Generate private key
# ─────────────────────────────────────────────
key = rsa.generate_private_key(
    public_exponent=65537,
    key_size=2048
)

# ─────────────────────────────────────────────
# 2. Self-signed certificate (simple CA-style)
# ─────────────────────────────────────────────
subject = issuer = x509.Name([
    x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
    x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Westlake Regional Medical Center"),
    x509.NameAttribute(NameOID.COMMON_NAME, "biomatrix-telem.wrmc.internal"),
])

cert = (
    x509.CertificateBuilder()
    .subject_name(subject)
    .issuer_name(issuer)
    .public_key(key.public_key())
    .serial_number(x509.random_serial_number())
    .not_valid_before(datetime.datetime.utcnow())
    .not_valid_after(datetime.datetime.utcnow() + datetime.timedelta(days=365))
    .add_extension(
        x509.BasicConstraints(ca=True, path_length=None),
        critical=True
    )
    .sign(key, hashes.SHA256())
)

# ─────────────────────────────────────────────
# 3. Write server key
# ─────────────────────────────────────────────
with open(f"{CERT_DIR}/server.key", "wb") as f:
    f.write(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption()
        )
    )

# ─────────────────────────────────────────────
# 4. Write server certificate
# ─────────────────────────────────────────────
with open(f"{CERT_DIR}/server.crt", "wb") as f:
    f.write(cert.public_bytes(serialization.Encoding.PEM))

# ─────────────────────────────────────────────
# 5. Create chain.pem (fix for your crash)
# ─────────────────────────────────────────────
with open(f"{CERT_DIR}/chain.pem", "wb") as f:
    f.write(cert.public_bytes(serialization.Encoding.PEM))

print("✔ Certificates generated in certs/")
print("  - server.key")
print("  - server.crt")
print("  - chain.pem")