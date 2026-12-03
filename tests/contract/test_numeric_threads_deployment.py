"""Every shipped runtime caps numerical threads at one per process (desk review, test 13).

On the desk's one PC, NumPy's OpenBLAS with a thread per core made a 519 x 90 SVD take 200-1,936
ms instead of 3-4 ms while other work ran. The small-desk compose and both runtime images set
the product's setting and the two library variables to 1; the configuration contract declares
all three, so the shipped templates carry them and preflight knows them.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from eurogas_nexus.core.config_contract import CONFIG_VARS_BY_NAME

ROOT = Path(__file__).resolve().parents[2]
THREAD_SETTINGS = {
    "EUROGAS_NEXUS_NUMERIC_THREADS": "1",
    "OPENBLAS_NUM_THREADS": "1",
    "OMP_NUM_THREADS": "1",
}


def test_the_small_desk_compose_sets_openblas_to_one_thread_in_every_python_service() -> None:
    compose = yaml.safe_load(
        (ROOT / "deploy" / "small-desk" / "compose.yaml").read_text(encoding="utf-8")
    )
    services = compose["services"]
    for name in ("config-check", "reference-seed", "api", "scheduler", "market-events"):
        environment = services[name]["environment"]
        for variable, value in THREAD_SETTINGS.items():
            assert environment.get(variable) == value, (name, variable)
    assert services["api"]["environment"]["OPENBLAS_NUM_THREADS"] == "1"


def test_both_runtime_images_set_one_thread() -> None:
    for relative in ("Dockerfile", "deploy/runtime/Dockerfile.api"):
        text = (ROOT / relative).read_text(encoding="utf-8")
        # The last stage is the runtime image.
        runtime_stage = text.rsplit("\nFROM ", 1)[1]
        for variable, value in THREAD_SETTINGS.items():
            assert re.search(rf"^\s*(ENV\s+)?{variable}={value}\b", runtime_stage, re.M), (
                relative,
                variable,
            )


def test_the_contract_declares_the_setting_and_the_templates_carry_it() -> None:
    setting = CONFIG_VARS_BY_NAME["EUROGAS_NEXUS_NUMERIC_THREADS"]
    assert setting.scope == "OPERATOR"
    assert setting.default == "1"
    assert setting.sensitivity == "public"
    for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
        declared = CONFIG_VARS_BY_NAME[variable]
        assert declared.scope == "OPERATOR" and declared.default == "1", variable
        # Read by the native library, written by the package: no Python read site.
        assert declared.emitted_only, variable

    for template in (".env.example", "deploy/runtime/env.server.example"):
        lines = (ROOT / template).read_text(encoding="utf-8").splitlines()
        for variable, value in THREAD_SETTINGS.items():
            assert f"{variable}={value}" in lines, (template, variable)
