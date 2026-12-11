"""Expose the same glass scan and print workflow on a local interface."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
from urllib.parse import urlsplit
from filterfolio.overlap import Analysis
from filterfolio.permit import Permits
from filterfolio.press import Station
from filterfolio.rack import Rack
from filterfolio.storage import Hold,dump,shape


class Endpoint(BaseHTTPRequestHandler):
    def log_message(self,*_):
        pass

    def answer(self,status,data):
        body = (dump(data)+'\n').encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        route,*args = urlsplit(self.path).path.strip('/').split('/')
        room = self.server.room
        handlers = {('healthz',0):lambda:{'status':'ready'},('analysis',1):lambda:Analysis(room).report(*args),
                    ('rack',1):lambda:Rack(room).state(*args),('panels',1):lambda:Rack(room).panels(*args),
                    ('panel',2):lambda:Rack(room).panel(*args),('permit',1):lambda:Permits(room).card(*args),
                    ('tally',1):lambda:Station(room).tally(*args),('receipt',2):lambda:Station(room).receipt(*args)}
        current = handlers.get((route,len(args)))
        if current is None:
            self.answer(404,{'error':'unknown local press view'})
            return
        try:
            result = current()
        except Hold as failure:
            self.answer(422,{'error':str(failure)})
        else:
            self.answer(200,result)

    def do_POST(self):
        route = urlsplit(self.path).path.strip('/')
        if route not in ('print','shutter','scan'):
            self.answer(404,{'error':'unknown local press action'})
            return
        try:
            length = int(self.headers.get('Content-Length',''))
            if not 1<=length<=32768:
                raise Hold('invalid payload length')
            data = json.loads(self.rfile.read(length))
            if route=='scan':
                shape(data,'exhibit','panel','source')
                result = Rack(self.server.room).scan(data['exhibit'],data['panel'],data['source'])
            else:
                result = Station(self.server.room).act(route,data)
        except (ValueError,UnicodeError) as failure:
            self.answer(422,{'error':str(failure)})
        else:
            self.answer(200,result)


def server(room,listen='127.0.0.1',port=23400):
    session = ThreadingHTTPServer((listen,port),Endpoint)
    session.room = room
    return session


def serve(room,listen,port):
    with server(room,listen,port) as session:
        print(dump({'port':session.server_port}),flush=True)
        session.serve_forever(poll_interval=.01)
