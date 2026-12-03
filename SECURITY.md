# Security policy

## Report a vulnerability

Do not open a public issue for a security problem.

Use [private vulnerability reporting](https://github.com/kerryhatcher/cad-skills/security/advisories/new) on GitHub. Include:

- The name of the skill or script.
- The steps that show the problem.
- The possible result of the problem.

## What to expect

| Step | Target time |
|---|---|
| We confirm that we received your report. | 5 days |
| We tell you if we accept the report. | 14 days |
| We publish a repair or a plan for a repair. | 90 days |

## Supported versions

| Version | Supported |
|---|---|
| 1.6.x | Yes |
| Earlier than 1.6.0 | No |

## Disclosure

We repair the problem first. Then we publish a security advisory on GitHub.
We give credit to the reporter in the advisory, if the reporter agrees.

## Scope

These skills run scripts on your computer, and they can read and write project files.
Report a problem if a script:

- Writes outside its confined project path.
- Runs a command that the user did not request.
- Sends project data to an external service.
