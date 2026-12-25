"""Synthetic-only SMTP fixture: consume DATA then close without acknowledgment."""
import socketserver,email
class SMTP(socketserver.StreamRequestHandler):
 def reply(self,b):self.wfile.write(b+b'\r\n');self.wfile.flush()
 def handle(self):
  self.reply(b'220 synthetic.invalid ESMTP')
  while True:
   line=self.rfile.readline(2048)
   if not line:return
   cmd=line.split(b' ',1)[0].strip().upper()
   if cmd in (b'EHLO',b'HELO'):self.reply(b'250 synthetic.invalid')
   elif cmd==b'MAIL':self.reply(b'250 OK')
   elif cmd==b'RCPT':self.reply(b'250 OK' if b'@EXAMPLE.INVALID' in line.upper() else b'550 synthetic only')
   elif cmd==b'DATA':
    self.reply(b'354 Send synthetic fixture')
    size=0;body=bytearray()
    while True:
     x=self.rfile.readline(100000);size+=len(x)
     if not x or size>300000:return
     if x==b'.\r\n':break
     body.extend(x)
    msg=email.message_from_bytes(bytes(body));payload=msg.get_payload(decode=True) or b''
    if b'SYNTH-TEMP' in payload:self.reply(b'451 Temporary fixture');continue
    if b'SYNTH-PERM' in payload:self.reply(b'550 Permanent fixture');continue
    with open('/tmp/accepted','ab') as f:f.write(b'1\n')
    return
   elif cmd==b'QUIT':self.reply(b'221 Bye');return
   else:self.reply(b'250 OK')
class Server(socketserver.ThreadingTCPServer):allow_reuse_address=True
with Server(('0.0.0.0',1025),SMTP) as s:s.serve_forever()
