# Keep It Simple

This is a personal Home Assistant integration maintained by one person. Choose the simplest thing that person could pick up again after months away, and leave out what isn't needed yet. That includes releasing and CI.

- **Don't optimize without a measurement.** There is one Fi account, a few collars, and one request per poll. Don't cache, batch or build lookup structures unless something has been measured to be slow.
- **Match the structure to the amount of data.** There are four entities per collar. For two or three cases, write them out one after another. A table of functions, a dataclass or a general-purpose loop has to make the code easier to read, not just shorter or more flexible.
- **Don't handle what can't happen.** Leave out messages, parameters, settings and return values that nothing uses. These always stay:
  - checks on what Fi returns, because its API is private and changes without notice
  - the protection against repeated logins with a rejected password, which could lock the account
  - redaction of credentials and personal data in logs and diagnostics
- **Use what Home Assistant already does** before writing custom code. Its APIs change often, so check the [contributor docs](https://contributors.home-assistant.io/llms.txt) rather than relying on memory.
- **Keep notification logic out of the integration.** Thresholds, time windows, reminders and sending belong in automations.
- **Keep Home Assistant out of the Fi client.** `client.py` only talks to Fi and has no `homeassistant` imports. The other files connect it to Home Assistant.

# Code Style

Readability wins over line count. Ruff enforces part of this. For everything this file doesn't cover, follow the [Home Assistant code style](https://contributors.home-assistant.io/core/development/style/). In short:

- **Docstrings:** one line on everything, tests included, written as a command (`"""Return the battery level."""`). Add Google-style `Args:` or `Raises:` sections only when they say something the signature doesn't.
- **Comments:** explain why, and never restate the code. Start in lower case and leave out the final period (`# only V1 collars report isCharging`).
- **Names:** the logger is `_LOGGER`, and shared constants go in `const.py`.
- **Prefer `if`/`else` over ternaries.** A ternary is fine only for picking between two simple values on one line, e.g. `unit = "minute" if minutes == 1 else "minutes"`.
- **One idea per line.** Don't combine a call, a condition and an assignment, or nest calls that each do real work (`f(g(h(x)))`); name the steps in between. If a line is too long, split the logic, not just the expression.
- **Blank lines between logical steps.** Inside a function, separate setup, the main work and the result.
- **Long boolean conditions get named.** `on_base = ...` followed by `if on_base:` instead of a three-clause `if`.
- **Test results get named too.** Write `result = await ...`, then `assert result["type"] is FlowResultType.CREATE_ENTRY`, rather than a call wrapped inside `assert (...)`. Common idioms such as `hass.states.get("sensor.rex_battery").state` are fine.
- **Simple comprehensions only.** If one needs more than one `for`, or a condition that isn't trivial, write a loop:

Bad:
```python
return [pet for household in data["currentUser"]["userHouseholds"] for pet in household["household"]["pets"] if pet.get("device")]
```

Good:
```python
collared = []
for household in data["currentUser"]["userHouseholds"]:
    for pet in household["household"]["pets"]:
        if pet.get("device"):
            collared.append(pet)

return collared
```

# Git

Conventional commit prefixes: `feat:`, `fix:`, `refactor:`, `test:`, `docs:`, `style:`, `chore:`.
