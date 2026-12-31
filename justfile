# list available recipes
default:
    @{{ just_executable() }} --list

# install dependencies, including the dev group
sync:
    uv sync

# move the tests to the newest Home Assistant release
upgrade:
    uv lock --upgrade-package pytest-homeassistant

# run the test suite
test:
    uv run pytest

# format check, lint, type check
lint:
    uv run ruff format --check
    uv run ruff check
    uv run ty check

# auto-fix lint issues and format with ruff
format:
    uv run ruff check --fix
    uv run ruff format

# what CI runs
check: lint test
