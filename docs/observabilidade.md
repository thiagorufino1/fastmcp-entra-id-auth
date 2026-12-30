# Observabilidade e auditoria do MCP

O servidor emite JSON em stdout por padrão (`LOG_STREAM=stderr` opcional) no nível INFO. A exportação OTLP é opcional e fica desligada por padrão. Para saber quem executou uma ferramenta, procure `mcp.tool.call.success` ou `mcp.tool.call.error` e use o par `tid` e `oid`. Para investigar a chamada, siga `request_id` e, com telemetria habilitada, `trace_id`.

## Executar localmente

1. Instale o perfil completo em ambiente virtual limpo. Ele inclui o driver opcional de AWS, mas só acessa DynamoDB quando configurado como backend. Para instalar apenas telemetria sem o driver AWS, use `python -m pip install ".[telemetry]"` em ambiente separado. Esse comando resolve as dependências sem o lock.

   ```sh
   python -m pip install --require-hashes -r requirements-observability.txt
   python -m pip install --no-deps .
   python -m pip check
   ```

2. Em um terminal, inicie o [Collector Contrib](https://github.com/open-telemetry/opentelemetry-collector-releases/releases/tag/v0.167.0) na mesma máquina ou rede de loopback da aplicação.

   ```sh
   otelcol-contrib --config infra/observability/collector-local.yaml
   ```

3. Em outro terminal, use o perfil JWT ou OAuth do [guia de operação](operacao-mcp.md). No PowerShell, habilite a exportação apenas para esse processo e seus filhos.

   ```powershell
   $env:OTEL_ENABLED = 'true'
   $env:MCP_ENVIRONMENT = 'local'
   $env:OTEL_SERVICE_NAME = 'fastmcp-entra-id-auth'
   $env:OTEL_EXPORTER_OTLP_ENDPOINT = 'http://127.0.0.1:4318'
   $env:OTEL_EXPORTER_OTLP_PROTOCOL = 'http/protobuf'
   $env:OTEL_EXPORTER_OTLP_TIMEOUT = '5'
   $env:OTEL_METRIC_EXPORT_INTERVAL = '30000'
   python -m app
   ```

4. Execute `python scripts/verify_entra.py` em outro terminal para o [registro JWT do laboratório](validacao-entra-mcp.md). O Collector local exibe totais por lote. O servidor imprime eventos JSON. Aguarde ao menos um intervalo de métricas. Para testar sem login, rode `python -m pytest tests/integration/test_telemetry.py -q`. O teste usa um receptor OTLP próprio em loopback.

Mantenha `LOG_LEVEL=INFO`. Níveis mais restritivos removem os eventos de sucesso e afetam painéis por log. Use `OTEL_ENABLED=false` e reinicie para voltar ao JSON local. O SDK é criado durante o lifespan ASGI em `python -m app`. Não desative lifespan. Os provedores privados exportam os três sinais por HTTP/protobuf. Não dependem de instrumentação automática global. Evite ativar outro agente que duplique spans ou colete payloads. Somente endpoints de loopback aceitam HTTP sem TLS.

## Interpretar os eventos

| Pergunta | Campo ou evento |
|---|---|
| Qual usuário e diretório? | `oid`, `tid` e `subject`, quando presentes no token validado. Sem identidade válida, não atribua a tentativa a um usuário. |
| Qual cliente? | `entra_client_id` vem de azp ou appid. Em OAuth pode identificar o proxy. `client_reported_name` e `client_reported_version` são autodeclarados e não provam a origem. |
| Quando, de onde e com quais permissões? | `timestamp` UTC, `client_ip`, `roles`, `scopes`, `auth_mode` e `auth.role.check`. Uma verificação pode ocorrer na listagem, sem execução. |
| Qual operação? | `mcp.method.name`, `tool`, `mcp.tools.list`, `mcp.tool.call.start`, `mcp.tool.call.success` ou `mcp.tool.call.error`. A duração da ferramenta aparece em `duration_ms`. |
| Como correlacionar? | `X-Request-ID` da resposta corresponde a `request_id`. `client_session` é um hash truncado. `trace_id` reúne spans HTTP, autenticação e execução. Um fluxo OAuth envolve várias requisições. |
| Por que falhou? | `auth.token.rejected`, `auth.token.invalid`, `auth.oauth.rejected`, `auth.role.check`, `mcp.http.completed` e tipo da exceção quando disponível. Um 401 inicial pode ser descoberta normal. Um 403 pode ser bloqueio de origem. Um erro MCP pode chegar com HTTP 200. |

As métricas de ferramenta são `mcp.tool.calls`, `mcp.tool.errors` e `mcp.tool.duration`. Há contadores de respostas 401 e 403 (`mcp.auth.failures` e `mcp.auth.denied`), de falhas de refresh e armazenamento, histogramas de duração HTTP e armazenamento em ms e contagem de requisições ativas. `mcp.sessions.started` conta inicializações. `mcp.sessions.active` estima sessões distintas que chamaram ferramentas nos últimos cinco minutos por processo, com teto de 10 mil. Não equivale ao número exato de conexões abertas. Mantenha IDs, usuários, URLs, chaves e mensagens de erro fora dos rótulos de métricas.

Ao integrar outro serviço, use nomes estáveis e encaminhe somente contexto de rastreamento para destinos confiáveis. O serviço de destino precisa extrair W3C Trace Context. O MCP inicia um trace por requisição e não aceita automaticamente uma identidade de trace fornecida pela internet.

```python
from app.telemetry import downstream

with downstream("inventory", "read") as headers:
    response = await client.get(url, headers=headers)
    response.raise_for_status()
```

## EKS com Fluent Bit

O servidor HTTP escreve um evento JSON por linha em stdout. O agente do nó precisa ler `/var/log/containers/*.log`, incluir o namespace e o contêiner e ter uma saída configurada. O perfil padrão do [Fluent Bit para Container Insights](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Container-Insights-setup-logs-FluentBit.html) encaminha esses arquivos para `/aws/containerinsights/<cluster>/application`. Aplique o parser de contêiner e habilite a interpretação do JSON interno para consultar `request_id` e `tool` como campos. Confira os filtros de stream e as permissões da role do agente. Verifique primeiro com `kubectl logs` e depois busque o mesmo `request_id` no destino. A coleta de logs funciona com `OTEL_ENABLED=false`. Traces e métricas exigem o pipeline OTLP.

## CloudWatch e X-Ray

Use o [template CloudFormation](../infra/observability/cloudwatch.yaml) em uma pilha por ambiente. Revise a política IAM antes de associá-la à role do Collector. O template cria o grupo de logs, política, painel, filtros e dois alarmes. Informe um tópico SNS existente em `NotificationTopic` para receber notificações. Sem tópico, os alarmes apenas mudam de estado. Os limiares iniciais são três erros de ferramenta ou dez respostas 403 em cinco minutos. Ajuste-os ao volume real.

Use [collector-aws.yaml](../infra/observability/collector-aws.yaml) com `AWS_REGION`, `MCP_LOG_GROUP` e `MCP_METRIC_NAMESPACE` das saídas da pilha e defina `MCP_LOG_STREAM` exclusivo por instância. A região é a da pilha. O Collector envia eventos JSON ao CloudWatch Logs, métricas via EMF e spans ao X-Ray. Não envie a mesma saída ao mesmo grupo via awslogs, pois isso duplicaria os alarmes por log. No ECS, use sidecar na mesma tarefa com rede compartilhada. Para construir a imagem use `docker build --build-arg LOCKFILE=requirements-observability.txt -t mcp-otel .`.

Exemplo para [CloudWatch Logs Insights](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/CWL_QuerySyntax.html), substituindo o identificador pelo valor recebido no cliente.

```text
fields @timestamp, event, tid, oid, tool, decision, reason, status, duration_ms, trace_id
| filter request_id = "ID_DA_REQUISICAO"
| sort @timestamp asc
```

## Dynatrace

Use [collector-dyn.yaml](../infra/observability/collector-dyn.yaml) como alternativa ao perfil AWS. Configure no Collector `DT_OTLP_ENDPOINT` com a URL HTTPS base da [API OTLP](https://docs.dynatrace.com/latest/ingest/opentelemetry/otlp-api), terminada em `/api/v2/otlp` para SaaS, e injete `DT_API_TOKEN` por cofre. Limite o token a `logs.ingest`, `metrics.ingest` e `openTelemetryTrace.ingest`. O Collector converte métricas cumulativas em delta.

O [modelo de painel](../infra/observability/dynatrace.json) tem cinco consultas DQL. Valide a importação no tenant ou copie as consultas para blocos do Dashboards. Ajuste o filtro de serviço e ambiente ao mapeamento do OpenPipeline. O modelo pressupõe o corpo JSON em `content`. Crie duas [regras de anomalia](https://docs.dynatrace.com/latest/intelligence/anomaly-detection-app/configure-an-advanced-ad) usando os blocos de [alerts.dql](../infra/observability/alerts.dql) separadamente. Os limiares de exemplo são por minuto. Vincule uma notificação e confirme a entrega com dados de homologação.

## Operação segura e custos

- Não exporte argumentos, respostas, tokens, dados de consentimento ou segredos. Revise também logs de bibliotecas, proxy e coleta de stdout. A filtragem de campos do aplicativo não sanitiza automaticamente texto livre de terceiros.
- Trate IPs, IDs e hashes como dados pessoais. Restrinja leitura e exportação por função. Separe acesso operacional de administração. Audite alterações e proteja arquivos de auditoria contra exclusão conforme a política da organização.
- A retenção inicial do grupo AWS é de 30 dias. O grupo é preservado ao excluir a pilha. Configure retenção equivalente no Dynatrace e revise acesso e custos. Ingestão, armazenamento, métricas, traces, consultas do painel, alarmes e notificações podem gerar cobrança.
- Monitore indisponibilidade do Collector, filas, descartes e ausência de sinais com verificação externa. Os lotes em memória podem ser perdidos em falhas. Os alarmes de erro não detectam interrupção total da coleta. Para auditoria regulatória, adicione armazenamento durável e retenção imutável.
- Antes de liberar, valide o perfil com `otelcol-contrib validate --config CAMINHO`, confira ingestão no destino, simule falhas controladas e confirme alerta e recuperação. O Collector 0.167.0 foi usado na validação local.

Para atualizar o perfil com hashes execute `uv pip compile pyproject.toml --extra telemetry --extra aws --python-version 3.11 --universal --generate-hashes --no-header -o requirements-observability.txt` e repita testes e auditoria. Consulte também [OpenTelemetry no FastMCP](https://gofastmcp.com/docs/servers/telemetry) e [configuração do Collector](https://opentelemetry.io/docs/collector/configuration/).
