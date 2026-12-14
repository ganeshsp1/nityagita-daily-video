"""Publishes a generated video as an Instagram Reel (Instagram API with
Instagram Login). The video must already be at a public URL.

usage: python3 publish/instagram_post.py <public_video_url> <meta.json>
env:   IG_USER_ID, IG_ACCESS_TOKEN (required)
       IG_API_VERSION (default: v23.0)
prints the Reel permalink on success.
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

API = f"https://graph.instagram.com/{os.environ.get('IG_API_VERSION', 'v23.0')}"


def call(method, path, **params):
    params["access_token"] = os.environ["IG_ACCESS_TOKEN"]
    data = urllib.parse.urlencode(params)
    if method == "GET":
        req = urllib.request.Request(f"{API}/{path}?{data}")
    else:
        req = urllib.request.Request(f"{API}/{path}", data=data.encode(), method="POST")
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def wait_for_container(container_id, label="media"):
    """Poll Instagram container until FINISHED."""
    for _ in range(60):
        status = call("GET", container_id, fields="status_code,status").get("status_code")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            sys.exit(f"Instagram could not process {label}: {status}")
        time.sleep(10)
    sys.exit(f"Timed out waiting for Instagram to process {label}")


def publish_reel(user, video_url, caption):
    container = call("POST", f"{user}/media", media_type="REELS", video_url=video_url,
                     caption=caption, share_to_feed="true")["id"]
    wait_for_container(container, "video")
    return call("POST", f"{user}/media_publish", creation_id=container)["id"]


def publish_image(user, image_url, caption):
    container = call("POST", f"{user}/media", image_url=image_url, caption=caption)["id"]
    wait_for_container(container, "image")
    return call("POST", f"{user}/media_publish", creation_id=container)["id"]


def publish_carousel(user, image_urls, caption):
    if len(image_urls) < 2:
        sys.exit("Carousel requires at least 2 image URLs")
    children = []
    for idx, url in enumerate(image_urls):
        child_id = call("POST", f"{user}/media", image_url=url, is_carousel_item="true")["id"]
        wait_for_container(child_id, f"carousel item {idx + 1}")
        children.append(child_id)
    container = call("POST", f"{user}/media", media_type="CAROUSEL",
                     children=",".join(children), caption=caption)["id"]
    wait_for_container(container, "carousel")
    return call("POST", f"{user}/media_publish", creation_id=container)["id"]


def main():
    args = sys.argv[1:]
    user = os.environ["IG_USER_ID"]

    if len(args) >= 3 and args[0] == "--image":
        image_url, meta_path = args[1], args[2]
        meta = json.load(open(meta_path, encoding="utf-8"))
        media_id = publish_image(user, image_url, meta["instagram_caption"])
    elif len(args) >= 4 and args[0] == "--carousel":
        meta_path = args[-1]
        image_urls = args[1:-1]
        meta = json.load(open(meta_path, encoding="utf-8"))
        media_id = publish_carousel(user, image_urls, meta["instagram_caption"])
    elif len(args) == 2:
        video_url, meta_path = args
        meta = json.load(open(meta_path, encoding="utf-8"))
        media_id = publish_reel(user, video_url, meta["instagram_caption"])
    else:
        sys.exit("Usage:\n"
                 "  instagram_post.py <video_url> <meta.json>\n"
                 "  instagram_post.py --image <image_url> <meta.json>\n"
                 "  instagram_post.py --carousel <url1> <url2> ... <meta.json>")

    print(call("GET", media_id, fields="permalink").get("permalink", media_id))


if __name__ == "__main__":
    main()
