"""Compatible launcher. Run --help for distributed roles."""
import argparse
import os
import secrets
import subprocess
import sys
import time
from utils.settings import config

COORDINATOR_URL = os.getenv('OPINION_COORDINATOR_URL', '')


def main():
    parser = argparse.ArgumentParser(description='Distributed opinion analysis platform')
    parser.add_argument('role', nargs='?', default='all', choices=['all', 'api', 'worker'])
    parser.add_argument('--host', default=os.getenv('OPINION_API_HOST', '127.0.0.1'))
    parser.add_argument('--port', type=int, default=int(os.getenv('OPINION_API_PORT') or config().get('system', {}).get('port', 9000)))
    parser.add_argument('--coordinator', default=COORDINATOR_URL)
    parser.add_argument('--worker-id')
    parser.add_argument('--workers', type=int, default=2)
    args = parser.parse_args()
    if args.role == 'api':
        if not os.environ.get('OPINION_WORKER_TOKEN'):
            parser.error('Set OPINION_WORKER_TOKEN for the API role')
        from web.fastapi_app import serve
        serve(args.host, args.port)
    elif args.role == 'worker':
        from tool.worker import Worker
        if not args.coordinator:
            parser.error('请设置 OPINION_COORDINATOR_URL 或传入 --coordinator')
        Worker(args.coordinator, args.worker_id).run()
    else:
        if not 1 <= args.workers <= 64:
            parser.error('--workers must be in 1..64')
        env = dict(os.environ)
        env.setdefault('OPINION_WORKER_TOKEN', secrets.token_urlsafe(32))
        children = []
        base = [sys.executable, '-u', os.path.abspath(__file__)]
        target = '127.0.0.1' if args.host in ('0.0.0.0', '') else args.host
        try:
            children.append(subprocess.Popen(base + ['api', '--host', args.host, '--port', str(args.port)], env=env))
            for _ in range(args.workers):
                coordinator = COORDINATOR_URL or f'http://{target}:{args.port}'
                children.append(subprocess.Popen(base + ['worker', '--coordinator', coordinator], env=env))
            while all(c.poll() is None for c in children):
                time.sleep(.5)
            raise SystemExit('Child process exited; local cluster stopped. Check logs above.')
        except KeyboardInterrupt:
            pass
        finally:
            for child in children:
                if child.poll() is None:
                    child.terminate()
            for child in children:
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()


if __name__ == '__main__':
    import multiprocessing
    multiprocessing.freeze_support()
    main()
