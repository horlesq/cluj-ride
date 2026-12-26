"""Where the server for Docker and GPU work is: reads tools/host.env (see host.env.example)."""
import pathlib
ENV = dict(l.split('=', 1) for l in (pathlib.Path(__file__).parent / 'host.env').read_text().splitlines() if '=' in l and l[0] != '#')
HOST, REPO = ENV['GPU_HOST'], ENV['REPOS'] + '/cluj-ride'
