"""Release one tested master SHA. Secret values never pass through this process."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import tempfile
import textwrap
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

ENV_KEYS = frozenset(
    """AI_PROVIDER AI_MODEL AI_CUSTOMER_MODEL AI_OPS_MODEL AI_PROXY_URL
AI_TIMEOUT_SECONDS AI_MAX_MODEL_REQUESTS AI_OPS_MAX_MODEL_REQUESTS AI_MAX_TOOL_CALLS
AI_MAX_OUTPUT_TOKENS AI_OCR_ENABLED AI_OCR_LANG AI_DAILY_GLOBAL_LIMIT BEDROCK_REGION
EVIDENCE_BUCKET EVIDENCE_S3_ENDPOINT EVIDENCE_S3_REGION HOLD_TTL_SECONDS""".split()
)
SECRET_KEYS = frozenset(
    """AI_API_KEY BEDROCK_ACCESS_KEY_ID BEDROCK_SECRET_ACCESS_KEY
BEDROCK_SESSION_TOKEN EVIDENCE_S3_ACCESS_KEY_ID EVIDENCE_S3_SECRET_ACCESS_KEY""".split()
)
CONFIG_PREFLIGHT = textwrap.dedent("""\
    from app.settings import Settings
    try:
        Settings(_env_file=None)
    except Exception:
        raise SystemExit("Invalid release API settings.") from None
""")


def require(value: str, pattern: str, name: str) -> str:
    if not re.fullmatch(pattern, value):
        raise ValueError(f"Invalid or missing {name}.")
    return value


def https_url(value: str, *, origin: bool = False) -> str:
    try:
        parsed = urlsplit(value)
        _ = parsed.port
    except ValueError:
        raise ValueError("Invalid HTTPS URL configuration.") from None
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or any(c.isspace() for c in value)
        or (origin and parsed.path not in ("", "/"))
    ):
        raise ValueError("An exact HTTPS URL without credentials or query data is required.")
    return value.rstrip("/")


def secret_ref(value: str) -> tuple[str, str]:
    require(value, r"[a-zA-Z0-9_-]{1,255}:[1-9][0-9]*", "pinned Secret Manager reference")
    return tuple(value.split(":"))


def json_map(value: str, keys: frozenset[str]) -> dict[str, str]:
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate JSON configuration key.")
        return result

    try:
        values = json.loads(value, object_pairs_hook=unique)
    except (ValueError, TypeError):
        raise ValueError("Invalid JSON configuration map.") from None
    if not isinstance(values, dict) or any(
        k not in keys or not isinstance(v, str) or not v or "\n" in v or "\r" in v
        for k, v in values.items()
    ):
        raise ValueError("Unsupported, reserved or empty API configuration entry.")
    return values


@dataclass(frozen=True)
class ReleaseConfig:
    project: str
    region: str
    service: str
    repository: str
    connection: str
    runtime_account: str
    migration_account: str
    migration_secret: str
    runtime_secret: str
    sha: str
    public_origin: str
    api_env: dict[str, str]
    api_secrets: dict[str, str]
    database: str = "guardian"

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> ReleaseConfig:
        if env.get("GITHUB_REF") != "refs/heads/master" or env.get("GITHUB_EVENT_NAME") not in (
            "push",
            "workflow_dispatch",
        ):
            raise ValueError("Only a master release can deploy.")

        def get(key, default=""):
            return env.get(key, default)

        project = require(get("GCP_PROJECT_ID"), r"[a-z][a-z0-9-]{4,28}[a-z0-9]", "GCP_PROJECT_ID")
        region = require(get("GCP_REGION", "asia-southeast1"), r"[a-z]+-[a-z]+[0-9]+", "GCP_REGION")
        service = require(
            get("GCP_SERVICE", "guardian"), r"[a-z][a-z0-9-]{0,48}[a-z0-9]|[a-z]", "GCP_SERVICE"
        )
        repository = require(
            get("GCP_ARTIFACT_REPOSITORY", "guardian"),
            r"[a-z][a-z0-9_-]{0,62}",
            "GCP_ARTIFACT_REPOSITORY",
        )
        account_pattern = (
            rf"[a-z][a-z0-9-]{{4,28}}[a-z0-9]@{re.escape(project)}\.iam\.gserviceaccount\.com"
        )
        for key in (
            "GCP_DEPLOY_SERVICE_ACCOUNT",
            "GCP_RUNTIME_SERVICE_ACCOUNT",
            "GCP_MIGRATION_SERVICE_ACCOUNT",
        ):
            require(get(key), account_pattern, key)
        require(
            get("GCP_WORKLOAD_IDENTITY_PROVIDER"),
            r"projects/[0-9]+/locations/global/workloadIdentityPools/[a-zA-Z0-9_-]+/providers/[a-zA-Z0-9_-]+",
            "GCP_WORKLOAD_IDENTITY_PROVIDER",
        )
        connection = require(
            get("GCP_CLOUD_SQL_CONNECTION"),
            rf"{re.escape(project)}:{re.escape(region)}:[a-z][a-z0-9-]+",
            "GCP_CLOUD_SQL_CONNECTION",
        )
        migration_secret, runtime_secret = (
            get("GCP_MIGRATION_DB_SECRET"),
            get("GCP_RUNTIME_DB_SECRET"),
        )
        secret_ref(migration_secret)
        secret_ref(runtime_secret)
        if migration_secret.split(":")[0] == runtime_secret.split(":")[0]:
            raise ValueError("Migration and runtime require separate database secrets.")
        sha = require(get("GITHUB_SHA"), r"[0-9a-f]{40}", "GITHUB_SHA")
        origin = (
            https_url(get("GCP_PUBLIC_APP_ORIGIN"), origin=True)
            if get("GCP_PUBLIC_APP_ORIGIN")
            else ""
        )
        api_env = json_map(get("GCP_API_ENV_JSON", "{}"), ENV_KEYS)
        api_secrets = json_map(get("GCP_API_SECRETS_JSON", "{}"), SECRET_KEYS)
        for value in api_secrets.values():
            secret_ref(value)
        provider = api_env.get("AI_PROVIDER")
        if not api_env.get("AI_MODEL") or provider not in (
            "bedrock_proxy",
            "openai_compatible",
            "bedrock",
        ):
            raise ValueError("Configure a supported production AI provider and model.")
        if provider in ("bedrock_proxy", "openai_compatible"):
            https_url(api_env.get("AI_PROXY_URL", ""))
            if "AI_API_KEY" not in api_secrets:
                raise ValueError("The provider requires an AI_API_KEY secret reference.")
        elif (
            "AI_API_KEY" not in api_secrets
            and not {"BEDROCK_ACCESS_KEY_ID", "BEDROCK_SECRET_ACCESS_KEY"} <= api_secrets.keys()
        ):
            raise ValueError("Bedrock requires configured credential secret references.")
        if (
            not {"EVIDENCE_BUCKET", "EVIDENCE_S3_ENDPOINT", "EVIDENCE_S3_REGION"} <= api_env.keys()
            or not {"EVIDENCE_S3_ACCESS_KEY_ID", "EVIDENCE_S3_SECRET_ACCESS_KEY"}
            <= api_secrets.keys()
        ):
            raise ValueError(
                "Configure the production evidence bucket and credential secret references."
            )
        https_url(api_env["EVIDENCE_S3_ENDPOINT"])
        return cls(
            project,
            region,
            service,
            repository,
            connection,
            get("GCP_RUNTIME_SERVICE_ACCOUNT"),
            get("GCP_MIGRATION_SERVICE_ACCOUNT"),
            migration_secret,
            runtime_secret,
            sha,
            origin,
            api_env,
            api_secrets,
            require(
                get("GCP_DATABASE_NAME", "guardian"), r"[A-Za-z0-9_.-]{1,63}", "GCP_DATABASE_NAME"
            ),
        )

    @property
    def registry(self) -> str:
        return f"{self.region}-docker.pkg.dev/{self.project}/{self.repository}"


def database_command(cfg: ReleaseConfig, action: str) -> str:
    """Validate actual secret targets inside the workload, before any connection."""
    if action not in ("migrate", "serve"):
        raise ValueError("Unsupported database workload action.")
    code = textwrap.dedent(f"""\
        import os
        import re
        import runpy
        import subprocess
        import sys
        from urllib.parse import parse_qsl, urlsplit
        from sqlalchemy.engine import make_url
        try:
            value = os.environ["DATABASE_URL"]
            url = make_url(value)
            parsed = urlsplit(value)
            pairs = parse_qsl(parsed.query, keep_blank_values=True, strict_parsing=True)
            keys = [key for key, _ in pairs]
            valid = (
                url.drivername == "postgresql+psycopg"
                and url.username and url.password and url.host is None and url.port is None
                and url.database == {cfg.database!r}
                and re.fullmatch(r"[A-Za-z0-9_.-]{{1,63}}", url.database)
                and not parsed.fragment and not any(c.isspace() for c in value)
                and len(keys) == len(set(keys))
                and set(keys) <= {{"host", "sslmode", "connect_timeout", "application_name"}}
                and dict(pairs).get("host") == {("/cloudsql/" + cfg.connection)!r}
            )
            if not valid:
                raise ValueError()
        except Exception:
            raise SystemExit("Database target does not match configured Cloud SQL.") from None
    """)
    if action == "migrate":
        code += 'subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)\n'
    else:
        code += 'runpy.run_module("app", run_name="__main__")\n'
    return code


def render_service(cfg: ReleaseConfig, api_image: str, web_image: str, origin: str) -> dict:
    for name, value in (("api", api_image), ("web", web_image)):
        require(
            value,
            rf"{re.escape(cfg.registry)}/{name}@sha256:[0-9a-f]{{64}}",
            "immutable release image",
        )
    values = {
        "PORT": "8081",
        "APP_ENV": "production",
        "GUARDIAN_AUTH_MODE": "judge",
        "PUBLIC_APP_ORIGIN": https_url(origin, origin=True),
        "DB_POOL_SIZE": "3",
        "DB_MAX_OVERFLOW": "2",
        "DB_CONNECT_TIMEOUT": "10",
        **cfg.api_env,
    }
    secret_values = {"DATABASE_URL": cfg.runtime_secret, **cfg.api_secrets}
    env = [{"name": key, "value": value} for key, value in sorted(values.items())]
    for key, value in sorted(secret_values.items()):
        name, version = secret_ref(value)
        env.append({"name": key, "valueFrom": {"secretKeyRef": {"name": name, "key": version}}})
    return {
        "apiVersion": "serving.knative.dev/v1",
        "kind": "Service",
        "metadata": {"name": cfg.service, "labels": {"cloud.googleapis.com/location": cfg.region}},
        "spec": {
            "template": {
                "metadata": {
                    "labels": {"guardian-source-sha": cfg.sha},
                    "annotations": {
                        "autoscaling.knative.dev/maxScale": "2",
                        "run.googleapis.com/execution-environment": "gen2",
                        "run.googleapis.com/cloudsql-instances": cfg.connection,
                        "run.googleapis.com/container-dependencies": json.dumps({"web": ["api"]}),
                    },
                },
                "spec": {
                    "serviceAccountName": cfg.runtime_account,
                    "containerConcurrency": 10,
                    "timeoutSeconds": 60,
                    "containers": [
                        {
                            "name": "web",
                            "image": web_image,
                            "ports": [{"containerPort": 8080}],
                            "resources": {"limits": {"cpu": "1", "memory": "512Mi"}},
                        },
                        {
                            "name": "api",
                            "image": api_image,
                            "command": ["python"],
                            "args": ["-c", database_command(cfg, "serve")],
                            "env": env,
                            "resources": {"limits": {"cpu": "1", "memory": "1Gi"}},
                            "startupProbe": {
                                "httpGet": {"path": "/api/v1/health", "port": 8081},
                                "periodSeconds": 3,
                                "timeoutSeconds": 2,
                                "failureThreshold": 40,
                            },
                        },
                    ],
                },
            },
            "traffic": [{"latestRevision": True, "percent": 100}],
        },
    }


def run_command(args: list[str]) -> str:
    try:
        return subprocess.run(args, check=True, capture_output=True, text=True).stdout
    except subprocess.CalledProcessError:
        raise RuntimeError(
            "A release command failed; inspect the named build/job in GCP. Output was withheld."
        ) from None


def smoke(origin: str) -> None:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for attempt in range(12):
        try:
            for path, expected in (
                ("/api/v1/health", {"status": "ok"}),
                ("/api/v1/auth/mode", {"mode": "judge"}),
            ):
                with opener.open(origin + path, timeout=20) as response:
                    if response.status != 200 or json.load(response) != expected:
                        raise ValueError("Unexpected release health/auth response.")
            with opener.open(origin + "/vi/sign-in", timeout=20) as response:
                html = response.read().decode("utf-8")
                # The judge form mounts after the browser fetches auth mode.
                # An HTTP probe can verify only the actual server-rendered shell.
                if (
                    response.status != 200
                    or "<title>Đăng nhập | Nemo Guardian</title>" not in html
                    or "/_next/static/" not in html
                ):
                    raise ValueError("The judge sign-in page is unavailable.")
            return
        except (urllib.error.URLError, ValueError, TimeoutError):
            if attempt == 11:
                raise RuntimeError(
                    "Release smoke failed; review the new revision before issuing UAT accounts."
                ) from None
            time.sleep(5)


def deploy(cfg: ReleaseConfig, *, run: Callable = run_command, smoke: Callable = smoke) -> dict:
    common = [f"--project={cfg.project}", f"--region={cfg.region}", "--quiet"]
    # A one-time bootstrap service supplies its stable origin and public IAM policy.
    current = json.loads(
        run(["gcloud", "run", "services", "describe", cfg.service, *common, "--format=json"])
    )
    origin = https_url(cfg.public_origin or current.get("status", {}).get("url", ""), origin=True)
    images = {}
    run(["gcloud", "auth", "configure-docker", f"{cfg.region}-docker.pkg.dev", "--quiet"])
    root = Path(__file__).resolve().parents[2]
    for name, context in (("api", "Backend"), ("web", "Frontend")):
        print(f"Building and publishing {name} for {cfg.sha}.", flush=True)
        tag = f"{cfg.registry}/{name}:{cfg.sha}"
        args = [
            "docker",
            "build",
            "--platform=linux/amd64",
            "--label",
            f"org.opencontainers.image.revision={cfg.sha}",
            "-t",
            tag,
        ]
        if name == "web":
            args += [
                "--build-arg",
                "BACKEND_ORIGIN=http://127.0.0.1:8081",
                "--build-arg",
                "NEXT_PUBLIC_API_BASE_URL=/api/v1",
                "--build-arg",
                f"NEXT_PUBLIC_APP_URL={origin}",
            ]
        run([*args, str(root / context)])
        run(["docker", "push", tag])
        digests = json.loads(run(["docker", "inspect", "--format", "{{json .RepoDigests}}", tag]))
        prefix = f"{cfg.registry}/{name}@sha256:"
        matches = [item for item in digests if isinstance(item, str) and item.startswith(prefix)]
        if len(matches) != 1:
            raise RuntimeError("The published image has no unambiguous registry digest.")
        images[name] = matches[0]
    document = render_service(cfg, images["api"], images["web"], origin)
    print("Validating settings inside the release API image before database changes.", flush=True)
    with tempfile.TemporaryDirectory(prefix="guardian-preflight-") as directory:
        env_file = Path(directory) / "api.env"
        env_file.write_text(
            "\n".join(
                f"{item['name']}={item['value']}"
                for item in document["spec"]["template"]["spec"]["containers"][1]["env"]
                if "value" in item
            )
            + "\n",
            encoding="utf-8",
        )
        run(
            [
                "docker",
                "run",
                "--rm",
                "--network=none",
                "--env-file",
                str(env_file),
                "--entrypoint=python",
                images["api"],
                "-c",
                CONFIG_PREFLIGHT,
            ]
        )
    print("Upgrading the database schema with the release API image.", flush=True)
    run(
        [
            "gcloud",
            "run",
            "jobs",
            "deploy",
            f"{cfg.service}-migrate",
            *common,
            f"--image={images['api']}",
            f"--service-account={cfg.migration_account}",
            f"--set-cloudsql-instances={cfg.connection}",
            f"--set-secrets=DATABASE_URL={cfg.migration_secret}",
            "--set-env-vars=APP_ENV=production,DB_POOL_SIZE=1,DB_MAX_OVERFLOW=0",
            "--command=python",
            "--args=^|^-c|" + database_command(cfg, "migrate"),
            "--tasks=1",
            "--parallelism=1",
            "--max-retries=0",
            "--task-timeout=300s",
        ]
    )
    run(["gcloud", "run", "jobs", "execute", f"{cfg.service}-migrate", *common, "--wait"])
    print("Deploying the paired web/API release.", flush=True)
    with tempfile.TemporaryDirectory(prefix="guardian-release-") as directory:
        manifest = Path(directory) / "service.json"
        manifest.write_text(json.dumps(document), encoding="utf-8")
        run(["gcloud", "run", "services", "replace", str(manifest), *common])
    smoke(origin)
    record = {
        "source_sha": cfg.sha,
        "origin": origin,
        "api_image": images["api"],
        "web_image": images["web"],
    }
    print(json.dumps(record), flush=True)
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="validate configuration without cloud calls"
    )
    args = parser.parse_args()
    try:
        cfg = ReleaseConfig.from_env(os.environ)
        if args.check:
            print("Release configuration is valid; no cloud actions executed.")
        else:
            deploy(cfg)
    except (ValueError, RuntimeError, OSError):
        print(
            "Release failed. Check configuration and the GCP build/job/revision. "
            "No seed or reset was requested."
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
