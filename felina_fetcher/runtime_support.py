"""Shared runtime collection anchors for the canonical application build.

Not invoked on startup; the imports are visible to generic PyInstaller
analysis. The engine contract separately checks availability before activation.
Technology hooks collect package data/native modules in the target runtime.
"""
def collection_anchors():
    import requests, requests.adapters, requests.auth
    import bs4
    import feedparser
    import yt_dlp, yt_dlp.globals, yt_dlp.utils, yt_dlp_ejs
    import urllib3.util.retry
    import argparse, concurrent.futures, csv, email.utils, html, http, ipaddress
    import itertools, mimetypes, queue, signal, subprocess, tempfile, threading
    import sqlite3, xml.etree.ElementTree, zipfile
    import PyQt6.QtWidgets, PyQt6.QtCore, PyQt6.QtGui
    import felina_fetcher.engines, felina_fetcher.engine_api
    import felina_fetcher.core.engine_contract, felina_fetcher.core.product
