"""Marketplace thumbnail workflow with a small Infrai HTTP client."""

from __future__ import annotations

import base64
import json
import os
import time
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


class InfraiClient:
    def __init__(self, key: str | None = None, base_url="https://api.infrai.cc/v1"):
        self.key = key or os.environ.get("INFRAI_API_KEY", "")
        if not self.key:
            raise ValueError("INFRAI_API_KEY is required")
        self.base_url = base_url.rstrip("/")

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = json.dumps(body).encode() if body is not None else None
        request = Request(
            self.base_url + path,
            data=payload,
            method=method,
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
        )
        for attempt in range(4):
            try:
                with urlopen(request, timeout=30) as response:
                    status = response.status
                    raw = response.read()
            except HTTPError as error:
                status = error.code
                raw = error.read()
                if status == 429 and attempt < 3:
                    retry_after = error.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after else 2**attempt
                    time.sleep(delay)
                    continue
                if status >= 500:
                    raise RuntimeError(f"Infrai transport status {status}") from error
            except URLError as error:
                raise RuntimeError("Infrai transport failed") from error
            envelope = json.loads(raw.decode())
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(str(error.get("code", "REQUEST_FAILED")), error, status)
            return envelope
        raise RuntimeError("request retry budget exhausted")

    def ensure_bucket(self, bucket: str) -> dict[str, Any]:
        return self.request("POST", "/storage/bucket/create", {"name": bucket})

    def upload(self, content: bytes, filename: str) -> dict[str, Any]:
        return self.request("POST", "/image/upload", {"file": base64.b64encode(content).decode(), "filename": filename})

    def resize(self, image: str, width: int, height: int, store: bool = True) -> dict[str, Any]:
        return self.request("POST", "/image/resize", {
            "image": image, "width": width, "height": height,
            "fit": "cover", "enlarge": False, "format": "webp", "store": store,
        })

    def serve(self, bucket: str, key: str) -> dict[str, Any]:
        return self.request("POST", f"/storage/object/presign/{bucket}/{key}", {
            "op": "get", "expires_seconds": 900,
            "response_disposition": "inline",
        })


@dataclass(frozen=True)
class SellerAsset:
    filename: str
    content: bytes


@dataclass(frozen=True)
class BuyerUpdate:
    thumbnail_url: str
    width: int
    height: int


def thumbnail_size(source_width: int, source_height: int, edge: int = 640) -> tuple[int, int]:
    """Keep the product image ratio while bounding its longest edge."""
    if source_width <= 0 or source_height <= 0:
        raise ValueError("image dimensions must be positive")
    scale = min(1.0, edge / max(source_width, source_height))
    return round(source_width * scale), round(source_height * scale)


def publish_thumbnail(client: InfraiClient, asset: SellerAsset, source_width: int, source_height: int) -> BuyerUpdate:
    bucket = "marketplace-thumbnails"
    client.ensure_bucket(bucket)
    uploaded = client.upload(asset.content, asset.filename)
    image_id = uploaded["data"]["id"]
    width, height = thumbnail_size(source_width, source_height)
    resized = client.resize(image_id, width, height)
    object_key = resized["data"]["key"]
    signed = client.serve(bucket, object_key)
    return BuyerUpdate(signed["data"]["url"], width, height)


def main() -> None:
    client = InfraiClient()
    image = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    update = publish_thumbnail(client, SellerAsset("shoe.png", image), 1600, 1200)
    print(json.dumps({"buyer_update": update.thumbnail_url, "size": [update.width, update.height]}))


if __name__ == "__main__":
    main()
