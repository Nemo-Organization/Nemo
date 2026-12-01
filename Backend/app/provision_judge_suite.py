"""Generate and apply ten private judge bundles, with one sandbox per scenario and bundle."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.db import create_database_engine
from app.provision_judges import (
    ACTOR_ORDER,
    apply_manifest,
    external_credential_path,
    generate_manifest,
    read_manifest,
    write_manifest,
)
from app.settings import Settings

BUNDLE_COUNT = 10
SCENARIO_SUFFIXES = {
    "MAIN_REFUND": "refund",
    "FALSE_POSITIVE": "correction",
    "INSUFFICIENT_EVIDENCE": "evidence",
}


def suite_index(batch_name: str, expires_at: str) -> dict[str, Any]:
    return {
        "version": 1,
        "batch_name": batch_name,
        "expires_at": expires_at,
        "scenarios": {
            scenario: {"batch_name": f"{batch_name}-{suffix}", "manifest": f"{suffix}.json"}
            for scenario, suffix in SCENARIO_SUFFIXES.items()
        },
        "bundles": [
            {
                "bundle_index": index,
                "handout": f"judge-{index:02}.json",
                "workspaces": dict.fromkeys(SCENARIO_SUFFIXES, index),
            }
            for index in range(1, BUNDLE_COUNT + 1)
        ],
    }


def _bundle_handout(
    bundle: dict[str, Any], expires_at: str, manifests: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    return {
        "bundle_index": bundle["bundle_index"],
        "expires_at": expires_at,
        "scenarios": {
            scenario: manifests[scenario]["workspaces"][index - 1]
            for scenario, index in bundle["workspaces"].items()
        },
    }


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("Duplicate JSON key.")
    return value


def generate_suite(directory: Path, *, batch_name: str, expires_at: str) -> None:
    directory = external_credential_path(directory)
    index = suite_index(batch_name, expires_at)
    manifests = {
        scenario: generate_manifest(
            batch_name=info["batch_name"],
            count=BUNDLE_COUNT,
            scenario=scenario,
            expires_at=expires_at,
        )
        for scenario, info in index["scenarios"].items()
    }
    index["expires_at"] = manifests["MAIN_REFUND"]["expires_at"]
    directory.mkdir(mode=0o700)
    written: list[Path] = []
    try:
        for scenario, info in index["scenarios"].items():
            written.append(write_manifest(directory / info["manifest"], manifests[scenario]))
        for bundle in index["bundles"]:
            handout = _bundle_handout(bundle, index["expires_at"], manifests)
            written.append(write_manifest(directory / bundle["handout"], handout))
        write_manifest(directory / "suite.json", index)
    except OSError:
        for path in written:
            path.unlink(missing_ok=True)
        directory.rmdir()
        raise


def read_suite(directory: Path) -> list[dict[str, Any]]:
    directory = external_credential_path(directory)
    source = external_credential_path(directory / "suite.json")
    with source.open(encoding="utf-8") as file:
        index = json.load(file)
    if not isinstance(index, dict):
        raise ValueError("Invalid judge suite index.")
    batch_name = index.get("batch_name")
    expires_at = index.get("expires_at")
    if (
        not isinstance(batch_name, str)
        or not isinstance(expires_at, str)
        or index != suite_index(batch_name, expires_at)
    ):
        raise ValueError("Invalid judge suite index.")

    manifests = {}
    usernames: set[str] = set()
    for scenario, info in index["scenarios"].items():
        manifest = read_manifest(directory / info["manifest"])
        workspaces = manifest["workspaces"]
        if (
            manifest["batch_name"] != info["batch_name"]
            or manifest["scenario"] != scenario
            or manifest["expires_at"] != expires_at
            or [workspace["workspace_index"] for workspace in workspaces]
            != list(range(1, BUNDLE_COUNT + 1))
            or any(len(workspace["accounts"]) != len(ACTOR_ORDER) for workspace in workspaces)
        ):
            raise ValueError("Scenario manifest does not match the judge suite index.")
        for workspace in workspaces:
            for account in workspace["accounts"]:
                username = account["username"]
                if username in usernames:
                    raise ValueError("A credential is shared across scenario manifests.")
                usernames.add(username)
        manifests[scenario] = manifest

    for bundle in suite_index(batch_name, expires_at)["bundles"]:
        error = f"Invalid judge handout for bundle {bundle['bundle_index']}."
        expected = _bundle_handout(bundle, expires_at, manifests)
        try:
            handout_path = external_credential_path(directory / bundle["handout"])
            with handout_path.open(encoding="utf-8") as file:
                handout = json.load(file, object_pairs_hook=_unique_json_object)
            # Compare JSON values without Python equating integers, floats and booleans.
            matches = json.dumps(handout, sort_keys=True) == json.dumps(expected, sort_keys=True)
        except (OSError, ValueError, RecursionError):
            raise ValueError(error) from None
        if not matches:
            raise ValueError(error)
    return list(manifests.values())


def apply_suite(engine: Engine, directory: Path) -> tuple[int, int]:
    created = existing = 0
    for manifest in read_suite(directory):
        count, was_created = apply_manifest(engine, manifest)
        if was_created:
            created += count
        else:
            existing += count
    return created, existing


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("generate", help="write private manifests and judge handouts")
    generate.add_argument("--batch", required=True)
    generate.add_argument("--expires-at", required=True)
    generate.add_argument("--out", required=True, type=Path)
    apply = commands.add_parser(
        "apply", help="apply three manifests from a private suite directory"
    )
    apply.add_argument("--suite", required=True, type=Path)
    arguments = parser.parse_args()

    try:
        if arguments.command == "generate":
            generate_suite(
                arguments.out, batch_name=arguments.batch, expires_at=arguments.expires_at
            )
            workspaces = BUNDLE_COUNT * len(SCENARIO_SUFFIXES)
            credentials = workspaces * len(ACTOR_ORDER)
            print(
                f"Generated {BUNDLE_COUNT} judge bundles, "
                f"{workspaces} workspaces, {credentials} credentials."
            )
        else:
            try:
                engine = create_database_engine(Settings())
            except (ValueError, RuntimeError, SQLAlchemyError):
                raise RuntimeError("Check the provisioning database configuration.") from None
            try:
                created, existing = apply_suite(engine, arguments.suite)
            finally:
                engine.dispose()
            print(f"Judge suite applied. {created} workspaces created, {existing} already applied.")
    except FileExistsError:
        print(
            "Judge suite provisioning failed. The output directory already exists.", file=sys.stderr
        )
        return 1
    except (OSError, UnicodeError, json.JSONDecodeError):
        print(
            "Judge suite provisioning failed. Check the private suite files and directory.",
            file=sys.stderr,
        )
        return 1
    except SQLAlchemyError:
        print(
            "Judge suite provisioning failed. Check the database connection and schema.",
            file=sys.stderr,
        )
        return 1
    except (ValueError, RuntimeError) as error:
        print(f"Judge suite provisioning failed. {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
