# Quick Start

1. Copy [`aci-preupgrade-validation-script.py`](https://raw.githubusercontent.com/datacenter/ACI-Pre-Upgrade-Validation-Script/master/aci-preupgrade-validation-script.py) to your APIC (suggested path: `/data/techsupport`)
2. On your APIC, run `cd /data/techsupport` then `python aci-preupgrade-validation-script.py`
3. Provide a user name and password (admin level privileges are recommended) 
4. Select the target version (the version needs to be on APIC)
5. Follow recommendations for all checks that have been flagged as `FAIL` or `MANUAL CHECK REQUIRED`

# Introduction

The Goal of this script is to provide you with an automated list of proactive checks before performing an ACI fabric upgrade. Each check is documented in [this page][1] with a detailed explanation of the importance to resolve each issue before upgrading.

Check out [ACI Pre-Upgrade Validation Script Document][1] for details of the script.

Check out [ACI Upgrade Guide][2] for details of ACI upgrades in general.

Failure to address an affected issue before an upgrade is known to cause challenges during or post upgrade.

For every check that has been flagged as `FAIL`, a general recommended action has been provided to guide next steps. There is also a summary with the number of checks that matched a given status.


[1]: https://datacenter.github.io/ACI-Pre-Upgrade-Validation-Script/
[2]: https://www.cisco.com/c/en/us/td/docs/switches/datacenter/aci/apic/sw/all/apic-installation-upgrade-downgrade/Cisco-APIC-Installation-Upgrade-Downgrade-Guide.html

# Maintainer Workflows

## Run Unit Tests

The script runs on the Python bundled with APIC, so the unit tests run on each
of those versions: 2.7, 3.8, 3.12 and 3.14. Each version has its own
dependency file, `tests/requirements-py<version>.txt` (for example,
`tests/requirements-py312.txt`). Both GitHub Actions and GitLab CI run the
tests on every version.

```sh
pip install -r tests/requirements-py<version>.txt
pytest tests/
```

When adding a Python version, add its requirements file and add the version to
the test matrix in both `.github/workflows/pytest.yml` and `.gitlab-ci.yml`.

## Refresh CIMC Release-Note Support

Before preparing a script release, add any new APIC target release, its Cisco
release-note URL, expected APIC models, and per-model minimum version counts to
`tools/cimc_release_note_sources.json`, then run:

```sh
python tools/update_cimc_release_note_support.py
python tools/update_cimc_release_note_support.py --check
```

The updater extracts supported CIMC versions by APIC model, ignores deferred
releases, normalizes Cisco's displayed version format, and rejects incomplete
or unrecognized model mappings. Legacy entries without model applicability must
be explicitly listed as ignored in the source configuration. The updater then
refreshes the generated data embedded in `aci-preupgrade-validation-script.py`.
Review the generated diff and run the test suite before publishing the script.
