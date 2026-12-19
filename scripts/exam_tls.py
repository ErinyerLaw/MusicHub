"""Create a local CA, issue/rotate a leaf certificate and publish its revocation list."""
import argparse
from datetime import datetime, timedelta, timezone
import ipaddress
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID

ROOT=Path(__file__).resolve().parents[1]/'exam'/'runtime'/'tls'


def save_key(path,key):
    path.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))


def main(action):
    ROOT.mkdir(parents=True,exist_ok=True)
    now=datetime.now(timezone.utc)
    if not (ROOT/'ca.key').exists():
        key=rsa.generate_private_key(public_exponent=65537,key_size=3072)
        name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'MusicHub Local CA')])
        ca=x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=1)).not_valid_after(now+timedelta(days=365)).add_extension(x509.BasicConstraints(ca=True,path_length=0),critical=True).add_extension(x509.KeyUsage(digital_signature=True,content_commitment=False,key_encipherment=False,data_encipherment=False,key_agreement=False,key_cert_sign=True,crl_sign=True,encipher_only=False,decipher_only=False),critical=True).sign(key,hashes.SHA256())
        save_key(ROOT/'ca.key',key);(ROOT/'ca.crt').write_bytes(ca.public_bytes(serialization.Encoding.PEM))
    key=serialization.load_pem_private_key((ROOT/'ca.key').read_bytes(),password=None)
    ca=x509.load_pem_x509_certificate((ROOT/'ca.crt').read_bytes())
    if action=='init' and (ROOT/'server.crt').exists(): return
    previous=[]
    if (ROOT/'ca.crl').exists(): previous=list(x509.load_pem_x509_crl((ROOT/'ca.crl').read_bytes()))
    if action in ('rotate','revoke') and (ROOT/'server.crt').exists():
        old=x509.load_pem_x509_certificate((ROOT/'server.crt').read_bytes())
        if old.serial_number not in [r.serial_number for r in previous]:
            previous.append(x509.RevokedCertificateBuilder().serial_number(old.serial_number).revocation_date(now).build())
        (ROOT/'previous.crt').write_bytes((ROOT/'server.crt').read_bytes())
        (ROOT/'previous.key').write_bytes((ROOT/'server.key').read_bytes())
    crl=x509.CertificateRevocationListBuilder().issuer_name(ca.subject).last_update(now).next_update(now+timedelta(days=30))
    for revoked in previous:crl=crl.add_revoked_certificate(revoked)
    (ROOT/'ca.crl').write_bytes(crl.sign(key,hashes.SHA256()).public_bytes(serialization.Encoding.PEM))
    if action=='revoke':return
    leaf=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    cert=x509.CertificateBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'localhost')])).issuer_name(ca.subject).public_key(leaf.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=1)).not_valid_after(now+timedelta(days=30)).add_extension(x509.BasicConstraints(ca=False,path_length=None),critical=True).add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost'),x509.DNSName('waf'),x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]),critical=False).add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),critical=False).sign(key,hashes.SHA256())
    save_key(ROOT/'server.key',leaf);(ROOT/'server.crt').write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    print('Issued localhost certificate; private keys remain in ignored exam/runtime/tls.')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['init','rotate','revoke']);main(parser.parse_args().action)
