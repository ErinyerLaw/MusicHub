"""Verify live TLS replacement and actual CRL enforcement by a local test client."""
import json
from http.server import BaseHTTPRequestHandler,HTTPServer
import ssl
import threading
from urllib.request import urlopen
from urllib.error import URLError
from cryptography import x509
from exam_tls import ROOT,main
from exam import dc,EXAM

main('rotate')
dc('exec','-T','waf','/usr/local/openresty/nginx/sbin/nginx','-t')
dc('exec','-T','waf','/usr/local/openresty/nginx/sbin/nginx','-s','reload')
bundle=ROOT/'ca-with-crl.pem'
bundle.write_bytes((ROOT/'ca.crt').read_bytes()+(ROOT/'ca.crl').read_bytes())
client=ssl.create_default_context(cafile=str(bundle))
client.verify_flags |= ssl.VERIFY_CRL_CHECK_LEAF
with urlopen('https://localhost:8443/api/catalog/hello',context=client,timeout=10) as response:
    status=response.status
    assert status==200
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):self.send_response(200);self.end_headers()
    def log_message(self,*args):pass
server=HTTPServer(('127.0.0.1',0),Handler)
old=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
old.load_cert_chain(str(ROOT/'previous.crt'),str(ROOT/'previous.key'))
server.socket=old.wrap_socket(server.socket,server_side=True)
threading.Thread(target=server.serve_forever,daemon=True).start()
rejected=False
try:
    urlopen('https://localhost:'+str(server.server_port),context=client,timeout=5)
except URLError as error:
    rejected=isinstance(error.reason,ssl.SSLCertVerificationError) and error.reason.verify_code==23
finally:server.shutdown();server.server_close()
assert rejected,'Client did not reject the revoked certificate'
current=x509.load_pem_x509_certificate((ROOT/'server.crt').read_bytes())
previous=x509.load_pem_x509_certificate((ROOT/'previous.crt').read_bytes())
result={'scenario':'7.3 TLS and certificate lifecycle','tls_min_version':'1.2','old_serial':str(previous.serial_number),
    'new_serial':str(current.serial_number),'new_certificate_https_status':status,'old_certificate_rejected_with_crl':rejected,
    'note':'CRL is enforced by this test client. Browsers must receive updated revocation information; revocation is not automatic for a private CA.'}
(EXAM/'evidence'/'tls.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
