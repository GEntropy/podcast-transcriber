#!/usr/bin/env python3
"""Resolve Apple Podcasts URL to audio file URL and metadata."""

from __future__ import annotations

import re
import json
import sys
from urllib.parse import urlparse, parse_qs, unquote

import requests
import feedparser


def parse_apple_url(url: str) -> tuple[str | None, str | None]:
    """Extract podcast_id and episode_id from Apple Podcasts URL."""
    parsed = urlparse(url)
    id_match = re.search(r"/id(\d+)", parsed.path)
    podcast_id = id_match.group(1) if id_match else None
    params = parse_qs(parsed.query)
    episode_id = params.get("i", [None])[0]
    return podcast_id, episode_id


def resolve_via_itunes_api(podcast_id: str, episode_id: str | None) -> dict | None:
    """Try iTunes Lookup API to get episode audio URL and metadata."""
    lookup_url = f"https://itunes.apple.com/lookup?id={podcast_id}&entity=podcastEpisode&limit=300"
    resp = requests.get(lookup_url, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    if data.get("resultCount", 0) == 0:
        return None

    podcast_info = None
    episode_info = None

    for result in data.get("results", []):
        if result.get("wrapperType") == "collection":
            podcast_info = result
        elif result.get("wrapperType") == "podcastEpisode":
            if episode_id and str(result.get("trackId")) == episode_id:
                episode_info = result
                break

    if not episode_info and not episode_id:
        episodes = [r for r in data["results"] if r.get("wrapperType") == "podcastEpisode"]
        if episodes:
            episode_info = episodes[0]

    if not episode_info:
        return None

    return {
        "audio_url": episode_info.get("episodeUrl"),
        "title": episode_info.get("trackName", "Unknown"),
        "show_name": podcast_info.get("collectionName", "") if podcast_info else episode_info.get("collectionName", ""),
        "published": episode_info.get("releaseDate", "")[:10],
        "description": episode_info.get("description", ""),
        "duration_ms": episode_info.get("trackTimeMillis"),
        "feed_url": podcast_info.get("feedUrl") if podcast_info else None,
    }


def resolve_via_rss(feed_url: str, episode_id: str | None, episode_title: str | None = None) -> dict | None:
    """Parse RSS feed to find episode audio URL."""
    feed = feedparser.parse(feed_url)
    if not feed.entries:
        return None

    target = None
    for entry in feed.entries:
        if episode_title and episode_title.lower() in entry.get("title", "").lower():
            target = entry
            break

    if not target:
        target = feed.entries[0]

    audio_url = None
    for link in target.get("links", []):
        if link.get("type", "").startswith("audio/") or link.get("rel") == "enclosure":
            audio_url = link.get("href")
            break
    if not audio_url:
        for enc in target.get("enclosures", []):
            audio_url = enc.get("href")
            break

    if not audio_url:
        return None

    return {
        "audio_url": audio_url,
        "title": target.get("title", "Unknown"),
        "show_name": feed.feed.get("title", ""),
        "published": "",
        "description": target.get("summary", ""),
        "duration_ms": None,
        "feed_url": feed_url,
    }


def resolve(url: str) -> dict:
    """Main resolution: try iTunes API, then RSS, raise on failure."""
    podcast_id, episode_id = parse_apple_url(url)
    if not podcast_id:
        raise ValueError(f"Cannot parse Apple Podcasts URL: {url}")

    result = resolve_via_itunes_api(podcast_id, episode_id)
    if result and result.get("audio_url"):
        return result

    if result and result.get("feed_url"):
        rss_result = resolve_via_rss(result["feed_url"], episode_id, result.get("title"))
        if rss_result and rss_result.get("audio_url"):
            rss_result["title"] = result.get("title") or rss_result["title"]
            rss_result["show_name"] = result.get("show_name") or rss_result["show_name"]
            rss_result["published"] = result.get("published") or rss_result["published"]
            return rss_result

    raise RuntimeError(
        f"Cannot resolve audio URL. iTunes API and RSS both failed for podcast_id={podcast_id}. "
        f"Try providing the audio URL directly with --audio-url."
    )


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: resolve_url.py <apple_podcasts_url>")
        sys.exit(1)
    info = resolve(sys.argv[1])
    print(json.dumps(info, ensure_ascii=False, indent=2))
