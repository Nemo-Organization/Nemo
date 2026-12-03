"""Manual, immutable UAT provisioning from the serving API image (stdlib only).

All child output is captured and discarded on failure: it can contain credentials.
The private GCS archive is the only durable output; never upload GitHub artifacts.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit, urlunsplit

DEFAULT_PROXY_IMAGE = (
    "gcr.io/cloud-sql-connectors/cloud-sql-proxy:2.21.0@sha256:"
    "0b4577061002d9326daa1f59ae0e4dff80f06992951e87074fb16e19e23f28fd"
)
ALLOCATION = {
    "MAIN_REFUND": ("refund", 1),
    "FALSE_POSITIVE": ("correction", 1),
    "INSUFFICIENT_EVIDENCE": ("evidence", 1),
    "ISOLATION_B": ("refund", 10),
    "WARN_FRESH": ("refund", 7),
    "PAIR_FRESH": ("refund", 2),
    "HOLD_FRESH": ("refund", 3),
    "RISK_FRESH": ("refund", 4),
    "DYNAMIC_FRESH": ("refund", 5),
    "STALE_FRESH": ("refund", 6),
}
SUITE_FILES = {
    "suite/suite.json",
    "suite/refund.json",
    "suite/correction.json",
    "suite/evidence.json",
} | {f"suite/judge-{i:02}.json" for i in range(1, 11)}
ARCHIVE_FILES = SUITE_FILES | {"provenance.json", "uat-guide.md"}
MAX_ARCHIVE_BYTES = 20 * 1024 * 1024


class SeedError(RuntimeError):
    """Only static, nonsecret messages belong in this exception."""


def require(pattern: str, value: str, message: str) -> str:
    if not re.fullmatch(pattern, value):
        raise SeedError(message)
    return value


def parse_expiry(value: str, *, future: bool = False) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError()
        if future and parsed <= datetime.now(UTC):
            raise ValueError()
        return parsed.astimezone(UTC)
    except (ValueError, TypeError):
        raise SeedError("Expiry must be a future ISO date-time with a UTC offset.") from None


def public_origin(value: str) -> str:
    try:
        parsed = urlsplit(value)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in ("", "/")
            or parsed.query
            or parsed.fragment
            or parsed.port not in (None, 443)
            or not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?", parsed.hostname)
            or any(char.isspace() for char in value)
        ):
            raise ValueError()
        return value.rstrip("/")
    except ValueError:
        raise SeedError("UAT public origin must be one exact HTTPS origin.") from None


@dataclass(frozen=True)
class Config:
    project: str
    region: str
    service: str
    repository: str
    sql: str
    secret: str
    bucket: str
    proxy_image: str
    action: str
    batch: str
    expiry: str
    origin: str = ""
    contact: str = "Ban tổ chức / UAT operator"
    database: str = "guardian"

    @classmethod
    def from_env(cls, env):
        if (
            env.get("GITHUB_REF") != "refs/heads/master"
            or env.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
        ):
            raise SeedError("UAT seeding requires manual dispatch on master.")
        project = require(
            r"[a-z][a-z0-9-]{4,28}[a-z0-9]",
            env.get("GCP_PROJECT_ID", ""),
            "Configure the GCP project.",
        )
        region = require(
            r"[a-z]+-[a-z]+[0-9]",
            env.get("GCP_REGION", "asia-southeast1"),
            "Configure a valid GCP region.",
        )
        service = require(
            r"[a-z][a-z0-9-]{0,61}[a-z0-9]|[a-z]",
            env.get("GCP_SERVICE", "guardian"),
            "Configure a valid Cloud Run service.",
        )
        repository = require(
            r"[a-z][a-z0-9_-]{0,62}",
            env.get("GCP_ARTIFACT_REPOSITORY", "guardian"),
            "Configure the Artifact Registry repository.",
        )
        require(
            r"projects/[0-9]+/locations/global/workloadIdentityPools/[a-z0-9-]+/providers/[a-z0-9-]+",
            env.get("GCP_WORKLOAD_IDENTITY_PROVIDER", ""),
            "Configure a valid WIF provider.",
        )
        require(
            r"[a-z][a-z0-9-]{4,28}[a-z0-9]@" + re.escape(project) + r"\.iam\.gserviceaccount\.com",
            env.get("GCP_SEED_SERVICE_ACCOUNT", ""),
            "Configure a seed service account in the target project.",
        )
        sql = require(
            re.escape(project + ":" + region + ":") + r"[a-z][a-z0-9-]{0,96}",
            env.get("GCP_CLOUD_SQL_CONNECTION", ""),
            "Cloud SQL must match the configured project and region.",
        )
        secret = require(
            r"[A-Za-z0-9_-]+:[1-9][0-9]*",
            env.get("GCP_PROVISIONING_DB_SECRET", ""),
            "Provisioning secret must use name:numeric-version.",
        )
        database = require(
            r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,62}",
            env.get("GCP_DATABASE_NAME", "guardian"),
            "Configure a plain PostgreSQL database name.",
        )
        bucket = require(
            r"[a-z0-9][a-z0-9._-]{1,61}[a-z0-9]",
            env.get("GCP_UAT_BUCKET", ""),
            "Configure a private UAT archive bucket.",
        )
        proxy = require(
            r"gcr\.io/cloud-sql-connectors/cloud-sql-proxy(?::[0-9]+\.[0-9]+\.[0-9]+)?@sha256:[a-f0-9]{64}",
            env.get("GCP_SQL_PROXY_IMAGE") or DEFAULT_PROXY_IMAGE,
            "Cloud SQL proxy must use an official immutable image digest.",
        )
        action = env.get("SEED_ACTION", "")
        if action not in ("new", "resume"):
            raise SeedError("Seed action must be new or resume.")
        # The CLI appends -correction and workspace/actor suffixes; cap early.
        batch = require(
            r"[a-z0-9][a-z0-9._-]{0,36}",
            env.get("SEED_BATCH", ""),
            "Batch must be 1-37 safe lowercase ASCII characters.",
        )
        expiry = env.get("SEED_EXPIRES_AT", "")
        if action == "new":
            expiry = parse_expiry(expiry, future=True).isoformat()
        elif expiry:
            raise SeedError("Resume cannot accept a replacement expiry.")
        origin = env.get("GCP_PUBLIC_APP_ORIGIN", "")
        contact = env.get("GCP_UAT_CONTACT", "") or "Ban tổ chức / UAT operator"
        if len(contact) > 200 or any(ord(char) < 32 for char in contact):
            raise SeedError("UAT contact must be a short single-line label.")
        return cls(
            project,
            region,
            service,
            repository,
            sql,
            secret,
            bucket,
            proxy,
            action,
            batch,
            expiry,
            public_origin(origin) if origin else "",
            contact,
            database,
        )

    @property
    def object_url(self):
        return f"gs://{self.bucket}/uat/{self.batch}.tar.gz"


@dataclass(frozen=True)
class Release:
    revision: str
    source: str
    image: str
    origin: str


def serving_revision(service):
    traffic = service.get("status", {}).get("traffic", [])
    active = [entry for entry in traffic if entry.get("percent", 0) != 0]
    if len(active) != 1 or active[0].get("percent") != 100:
        raise SeedError("Seeding requires one revision serving 100 percent of traffic.")
    return require(
        r"[a-z][a-z0-9-]{0,62}",
        active[0].get("revisionName", ""),
        "Serving revision is not resolved.",
    )


def parse_release(config, service, revision):
    name = serving_revision(service)
    if revision.get("metadata", {}).get("name") != name:
        raise SeedError("Serving revision metadata does not match traffic.")
    ready = revision.get("status", {}).get("conditions", [])
    if not any(
        item.get("type") == "Ready" and str(item.get("status")).lower() == "true" for item in ready
    ):
        raise SeedError("Serving API revision must be ready.")
    source = require(
        r"[a-f0-9]{40}",
        revision.get("metadata", {}).get("labels", {}).get("guardian-source-sha", ""),
        "Serving revision needs its guardian-source-sha label.",
    )
    containers = [
        container
        for container in revision.get("spec", {}).get("containers", [])
        if container.get("name") == "api"
    ]
    if len(containers) != 1:
        raise SeedError("Serving revision must contain exactly one API container.")
    serving_env = {}
    for env_name in ("PUBLIC_APP_ORIGIN", "GUARDIAN_AUTH_MODE"):
        entries = [entry for entry in containers[0].get("env", []) if entry.get("name") == env_name]
        if (
            len(entries) != 1
            or not isinstance(entries[0].get("value"), str)
            or "valueFrom" in entries[0]
        ):
            raise SeedError("Serving API must declare a literal public origin and judge auth mode.")
        serving_env[env_name] = entries[0]["value"]
    if serving_env["GUARDIAN_AUTH_MODE"] != "judge":
        raise SeedError("Serving API must use judge auth mode before UAT seeding.")
    origin = public_origin(serving_env["PUBLIC_APP_ORIGIN"])
    if config.origin and config.origin != origin:
        raise SeedError("Configured public origin does not match the serving API revision.")
    prefix = f"{config.region}-docker.pkg.dev/{config.project}/{config.repository}/"
    image = require(
        re.escape(prefix) + r"[a-z0-9_-]+@sha256:[a-f0-9]{64}",
        containers[0].get("image", ""),
        "Serving API must use a digest in the configured registry.",
    )
    for status in revision.get("status", {}).get("containerStatuses", []):
        if status.get("name") == "api" and status.get("imageDigest") not in (
            None,
            image,
            image.split("@")[1],
        ):
            raise SeedError("Serving API digest disagrees with revision configuration.")
    return Release(name, source, image, origin)


def proxy_database_url(value: str, connection: str, database: str = "guardian") -> str:
    """Keep the original escaped userinfo; replace only the verified SQL socket."""
    try:
        parsed = urlsplit(value.strip())
        pairs = parse_qsl(parsed.query, keep_blank_values=True, strict_parsing=True)
        hosts = [item for key, item in pairs if key == "host"]
        keys = [key for key, _ in pairs]
        database_name = unquote(parsed.path[1:])
        if (
            parsed.scheme != "postgresql+psycopg"
            or not parsed.username
            or not parsed.password
            or parsed.hostname is not None
            or parsed.port is not None
            or hosts != ["/cloudsql/" + connection]
            or not parsed.path.startswith("/")
            or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,62}", database_name)
            or database_name != database
            or parsed.fragment
            or len(keys) != len(set(keys))
            or any(
                key not in ("host", "sslmode", "connect_timeout", "application_name")
                for key in keys
            )
            or "\n" in value
            or "\r" in value
        ):
            raise ValueError()
        userinfo = parsed.netloc.rsplit("@", 1)[0]
        return urlunsplit(
            (
                parsed.scheme,
                userinfo + "@127.0.0.1:15432",
                parsed.path,
                # Unix socket connections ignore SSL mode. The proxy handles the
                # encrypted remote connection; its loopback listener is plain TCP.
                urlencode(
                    [(key, item) for key, item in pairs if key not in ("host", "sslmode")]
                    + [("sslmode", "disable")]
                ),
                "",
            )
        )
    except (ValueError, TypeError):
        raise SeedError(
            "Provisioning database URL must target the configured database and Cloud SQL socket."
        ) from None


def run_command(command, *, env=None, call=subprocess.run):
    try:
        result = call(command, check=True, capture_output=True, text=True, env=env)
        return result.stdout
    except (subprocess.SubprocessError, OSError):
        raise SeedError(
            "A cloud or container operation failed; "
            "child output was suppressed to protect credentials."
        ) from None


def private_write(path, value):
    with os.fdopen(
        os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8"
    ) as file:
        file.write(value)


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render_guide(root, template, config, deployed, expires, created):
    values = {
        "UAT_URL": deployed.origin + "/vi/sign-in",
        "DEPLOYED_REVISION": deployed.source,
        "SEEDED_AT": created.astimezone(timezone(timedelta(hours=7))).strftime(
            "%Y-%m-%d %H:%M:%S UTC+07"
        ),
        "EXPIRES_AT": parse_expiry(expires)
        .astimezone(timezone(timedelta(hours=7)))
        .strftime("%Y-%m-%d %H:%M:%S UTC+07"),
        "BUNDLE_LABEL": config.batch,
        "UAT_CONTACT": config.contact,
    }
    for context, (scenario, index) in ALLOCATION.items():
        manifest = json.loads((root / "suite" / f"{scenario}.json").read_text(encoding="utf-8"))
        workspace = next(
            item for item in manifest["workspaces"] if item["workspace_index"] == index
        )
        for account in workspace["accounts"]:
            for field in ("username", "password"):
                values[f"{context}.{account['actor']}.{field}"] = account[field]

    def substitute(match):
        if match[1] not in values:
            raise SeedError("UAT guide contains an unknown account or metadata placeholder.")
        return values[match[1]]

    guide = re.sub(r"\{\{([^{}]+)\}\}", substitute, template)
    if "{{" in guide or "}}" in guide:
        raise SeedError("UAT guide has unresolved placeholders.")
    private_write(root / "uat-guide.md", guide)


def pack_archive(root, archive):
    files = {str(path.relative_to(root)).replace("\\", "/") for path in (root / "suite").iterdir()}
    if files != SUITE_FILES:
        raise SeedError("Generated suite has an unexpected file set.")
    descriptor = os.open(archive, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "wb") as output, tarfile.open(fileobj=output, mode="w:gz") as tar:
        for name in sorted(ARCHIVE_FILES):
            path = root / name
            if path.is_symlink() or not path.is_file():
                raise SeedError("Suite archive may contain only expected regular files.")
            tar.add(path, arcname=name, recursive=False)


def extract_archive(archive, root):
    root.mkdir(mode=0o700)
    try:
        if archive.stat().st_size > MAX_ARCHIVE_BYTES:
            raise SeedError("Private archive exceeds the supported size.")
        with tarfile.open(archive, "r:gz") as tar:
            members = tar.getmembers()
            names = [member.name for member in members]
            if (
                len(names) != len(ARCHIVE_FILES)
                or set(names) != ARCHIVE_FILES
                or sum(member.size for member in members) > MAX_ARCHIVE_BYTES
                or any(not member.isfile() or member.size < 0 for member in members)
            ):
                raise SeedError("Private archive contains unsafe or unexpected members.")
            for member in members:
                path = root / member.name
                path.parent.mkdir(mode=0o700, exist_ok=True)
                source = tar.extractfile(member)
                with (
                    source,
                    os.fdopen(
                        os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb"
                    ) as output,
                ):
                    shutil.copyfileobj(source, output)
    except (tarfile.TarError, OSError, EOFError):
        raise SeedError("Cannot read the original private archive safely.") from None


def validate_original(root, config, deployed):
    provenance = json.loads((root / "provenance.json").read_text(encoding="utf-8"))
    index = json.loads((root / "suite/suite.json").read_text(encoding="utf-8"))
    if (
        provenance.get("version") != 1
        or provenance.get("batch") != config.batch
        or provenance.get("api_image") != deployed.image
        or provenance.get("source_sha") != deployed.source
        or provenance.get("project") != config.project
        or provenance.get("cloud_sql") != config.sql
        or provenance.get("database") != config.database
        or provenance.get("service") != config.service
        or provenance.get("origin") != deployed.origin
        or provenance.get("expiry") != index.get("expires_at")
        or index.get("batch_name") != config.batch
    ):
        raise SeedError("Original batch provenance does not match this serving release and target.")
    parse_expiry(provenance["expiry"], future=True)
    files = provenance.get("files", {})
    if set(files) != SUITE_FILES | {"uat-guide.md"} or any(
        file_hash(root / name) != digest for name, digest in files.items()
    ):
        raise SeedError("Original batch file checksums do not match provenance.")


def execute(config, cloud, *, template=None):
    cloud.preflight()
    deployed = cloud.discover()
    # TemporaryDirectory defaults outside the checkout; its parent and files stay private.
    with tempfile.TemporaryDirectory(prefix="guardian-uat-") as temporary:
        root = Path(temporary)
        os.chmod(root, 0o700)
        archive = root / "private-suite.tar.gz"
        if config.action == "new":
            cloud.prepare_image(deployed)
            cloud.generate(deployed, config, root)
            index = json.loads((root / "suite/suite.json").read_text(encoding="utf-8"))
            expires = index["expires_at"]
            if (
                parse_expiry(expires) != parse_expiry(config.expiry)
                or index.get("batch_name") != config.batch
            ):
                raise SeedError("Generated suite metadata does not match the requested batch.")
            created = datetime.now(UTC)
            if template is None:
                template = (
                    Path(__file__).resolve().parents[2] / "docs/guardian/uat-guide.md"
                ).read_text(encoding="utf-8")
            render_guide(root, template, config, deployed, expires, created)
            files = {
                name: file_hash(root / name) for name in sorted(SUITE_FILES | {"uat-guide.md"})
            }
            provenance = {
                "version": 1,
                "batch": config.batch,
                "expiry": expires,
                "source_sha": deployed.source,
                "api_image": deployed.image,
                "revision": deployed.revision,
                "project": config.project,
                "service": config.service,
                "cloud_sql": config.sql,
                "database": config.database,
                "origin": deployed.origin,
                "created_at": created.isoformat(),
                "files": files,
                "guide_allocation": ALLOCATION,
            }
            private_write(root / "provenance.json", json.dumps(provenance, indent=2) + "\n")
            pack_archive(root, archive)
            # This is create-only and MUST complete before fetching DB credentials or applying.
            cloud.upload(config, archive)
        else:
            cloud.download(config, archive)
            extracted = root / "original"
            extract_archive(archive, extracted)
            root = extracted
            validate_original(root, config, deployed)
            cloud.prepare_image(deployed)
        current = cloud.discover()
        if (current.source, current.image, current.origin) != (
            deployed.source,
            deployed.image,
            deployed.origin,
        ):
            raise SeedError(
                "Serving release changed during seed preparation; original archive is retained."
            )
        cloud.apply(deployed, config, root)


class Cloud:
    def __init__(self, config, command=run_command):
        self.config, self.command = config, command

    def gcloud(self, *arguments):
        return self.command(["gcloud", *arguments, "--project", self.config.project, "--quiet"])

    def preflight(self):
        bucket = json.loads(
            self.gcloud(
                "storage", "buckets", "describe", f"gs://{self.config.bucket}", "--format=json"
            )
        )
        iam = bucket.get("iamConfiguration", {})
        uniform = bucket.get(
            "uniform_bucket_level_access", iam.get("uniformBucketLevelAccess", {}).get("enabled")
        )
        prevention = bucket.get("public_access_prevention", iam.get("publicAccessPrevention"))
        if uniform is not True or prevention != "enforced":
            raise SeedError("UAT bucket must enforce uniform access and public access prevention.")
        credential_path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "")
        if not credential_path or not Path(credential_path).is_file():
            raise SeedError("WIF application credentials are required for the Cloud SQL proxy.")

    def discover(self):
        config = self.config
        service = json.loads(
            self.gcloud(
                "run",
                "services",
                "describe",
                config.service,
                "--region",
                config.region,
                "--format=json",
            )
        )
        revision = json.loads(
            self.gcloud(
                "run",
                "revisions",
                "describe",
                serving_revision(service),
                "--region",
                config.region,
                "--format=json",
            )
        )
        return parse_release(config, service, revision)

    def prepare_image(self, deployed):
        self.gcloud("auth", "configure-docker", f"{self.config.region}-docker.pkg.dev")
        self.command(["docker", "pull", deployed.image])
        labels = json.loads(
            self.command(
                [
                    "docker",
                    "image",
                    "inspect",
                    deployed.image,
                    "--format",
                    "{{json .Config.Labels}}",
                ]
            )
        )
        if (
            not isinstance(labels, dict)
            or labels.get("org.opencontainers.image.revision") != deployed.source
        ):
            raise SeedError("API image source label does not match its serving revision.")

    def suite_command(self, deployed, root):
        return [
            "docker",
            "run",
            "--rm",
            "--user",
            f"{os.getuid()}:{os.getgid()}",
            "--network",
            "host",
            "--mount",
            f"type=bind,source={root},target=/private",
            "--env",
            "PYTHONDONTWRITEBYTECODE=1",
            "--entrypoint",
            "python",
            deployed.image,
            "-m",
            "app.provision_judge_suite",
        ]

    def generate(self, deployed, config, root):
        self.command(
            self.suite_command(deployed, root)
            + [
                "generate",
                "--batch",
                config.batch,
                "--expires-at",
                config.expiry,
                "--out",
                "/private/suite",
            ]
        )

    def upload(self, config, path):
        self.gcloud("storage", "cp", str(path), config.object_url, "--if-generation-match=0")

    def download(self, config, path):
        # Create before gcloud writes so it cannot choose a permissive mode.
        private_write(path, "")
        self.gcloud("storage", "cp", config.object_url, str(path))

    def apply(self, deployed, config, root):
        secret_file = root / "provisioning-db-url"
        private_write(secret_file, "")
        secret_name, version = config.secret.split(":")
        self.gcloud(
            "secrets",
            "versions",
            "access",
            version,
            "--secret",
            secret_name,
            "--out-file",
            str(secret_file),
        )
        os.chmod(secret_file, 0o600)
        database_url = proxy_database_url(
            secret_file.read_text(encoding="utf-8"), config.sql, database=config.database
        )
        # Keep the rewritten value private too; it never enters command arguments.
        secret_file.write_text(database_url, encoding="utf-8")
        credential_path = Path(os.environ["GOOGLE_APPLICATION_CREDENTIALS"]).resolve()
        name = f"guardian-uat-proxy-{os.getpid()}"
        self.command(["docker", "pull", config.proxy_image])
        # Host networking is Linux-only: GitHub workflow deliberately uses Ubuntu.
        try:
            self.command(
                [
                    "docker",
                    "run",
                    "--detach",
                    "--rm",
                    "--name",
                    name,
                    "--user",
                    f"{os.getuid()}:{os.getgid()}",
                    "--network",
                    "host",
                    "--mount",
                    f"type=bind,source={credential_path},target=/wif/credentials.json,readonly",
                    "--env",
                    "GOOGLE_APPLICATION_CREDENTIALS=/wif/credentials.json",
                    config.proxy_image,
                    "--address",
                    "127.0.0.1",
                    "--port",
                    "15432",
                    config.sql,
                ]
            )
            deadline = time.monotonic() + 45
            while True:
                try:
                    with socket.create_connection(("127.0.0.1", 15432), timeout=1):
                        break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise SeedError("Cloud SQL proxy did not become ready.") from None
                    time.sleep(1)
            base = self.suite_command(deployed, root)
            image_index = base.index("--entrypoint")
            command = (
                base[:image_index]
                + ["--env", "DATABASE_URL", "--env", "GUARDIAN_AUTH_MODE=judge"]
                + base[image_index:]
            )
            child_env = os.environ.copy()
            child_env["DATABASE_URL"] = database_url
            self.command(command + ["apply", "--suite", "/private/suite"], env=child_env)
        finally:
            secret_file.unlink(missing_ok=True)
            try:
                self.command(["docker", "rm", "--force", name])
            except SeedError:
                pass


def main():
    os.umask(0o077)
    try:
        config = Config.from_env(os.environ)
        execute(config, Cloud(config))
    except SeedError as error:
        print(f"UAT seed stopped: {error}", file=sys.stderr)
        return 1
    except Exception:
        # Never emit raw JSON, URLs, credentials, child stderr, or a traceback.
        print(
            "UAT seed stopped. Private archive is retained if persistence completed; "
            "inspect configuration and resume the same batch.",
            file=sys.stderr,
        )
        return 1
    print(
        "UAT suite applied. Retrieve the original private GCS archive "
        "to publish its guide and handouts."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
