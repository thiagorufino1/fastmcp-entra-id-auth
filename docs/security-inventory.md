# Dependency and alert inventory, December 30, 2026

Baseline commit `b06be28`. The PyPI column records `info.version` from each package API at the time of review. The candidate combines runtime dependencies and the DynamoDB extra on Linux x86-64 with CPython 3.12. A dash indicates a package absent from that resolution. Development tools show their declared minimum versions.

| Distribution | Baseline | PyPI | Candidate |
|---|---|---|---|
| [aiofile](https://pypi.org/project/aiofile/) | 3.11.1 | 3.14.0 | 3.14.0 |
| [annotated-types](https://pypi.org/project/annotated-types/) | 0.7.0 | 0.9.0 | 0.9.0 |
| [anyio](https://pypi.org/project/anyio/) | 4.13.0 | 4.17.0 | 4.17.0 |
| [attrs](https://pypi.org/project/attrs/) | 26.1.0 | 26.1.0 | 26.1.0 |
| [authlib](https://pypi.org/project/authlib/) | 1.7.2 | 1.10.0 | — |
| [beartype](https://pypi.org/project/beartype/) | 0.22.9 | 0.23.1 | 0.23.1 |
| [cachetools](https://pypi.org/project/cachetools/) | 7.1.3 | 8.0.5 | 8.0.5 |
| [caio](https://pypi.org/project/caio/) | 0.9.25 | 1.0.1 | 1.0.1 |
| [certifi](https://pypi.org/project/certifi/) | 2026.4.22 | 2026.11.20 | 2026.11.20 |
| [cffi](https://pypi.org/project/cffi/) | 2.0.0 | 2.1.1 | 2.1.1 |
| [click](https://pypi.org/project/click/) | 8.4.0 | 8.5.1 | 8.5.1 |
| [colorama](https://pypi.org/project/colorama/) | 0.4.6 | 0.4.6 | — |
| [cryptography](https://pypi.org/project/cryptography/) | 48.0.0 | 51.0.1 | 51.0.1 |
| [cyclopts](https://pypi.org/project/cyclopts/) | 4.14.1 | 5.10.0 | 5.10.0 |
| [dnspython](https://pypi.org/project/dnspython/) | 2.8.0 | 2.9.2 | 2.9.2 |
| [docstring-parser](https://pypi.org/project/docstring-parser/) | 0.18.0 | 0.18.0 | 0.18.0 |
| [email-validator](https://pypi.org/project/email-validator/) | 2.3.0 | 2.4.0 | 2.4.0 |
| [exceptiongroup](https://pypi.org/project/exceptiongroup/) | 1.3.1 | 1.3.2 | 1.3.2 |
| [fastmcp](https://pypi.org/project/fastmcp/) | 3.2.4 | 4.2.12 | 4.2.12 |
| [fastmcp-slim](https://pypi.org/project/fastmcp-slim/) | — | 4.2.12 | 4.2.12 |
| [h11](https://pypi.org/project/h11/) | 0.16.0 | 0.16.0 | 0.16.0 |
| [hatchling](https://pypi.org/project/hatchling/) | hatchling>=1.27 | 1.33.0 | — |
| [httpcore](https://pypi.org/project/httpcore/) | 1.0.9 | 1.0.9 | — |
| [httpx](https://pypi.org/project/httpx/) | 0.28.1 | 0.29.0 | — |
| [httpx-sse](https://pypi.org/project/httpx-sse/) | 0.4.3 | 0.4.3 | — |
| [idna](https://pypi.org/project/idna/) | 3.15 | 3.22 | 3.22 |
| [jaraco-classes](https://pypi.org/project/jaraco-classes/) | 3.4.0 | 3.4.0 | — |
| [jaraco-context](https://pypi.org/project/jaraco-context/) | 6.1.2 | 6.1.2 | — |
| [jaraco-functools](https://pypi.org/project/jaraco-functools/) | 4.5.0 | 4.6.0 | — |
| [joserfc](https://pypi.org/project/joserfc/) | 1.6.5 | 1.8.0 | 1.8.0 |
| [jsonref](https://pypi.org/project/jsonref/) | 1.1.0 | 1.1.0 | 1.1.0 |
| [jsonschema](https://pypi.org/project/jsonschema/) | 4.26.0 | 4.26.0 | 4.26.0 |
| [jsonschema-path](https://pypi.org/project/jsonschema-path/) | 0.5.0 | 0.5.0 | 0.5.0 |
| [jsonschema-specifications](https://pypi.org/project/jsonschema-specifications/) | 2025.9.1 | 2025.9.1 | 2025.9.1 |
| [keyring](https://pypi.org/project/keyring/) | 25.7.0 | 25.7.0 | — |
| [markdown-it-py](https://pypi.org/project/markdown-it-py/) | 4.2.0 | 4.4.0 | 4.4.0 |
| [mcp](https://pypi.org/project/mcp/) | 1.27.1 | 2.4.1 | 2.4.1 |
| [mdurl](https://pypi.org/project/mdurl/) | 0.1.2 | 0.1.2 | 0.1.2 |
| [more-itertools](https://pypi.org/project/more-itertools/) | 11.0.2 | 11.2.1 | — |
| [mypy](https://pypi.org/project/mypy/) | mypy>=1.13 | 2.5.0 | — |
| [openapi-pydantic](https://pypi.org/project/openapi-pydantic/) | 0.5.1 | 0.6.0 | 0.6.0 |
| [opentelemetry-api](https://pypi.org/project/opentelemetry-api/) | 1.42.0 | 1.46.2 | 1.46.2 |
| [packaging](https://pypi.org/project/packaging/) | 26.2 | 26.4 | 26.4 |
| [pathable](https://pypi.org/project/pathable/) | 0.6.0 | 0.6.0 | 0.6.0 |
| [pip-audit](https://pypi.org/project/pip-audit/) | pip-audit>=2.7 | 2.10.1 | — |
| [pip-tools](https://pypi.org/project/pip-tools/) | pip-tools>=7.4 | 7.7.0 | — |
| [platformdirs](https://pypi.org/project/platformdirs/) | 4.9.6 | 4.16.0 | 4.16.0 |
| [pre-commit](https://pypi.org/project/pre-commit/) | pre-commit>=4.0 | 4.7.0 | — |
| [py-key-value-aio](https://pypi.org/project/py-key-value-aio/) | 0.4.4 | 0.5.0 | 0.5.0 |
| [pycparser](https://pypi.org/project/pycparser/) | 3.0 | 3.12 | 3.12 |
| [pydantic](https://pypi.org/project/pydantic/) | 2.13.4 | 2.14.4 | 2.14.4 |
| [pydantic-core](https://pypi.org/project/pydantic-core/) | 2.46.4 | 2.50.5 | 2.50.5 |
| [pydantic-settings](https://pypi.org/project/pydantic-settings/) | 2.14.1 | 2.16.4 | 2.16.4 |
| [pygments](https://pypi.org/project/pygments/) | 2.20.0 | 2.21.1 | 2.21.1 |
| [pyjwt](https://pypi.org/project/pyjwt/) | 2.12.1 | 2.15.1 | 2.15.1 |
| [pyperclip](https://pypi.org/project/pyperclip/) | 1.11.0 | 1.11.0 | 1.11.0 |
| [pytest](https://pypi.org/project/pytest/) | pytest>=8.3 | 9.2.0 | — |
| [pytest-asyncio](https://pypi.org/project/pytest-asyncio/) | pytest-asyncio>=0.24 | 1.5.0 | — |
| [python-dotenv](https://pypi.org/project/python-dotenv/) | 1.2.2 | 1.2.5 | 1.2.5 |
| [python-multipart](https://pypi.org/project/python-multipart/) | 0.0.29 | 0.0.37 | 0.0.37 |
| [pywin32](https://pypi.org/project/pywin32/) | 311; | 312 | — |
| [pywin32-ctypes](https://pypi.org/project/pywin32-ctypes/) | 0.2.3; | 0.2.3 | — |
| [pyyaml](https://pypi.org/project/pyyaml/) | 6.0.3 | 6.0.5 | 6.0.5 |
| [referencing](https://pypi.org/project/referencing/) | 0.37.0 | 0.37.0 | 0.37.0 |
| [rich](https://pypi.org/project/rich/) | 15.0.0 | 15.0.0 | 15.0.0 |
| [rich-rst](https://pypi.org/project/rich-rst/) | 2.0.1 | 2.2.0 | 2.2.0 |
| [rpds-py](https://pypi.org/project/rpds-py/) | 0.30.0 | 2026.12.2 | 2026.12.2 |
| [ruff](https://pypi.org/project/ruff/) | ruff>=0.8 | 0.17.8 | — |
| [sse-starlette](https://pypi.org/project/sse-starlette/) | 3.4.4 | 5.0.1 | 5.0.1 |
| [starlette](https://pypi.org/project/starlette/) | 1.0.0 | 1.11.2 | 1.11.2 |
| [structlog](https://pypi.org/project/structlog/) | 25.5.0 | 26.1.0 | 26.1.0 |
| [typing-extensions](https://pypi.org/project/typing-extensions/) | 4.15.0 | 4.16.0 | 4.16.0 |
| [typing-inspection](https://pypi.org/project/typing-inspection/) | 0.4.2 | 0.4.5 | 0.4.5 |
| [uncalled-for](https://pypi.org/project/uncalled-for/) | 0.3.2 | 0.8.0 | 0.8.0 |
| [uvicorn](https://pypi.org/project/uvicorn/) | 0.47.0 | 0.58.0 | 0.58.0 |
| [watchfiles](https://pypi.org/project/watchfiles/) | 1.2.0 | 1.3.0 | 1.3.0 |
| [websockets](https://pypi.org/project/websockets/) | 16.0 | 17.4 | 17.4 |

## Mapping to open alerts at the time of review

Only #1 refers to `pyproject.toml`. All other alerts refer to `requirements.txt`. This comparison uses the affected version ranges reported by GitHub. It does not establish exploitability.

| Alert | Severity | Package | Affected range | Candidate |
|---|---|---|---|---|
| [#60](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/60) | high | mcp | `>= 1.9.1, < 1.30.0` | 2.4.1 |
| [#59](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/59) | high | dnspython | `< 2.9.2` | 2.9.2 |
| [#58](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/58) | medium | opentelemetry-api | `<= 1.45.1` | 1.46.2 |
| [#57](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/57) | high | authlib | `>= 0.15, <= 1.9.0` | absent |
| [#56](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/56) | medium | joserfc | `< 1.7.6` | 1.8.0 |
| [#55](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/55) | high | joserfc | `< 1.7.5` | 1.8.0 |
| [#54](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/54) | medium | mcp | `>= 1.10.0, < 1.30.0` | 2.4.1 |
| [#53](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/53) | medium | mcp | `>= 1.8.0, < 1.30.0` | 2.4.1 |
| [#52](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/52) | medium | mcp | `>= 1.10.0, < 1.30.0` | 2.4.1 |
| [#51](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/51) | high | authlib | `< 1.9.1` | absent |
| [#50](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/50) | medium | authlib | `>= 1.6.0, < 1.9.0` | absent |
| [#49](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/49) | medium | authlib | `<= 1.8.0` | absent |
| [#48](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/48) | medium | authlib | `< 1.9.0` | absent |
| [#47](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/47) | medium | authlib | `< 1.9.0` | absent |
| [#46](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/46) | high | authlib | `>= 1.3.1, <= 1.8.0` | absent |
| [#45](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/45) | low | authlib | `<= 1.7.2` | absent |
| [#44](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/44) | high | dnspython | `< 2.9.0` | 2.9.2 |
| [#43](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/43) | critical | authlib | `<= 1.8.0` | absent |
| [#42](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/42) | critical | certifi | `>= 2019.03.09, < 2026.10.18` | 2026.11.20 |
| [#41](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/41) | medium | fastmcp | `>= 3.0.0, < 3.4.10` | 4.2.12 |
| [#40](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/40) | medium | opentelemetry-api | `<= 1.45.0` | 1.46.2 |
| [#39](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/39) | high | pyjwt | `<= 2.13.0` | 2.15.1 |
| [#38](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/38) | medium | mcp | `>= 1.8.0, < 1.30.0` | 2.4.1 |
| [#37](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/37) | medium | pyjwt | `>= 2.1.0, <= 2.14.0` | 2.15.1 |
| [#36](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/36) | medium | pyjwt | `>= 2.11.0, <= 2.13.0` | 2.15.1 |
| [#35](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/35) | medium | pyjwt | `>= 2.0.0a1, <= 2.14.0` | 2.15.1 |
| [#34](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/34) | medium | pyjwt | `<= 2.13.0` | 2.15.1 |
| [#33](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/33) | medium | pyjwt | `<= 2.13.0` | 2.15.1 |
| [#32](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/32) | critical | pyjwt | `<= 2.13.0` | 2.15.1 |
| [#31](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/31) | high | pyjwt | `<= 2.13.0` | 2.15.1 |
| [#30](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/30) | high | pyjwt | `>= 2.4.0, < 2.14.0` | 2.15.1 |
| [#29](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/29) | medium | pyjwt | `<= 2.13.0` | 2.15.1 |
| [#28](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/28) | medium | pyjwt | `>= 2.9.0, <= 2.13.0` | 2.15.1 |
| [#27](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/27) | medium | cryptography | `>= 45.0.0, < 49.0.0` | 51.0.1 |
| [#26](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/26) | high | cryptography | `>= 42.0.0, < 49.0.0` | 51.0.1 |
| [#25](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/25) | critical | anyio | `< 4.14.2` | 4.17.0 |
| [#24](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/24) | medium | anyio | `< 4.14.2` | 4.17.0 |
| [#23](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/23) | high | cryptography | `>= 44.0.0, < 50.0.0` | 51.0.1 |
| [#22](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/22) | medium | pyjwt | `>= 2.0.0, <= 2.12.1` | 2.15.1 |
| [#21](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/21) | low | pyjwt | `>= 2.0.0, <= 2.12.1` | 2.15.1 |
| [#20](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/20) | high | mcp | `< 1.28.1` | 2.4.1 |
| [#19](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/19) | high | mcp | `<= 1.27.1` | 2.4.1 |
| [#18](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/18) | high | mcp | `>= 1.23.0, <= 1.27.1` | 2.4.1 |
| [#17](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/17) | high | joserfc | `<= 1.6.7` | 1.8.0 |
| [#16](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/16) | medium | joserfc | `>= 1.3.4, < 1.6.7` | 1.8.0 |
| [#15](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/15) | medium | pydantic-settings | `>= 2.12.0, < 2.14.2` | 2.16.4 |
| [#14](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/14) | high | starlette | `>= 0.4.1, < 1.3.1` | 1.11.2 |
| [#13](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/13) | low | starlette | `< 1.3.0` | 1.11.2 |
| [#12](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/12) | high | python-multipart | `< 0.0.30` | 0.0.37 |
| [#11](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/11) | low | python-multipart | `< 0.0.31` | 0.0.37 |
| [#10](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/10) | low | python-multipart | `< 0.0.30` | 0.0.37 |
| [#9](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/9) | low | python-multipart | `< 0.0.30` | 0.0.37 |
| [#8](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/8) | high | starlette | `< 1.1.0` | 1.11.2 |
| [#7](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/7) | medium | starlette | `< 1.1.0` | 1.11.2 |
| [#6](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/6) | high | cryptography | `>= 0.5.0, < 48.0.1` | 51.0.1 |
| [#5](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/5) | medium | pyjwt | `>= 2.8.0, <= 2.12.1` | 2.15.1 |
| [#4](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/4) | high | pyjwt | `< 2.13.0` | 2.15.1 |
| [#3](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/3) | medium | pyjwt | `>= 2.9.0, < 2.13.0` | 2.15.1 |
| [#2](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/2) | medium | starlette | `<= 1.0.0` | 1.11.2 |
| [#1](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot/1) | medium | fastmcp | `>= 3.0.0, < 3.4.10` | 4.2.12 |

## Complete experimental resolution

Save the following block to a temporary file to reproduce the audit. For installation, use the hashed requirements files in the repository.

```text
aiobotocore==3.10.0
aiofile==3.14.0
aiohappyeyeballs==2.7.1
aiohttp==3.14.5
aioitertools==0.13.0
aiosignal==1.4.0
annotated-types==0.9.0
anyio==4.17.0
attrs==26.1.0
azure-core==1.41.0
azure-identity==1.27.1
beartype==0.23.1
botocore==1.43.117
botocore-stubs==1.43.126
cachetools==8.0.5
caio==1.0.1
certifi==2026.11.20
cffi==2.1.1
charset-normalizer==3.5.3
click==8.5.1
cryptography==51.0.1
cyclopts==5.10.0
dnspython==2.9.2
docstring-parser==0.18.0
email-validator==2.4.0
exceptiongroup==1.3.2
fastmcp==4.2.12
fastmcp-slim==4.2.12
frozenlist==1.8.0
griffelib==2.5.0
h11==0.16.0
httpcore2==2.18.4
httpx2==2.18.4
idna==3.22
jmespath==1.1.0
joserfc==1.8.0
jsonref==1.1.0
jsonschema==4.26.0
jsonschema-path==0.5.0
jsonschema-specifications==2025.9.1
markdown-it-py==4.4.0
mcp==2.4.1
mcp-types==2.4.1
mdurl==0.1.2
msal==1.40.0
msal-extensions==1.3.1
multidict==7.3.0
openapi-pydantic==0.6.0
opentelemetry-api==1.46.2
packaging==26.4
pathable==0.6.0
platformdirs==4.16.0
propcache==0.5.4
py-key-value-aio==0.5.0
pycparser==3.12
pydantic==2.14.4
pydantic-core==2.50.5
pydantic-settings==2.16.4
pygments==2.21.1
pyjwt==2.15.1
pyperclip==1.11.0
python-dateutil==2.9.0.post0
python-dotenv==1.2.5
python-multipart==0.0.37
pyyaml==6.0.5
referencing==0.37.0
requests==2.34.2
rich==15.0.0
rich-rst==2.2.0
rpds-py==2026.12.2
six==1.17.0
sse-starlette==5.0.1
starlette==1.11.2
structlog==26.1.0
truststore==0.10.5
types-aiobotocore-dynamodb==3.10.0
types-aiobotocore-lite==3.10.0
typing-extensions==4.16.0
typing-inspection==0.4.5
uncalled-for==0.8.0
urllib3==2.8.1
uvicorn==0.58.0
watchfiles==1.3.0
websockets==17.4
wrapt==2.5.2
yarl==1.25.1
```
