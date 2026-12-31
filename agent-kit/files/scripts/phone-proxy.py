#!/usr/bin/env python3
import socket, socketserver, threading, time
BIND=('100.115.60.107', 18080)
class Proxy(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address=True
    daemon_threads=True
    request_queue_size=128
class Handle(socketserver.BaseRequestHandler):
    def handle(self):
        s=self.request
        up=None
        def close_both():
            for x in (s, up):
                if x is None: continue
                try: x.shutdown(socket.SHUT_RDWR)
                except Exception: pass
                try: x.close()
                except Exception: pass
        def pipe(a,b):
            try:
                while True:
                    d=a.recv(65536)
                    if not d: break
                    b.sendall(d)
            except Exception: pass
            close_both()
        try:
            s.settimeout(20)
            data=b''
            while b'\r\n\r\n' not in data and len(data)<65536:
                b=s.recv(4096)
                if not b: return
                data+=b
            head, rest = data.split(b'\r\n\r\n',1)
            lines=head.split(b'\r\n')
            first=lines[0].decode('latin1','replace')
            method, target, _ = (first.split(' ',2)+['',''])[:3]
            if method.upper()!='CONNECT':
                s.sendall(b'HTTP/1.1 405 Method Not Allowed\r\nContent-Length: 0\r\n\r\n'); return
            host, port = target.rsplit(':',1); port=int(port)
            up=socket.create_connection((host,port), timeout=20)
            try: up.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            except Exception: pass
            s.sendall(b'HTTP/1.1 200 Connection Established\r\n\r\n')
            if rest: up.sendall(rest)
            s.settimeout(None); up.settimeout(None)
            t=threading.Thread(target=pipe,args=(s,up),daemon=True); t.start()
            pipe(up,s)
            t.join(timeout=1)
        except Exception:
            try: s.sendall(b'HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\n\r\n')
            except Exception: pass
        finally:
            close_both()
with open('/var/jb/tmp/opencode/phone-proxy.log','a') as f:
    f.write(time.strftime('%Y-%m-%d %H:%M:%S')+' starting proxy on %s:%d\n'%BIND); f.flush()
    try:
        with Proxy(BIND, Handle) as srv:
            srv.serve_forever()
    except Exception as e:
        f.write('ERR '+repr(e)+'\n'); f.flush()
