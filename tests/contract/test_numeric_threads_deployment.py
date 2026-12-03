"""Every shipped runtime caps numerical threads at one per process (desk review, test 13).

On the desk's one PC, NumPy's OpenBLAS with a thread per core made a 519 x 90 SVD take 200-1,936
ms instead of 3-4 ms while other work ran. The small-desk compose and both runtime images set
the product's setting to 1 and nothing else: the package derives the BLAS and OpenMP variables
from it, so raising the one setting raises them all (PR #90 review, item 7). The configuration
contract declares the library variables, blank in the templates, so preflight knows them.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from eurogas_nexus.core.config_contract import CONFIG_VARS_BY_NAME

ROOT = Path(__file__).resolve().parents[2]
SETTING = "EUROGAS_NEXUS_NUMERIC_THREADS"
#: Set by the package from the setting; a deployment that set them would override it.
LIBRARY_VARIABLES = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS")


def test_the_small_desk_compose_sets_openblas_to_one_thread_in_every_python_service() -> None:
    compose = yaml.safe_load(
        (ROOT / "deploy" / "small-desk" / "compose.yaml").read_text(encoding="utf-8")
    )
    services = compose["services"]
    for name in ("config-check", "reference-seed", "api", "scheduler", "market-events"):
        environment = services[name]["environment"]
        assert environment.get(SETTING) == "1", name
        for variable in LIBRARY_VARIABLES:
            assert variable not in environment, (name, variable)


def test_both_runtime_images_set_one_thread() -> None:
    for relative in ("Dockerfile", "deploy/runtime/Dockerfile.api"):
        text = (ROOT / relative).read_text(encoding="utf-8")
        # The last stage is the runtime image.
        runtime_stage = text.rsplit("\nFROM ", 1)[1]
        assert re.search(rf"^\s*(ENV\s+)?{SETTING}=1\b", runtime_stage, re.M), relative
        for variable in LIBRARY_VARIABLES:
            assert not re.search(rf"\b{variable}=", text), (relative, variable)


def test_the_contract_declares_the_setting_and_the_templates_carry_it() -> None:
    setting = CONFIG_VARS_BY_NAME["EUROGAS_NEXUS_NUMERIC_THREADS"]
    assert setting.scope == "OPERATOR"
    assert setting.default == "1"
    assert setting.sensitivity == "public"
    for variable in LIBRARY_VARIABLES:
        declared = CONFIG_VARS_BY_NAME[variable]
        # No default of its own: unset (or blank), the package derives it from the setting.
        assert declared.scope == "OPERATOR" and declared.default is None, variable
        # Read by the native library, written by the package: no Python read site.
        assert declared.emitted_only, variable

    for template in (".env.example", "deploy/runtime/env.server.example"):
        lines = (ROOT / template).read_text(encoding="utf-8").splitlines()
        assert f"{SETTING}=1" in lines, template
        for variable in LIBRARY_VARIABLES:
            # Blank: a copied template never pins BLAS apart from the setting.
            assert f"{variable}=" in lines, (template, variable)
