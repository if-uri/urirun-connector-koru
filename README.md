# urirun-connector-koru

Native `koru://` URI surface over [koru](https://github.com/semcod/koru) closed-loop
automation — so autonomous generation composes as URI processes, exactly like urivision.

| route | does |
|---|---|
| `koru://{node}/doctor/query/report` | koru diagnostics for a project (in-process, read-only) |
| `koru://{node}/catalog/query/list` | koru's capability/context catalog |
| `koru://{node}/queue/command/next` | run ONE queue ticket (claim → generate/fix → verify → done) |
| `koru://{node}/cycle/command/run` | run bounded closed-loop cycles |

The autonomy loop closes over URI: the reasoner finds a capability blocked → a
`koru://host/queue/command/next` step drives koru to generate the missing connector.
Config via `KORU_BIN` / `KORU_PROJECT`. Part of the ifURI solution · Apache-2.0
