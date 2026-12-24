from server import ThreadingHTTPServer, Handler
import argparse, threading, webbrowser
def main():
    p=argparse.ArgumentParser(); p.add_argument("--port",type=int,default=8765); p.add_argument("--no-browser",action="store_true")
    args=p.parse_args()
    server=ThreadingHTTPServer(("127.0.0.1",args.port),Handler)
    url=f"http://127.0.0.1:{args.port}"
    print(f"AtlasGeo AI is running: {url}")
    if not args.no_browser: threading.Timer(.6,lambda:webbrowser.open(url)).start()
    try: server.serve_forever()
    except KeyboardInterrupt: print("\nStopping AtlasGeo AI.")
    finally: server.server_close()
if __name__=="__main__": main()
