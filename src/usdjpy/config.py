"""Project-wide settings.

Where the data lives
--------------------
Bulk data (ticks, bars, macro, official, ...) lives in DATA_DIR. By default that is
<repo>/data. To keep it somewhere else, such as an external SSD, put one line in a `.env`
file at the repo root (git-ignored, so each person sets their own):

    USDJPY_DATA_DIR=/Volumes/MySSD/usdjpy-data

An environment variable of the same name overrides `.env`. If the variable is set but the
folder is missing (drive unplugged, typo), importing this module raises rather than quietly
falling back to <repo>/data: a fallback would run backtests on a different dataset, and a
fetch would write to the internal disk.

The small, git-tracked inputs (data/calendars/) always stay in the repo: CALENDARS_DIR.
"""
import os
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
REPO_DATA_DIR = ROOT / "data"
CALENDARS_DIR = REPO_DATA_DIR / "calendars"   # tracked in git; never moves
RESULTS_DIR = ROOT / "results"
ENV_FILE = ROOT / ".env"
DATA_DIR_VAR = "USDJPY_DATA_DIR"
SYMBOL = "USDJPY"

# Out-of-sample holdout. Nothing on/after this date is used until a strategy has passed on
# earlier data and its spec is frozen. Pass allow_holdout=True only for the final check.
HOLDOUT_START = "2025-01-01"


def read_dotenv(path: pathlib.Path) -> dict[str, str]:
    """Minimal KEY=VALUE reader: blank lines and # comments skipped, optional `export `,
    surrounding quotes stripped. No dependency on python-dotenv."""
    out: dict[str, str] = {}
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return out
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        key, val = line.split("=", 1)
        key, val = key.strip(), val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
            val = val[1:-1]
        elif " #" in val:                      # trailing comment on an unquoted value
            val = val.split(" #", 1)[0].rstrip()
        out[key] = val
    return out


def resolve_data_dir(env: dict[str, str] | None = None,
                     env_file: pathlib.Path | None = None) -> pathlib.Path:
    """DATA_DIR from the environment, then .env, then <repo>/data."""
    env = os.environ if env is None else env
    value = env.get(DATA_DIR_VAR) or read_dotenv(ENV_FILE if env_file is None else env_file).get(DATA_DIR_VAR)
    if not value:
        return REPO_DATA_DIR
    path = pathlib.Path(os.path.expandvars(value)).expanduser()
    if not path.is_absolute():
        path = ROOT / path
    if not path.is_dir():
        raise RuntimeError(
            f"{DATA_DIR_VAR} points to {path}, which is not an existing folder.\n"
            f"If it is on an external drive, plug the drive in. To use <repo>/data instead, "
            f"remove or comment out the {DATA_DIR_VAR} line in {ENV_FILE}.")
    return path.resolve()


DATA_DIR = resolve_data_dir()
