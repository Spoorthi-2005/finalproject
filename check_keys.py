import os
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

priv_path = "keys/teller_private.pem"
pub_path = "keys/teller_public.pem"

with open(priv_path, "rb") as f:
    private_key = serialization.load_pem_private_key(f.read(), password=None)

with open(pub_path, "rb") as f:
    public_key_disk = serialization.load_pem_public_key(f.read())

public_key_derived = private_key.public_key()

der_disk = public_key_disk.public_bytes(
    encoding=serialization.Encoding.DER,
    format=serialization.PublicFormat.SubjectPublicKeyInfo
)
der_derived = public_key_derived.public_bytes(
    encoding=serialization.Encoding.DER,
    format=serialization.PublicFormat.SubjectPublicKeyInfo
)

print(f"Match: {der_disk == der_derived}")
if der_disk != der_derived:
    print("KEYS DO NOT MATCH!")
