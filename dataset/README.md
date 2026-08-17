# Product dataset

This directory contains 100 electronics product JSON files with sequential IDs from `001` to `100`. Files follow the `<id>_<product>.json` naming pattern; for example, `001_mouse.json`.

The documents describe static product data and the supported way to request dynamic attributes. Price and availability are intentionally excluded because they are returned by the product API through `GET /products/{product_id}`.

## Bedrock Knowledge Bases

Amazon Bedrock Knowledge Bases reliably ingest text documents such as `.md` and `.txt`. If the console does not accept JSON as a source, convert each `knowledge_base_text` field to a Markdown file before uploading it to the data-source S3 bucket. Keep these JSON files as the versioned structured source.

After uploading the documents, run **Sync** on the Knowledge Base data source.

## Local backend

The backend accepts product IDs from `001` to `100` and exposes a local catalog at `GET /products/{product_id}`. Its prices and availability are deterministic test data, not real inventory. When `EXTERNAL_API_BASE_URL` is configured, the external API must implement the same endpoints to provide live data.
