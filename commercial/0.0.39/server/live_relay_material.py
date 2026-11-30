"""Generate dedicated private relay material without printing or transmitting secrets."""
import argparse
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
from secrets import token_urlsafe
from ssl import PEM_cert_to_DER_cert

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from .audit_ops import write_new
from .live_webhooks import LiveInbox
from .live_webhook_relay import PRIVATE_HOST

CERTIFICATE = 'aevrix-live-relay.pem'
PRIVATE_KEY = 'aevrix-live-relay.key'
GRANT = 'aevrix-live-relay.grant'
VALID_DAYS = 90


def create(target):
    target=Path(target).absolute()
    parent=target.parent
    if parent.resolve(strict=True)!=parent:
        raise ValueError('private non-symlink parent required')
    LiveInbox._private(parent, True)
    target.mkdir(mode=0o700)
    LiveInbox._private(target, True)
    key=rsa.generate_private_key(public_exponent=65537,key_size=3072)
    now=datetime.now(timezone.utc)
    subject=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,PRIVATE_HOST)])
    cert=(x509.CertificateBuilder().subject_name(subject).issuer_name(subject)
          .public_key(key.public_key()).serial_number(x509.random_serial_number())
          .not_valid_before(now-timedelta(minutes=5)).not_valid_after(now+timedelta(days=VALID_DAYS))
          .add_extension(x509.BasicConstraints(ca=False,path_length=None),critical=True)
          .add_extension(x509.SubjectAlternativeName([x509.DNSName(PRIVATE_HOST)]),critical=False)
          .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),critical=False)
          .add_extension(x509.KeyUsage(digital_signature=True,content_commitment=False,key_encipherment=True,
                  data_encipherment=False,key_agreement=False,key_cert_sign=False,crl_sign=False,
                  encipher_only=False,decipher_only=False),critical=True)
          .sign(key,hashes.SHA256()))
    pem=cert.public_bytes(serialization.Encoding.PEM)
    grant=token_urlsafe(32)
    write_new(target/PRIVATE_KEY,key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,
                                                 serialization.NoEncryption()))
    write_new(target/GRANT,grant.encode('ascii'))
    write_new(target/CERTIFICATE,pem)
    metadata={'host':PRIVATE_HOST,'expires_utc':(now+timedelta(days=VALID_DAYS)).isoformat(timespec='seconds'),
              'certificate_der_sha256':sha256(PEM_cert_to_DER_cert(pem.decode('ascii'))).hexdigest(),
              'certificate_pem_sha256':sha256(pem).hexdigest()}
    write_new(target/'public-metadata.json',(json.dumps(metadata,sort_keys=True)+'\n').encode('ascii'))
    for directory in (target,parent):
        fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    return metadata


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--new-private-directory',required=True)
    args=parser.parse_args(argv)
    try:
        public=create(args.new_private_directory)
    except (ValueError, OSError, TypeError, RuntimeError):
        print('Relay material creation refused; no existing directory is overwritten.')
        return 3
    print(json.dumps(public,sort_keys=True))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
