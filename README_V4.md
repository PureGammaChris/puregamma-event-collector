# V4 — Telegram automatic English → Simplified Chinese translation

This is an additive patch to an existing PureGamma RSS & Event Collector on
`instabox-pg-test`; it is NOT a fresh deployment and it does not change feed
sources, article/event deduplication, priorities, Telegram credentials or group
reader authorization. It is compatible with the original V1 and V3 deployments.

## Features

- Every English RSS title sent via the existing Telegram outbox is translated
  locally to Simplified Chinese using LibreTranslate/Argos (`en` → `zh`).
- Telegram message has Chinese headline, English original, original source URL,
  Chinese category label, priority and timestamp. P2 digest titles are also
  translated. Already-Chinese titles are not retranslated.
- Initial historical articles stay silent; old delivered Telegram messages are
  unchanged. Translation is done **after** ingestion, dedupe, classification and
  queuing. Translation results are cached in the same SQLite DB.
- If translation is unavailable, English messages remain pending for retry. A
  system without a ready model cannot claim Chinese delivery success. Chinese
  translation may be imperfect for names/tickers; compare linked original.
- No news data is submitted to third-party hosted translation APIs: the model
  runs in its own container on InstaBox. First start must download the model.

## Resources

- LibreTranslate `v1.9.6`: capped at 1.25 vCPU, 2560 MiB memory.
- Existing RSSHub/collector remain unchanged in capacity.
- Translation service has no host/public port; accessible only over Docker
  network `events`; only English and Chinese models loaded.
- Model storage is a persistent Docker named volume `libretranslate_models`.
  Ensure available disk space for Docker image and translation models.

## Enable translation from a source checkout

Log in to the VM and work from the existing collector deployment directory.
The public source includes `src/translation.py`, `src/verify_translation.py`
and the LibreTranslate service in `compose.override.yaml`. For an older
installation, stage the source in a separate directory and compare it with
the installed collector before applying updates. Take an online SQLite backup
of `data/events.db` and preserve the existing `.env`, `secrets/`, `data/`,
Docker volumes, `config/sources.json` and local Compose customizations. Apply
updates to the original Compose project so it continues using the same volumes.

With the updated source and Compose files in the deployment directory and
the existing RSSHub service running, start the translation service and apply
the collector configuration:

```sh
docker compose config -q
docker compose up -d --no-deps libretranslate collector
docker compose ps libretranslate collector
docker compose logs --tail=30 collector
```

Once LibreTranslate is healthy, the following optional check translates a sample
and sends one labeled test message to the configured Telegram chat:

```sh
docker compose exec collector python /app/verify_translation.py
```

If the model is still downloading, events are retained in the SQLite outbox
until translation is available. If you want to temporarily disable translation
(for example, under resource pressure), edit `compose.override.yaml` and set
`TRANSLATE_ENABLED: 'false'`; then `docker compose up -d --no-deps collector`.
This allows English notifications again, so the Chinese-only guarantee stops.

**Note:** InstaBox's idle auto-pause must be disabled separately using
`instabox auto-suspend instabox-pg-test 0` from an authenticated InstaBox CLI
with manual-lifecycle permission. A Docker restart policy cannot override
server suspension.
