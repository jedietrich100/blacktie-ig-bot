"""Circus-only Buffer sender. A Buffer receipt is not proof of an Instagram post."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time

import requests
from publish_daily import ROOT, ZONE, JOKES, RELAUNCH_JOKE_START, render

CHANNEL = "6b27452401be4a856c80293d"
USERNAME = "circuspeanutsdaily"
LEDGER = ROOT / "circus/buffer_ledger.json"
HISTORY = ROOT / "circus/ledger.json"
API = "https://api.buffer.com"

def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

def gql(key, query):
    response = requests.post(API, headers={"Authorization": "Bearer " + key},
                             json={"query": query}, timeout=45)
    if not response.ok:
        raise RuntimeError(f"Buffer HTTP {response.status_code}; inspect Circus connection")
    data = response.json()
    if data.get("errors"):
        raise RuntimeError("Buffer GraphQL request failed; inspect Circus connection")
    return data["data"]

def normalize(val):
    return re.sub(r"[^a-z0-9]", "", str(val).lower())

def verify(key):
    orgs = gql(key, "query { account { organizations { id } } }")["account"]["organizations"]
    matches = []
    for org in orgs:
        org_id = str(org["id"])
        query = "query { channels(input: { organizationId: " + json.dumps(org_id) + " }) { id name service } }"
        for channel in gql(key, query)["channels"]:
            if str(channel["id"]) == CHANNEL:
                matches.append((org_id, channel))
    if len(matches) != 1:
        raise RuntimeError("Exact Circus channel is missing or ambiguous; no publication attempted")
    org, ch = matches[0]
    if normalize(ch["name"]) != USERNAME or normalize(ch["service"]) != "instagram":
        raise RuntimeError("Channel username/platform mismatch; no publication attempted")
    print("Verified Buffer Instagram channel @" + USERNAME + " (" + CHANNEL + ")")
    return org

def persist(ledger, message, extra=()):
    LEDGER.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    git("config", "user.name", "circus-peanuts-bot")
    git("config", "user.email", "actions@users.noreply.github.com")
    git("add", str(LEDGER.relative_to(ROOT)), *extra)
    if git("diff", "--cached", "--name-only"):
        git("commit", "-m", message)
        for attempt in range(3):
            git("pull", "--rebase", "origin", "main")
            try:
                git("push", "origin", "HEAD:main")
                return
            except subprocess.CalledProcessError:
                if attempt == 2:
                    raise
                time.sleep(3)

def create_post(key, url, caption):
    query = """mutation CreatePost {
      createPost(input: {
        text: %s
        channelId: %s
        schedulingType: automatic
        mode: shareNow
        assets: [{ image: { url: %s } }]
        metadata: { instagram: { type: post, shouldShareToFeed: true } }
      }) {
        ... on PostActionSuccess { post { id status dueAt } }
        ... on MutationError { message }
      }
    }""" % (json.dumps(caption), json.dumps(CHANNEL), json.dumps(url))
    return gql(key, query)["createPost"]

def main():
    if os.getenv("GITHUB_REPOSITORY") != "jedietrich100/blacktie-ig-bot":
        raise RuntimeError("Unexpected repository; blocked")
    key = os.environ.get("CIRCUS_BUFFER_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Buffer API credential unavailable")
    org = verify(key)
    if os.environ.get("CIRCUS_VERIFY_ONLY") == "true":
        # Also ensure the original mascot renderer still works.
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            render(JOKES[RELAUNCH_JOKE_START], Path(directory) / "preview.jpg")
        print("PASS: identity and original mascot renderer verified; no post submitted")
        return
    now = dt.datetime.now(ZONE)
    day = now.date().isoformat()
    if os.getenv("GITHUB_EVENT_NAME") == "schedule" and now.hour < 12:
        print("Before the local noon posting window; no submission")
        return
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    old = json.loads(HISTORY.read_text(encoding="utf-8"))
    if not isinstance(ledger, dict) or not isinstance(old, dict):
        raise RuntimeError("Invalid history; publishing blocked")
    if day in old:
        raise RuntimeError("Prior direct-route state exists today; inspect Instagram before posting")
    entry = ledger.get(day)
    if entry:
        if entry["state"] == "accepted":
            print("Buffer already accepted today's post " + entry["buffer_post_id"] + "; no duplicate; verify Sent")
            return
        if entry["state"] != "prepared":
            raise RuntimeError("Today's previous submission outcome needs reconciliation; no retry")
    else:
        used = {x.get("joke_index") for x in list(ledger.values()) + list(old.values())}
        indexes = [i for i in range(len(JOKES)) if i not in used]
        if not indexes:
            raise RuntimeError("Original joke bank exhausted; add more curated jokes")
        index = next((i for i in indexes if i >= RELAUNCH_JOKE_START), indexes[0])
        joke = JOKES[index]
        caption = joke + "\n\nLife is a circus. Enjoy the peanuts.\nFollow @circuspeanutsdaily for your daily laugh.\n\n#CircusPeanutsDaily #EverydayHumor #LifesACircus"
        rel = "docs/circus-buffer-posts/" + day + ".jpg"
        render(joke, ROOT / rel)
        entry = {"state": "prepared", "joke_index": index, "caption": caption, "image_path": rel, "organization_id": org, "channel_id": CHANNEL}
        ledger[day] = entry
        persist(ledger, "Circus: prepare Buffer post " + day, (rel,))
    if entry.get("channel_id") != CHANNEL or entry.get("organization_id") != org:
        raise RuntimeError("Prepared post does not match verified Circus channel/organization")
    if entry["image_path"] != "docs/circus-buffer-posts/" + day + ".jpg":
        raise RuntimeError("Prepared image path is not Circus/date-specific")
    sha = git("log", "-1", "--format=%H", "--", entry["image_path"])
    url = "https://raw.githubusercontent.com/jedietrich100/blacktie-ig-bot/" + sha + "/" + entry["image_path"]
    expected = hashlib.sha256((ROOT / entry["image_path"]).read_bytes()).hexdigest()
    for _ in range(12):
        try:
            response = requests.get(url, timeout=15)
            if response.ok and hashlib.sha256(response.content).hexdigest() == expected:
                break
        except requests.RequestException:
            pass
        time.sleep(5)
    else:
        raise RuntimeError("Public Circus JPEG not ready")
    if dt.datetime.now(ZONE).date().isoformat() != day:
        raise RuntimeError("Local date changed during generation; no submission")
    # Write a durable reservation BEFORE calling the irreversible external mutation.
    entry.update(state="submitting", image_commit=sha, submitted_at=dt.datetime.now(ZONE).isoformat())
    persist(ledger, "Circus: reserve Buffer submission " + day)
    if dt.datetime.now(ZONE).date().isoformat() != day:
        entry["state"] = "prepared"
        persist(ledger, "Circus: defer unsubmitted post " + day)
        return
    payload = create_post(key, url, entry["caption"])
    receipt = payload.get("post") or {}
    if not receipt.get("id"):
        raise RuntimeError("Buffer returned no post receipt; inspect Buffer before retrying")
    status = str(receipt.get("status", "")).lower()
    entry.update(state="accepted" if status not in ("error", "failed") else "failed",
                 buffer_post_id=receipt["id"], buffer_status=status, buffer_due_at=receipt.get("dueAt"))
    persist(ledger, "Circus: record Buffer receipt " + day)
    if entry["state"] == "failed":
        raise RuntimeError("Buffer reported a failed post; inspect before retrying")
    print("Buffer accepted Circus post " + str(receipt["id"]) + " with status " + status + "; verify live Instagram publication separately")

if __name__ == "__main__":
    main()
