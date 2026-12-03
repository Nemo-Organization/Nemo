"""Local regressions: no Google Cloud or database access."""

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE = Path(__file__).resolve().parents[1] / "seed_uat.py"
spec = importlib.util.spec_from_file_location("seed_uat", MODULE)
seed = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = seed
if MODULE.exists():
    spec.loader.exec_module(seed)


def environment(**updates):
    values = {
        "GITHUB_REF": "refs/heads/master",
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GCP_PROJECT_ID": "guardian-test",
        "GCP_REGION": "asia-southeast1",
        "GCP_SERVICE": "guardian",
        "GCP_ARTIFACT_REPOSITORY": "guardian",
        "GCP_WORKLOAD_IDENTITY_PROVIDER": (
            "projects/123456789/locations/global/workloadIdentityPools/github/providers/github"
        ),
        "GCP_SEED_SERVICE_ACCOUNT": "guardian-seed@guardian-test.iam.gserviceaccount.com",
        "GCP_CLOUD_SQL_CONNECTION": "guardian-test:asia-southeast1:guardian",
        "GCP_PROVISIONING_DB_SECRET": "provision-db:7",
        "GCP_UAT_BUCKET": "guardian-private-uat",
        "GCP_SQL_PROXY_IMAGE": "gcr.io/cloud-sql-connectors/cloud-sql-proxy:2.20.0@sha256:"
        + "b" * 64,
        "SEED_ACTION": "new",
        "SEED_BATCH": "judge-2026",
        "SEED_EXPIRES_AT": "2099-12-31T23:00:00+07:00",
    }
    values.update(updates)
    return values


def release():
    return seed.Release(
        "guardian-rev",
        "a" * 40,
        "asia-southeast1-docker.pkg.dev/guardian-test/guardian/api@sha256:" + "c" * 64,
        "https://guardian.example.run.app",
    )


def serving_metadata(origin="https://guardian.example.run.app"):
    return (
        {
            "status": {
                "url": "https://guardian.example.run.app",
                "traffic": [{"revisionName": "guardian-rev", "percent": 100}],
            }
        },
        {
            "metadata": {"name": "guardian-rev", "labels": {"guardian-source-sha": "a" * 40}},
            "status": {"conditions": [{"type": "Ready", "status": "True"}]},
            "spec": {
                "containers": [
                    {
                        "name": "api",
                        "image": release().image,
                        "env": [
                            {"name": "PUBLIC_APP_ORIGIN", "value": origin},
                            {"name": "GUARDIAN_AUTH_MODE", "value": "judge"},
                        ],
                    }
                ]
            },
        },
    )


class FakeCloud:
    def __init__(self, fail_upload=False, fail_apply=False):
        self.events = []
        self.archive = None
        self.fail_upload, self.fail_apply = fail_upload, fail_apply

    def discover(self):
        return release()

    def preflight(self):
        self.events.append("preflight")

    def prepare_image(self, deployed):
        self.events.append("pull")

    def generate(self, deployed, config, root):
        self.events.append("generate")
        suite = root / "suite"
        suite.mkdir()
        (suite / "suite.json").write_text(
            json.dumps({"batch_name": config.batch, "expires_at": config.expiry})
        )
        for scenario in ("refund", "correction", "evidence"):
            workspaces = [
                {
                    "workspace_index": i,
                    "accounts": [
                        {
                            "actor": actor,
                            "username": f"{scenario}-{i}-{actor}",
                            "password": "private-password",
                        }
                        for actor in ("LINH", "AN", "BINH", "MAI", "SHOP", "OPS")
                    ],
                }
                for i in range(1, 11)
            ]
            (suite / f"{scenario}.json").write_text(json.dumps({"workspaces": workspaces}))
        for i in range(1, 11):
            (suite / f"judge-{i:02}.json").write_text("{}")

    def upload(self, config, path):
        self.events.append("upload")
        if self.fail_upload:
            raise seed.SeedError("archive creation failed")
        if self.archive is not None:
            raise seed.SeedError("duplicate archive")
        self.archive = path.read_bytes()

    def download(self, config, path):
        self.events.append("download")
        path.write_bytes(self.archive)

    def apply(self, deployed, config, root):
        self.events.append("apply")
        if self.fail_apply:
            raise seed.SeedError("database apply failed")


class SeedTests(unittest.TestCase):
    def test_config_rejects_untrusted_dispatch_and_unsafe_values(self):
        for updates in (
            {"GITHUB_REF": "refs/heads/dev"},
            {"GITHUB_EVENT_NAME": "push"},
            {"SEED_BATCH": "../escape"},
            {"SEED_BATCH": "x" * 40},
            {"SEED_EXPIRES_AT": "2099-01-01T00:00:00"},
            {"SEED_EXPIRES_AT": "2001-01-01T00:00:00+00:00"},
            {"GCP_PROVISIONING_DB_SECRET": "provision-db:latest"},
            {"GCP_SQL_PROXY_IMAGE": "gcr.io/cloud-sql-connectors/cloud-sql-proxy:latest"},
            {"GCP_SEED_SERVICE_ACCOUNT": "seed@other-project.iam.gserviceaccount.com"},
            {"GCP_CLOUD_SQL_CONNECTION": "other:asia-southeast1:db"},
            {"GCP_WORKLOAD_IDENTITY_PROVIDER": "bad-provider"},
            {"GCP_PUBLIC_APP_ORIGIN": "https://*.example.com"},
            {"GCP_DATABASE_NAME": "host=evil"},
            {"SEED_ACTION": "resume", "SEED_EXPIRES_AT": "2099-01-01T00:00:00Z"},
        ):
            with self.subTest(updates=updates), self.assertRaises(seed.SeedError):
                seed.Config.from_env(environment(**updates))

    def test_serving_revision_requires_single_full_traffic_digest_and_source(self):
        config = seed.Config.from_env(environment())
        service, revision = serving_metadata()
        actual = seed.parse_release(config, service, revision)
        self.assertEqual(actual.revision, "guardian-rev")
        self.assertEqual(actual.source, "a" * 40)
        self.assertEqual(actual.image, release().image)
        for replacement in (
            [
                {"revisionName": "guardian-rev", "percent": 50},
                {"revisionName": "old", "percent": 50},
            ],
            [],
        ):
            service["status"]["traffic"] = replacement
            with self.assertRaises(seed.SeedError):
                seed.parse_release(config, service, revision)
        service["status"]["traffic"] = [{"revisionName": "guardian-rev", "percent": 100}]
        revision["spec"]["containers"][0]["image"] = "api:latest"
        with self.assertRaises(seed.SeedError):
            seed.parse_release(config, service, revision)

    def test_seed_uses_serving_custom_origin_after_repository_override_is_cleared(self):
        service, revision = serving_metadata("https://guardian.example.com")
        for override in ("", "https://guardian.example.com/"):
            with self.subTest(override=override):
                config = seed.Config.from_env(environment(GCP_PUBLIC_APP_ORIGIN=override))
                deployed = seed.parse_release(config, service, revision)
                self.assertEqual(deployed.origin, "https://guardian.example.com")

    def test_seed_rejects_repository_override_changed_without_deploying_it(self):
        service, revision = serving_metadata("https://guardian.example.com")
        config = seed.Config.from_env(
            environment(GCP_PUBLIC_APP_ORIGIN="https://replacement.example.com")
        )
        with self.assertRaises(seed.SeedError):
            seed.parse_release(config, service, revision)

    def test_seed_rejects_missing_demo_or_nonliteral_serving_bootstrap_configuration(self):
        for env in (
            [],
            [{"name": "PUBLIC_APP_ORIGIN", "value": "https://guardian.example.com"}],
            [{"name": "GUARDIAN_AUTH_MODE", "value": "judge"}],
            [
                {"name": "PUBLIC_APP_ORIGIN", "value": "https://guardian.example.com"},
                {"name": "GUARDIAN_AUTH_MODE", "value": "demo"},
            ],
            [
                {"name": "PUBLIC_APP_ORIGIN", "value": "http://localhost:3000"},
                {"name": "GUARDIAN_AUTH_MODE", "value": "judge"},
            ],
            [
                {"name": "PUBLIC_APP_ORIGIN", "valueFrom": {"secretKeyRef": {"name": "origin"}}},
                {"name": "GUARDIAN_AUTH_MODE", "value": "judge"},
            ],
            [
                {"name": "PUBLIC_APP_ORIGIN", "value": "https://guardian.example.com"},
                {"name": "GUARDIAN_AUTH_MODE", "value": "judge"},
                {"name": "GUARDIAN_AUTH_MODE", "value": "demo"},
            ],
        ):
            with self.subTest(env=env), self.assertRaises(seed.SeedError):
                service, revision = serving_metadata()
                revision["spec"]["containers"][0]["env"] = env
                # A repository override cannot repair an unconfigured serving API.
                config = seed.Config.from_env(
                    environment(GCP_PUBLIC_APP_ORIGIN="https://guardian.example.com")
                )
                seed.parse_release(config, service, revision)

    def test_database_rewrite_keeps_encoded_credentials_but_requires_exact_sql_socket(self):
        original = "postgresql+psycopg://seed:p%40ss%3Aword@/guardian?host=%2Fcloudsql%2Fguardian-test%3Aasia-southeast1%3Aguardian&sslmode=disable"
        rewritten = seed.proxy_database_url(original, "guardian-test:asia-southeast1:guardian")
        self.assertEqual(
            rewritten,
            "postgresql+psycopg://seed:p%40ss%3Aword@127.0.0.1:15432/guardian?sslmode=disable",
        )
        for value in (
            original.replace("guardian-test%3A", "other%3A"),
            original + "&host=evil",
            original.replace("@/", "@evil/"),
        ):
            with self.assertRaises(seed.SeedError) as error:
                seed.proxy_database_url(value, "guardian-test:asia-southeast1:guardian")
            self.assertNotIn("p%40ss", str(error.exception))

    def test_database_proxy_disables_local_tls_and_preserves_encoded_credentials(self):
        base = (
            "postgresql+psycopg://seed:p%40ss%3Aword%2F%25@/guardian?"
            "host=%2Fcloudsql%2Fguardian-test%3Aasia-southeast1%3Aguardian"
        )
        for suffix in ("", "&sslmode=require", "&sslmode=verify-full", "&sslmode=prefer"):
            with self.subTest(suffix=suffix):
                rewritten = seed.proxy_database_url(
                    base + suffix + "&connect_timeout=10&application_name=guardian-seed",
                    "guardian-test:asia-southeast1:guardian",
                )
                self.assertEqual(
                    rewritten,
                    "postgresql+psycopg://seed:p%40ss%3Aword%2F%25@127.0.0.1:15432/guardian?"
                    "connect_timeout=10&application_name=guardian-seed&sslmode=disable",
                )

    def test_database_proxy_requires_configured_database_on_exact_sql_instance(self):
        base = (
            "postgresql+psycopg://seed:p%40ss%3Aword@/otherdb?"
            "host=%2Fcloudsql%2Fguardian-test%3Aasia-southeast1%3Aguardian"
        )
        with self.assertRaises(seed.SeedError):
            seed.proxy_database_url(base, "guardian-test:asia-southeast1:guardian")
        config = seed.Config.from_env(environment(GCP_DATABASE_NAME="otherdb"))
        self.assertEqual(config.database, "otherdb")
        self.assertEqual(
            seed.proxy_database_url(
                base, "guardian-test:asia-southeast1:guardian", database=config.database
            ),
            "postgresql+psycopg://seed:p%40ss%3Aword@127.0.0.1:15432/otherdb?sslmode=disable",
        )
        encoded = base.replace("/otherdb?", "/%6Ftherdb?")
        self.assertIn(
            "@127.0.0.1:15432/%6Ftherdb?sslmode=disable",
            seed.proxy_database_url(
                encoded, "guardian-test:asia-southeast1:guardian", database=config.database
            ),
        )

    def test_new_persists_archive_before_apply_and_keeps_it_on_failure(self):
        cloud = FakeCloud(fail_apply=True)
        with self.assertRaises(seed.SeedError):
            seed.execute(
                seed.Config.from_env(environment()), cloud, template="{{MAIN_REFUND.LINH.password}}"
            )
        self.assertLess(cloud.events.index("upload"), cloud.events.index("apply"))
        self.assertIsNotNone(cloud.archive)
        blocked = FakeCloud(fail_upload=True)
        with self.assertRaises(seed.SeedError):
            seed.execute(
                seed.Config.from_env(environment()),
                blocked,
                template="{{MAIN_REFUND.LINH.password}}",
            )
        self.assertNotIn("apply", blocked.events)

    def test_resume_uses_original_archive_and_never_generates(self):
        cloud = FakeCloud()
        seed.execute(
            seed.Config.from_env(environment()), cloud, template="{{MAIN_REFUND.LINH.password}}"
        )
        original = cloud.archive
        cloud.events.clear()
        seed.execute(
            seed.Config.from_env(environment(SEED_ACTION="resume", SEED_EXPIRES_AT="")),
            cloud,
            template="THIS TEMPLATE MUST NOT BE USED ON RESUME",
        )
        self.assertEqual(cloud.archive, original)
        self.assertEqual(cloud.events, ["preflight", "download", "pull", "apply"])

    def test_resume_rejects_different_serving_api_or_source_before_apply(self):
        cloud = FakeCloud()
        seed.execute(
            seed.Config.from_env(environment()), cloud, template="{{MAIN_REFUND.LINH.password}}"
        )
        cloud.events.clear()
        current = release()
        cloud.discover = lambda: seed.Release(
            current.revision, "d" * 40, current.image, current.origin
        )
        with self.assertRaises(seed.SeedError):
            seed.execute(
                seed.Config.from_env(environment(SEED_ACTION="resume", SEED_EXPIRES_AT="")), cloud
            )
        self.assertNotIn("apply", cloud.events)

    def test_resume_rejects_changed_database_target_before_apply(self):
        cloud = FakeCloud()
        seed.execute(
            seed.Config.from_env(environment()), cloud, template="{{MAIN_REFUND.LINH.password}}"
        )
        cloud.events.clear()
        with self.assertRaises(seed.SeedError):
            seed.execute(
                seed.Config.from_env(
                    environment(SEED_ACTION="resume", SEED_EXPIRES_AT="", GCP_DATABASE_NAME="other")
                ),
                cloud,
            )
        self.assertNotIn("apply", cloud.events)

    def test_extraction_rejects_traversal_and_symlinks(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            for name, kind in (
                ("../escaped", tarfile.REGTYPE),
                ("suite/refund.json", tarfile.SYMTYPE),
            ):
                archive = base / "bad.tar.gz"
                with tarfile.open(archive, "w:gz") as tar:
                    member = tarfile.TarInfo(name)
                    member.type = kind
                    member.linkname = "/etc/passwd"
                    tar.addfile(member)
                with self.assertRaises(seed.SeedError):
                    seed.extract_archive(archive, base / ("out-" + str(kind)))
            self.assertFalse((base.parent / "escaped").exists())

    def test_command_failure_never_exposes_child_output_or_environment(self):
        def fail(*args, **kwargs):
            raise subprocess.CalledProcessError(
                1, args[0], output="secret-password", stderr="secret-password"
            )

        with self.assertRaises(seed.SeedError) as caught:
            seed.run_command(
                ["docker", "run", "--env", "DATABASE_URL"],
                env={"DATABASE_URL": "secret-password"},
                call=fail,
            )
        self.assertNotIn("secret-password", str(caught.exception))

    def test_database_query_cannot_override_verified_target_with_conninfo(self):
        base = "postgresql+psycopg://seed:private-password@/guardian?host=%2Fcloudsql%2Fguardian-test%3Aasia-southeast1%3Aguardian"
        for suffix in (
            "&dbname=postgresql%3A%2F%2Fevil%2Fdb",
            "&user=someone",
            "&password=override",
            "&sslmode=disable&sslmode=require",
        ):
            with self.subTest(suffix=suffix), self.assertRaises(seed.SeedError):
                seed.proxy_database_url(base + suffix, "guardian-test:asia-southeast1:guardian")
        for database in ("postgresql://evil/db", "host%3Devil", "db/other"):
            with self.subTest(database=database), self.assertRaises(seed.SeedError):
                seed.proxy_database_url(
                    base.replace("/guardian?", "/" + database + "?"),
                    "guardian-test:asia-southeast1:guardian",
                )

    def test_full_current_guide_renders_all_51_pairs_with_approved_context_allocation(self):
        cloud = FakeCloud()
        seed.execute(seed.Config.from_env(environment()), cloud)
        with tarfile.open(fileobj=io.BytesIO(cloud.archive), mode="r:gz") as archive:
            guide = archive.extractfile("uat-guide.md").read().decode("utf-8")
        self.assertNotIn("{{", guide)
        self.assertEqual(guide.count("Password: private-password"), 51)
        for value in (
            "refund-10-OPS",
            "refund-7-LINH",
            "refund-2-AN",
            "refund-3-SHOP",
            "refund-4-BINH",
            "refund-5-BINH",
            "refund-6-BINH",
            "correction-1-OPS",
            "evidence-1-LINH",
            "/vi/sign-in",
        ):
            self.assertIn(value, guide)

    def test_duplicate_new_batch_never_applies_or_replaces_original(self):
        cloud = FakeCloud()
        config = seed.Config.from_env(environment())
        seed.execute(config, cloud, template="{{MAIN_REFUND.LINH.password}}")
        original = cloud.archive
        cloud.events.clear()
        with self.assertRaises(seed.SeedError):
            seed.execute(config, cloud, template="{{MAIN_REFUND.LINH.password}}")
        self.assertEqual(cloud.archive, original)
        self.assertNotIn("apply", cloud.events)

    def test_upload_is_create_only_at_batch_object_path(self):
        config = seed.Config.from_env(environment())
        commands = []
        cloud = seed.Cloud(config, lambda args: commands.append(args) or "")
        cloud.upload(config, Path("/private/archive.tar.gz"))
        self.assertEqual(
            commands,
            [
                [
                    "gcloud",
                    "storage",
                    "cp",
                    str(Path("/private/archive.tar.gz")),
                    "gs://guardian-private-uat/uat/judge-2026.tar.gz",
                    "--if-generation-match=0",
                    "--project",
                    "guardian-test",
                    "--quiet",
                ]
            ],
        )

    def test_private_bucket_preflight_rejects_public_or_acl_based_bucket(self):
        config = seed.Config.from_env(environment())
        with tempfile.TemporaryDirectory() as temp:
            credentials = Path(temp) / "wif.json"
            credentials.write_text("{}")
            with patch.dict(os.environ, {"GOOGLE_APPLICATION_CREDENTIALS": str(credentials)}):
                for metadata in (
                    {"uniform_bucket_level_access": False, "public_access_prevention": "enforced"},
                    {"uniform_bucket_level_access": True, "public_access_prevention": "inherited"},
                    {},
                ):
                    with self.subTest(metadata=metadata), self.assertRaises(seed.SeedError):
                        seed.Cloud(
                            config, lambda args, metadata=metadata: json.dumps(metadata)
                        ).preflight()
                seed.Cloud(
                    config,
                    lambda args: json.dumps(
                        {
                            "uniform_bucket_level_access": True,
                            "public_access_prevention": "enforced",
                        }
                    ),
                ).preflight()

    def test_resume_rejects_modified_credentials_even_with_matching_source(self):
        cloud = FakeCloud()
        seed.execute(
            seed.Config.from_env(environment()), cloud, template="{{MAIN_REFUND.LINH.password}}"
        )
        buffer = io.BytesIO()
        with (
            tarfile.open(fileobj=io.BytesIO(cloud.archive), mode="r:gz") as original,
            tarfile.open(fileobj=buffer, mode="w:gz") as changed,
        ):
            for member in original.getmembers():
                data = original.extractfile(member).read()
                if member.name == "suite/refund.json":
                    data = data.replace(b"private-password", b"changed-password")
                info = tarfile.TarInfo(member.name)
                info.size = len(data)
                changed.addfile(info, io.BytesIO(data))
        cloud.archive = buffer.getvalue()
        cloud.events.clear()
        with self.assertRaises(seed.SeedError):
            seed.execute(
                seed.Config.from_env(environment(SEED_ACTION="resume", SEED_EXPIRES_AT="")), cloud
            )
        self.assertNotIn("apply", cloud.events)

    def test_proxy_and_apply_commands_mount_wif_readonly_and_never_pass_database_value(self):
        config = seed.Config.from_env(environment())
        calls = []
        original = "postgresql+psycopg://seed:private-password@/guardian?host=%2Fcloudsql%2Fguardian-test%3Aasia-southeast1%3Aguardian"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            credentials = root / "wif.json"
            credentials.write_text("{}")

            def command(args, **kwargs):
                calls.append((args, kwargs))
                if args[:4] == ["gcloud", "secrets", "versions", "access"]:
                    Path(args[args.index("--out-file") + 1]).write_text(original)
                return ""

            with (
                patch.dict(os.environ, {"GOOGLE_APPLICATION_CREDENTIALS": str(credentials)}),
                patch.object(seed.os, "getuid", return_value=1001, create=True),
                patch.object(seed.os, "getgid", return_value=1001, create=True),
                patch.object(
                    seed.socket, "create_connection", return_value=contextlib.nullcontext()
                ),
            ):
                seed.Cloud(config, command).apply(release(), config, root)
            proxy = next(args for args, _ in calls if "--detach" in args)
            self.assertIn(
                "type=bind,source="
                + str(credentials.resolve())
                + ",target=/wif/credentials.json,readonly",
                proxy,
            )
            self.assertIn("GOOGLE_APPLICATION_CREDENTIALS=/wif/credentials.json", proxy)
            self.assertEqual(proxy[proxy.index("--address") + 1], "127.0.0.1")
            apply, options = next(
                (args, kwargs) for args, kwargs in calls if "app.provision_judge_suite" in args
            )
            self.assertIn("DATABASE_URL", apply)
            self.assertIn(release().image, apply)
            self.assertIn("127.0.0.1:15432", options["env"]["DATABASE_URL"])
            self.assertNotIn("private-password", str([args for args, _ in calls]))
            self.assertFalse((root / "provisioning-db-url").exists())


if __name__ == "__main__":
    unittest.main()
