"""Synthetic-only isolated STARTTLS sink. Never forwards or stores message bodies.
One configured sender and recipient; authenticate only after TLS; aggregate counts.
"""
import base64,hmac,json,os,re,socketserver,ssl,threading
from pathlib import Path
root=Path("/fixture/tls");stats=Path("/stats")
def secret(name):return (Path("/run/secrets")/name).read_bytes().strip()
user=secret("smtp_username");password=secret("smtp_password")
sender=secret("mail_from").decode().lower();recipient=secret("mail_to").decode().lower()
assert sender.endswith("@example.invalid") and recipient.endswith("@example.invalid"),"Synthetic addresses only"
context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);context.minimum_version=ssl.TLSVersion.TLSv1_2
context.load_cert_chain(root/"server.pem",root/"server.key")
lock=threading.Lock()
counts={k:0 for k in ("connections","tls_handshakes","auth_success","accepted_messages","rejections","body_bytes_discarded")}
def publish():
 tmp=stats/"counts.tmp";tmp.write_text(json.dumps(counts));os.replace(tmp,stats/"counts.json")
def add(key,n=1):
 with lock:
  counts[key]+=n;publish()
def equal(a,b):return hmac.compare_digest(a,b)
class Handler(socketserver.BaseRequestHandler):
 def handle(self):
  sock=self.request;sock.settimeout(15);f=sock.makefile("rb");tls=False;auth=False;mail=False;rcpt=False
  add("connections")
  def send(s):sock.sendall((s+"\r\n").encode("ascii"))
  def read():
   b=f.readline(8192)
   if len(b)>=8192:raise ValueError("line too long")
   return b
  def reject(s="503 bad sequence"):add("rejections");send(s)
  def parse(raw):
   m=re.search(rb"<([^<>]+)>",raw)
   if m:
    try:return m.group(1).decode("ascii").lower()
    except UnicodeDecodeError:return ""
   return ""
  try:
   send("220 tlsmail synthetic fixture ESMTP")
   while True:
    line=read()
    if not line:break
    raw=line.rstrip(b"\r\n");v=raw.upper()
    if v.startswith(b"EHLO ") or v.startswith(b"HELO "):
     mail=rcpt=False
     send("250-tlsmail")
     send("250-SIZE 65536")
     if tls:send("250 AUTH PLAIN LOGIN")
     else:send("250 STARTTLS")
    elif v==b"STARTTLS":
     if tls:reject();continue
     send("220 Ready for TLS")
     f.close()
     sock=context.wrap_socket(sock,server_side=True);sock.settimeout(15);f=sock.makefile("rb");tls=True;auth=mail=rcpt=False;add("tls_handshakes")
    elif v.startswith(b"AUTH "):
     if not tls:reject("538 Encryption required");continue
     parts=raw.split(b" ",2);ok=False
     try:
      if parts[1].upper()==b"PLAIN":
       payload=parts[2] if len(parts)==3 else None
       if payload is None:send("334 ");payload=read().strip()
       fields=base64.b64decode(payload,validate=True).split(b"\0")
       ok=len(fields)==3 and equal(fields[1],user) and equal(fields[2],password)
      elif parts[1].upper()==b"LOGIN":
       if len(parts)==3:u=base64.b64decode(parts[2],validate=True)
       else:send("334 VXNlcm5hbWU6");u=base64.b64decode(read().strip(),validate=True)
       send("334 UGFzc3dvcmQ6");p=base64.b64decode(read().strip(),validate=True)
       ok=equal(u,user) and equal(p,password)
     except (ValueError,IndexError):ok=False
     if ok:auth=True;add("auth_success");send("235 Authentication successful")
     else:reject("535 Authentication credentials invalid")
    elif v.startswith(b"MAIL FROM:"):
     if not tls or not auth:reject("530 TLS authentication required");continue
     mail=parse(raw)==sender;rcpt=False
     if mail:send("250 Sender accepted")
     else:reject("550 Sender not permitted")
    elif v.startswith(b"RCPT TO:"):
     if not mail:reject();continue
     rcpt=parse(raw)==recipient
     if rcpt:send("250 Recipient accepted")
     else:reject("550 Recipient not permitted")
    elif v==b"DATA":
     if not tls or not auth or not mail or not rcpt:reject();continue
     send("354 End data with <CRLF>.<CRLF>")
     size=0
     while True:
      b=read()
      if not b:raise ValueError("incomplete")
      if b==b".\r\n":break
      size+=len(b)
      if size>65536:raise ValueError("message too large")
     add("accepted_messages");add("body_bytes_discarded",size);send("250 Synthetic delivery captured");mail=rcpt=False
    elif v==b"RSET":mail=rcpt=False;send("250 Reset")
    elif v==b"NOOP":send("250 OK")
    elif v==b"QUIT":send("221 Bye");break
    else:reject("500 Unsupported fixture command")
  except (OSError,ValueError,ssl.SSLError):
   # Do not log protocol, credentials, recipient or body.
   pass
  finally:
   try:f.close();sock.close()
   except OSError:pass
class Server(socketserver.ThreadingTCPServer):
 allow_reuse_address=True
 daemon_threads=True
with Server(("0.0.0.0",587),Handler) as server:
 publish();(stats/"ready").write_text("ready")
 server.serve_forever()
