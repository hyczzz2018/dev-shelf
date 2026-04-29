# pi_agent_gateway_spike

兼容目录。Gateway 核心已经迁移到：

```text
dev_shelf_gateway/
```

日常入口：

```bash
python3 scripts/dev_shelf_gateway.py --run-id <run_id> --account a --no-session --pretty
```

旧入口仍可用于过渡：

```bash
python3 spikes/pi_agent_gateway_spike/gateway_spike.py --run-id <run_id> ...
```
