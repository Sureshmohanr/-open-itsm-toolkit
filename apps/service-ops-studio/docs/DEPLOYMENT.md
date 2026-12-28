# Run ServiceOps Studio locally

## Python

Requires Python 3.10+ and no runtime third-party packages. Use a fresh database for protected-mode experimentation. Do not store employer or customer material.

```sh
python app.py --seed
python app.py --protected --db studio-protected.sqlite3 --seed
```

Only one command should run on port 8765 at a time. Open http://127.0.0.1:8765 from the same computer; first protected startup prompts for credentials. Back up the SQLite database while the server is stopped. Restrict file permissions and protect backups. No TLS, remote clients or multi-tenant isolation are supported.

## Container (Linux host networking)

Build from this application directory; no credentials baked into the image:

```sh
docker build -t serviceops-studio:0.2.0 .
docker volume create studio-data
docker run --rm -it --network host -v studio-data:/data serviceops-studio:0.2.0 --protected --seed
```

Uses a non-root numeric UID and a named data volume. The listener remains 127.0.0.1. Host networking is required to reach the loopback listener from Linux; do not publish container ports or use a public proxy. Hosted CI verified the Linux image build, anonymous demo listener and non-root UID. Protected container bootstrap and Docker Desktop host networking are not validated here. Use the Python method if unsupported. A fresh anonymous smoke-test container can use `--seed` instead of `--protected --seed` and a separate ephemeral volume. Do not downgrade a protected database. An exposed remote deployment requires substantial redesign and independent security review.
