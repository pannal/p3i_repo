"""
   Copyright (C) 2015- enen92
   This file is part of screensaver.atv4 - https://github.com/enen92/screensaver.atv4

   SPDX-License-Identifier: GPL-2.0-only
   See LICENSE for more information.
"""

import http.client
import ssl
from urllib import request
from urllib.parse import urlsplit

import xbmcaddon
import xbmcgui

APPLE_AERIAL_HOSTS = {"sylvan.apple.com"}

addon = xbmcaddon.Addon()
addon_path = addon.getAddonInfo("path")
addon_icon = addon.getAddonInfo("icon")
dialog = xbmcgui.Dialog()


def translate(text):
    return addon.getLocalizedString(text)


def notification(header, message, time=2000, icon=addon_icon,
                 sound=True):
    xbmcgui.Dialog().notification(header, message, icon, time, sound)


# Given a block and a set of keys to check, return the first one we find a nonempty value for
def find_ranked_key_in_dict(dict, key_list):
    for key in key_list:
        if key in dict:
            return dict[key]
    # Explicitly return None if no value exists
    return None


# Compute the struct where we'll keep the preferred URL key ordering. The earlier we append, the higher the priority
def compute_block_key_list(enable_4k, enable_hdr, enable_hevc):
    block_key_list = []
    # Possible URL keys are "url-1080-H264","url-1080-SDR","url-1080-HDR","url-4K-SDR","url-4K-HDR"
    if enable_hevc:
        if enable_hdr and enable_4k:
            # We have all features. Get 4K HDR/SDR first, then 1080 HDR/SDR, then H264
            block_key_list.append("url-4K-HDR")
            block_key_list.append("url-4K-SDR")
            block_key_list.append("url-1080-HDR")
        if enable_hdr and not enable_4k:
            # We have all HDR but not 4K. Get 1080 HDR/SDR, then H264
            block_key_list.append("url-1080-HDR")
        if enable_4k and not enable_hdr:
            # We have all 4K but not HDR. Get 4K SDR, then 1080 SDR, then H264
            block_key_list.append("url-4K-SDR")
        # We don't have 4K or HDR. Get 1080 SDR, then H264
        block_key_list.append("url-1080-SDR")

    # Always check H264 as the default option
    block_key_list.append("url-1080-H264")
    return block_key_list


def is_apple_aerial_https(url):
    """Return True when url is an HTTPS stream on Apple's private-CA Aerial CDN."""
    parsed = urlsplit(str(url))
    return (
        parsed.scheme.lower() == "https"
        and (parsed.hostname or "").lower() in APPLE_AERIAL_HOSTS
    )


class AppleAerialHTTPSHandler(request.HTTPSHandler):
    """Choose the TLS context per request, so every redirect hop is checked.

    Only requests to Apple's private-CA Aerial host skip certificate
    verification. Any other HTTPS host, including one reached by a redirect
    from Apple, gets Python's normal verified context.
    """

    def https_open(self, req):
        if is_apple_aerial_https(req.full_url):
            context = ssl._create_unverified_context()
        else:
            context = ssl.create_default_context()
        return self.do_open(http.client.HTTPSConnection, req, context=context)


def open_url(url):
    """Open url with certificate verification relaxed only for Apple's Aerial host."""
    return request.build_opener(AppleAerialHTTPSHandler()).open(url)


def kodi_playback_url(item):
    """Disable peer verification and redirects only for Apple's private-CA host.

    Kodi's CCurlFile applies peer verification and redirect following to the
    same curl handle, so redirect-limit=0 is always paired with
    verifypeer=false to prevent redirects from carrying the exception to
    another HTTPS host.
    """
    text = str(item)
    base, sep, raw_options = text.partition("|")
    if not is_apple_aerial_https(base):
        return item

    options = []
    if sep and raw_options:
        for part in raw_options.split("&"):
            if not part:
                continue
            key = part.split("=", 1)[0].lower()
            if key in ("verifypeer", "redirect-limit"):
                continue
            options.append(part)

    options.extend(("verifypeer=false", "redirect-limit=0"))
    return f"{base}|{'&'.join(options)}"
