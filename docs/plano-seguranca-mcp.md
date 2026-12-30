# Plano de implementação de segurança do FastMCP com Entra ID

30/12/2026 · main · `b06be28` · Planejamento inicial, sem mudança em produção

> Registro histórico. Para a configuração vigente, consulte o [guia de operação](operacao-mcp.md). Os padrões foram alterados para OAuth e memória.

**Objetivo** — Resolver os 60 [alertas de dependências](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot) e os 6 [achados de código](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/code-scanning), preservar o acesso autorizado e preparar o OAuth para mais de uma réplica.

**Arquitetura** — Manter o Entra como provedor de identidade, proxy OAuth como padrão e JWT direto por configuração explícita. Separar validação de identidade, política por ferramenta e armazenamento de estado do proxy. O projeto usa Python, Hatchling, pip-tools, Uvicorn e PowerShell. O equivalente ao pedido de configuração Maven é declarar extras em `pyproject.toml` e gerar locks. Não há módulo Java que consuma um `pom.xml`.

**Base de revisão** — [Arquitetura](architecture.md), [decisão de autenticação](adr/0001-dual-auth-modes-jwt-and-oauth-proxy.md), [App Roles](adr/0002-app-roles-over-oauth-scopes.md) e [inventário com os 60 IDs, versões e resolução experimental](inventario-seguranca.md). Para executar, usar superpowers:executing-plans, uma entrega por vez.

## Evidência e decisão de versão

O GitHub apontou 4 críticas, 21 altas, 29 médias e 6 baixas em dependências. No código há 3 altas e 3 médias. A prioridade imediata é impedir concessões indevidas durante o provisionamento e proteger credenciais enquanto se valida a migração.

| Componente | Atual → candidato | Consequência |
|---|---|---|
| FastMCP | 3.2.4 → 4.2.12 com extra azure | Adaptar autorização e validar chamadas diretas, inclusive o alerta #1 do Dependabot |
| SDK mcp | 1.27.1 → 2.4.1 | Retestar transporte, descoberta, tipos e clientes |
| py-key-value-aio | 0.4.4 → 0.5.0 | Usar armazenamento assíncrono e extra dynamodb |
| Críticas #25, #32, #42 e #43 | AnyIO 4.17.0, PyJWT 2.15.1, certifi 2026.11.20, Authlib ausente | Conferir novamente os dois perfis no lock final |

Consultei o PyPI para os 68 pacotes fixados e as ferramentas declaradas. Inspecionei as distribuições de fastmcp-slim e py-key-value-aio. Para reproduzir o experimento, salvar estas linhas em `candidate.in` temporário.

```text
fastmcp[azure]==4.2.12
python-dotenv>=1.2
structlog>=24.4
py-key-value-aio[filetree,memory,wrappers-encryption,dynamodb]==0.5.0
platformdirs
uvicorn
cryptography
```

```sh
uv pip compile candidate.in --python-version 3.12 --python-platform x86_64-unknown-linux-gnu -o candidate.txt
uvx pip-audit --disable-pip --no-deps -r candidate.txt
```

A resolução Linux tem 86 pacotes. Nenhuma versão presente coincidiu com as faixas dos 60 alertas. O pip-audit não encontrou vulnerabilidades conhecidas nesse conjunto. Isso não valida o código, a imagem ou os ambientes Windows. O alerta #36 não informa primeira versão corrigida, mas a faixa termina em 2.13.0. Revalidar pelo advisory antes do merge.

**Bloqueio reproduzido** — No Windows com Python 3.12 e dependências candidatas, pytest-asyncio interrompeu a inicialização por falta de escopo explícito. Com `-o asyncio_default_fixture_loop_scope=function`, a coleta parou em `src/app/auth/checks.py:1` por ausência de `fastmcp.server.auth.authorization`. A suíte ainda não executou. O upgrade direto está bloqueado.

## Regras para todas as entregas

Preservar Python 3.11–3.13 declarado, com 3.12 como alvo inicial do contêiner. Não usar tokens reais em testes. Negar acesso se faltar identidade, autorização ou estado obrigatório. Não registrar tokens, códigos, segredos nem corpos de chamadas. Para cada entrega, registrar o teste que falha antes da mudança, aplicar a correção, repetir o teste e separar o commit com as evidências. Fazer 1 e 2 imediatamente, 3 antes de 4 e 5, e 6 somente depois de 5.

## 1. P0 · Provisionamento e segredos

- [ ] Criar `tests/powershell/Provision.Tests.ps1` com Pester e Graph simulado. Cobrir nomes duplicados, objeto de outro proprietário, tenant divergente, segunda execução legítima e cancelamento. Verificar zero concessões ou exclusões em qualquer caso ambíguo.
- [ ] Corrigir #1 e #2 em `scripts/modules/McpEntra.psm1` nas linhas de referência 283 e 39. Em `scripts/Provision-McpEntra.ps1`, exigir IDs explícitos para reutilização e validar tenant, tipo, proprietário autorizado e vínculo com a implantação. Distinguir appId, objectId e service principal. Para grupo administrativo conferir membros e responsáveis antes de conceder a role. Persistir IDs criados sem segredos. Aplicar as mesmas verificações em `scripts/Remove-McpEntra.ps1`.
- [ ] Para #3, testar o arquivo de saída no Windows e Unix. Tornar a exportação opcional, criar com acesso exclusivo do usuário desde a abertura, ACL restrita no Windows e modo 0600 no Unix. Recusar links e sobrescrita. Falhar se a proteção não puder ser aplicada. Preferir cofre de segredos em implantação.
- [ ] Para #6, incluir `.env.*` seguido de `!.env.example` em `.gitignore`. Preservar a proteção já existente em `.dockerignore`. Atualizar `scripts/provisioning.md`. Verificar `git check-ignore -v .env.stg`, manter o exemplo versionado e verificar histórico e logs sem imprimir valores. Se houver exposição, revogar e rotacionar.
- [ ] Executar `Invoke-Pester -Path tests/powershell -CI` nos dois sistemas. Exigir execução idempotente e permissões verificadas.

## 2. P0 · Transporte e auditoria

- [ ] Ampliar `tests/unit/test_correlation_middleware.py` e criar `tests/integration/test_transport.py`. Simular conexão direta, proxy autorizado com cadeia de endereços, origem inválida e host inesperado.
- [ ] Resolver #4 em `src/app/middleware/correlation.py` e `src/app/__main__.py`. Centralizar em Uvicorn a interpretação dos cabeçalhos, desativá-la por padrão e exigir lista explícita de proxies confiáveis quando habilitada. A borda deve substituir cabeçalhos externos. Registrar o IP resolvido do escopo ASGI uma única vez.
- [ ] Resolver #5 em `src/app/config.py`, `src/app/server.py`, Dockerfile, README e `.env.example`. Usar loopback local. Em contêiner, explicitar bind interno e publicar apenas em loopback ou rede privada atrás de TLS. Exigir HTTPS para URL pública, impedir acesso direto ao backend e validar Host e Origin quando presente. Testar cliente nativo sem Origin. Não redirecionar requisições que já tragam Bearer em HTTP público.
- [ ] Executar `pytest tests/unit/test_correlation_middleware.py tests/integration/test_transport.py`. Confirmar que a origem inválida recebe 403, o IP não pode ser escolhido pelo cliente e o healthcheck continua funcional.

## 3. P0 · Dependências e compatibilidade

- [ ] Registrar a linha de base em ambiente isolado com o lock atual. Em `pyproject.toml`, definir `asyncio_default_fixture_loop_scope = "function"` após conferir fixtures, corrigir URLs do repositório e explicitar imports diretos, inclusive Starlette e Pydantic. Separar o extra AWS das dependências locais.
- [ ] Em `src/app/auth/checks.py`, adaptar AuthCheck e AuthContext à API de `fastmcp.utilities.authorization`. Comparar o helper nativo de roles com a semântica OR atual antes de substituir o helper local. Conferir imports de middleware, decoradores e cliente de teste. Executar `pytest --collect-only` até coletar toda a suíte sem suprimir avisos globalmente.
- [ ] Gerar `requirements.txt` e `requirements-aws.txt` em Linux 3.12 com `pip-compile --upgrade --generate-hashes --strip-extras -o requirements.txt pyproject.toml` e repetir com `--extra aws` e o segundo destino. O lock atual veio de Python 3.14 e o Dockerfile fixa 3.12.7. Atualizar imagem 3.12 para patch suportado e digest verificado. Instalar com hashes e executar `pip check` em cada perfil.
- [ ] Rodar `pytest -q`, `ruff check .`, `ruff format --check .`, `mypy` e `pip-audit -r` para cada lock. Se a migração principal atrasar, avaliar patch 3.x em PR separado, com a mesma comparação por advisory e sem presumir cobertura integral.

## 4. P1 · Autenticação e autorização MCP

- [ ] Criar `tests/integration/test_auth_matrix.py` com chaves efêmeras, JWKS simulado e cliente HTTP. Incluir os dois modos, descoberta de recurso protegido, desafio 401 com `resource_metadata`, escopo insuficiente, expiração, rotação de chave, issuer, tenant e audiência incorretos. Recusar ID token, token de Graph e token destinado a outro recurso.
- [ ] Em `src/app/auth/verifier.py` e `checks.py`, aplicar política comum após validação do provedor. Hoje apenas JWT usa RoleEnforcedJWTVerifier. No proxy confirmar a origem confiável das roles no token emitido e após refresh. Exigir `access_as_user` no fluxo delegado e lista válida de roles. Não aceitar roles fornecidas pelo cliente. Preservar read OU admin nas quatro ferramentas até decisão explícita de negócio.
- [ ] Testar `tools/list`, `tools/call` e execução direta após transformações. Sem role, a ferramenta deve ficar oculta e a execução deve ser negada. Garantir que a função não rodou. Usar ferramenta exclusiva de admin na fixture para detectar elevação indevida.
- [ ] No proxy validar PKCE S256, state de uso único, consentimento por cliente e redirects cadastrados. Conferir parâmetro resource e audiência em cada trecho do fluxo com Entra. Proibir repasse de tokens a APIs externas. Documentar em novo ADR a compatibilidade de clientes pré-registrados, CIMD e registro dinâmico antes de habilitar novas modalidades. Manter credenciais de aplicação sem usuário fora do fluxo delegado.
- [ ] Testar renovação, revogação, troca de tenant, vínculo de sessão ao usuário e rejeição de sessão usada como identidade. Revisar `src/app/middleware/audit.py` para registrar decisão, ferramenta e correlação sem payload sensível. Validar em homologação com cliente MCP real antes da liberação.

## 5. P1 · Memória e pasta local

- [ ] Em `tests/unit/test_config.py` e `test_oauth_storage.py`, parametrizar `MCP_OAUTH_STORAGE_BACKEND=file|memory|dynamodb`. Usar memory como padrão do OAuth e `MCP_OAUTH_STORAGE_DIR`. JWT não deve abrir armazenamento nem exigir segredo OAuth. Rejeitar backend inválido e memória em produção.
- [ ] Alterar `build_oauth_client_storage(*, settings: Settings) -> AsyncKeyValue` em `src/app/auth/oauth_storage.py` e a chamada em `verifier.py`. Usar MemoryStore para testes e desenvolvimento descartável, FileTreeStore com diretório privado e volume persistente para instância única. Manter Fernet para persistência e separar chave de criptografia da chave de assinatura.
- [ ] Validar gravação, leitura, expiração, exclusão, isolamento por coleção, reinício, diretório sem permissão e chave incorreta. Estado em memória deve desaparecer ao reiniciar. Testar leitura do formato antigo com dados sintéticos ou planejar novo login. Nunca trocar silenciosamente para memória em caso de falha.

## 6. P2 · DynamoDB opcional

- [ ] Criar `src/app/auth/dynamodb_storage.py` com import sob demanda de `key_value.aio.stores.dynamodb.DynamoDBStore` pelo extra `py-key-value-aio[dynamodb]`. O candidato traz aiobotocore. Usar `AWS_REGION`, `MCP_OAUTH_DYNAMODB_TABLE`, credenciais da role da carga de trabalho e `auto_create=False`. Exigir tabela separada por ambiente e chaves compartilhadas pelas réplicas autorizadas.
- [ ] Descrever em `infra/dynamodb.yaml` tabela com partição string `collection` e ordenação string `key`, TTL conforme atributo serializado pelo adaptador, criptografia, métricas e IAM mínimo. Separar criação e configuração de TTL do acesso da aplicação. Conferir chamadas Describe do driver. Começar sob demanda se o tráfego for irregular e estimar custo de leituras, gravações, armazenamento, backups, logs e KMS antes de provisionar.
- [ ] Criar `tests/integration/test_dynamodb_storage.py` usando DynamoDB Local e validar IAM em conta de teste autorizada. Simular item expirado ainda presente, leituras imediatas entre réplicas, disputa pelo mesmo código, indisponibilidade e limitação de capacidade. Exigir um único resgate bem-sucedido. TTL físico é assíncrono. Se o contrato do driver não garantir consumo atômico, implementar operação condicional no ponto de resgate ou bloquear múltiplas réplicas.
- [ ] Verificar separadamente o estado de transporte MCP. Compartilhar o armazenamento OAuth não assegura continuidade de sessões HTTP. Testar troca de réplica e encerramento dos clientes assíncronos. Registrar estratégia de reautenticação, rotação e reversão em `docs/architecture.md`.

## 7. Critérios de liberação e reversão

- [ ] Criar `.github/workflows/ci.yml` e `.github/dependabot.yml`. Testar versões Python declaradas, PowerShell, imagem sem root, auditoria dos locks, varredura da imagem e detecção de segredos. Fixar actions por SHA e restringir permissões. Manter o scanner original dos seis achados na revalidação.
- [ ] Reconsultar GitHub após merge na branch padrão. Anexar a cada ID o PR, teste e resultado do scanner. Exigir os 66 resolvidos e nenhum alerta novo sem triagem. Não encerrar por simples ausência no pip-audit.
- [ ] Liberar gradualmente em homologação e observar falhas de login, 401/403, erros de armazenamento e latência. Interromper diante de autorização indevida. Manter a última imagem segura e configuração compatível. Em reversão de backend invalidar sessões incompatíveis e solicitar novo login. Não restaurar segredos revogados.

## Referências para implementação

- MCP — [autorização](https://modelcontextprotocol.io/specification/latest/basic/authorization), [segurança](https://modelcontextprotocol.io/specification/latest/basic/security_best_practices), [transportes](https://modelcontextprotocol.io/specification/latest/basic/transports) e [SDK Python](https://github.com/modelcontextprotocol/python-sdk).
- FastMCP — [autorização](https://gofastmcp.com/docs/servers/authorization), [distribuição 4.2.12](https://pypi.org/project/fastmcp-slim/4.2.12/) e [armazenamento 0.5.0](https://pypi.org/project/py-key-value-aio/0.5.0/).
- Identidade — [validação de claims do Entra](https://learn.microsoft.com/en-us/entra/identity-platform/claims-validation), [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700), [RFC 9728](https://www.rfc-editor.org/rfc/rfc9728) e [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707).
- AWS — [TTL](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html), [consistência](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html) e [preços](https://aws.amazon.com/dynamodb/pricing/). Revisão complementar pelo [OWASP MCP Top 10](https://owasp.org/www-project-mcp-top-10/).
