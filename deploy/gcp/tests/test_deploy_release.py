import importlib.util
import io
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).parents[1] / "deploy_release.py"


def fixture_env():
    return {
        "GITHUB_REF": "refs/heads/master",
        "GITHUB_EVENT_NAME": "push",
        "GITHUB_SHA": "a" * 40,
        "GCP_PROJECT_ID": "guardian-demo",
        "GCP_REGION": "asia-southeast1",
        "GCP_SERVICE": "guardian",
        "GCP_ARTIFACT_REPOSITORY": "guardian",
        "GCP_CLOUD_SQL_CONNECTION": "guardian-demo:asia-southeast1:guardian-judge",
        "GCP_WORKLOAD_IDENTITY_PROVIDER": (
            "projects/123/locations/global/workloadIdentityPools/github/providers/github"
        ),
        "GCP_DEPLOY_SERVICE_ACCOUNT": "guardian-deploy@guardian-demo.iam.gserviceaccount.com",
        "GCP_RUNTIME_SERVICE_ACCOUNT": "guardian-app@guardian-demo.iam.gserviceaccount.com",
        "GCP_MIGRATION_SERVICE_ACCOUNT": "guardian-migrate@guardian-demo.iam.gserviceaccount.com",
        "GCP_MIGRATION_DB_SECRET": "migration-db:1",
        "GCP_RUNTIME_DB_SECRET": "runtime-db:2",
        "GCP_API_ENV_JSON": json.dumps(
            {
                "AI_PROVIDER": "bedrock_proxy",
                "AI_MODEL": "model",
                "AI_PROXY_URL": "https://provider.example/api",
                "EVIDENCE_BUCKET": "guardian-evidence",
                "EVIDENCE_S3_ENDPOINT": "https://storage.googleapis.com",
                "EVIDENCE_S3_REGION": "auto",
            }
        ),
        "GCP_API_SECRETS_JSON": json.dumps(
            {
                "AI_API_KEY": "ai-key:3",
                "EVIDENCE_S3_ACCESS_KEY_ID": "storage-id:4",
                "EVIDENCE_S3_SECRET_ACCESS_KEY": "storage-key:5",
            }
        ),
    }


class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not SCRIPT.exists():
            return
        spec = importlib.util.spec_from_file_location("deploy_release", SCRIPT)
        cls.subject = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = cls.subject
        spec.loader.exec_module(cls.subject)

    def subject_or_fail(self):
        self.assertTrue(SCRIPT.exists(), "Release orchestrator has not been implemented")
        return self.subject

    def test_invalid_config_fails_before_cloud_work(self):
        subject = self.subject_or_fail()
        for changes in (
            {"GCP_PROJECT_ID": ""},
            {"GITHUB_REF": "refs/heads/dev"},
            {"GITHUB_EVENT_NAME": "pull_request"},
            {"GCP_RUNTIME_DB_SECRET": "db:latest"},
            {"GCP_CLOUD_SQL_CONNECTION": "other-project:asia-southeast1:db"},
            {"GCP_RUNTIME_SERVICE_ACCOUNT": "app@other-project.iam.gserviceaccount.com"},
            {"GCP_API_ENV_JSON": '{"GUARDIAN_AUTH_MODE":"demo"}'},
            {"GCP_API_SECRETS_JSON": '{"AI_API_KEY":"raw-secret-value"}'},
            {"GCP_API_ENV_JSON": "{}"},
            {"GCP_PUBLIC_APP_ORIGIN": "https://app.example/path"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                subject.ReleaseConfig.from_env({**fixture_env(), **changes})

    def test_service_uses_same_release_digests_fixed_auth_and_no_web_db_secret(self):
        subject = self.subject_or_fail()
        cfg = subject.ReleaseConfig.from_env(fixture_env())
        base = "asia-southeast1-docker.pkg.dev/guardian-demo/guardian"
        doc = subject.render_service(
            cfg,
            f"{base}/api@sha256:{'1' * 64}",
            f"{base}/web@sha256:{'2' * 64}",
            "https://guardian.example",
        )
        template = doc["spec"]["template"]
        self.assertEqual(template["metadata"]["labels"]["guardian-source-sha"], "a" * 40)
        self.assertEqual(
            json.loads(
                template["metadata"]["annotations"]["run.googleapis.com/container-dependencies"]
            ),
            {"web": ["api"]},
        )
        self.assertEqual(template["spec"]["containerConcurrency"], 10)
        web, api = template["spec"]["containers"]
        self.assertEqual(web["name"], "web")
        self.assertEqual(web["ports"], [{"containerPort": 8080}])
        self.assertNotIn("env", web)
        env = {e["name"]: e for e in api["env"]}
        self.assertEqual(env["GUARDIAN_AUTH_MODE"]["value"], "judge")
        self.assertEqual(env["PORT"]["value"], "8081")
        self.assertEqual(env["PUBLIC_APP_ORIGIN"]["value"], "https://guardian.example")
        self.assertEqual(
            env["DATABASE_URL"]["valueFrom"]["secretKeyRef"], {"name": "runtime-db", "key": "2"}
        )
        self.assertEqual(api["startupProbe"]["httpGet"], {"path": "/api/v1/health", "port": 8081})
        with self.assertRaises(ValueError):
            subject.render_service(
                cfg, f"{base}/api:latest", f"{base}/web:latest", "https://guardian.example"
            )

    def test_migration_failure_does_not_replace_service(self):
        subject = self.subject_or_fail()
        cfg = subject.ReleaseConfig.from_env(fixture_env())
        calls = []

        def run(args):
            calls.append(args)
            if args[1:4] == ["run", "services", "describe"]:
                return json.dumps({"status": {"url": "https://guardian.example"}})
            if args[:3] == ["docker", "inspect", "--format"]:
                return json.dumps([f"{args[-1].split(':')[0]}@sha256:{'1' * 64}"])
            if args[1:4] == ["run", "jobs", "execute"]:
                raise RuntimeError("migration failed")
            return ""

        with self.assertRaises(RuntimeError):
            subject.deploy(
                cfg, run=run, smoke=lambda _: self.fail("smoke ran after migration failure")
            )
        self.assertFalse(any(c[1:4] == ["run", "services", "replace"] for c in calls))
        execute = next(c for c in calls if c[1:4] == ["run", "jobs", "execute"])
        self.assertIn("--wait", execute)

    def test_success_upgrades_before_deploy_without_seed_or_downgrade(self):
        subject = self.subject_or_fail()
        cfg = subject.ReleaseConfig.from_env(fixture_env())
        calls, manifests, smoked = [], [], []

        def run(args):
            calls.append(args)
            if args[1:4] == ["run", "services", "describe"]:
                return json.dumps({"status": {"url": "https://guardian.example"}})
            if args[:3] == ["docker", "inspect", "--format"]:
                return json.dumps([f"{args[-1].split(':')[0]}@sha256:{'1' * 64}"])
            if args[1:4] == ["run", "services", "replace"]:
                manifests.append(json.loads(Path(args[4]).read_text()))
            return ""

        subject.deploy(cfg, run=run, smoke=smoked.append)
        self.assertEqual(smoked, ["https://guardian.example"])
        self.assertEqual(len(manifests), 1)
        migrate = next(i for i, c in enumerate(calls) if c[1:4] == ["run", "jobs", "execute"])
        release = next(i for i, c in enumerate(calls) if c[1:4] == ["run", "services", "replace"])
        self.assertLess(migrate, release)
        all_args = " ".join(" ".join(c) for c in calls)
        self.assertIn('"-m", "alembic", "upgrade", "head"', all_args)
        for forbidden in ("downgrade", "provision_judge", "DROP SCHEMA", "--allow-unauthenticated"):
            self.assertNotIn(forbidden, all_args)

    def test_proxy_urls_cannot_contain_credentials_or_query_secrets(self):
        subject = self.subject_or_fail()
        for url in (
            "http://provider.example",
            "https://user:password@provider.example",
            "https://provider.example?api_key=secret",
        ):
            env = fixture_env()
            settings = json.loads(env["GCP_API_ENV_JSON"])
            settings["AI_PROXY_URL"] = url
            env["GCP_API_ENV_JSON"] = json.dumps(settings)
            with self.subTest(url=url), self.assertRaises(ValueError):
                subject.ReleaseConfig.from_env(env)

    def test_hold_ttl_seconds_override_is_allowed_in_api_env_json(self):
        subject = self.subject_or_fail()
        env = fixture_env()
        settings = json.loads(env["GCP_API_ENV_JSON"])
        settings["HOLD_TTL_SECONDS"] = "10800"
        env["GCP_API_ENV_JSON"] = json.dumps(settings)
        cfg = subject.ReleaseConfig.from_env(env)
        self.assertEqual(cfg.api_env["HOLD_TTL_SECONDS"], "10800")

    def test_release_image_config_failure_stops_before_database_job(self):
        subject = self.subject_or_fail()
        cfg = subject.ReleaseConfig.from_env(fixture_env())
        calls = []

        def run(args):
            calls.append(args)
            if args[1:4] == ["run", "services", "describe"]:
                return json.dumps({"status": {"url": "https://guardian.example"}})
            if args[:3] == ["docker", "inspect", "--format"]:
                return json.dumps([f"{args[-1].split(':')[0]}@sha256:{'1' * 64}"])
            if args[:2] == ["docker", "run"]:
                raise RuntimeError("release image settings rejected")
            return ""

        with self.assertRaises(RuntimeError):
            subject.deploy(cfg, run=run, smoke=lambda _: None)
        self.assertFalse(any(c[1:3] == ["run", "jobs"] for c in calls))

    def test_release_config_preflight_uses_actual_backend_settings(self):
        subject = self.subject_or_fail()
        sys.path.insert(0, str(Path(__file__).parents[3] / "Backend"))
        try:
            for value in ("garbage", "0", "11"):
                with (
                    self.subTest(value=value),
                    patch.dict(os.environ, {"AI_MAX_MODEL_REQUESTS": value}, clear=True),
                    self.assertRaises(SystemExit) as failure,
                ):
                    exec(subject.CONFIG_PREFLIGHT, {})
                self.assertEqual(failure.exception.code, "Invalid release API settings.")
            with patch.dict(os.environ, {"AI_MAX_MODEL_REQUESTS": "3"}, clear=True):
                exec(subject.CONFIG_PREFLIGHT, {})
        finally:
            sys.path.pop(0)

    def test_database_guard_blocks_wrong_targets_before_migration_or_startup(self):
        subject = self.subject_or_fail()
        cfg = subject.ReleaseConfig.from_env(fixture_env())
        # Import before mocking subprocess: Windows platform discovery invokes it.
        importlib.import_module("sqlalchemy.engine")
        valid = "postgresql+psycopg://guardian:a%40b%25c@/guardian?host=/cloudsql/" + cfg.connection
        invalid = (
            valid.replace("@/guardian", "@neon.example/guardian"),
            valid.replace("/guardian?", "/other?"),
            valid.replace(cfg.connection, "other-project:us-central1:wrong"),
            valid + "&host=/cloudsql/other",
            valid + "&service=other",
            valid.replace("/guardian?", "/host%3Dother?"),
            valid.replace("postgresql+psycopg", "postgresql"),
        )
        for action in ("migrate", "serve"):
            for value in invalid:
                with (
                    self.subTest(action=action, value=value),
                    patch.dict(os.environ, {"DATABASE_URL": value}, clear=True),
                    patch("subprocess.run") as migrated,
                    patch("runpy.run_module") as started,
                ):
                    with self.assertRaises(SystemExit):
                        exec(subject.database_command(cfg, action), {})
                    migrated.assert_not_called()
                    started.assert_not_called()
            with (
                patch.dict(os.environ, {"DATABASE_URL": valid}, clear=True),
                patch("subprocess.run") as migrated,
                patch("runpy.run_module") as started,
            ):
                exec(subject.database_command(cfg, action), {})
                if action == "migrate":
                    self.assertEqual(
                        migrated.call_args.args[0][-4:], ["-m", "alembic", "upgrade", "head"]
                    )
                    started.assert_not_called()
                else:
                    started.assert_called_once_with("app", run_name="__main__")
                    migrated.assert_not_called()

    def test_http_smoke_accepts_actual_server_rendered_sign_in_shell(self):
        subject = self.subject_or_fail()

        class Response(io.BytesIO):
            status = 200

        def response(url, **kwargs):
            if url.endswith("/health"):
                return Response(b'{"status":"ok"}')
            if url.endswith("/auth/mode"):
                return Response(b'{"mode":"judge"}')
            # Judge form appears only after client-side auth-mode fetching.
            return Response(
                '<html lang="vi"><title>Đăng nhập | Nemo Guardian</title>'
                '<script src="/_next/static/chunks/app.js"></script></html>'.encode()
            )

        with (
            patch.object(subject.urllib.request, "build_opener") as opener,
            patch.object(subject.time, "sleep"),
        ):
            opener.return_value.open.side_effect = response
            subject.smoke("https://guardian.example")


if __name__ == "__main__":
    unittest.main()
