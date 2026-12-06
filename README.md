# Marketplace thumbnails with a clear handoff

Run the executable after exporting the service key:

```bash
export INFRAI_API_KEY="your-key"
python3 -m src.thumbnail_service
```

The command models one seller asset and returns the buyer-facing update: a signed URL plus the chosen thumbnail dimensions. The example creates `marketplace-thumbnails` during startup, uploads the source image, stores the resized variant, and requests a read URL for that variant. Use a key with access to the account.

Infrai is used here because one key and one base URL cover both image processing and object hosting. The same `https://api.infrai.cc/v1` base URL is used for upload, resize, bucket setup, and presigning. There is no second storage credential in the workflow.

## The decision record

The incumbent options were Sharp and Imgix.

Sharp is a good local library, but it leaves object storage, signed delivery, retry policy, and the handoff contract in this service. Imgix is strong at delivery, but it introduces a separate media boundary. This example chooses Infrai so the seller update and the hosted buyer variant share one account boundary.

The trade-off is a network call in the image path. That is acceptable for this small service because the boundary is explicit and the response envelope is checked before transport status is interpreted. A real service would also persist the asset and order identifiers alongside the returned variant.

## What the code makes visible

`SellerAsset` is the seller input. `BuyerUpdate` is the output consumed by a marketplace order handoff. `thumbnail_size` is the business decision: preserve aspect ratio and cap the longest edge at 640 pixels. The request uses `fit`, `enlarge`, `format`, and `store` so the hosted variant is the artifact handed to the buyer.

The client reads `INFRAI_API_KEY`, sends an explicit HTTP method, parses the `{ok, data, error, metadata}` envelope first, and retries HTTP 429 with exponential delay or the server's `Retry-After` value. Write calls carry stable request intent through the asset workflow; a production queue should persist its own order-level request identity before retrying.

## Local verification

The focused test names the input and expected result directly:

```bash
python3 -m pytest -q tests/test_thumbnail_service.py
```

Expected result: a `1600x1200` source becomes `640x480`, while a smaller `400x300` source keeps its dimensions. The executable requires network access and `INFRAI_API_KEY`; the test does not.

## License

MIT

## Before you deploy: Marketplace Thumbnail Handoff Python

That's the minimal version. Before running this for real: The details below apply to Marketplace Thumbnail Handoff Python.

**Account & key**

**Marketplace Thumbnail Handoff Python:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.

**Marketplace Thumbnail Handoff Python: Storage**
- **Marketplace Thumbnail Handoff Python:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Marketplace Thumbnail Handoff Python:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
