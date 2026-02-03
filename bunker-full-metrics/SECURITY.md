# Security Policy

Responsible disclosure

If you find a security vulnerability in this plugin, please report it to the maintainers by opening an issue on the project's GitHub and tagging it as a security issue. Do not disclose vulnerabilities publicly until they are fixed.

Data handling

- The plugin reads ModSecurity and CrowdSec logs in read-only mode. It does not modify or write to these files.
- No raw logs are stored in Redis; only aggregated numeric counters are stored.
- Redis keys are namespaced with the `fw:` prefix.

Operational guidance

- Run Redis behind proper network controls and with authentication.
- Do not expose plugin endpoints directly to the internet without proper access controls.
