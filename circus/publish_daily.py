"""Independent Circus renderer/publisher. Stops on uncertain publish outcomes."""
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import time
from zoneinfo import ZoneInfo

import requests
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / 'circus/ledger.json'
BASE = 'https://graph.instagram.com/v26.0'
ZONE = ZoneInfo('America/Chicago')
DAILY_CRON = '7,27,47 17-23,0-5 * * *'
# Noon remains the target. Delayed starts may catch up only on their current
# Chicago date, until midnight; no historic-date argument/backfill is supported.
SCHEDULES = {-5: {'0 17 * * *', DAILY_CRON}, -6: {'0 18 * * *', DAILY_CRON}}

JOKES = [
    'Life’s a circus.\nWe brought the peanuts.',
    'I finally got 8 hours of sleep.\nIt took me three days, but I got it.',
    'Being an adult is mostly wondering why you walked into a room.',
    'My to-do list has started adding things without consulting me.',
    'I put my phone somewhere safe.\nApparently, it’s safe from me too.',
    'I’m not running late.\nI’m giving everyone time to miss me.',
    'My laundry has entered its permanent residency era.',
    'I opened the fridge for inspiration.\nThe cheese understood the assignment.',
    'I made a five-year plan.\nThen I needed a snack.',
    'My coffee and I are taking this one sip at a time.',
    'I came. I saw.\nI forgot what I came for.',
    'The fitted sheet and I have agreed to call it abstract art.',
    'I cleaned one drawer.\nPlease respect my journey.',
    'My calendar thinks we’re a lot more ambitious than we are.',
    'I’m available for adventure.\nDoes it have parking?',
    'I bought a planner.\nNow I can schedule my procrastination.',
    'The best part of making plans is the outfit I imagine wearing.',
    'I have a lot on my plate.\nUnfortunately, none of it is cake.',
    'My house is organized by the very advanced system of “somewhere.”',
    'I’m not ignoring my responsibilities.\nWe’re taking a little space.',
    'I went for a walk to clear my head.\nCame back thinking about tacos.',
    'I’ve reached the age where a good chair can change my plans.',
    'My grocery list said “essentials.”\nThe cookies looked essential.',
    'I love a spontaneous plan with three days’ notice.',
    'I put things off so efficiently, I should teach a class.\nLater.',
    'The weekend has a suspiciously short attention span.',
    'I saved the box just in case.\nThe case has yet to introduce itself.',
    'My plants and I are both doing our best with inconsistent routines.',
    'I came home to relax.\nThe dishes had other proposals.',
    'I don’t need much.\nJust a snack and fewer passwords.',
    'My screen-time report would like a word.\nI muted it.',
    'I rehearsed that conversation perfectly in the shower.',
    'I’m practicing mindfulness.\nMostly being mindful of lunch.',
    'My hobbies include moving things to slightly different piles.',
    'I was going to be productive.\nThen the dog looked comfortable.',
    'My budget and my shopping cart are in separate group chats.',
    'I enjoy a good mystery.\nLike where my other sock went.',
    'I’m in my quiet era.\nExcept when opening a bag of chips.',
    'I have excellent intentions.\nThey just don’t like getting up early.',
    'I checked the weather.\nThen dressed for the weather I preferred.',
    'I’m getting my steps in.\nMostly looking for my glasses.',
    'I followed the recipe exactly.\nExcept for the ingredients and timing.',
    'I made room for dessert.\nThat’s the kind of planning I believe in.',
    'I said “just browsing.”\nThe checkout button heard something else.',
    'I’m very good at remembering things five minutes too late.',
    'I like my mornings slow and my toast emotionally supportive.',
    'I sat down for a minute.\nThe couch filed an extension.',
    'I packed light.\nThen added everything I might possibly need.',
    'I don’t have a junk drawer.\nI have a museum of possibilities.',
    'I deserve a little treat.\nMy evidence is that it’s today.',
    'I’m working on balance.\nOne cookie in each hand.',
    'The doorbell rang.\nSuddenly, we’re all professional detectives.',
    'I’m not overthinking.\nI’m offering the situation several unnecessary sequels.',
    'I have a backup plan.\nIt involves pajamas.',
    'I bought the salad.\nThat should count for something.',
    'My “quick errand” has developed a supporting cast.',
    'I finally found a routine.\nIt’s looking for a routine.',
    'I’m embracing change.\nUnless someone moved my favorite mug.',
    'I left early to avoid stress.\nThen stressed about being early.',
    'My patience is rechargeable.\nPlease connect coffee.',
    "My smart home and I are no longer on speaking terms.\nThe lights are taking its side.",
    "I downloaded an app to simplify my life.\nNow I need a password to relax.",
    "My calendar has a reminder to do nothing.\nNaturally, I rescheduled it.",
    "We spent twenty minutes deciding where to eat.\nThen we ordered our usual.",
    "I used to memorize phone numbers.\nNow I forget why I unlocked my phone.",
    "The printer sensed that I was in a hurry.\nIt took that personally.",
    "I asked AI to organize my life.\nIt suggested a meeting. We’re not friends anymore.",
    "They called it a quick software update.\nMy coffee had time to become iced coffee.",
    "I opened a drawer looking for batteries.\nI found the history of every remote I’ve ever owned.",
    "Remember when a phone cord was the only thing keeping you in the kitchen?",
    "My spouse said, “Let’s leave in five minutes.”\nApparently, that is a very flexible unit of time.",
    "I cleaned the kitchen before guests arrived.\nNow I don't know where anything lives.",
    "I have officially entered the era of bringing my own comfortable shoes.",
    "My favorite part of a fancy hotel?\nThe breakfast I didn’t have to clean up.",
    "I signed up for fewer emails.\nThey sent me seven emails about it.",
    "I bought a robot vacuum.\nIt has now mapped more of the house than I have.",
    "My laundry basket is a very ambitious storage solution.",
    "I’m not indecisive.\nI’m conducting an unnecessarily thorough review.",
    "I miss the days when being unavailable meant you were out of the house.",
    "My phone recognized my face.\nThe automatic door at the grocery store was less impressed.",
    "I finally found time for my hobbies.\nFirst I had to find my reading glasses.",
    "I went into the hardware store for one screw.\nCame out qualified to build a shed.",
    "The dog has a very consistent morning routine.\nMy job is to keep up.",
    "I cleaned out my email inbox.\nThe internet took it as an invitation.",
    "I bought a universal remote.\nIt's only universally confusing.",
    "My retirement plans have a lot of coffee breaks.\nThe planning alone is exhausting.",
    "I’m not collecting mugs.\nI’m curating my beverage experiences.",
    "The restaurant has a QR-code menu.\nMy appetite is waiting for Wi-Fi.",
    "Someone asked what I do for fun.\nI said: canceling plans before I put shoes on.",
    "I made a grocery list on my phone.\nThen spent the trip looking for my phone.",
    "Remember when a road trip meant a folded map and a very confident wrong turn?",
    "I made my home smarter.\nNow I need permission from a light bulb.",
    "My plans for the weekend are flexible.\nAs long as they don’t interfere with the nap.",
    "I keep my passwords in a very secure place.\nApparently, the place is secure from me.",
    "Life is a circus.\nFortunately, nobody asked me to juggle.",
]
# New curated entries begin after the original 60; keep all prior ledger indexes stable.
RELAUNCH_JOKE_START = 60

def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()

def persist(ledger, message, extra=()):
    LEDGER.parent.mkdir(exist_ok=True)
    LEDGER.write_text(json.dumps(ledger, indent=2) + '\n')
    git('config', 'user.name', 'circus-peanuts-bot')
    git('config', 'user.email', 'actions@users.noreply.github.com')
    git('add', 'circus/ledger.json', *extra)
    if not git('diff', '--cached', '--name-only'):
        return
    git('commit', '-m', message)
    for attempt in range(3):
        git('pull', '--rebase', 'origin', 'main')
        try:
            git('push', 'origin', 'HEAD:main')
            return
        except subprocess.CalledProcessError:
            if attempt == 2:
                raise
            time.sleep(3)

def api(method, path, token, **kwargs):
    response = requests.request(method, BASE + '/' + path, headers={'Authorization': 'Bearer ' + token}, timeout=45, **kwargs)
    if not response.ok:
        try:
            error = response.json().get('error', {})
        except ValueError:
            error = {}
        if response.status_code == 401 or error.get("code") == 190:
            raise RuntimeError(f'Circus Instagram authorization invalid (HTTP {response.status_code}, code {error.get("code")}); '
                               'reauthorize @circuspeanutsdaily via Instagram Login and replace only '
                               'CIRCUS_IG_ACCESS_TOKEN. No daily post was published by this request.')
        raise RuntimeError(f'Instagram HTTP {response.status_code}; code {error.get("code")}; {error.get("message", "Request failed")}')
    return response.json()

def not_published(reason):
    print(reason)
    with open(os.environ.get('GITHUB_STEP_SUMMARY', os.devnull), 'a', encoding='utf-8') as summary:
        summary.write('Circus Peanuts Daily NOT PUBLISHED by this workflow run: ' + reason +
                      '. A successful or skipped schedule is not an Instagram receipt.\n')


def font(size, bold=False):
    name = 'DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'
    return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/' + name, size)

def render(text, path):
    image = Image.new('RGB', (1080, 1350), '#FFF1DC')
    draw = ImageDraw.Draw(image)
    # A clean editorial header and the original candy mascot replace the retired tent.
    draw.text((540, 136), 'CIRCUS PEANUTS DAILY', font=font(38, True), fill='#22201E', anchor='mm')
    draw.line([(420, 193), (660, 193)], fill='#E96921', width=5)
    for size in range(72, 43, -2):
        f = font(size, True)
        lines = []
        for paragraph in text.split('\n'):
            line = ''
            for word in paragraph.split():
                candidate = (line + ' ' + word).strip()
                if draw.textlength(candidate, font=f) > 850 and line:
                    lines.append(line)
                    line = word
                else:
                    line = candidate
            lines.append(line)
        if len(lines) * (size + 20) <= 485:
            break
    y = 481 - len(lines) * (size + 20) / 2
    for line in lines:
        draw.text((540, y), line, font=f, fill='#22201E', anchor='mt')
        y += size + 20
    mascot = Image.open(ROOT / 'assets/circus/candy-mascot.png').convert('RGBA')
    mascot = mascot.crop(mascot.getbbox())
    scale = min(350 / mascot.width, 385 / mascot.height)
    mascot = mascot.resize((round(mascot.width * scale), round(mascot.height * scale)), Image.Resampling.LANCZOS)
    image.paste(mascot, (540 - mascot.width // 2, 1100 - mascot.height), mascot)
    draw.line([(430, 1110), (650, 1110)], fill='#D45432', width=4)
    draw.text((540, 1170), 'LIFE IS A CIRCUS. ENJOY THE PEANUTS.', font=font(26, True), fill='#B24D32', anchor='mm')
    draw.text((540, 1235), '@circuspeanutsdaily', font=font(24), fill='#22201E', anchor='mm')
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, 'JPEG', quality=95, optimize=True)

def recent_today(user, token, today):
    rows = api('GET', user + '/media', token, params={'fields': 'id,timestamp,permalink,caption,media_type,media_product_type', 'limit': 100}).get('data')
    if not isinstance(rows, list):
        raise RuntimeError('Could not inspect recent Circus posts')
    result = []
    for row in rows:
        if dt.datetime.fromisoformat(row['timestamp'].replace('Z', '+00:00')).astimezone(ZONE).date().isoformat() != today:
            continue
        if row.get('media_product_type') == 'REELS':
            continue
        if row.get('media_type') not in ('IMAGE', 'CAROUSEL_ALBUM'):
            raise RuntimeError('Unrecognized same-day media type; inspect before publishing')
        if 'Morning coffee with Luna Grace.' not in row.get('caption', ''):
            result.append(row)
    return result

def noon_window_open(now, today=None):
    local = now.astimezone(ZONE)
    return 12 <= local.hour < 24 and (today is None or local.date().isoformat() == today)


def schedule_skip_reason(now, scheduled):
    local = now.astimezone(ZONE)
    offset = int(local.utcoffset().total_seconds() // 3600)
    if scheduled not in SCHEDULES.get(offset, set()):
        return 'Skipping alternate daylight-saving cron slot'
    if not noon_window_open(local):
        return 'Skipping outside same-day publishing window'
    return None


def main():
    now = dt.datetime.now(ZONE)
    event_name = os.getenv('GITHUB_EVENT_NAME', '')
    if event_name == 'schedule':
        event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
        scheduled = event.get('schedule', '')
        reason = schedule_skip_reason(now, scheduled)
        if reason:
            not_published(reason)
            return
    elif event_name not in ('workflow_dispatch', ''):
        not_published('Skipping unsupported event; use an explicit manual dispatch')
        return
    today = now.date().isoformat()
    token = os.environ['CIRCUS_IG_ACCESS_TOKEN'].strip()
    user = os.environ['CIRCUS_IG_USER_ID'].strip()
    if not token or not user.isdigit():
        raise RuntimeError('Circus-specific credentials are missing')
    account = api('GET', 'me', token, params={'fields': 'user_id,username,id'})
    if account.get('username') != 'circuspeanutsdaily' or str(account.get('user_id') or account.get('id')) != user:
        raise RuntimeError('Credentials do not match @circuspeanutsdaily; publishing blocked')
    print('PASS: verified @circuspeanutsdaily')
    ledger = json.loads(LEDGER.read_text())  # Missing history is a blocker, not an empty slate.
    if not isinstance(ledger, dict) or not all(isinstance(entry, dict) and entry.get('state') in ('prepared', 'submitting', 'published') for entry in ledger.values()):
        raise RuntimeError('Invalid Circus image ledger; publishing blocked')
    rows = recent_today(user, token, today)
    if rows:
        entry = ledger.setdefault(today, {})
        entry.update(state='published', media_id=rows[0]['id'], permalink=rows[0].get('permalink'), verified_at=now.isoformat())
        persist(ledger, 'Circus: reconcile verified post ' + today)
        print('Already live today:', rows[0].get('permalink', rows[0]['id']))
        with open(os.environ.get('GITHUB_STEP_SUMMARY', os.devnull), 'a', encoding='utf-8') as summary:
            summary.write('Circus Peanuts image RECONCILED with live Instagram media: ' +
                          str(rows[0].get('permalink', rows[0]['id'])) + '\n')
        return
    entry = ledger.get(today, {})
    if entry.get('state') in ('submitting', 'published'):
        raise RuntimeError('Prior submission needs reconciliation; refusing a blind duplicate retry')
    if entry.get('state') != 'prepared':
        used = {x.get('joke_index') for x in ledger.values() if x.get('joke_index') is not None}
        available = [i for i in range(len(JOKES)) if i not in used]
        if not available:
            raise RuntimeError('Curated joke bank exhausted; add fresh jokes before publishing')
        index = next((i for i in available if i >= RELAUNCH_JOKE_START), available[0])
        text = JOKES[index]
        caption = text + '\n\nLife is a circus. Enjoy the peanuts.\nFollow @circuspeanutsdaily for your daily laugh.\n\n#CircusPeanutsDaily #EverydayHumor #LifesACircus'
        rel = 'docs/circus-posts/' + today + '.jpg'
        render(text, ROOT / rel)
        entry = {'state': 'prepared', 'joke_index': index, 'caption': caption, 'image_path': rel}
        ledger[today] = entry
        persist(ledger, 'Circus: prepare daily joke ' + today, (rel,))
        entry['image_commit'] = git('rev-parse', 'HEAD')
        persist(ledger, 'Circus: record image commit ' + today)
    if not entry.get('image_commit'):
        entry['image_commit'] = git('log', '-1', '--format=%H', '--', entry['image_path'])
        persist(ledger, 'Circus: recover image commit ' + today)
    image_url = f'https://raw.githubusercontent.com/{os.environ["GITHUB_REPOSITORY"]}/{entry["image_commit"]}/{entry["image_path"]}'
    for attempt in range(12):
        response = requests.get(image_url, timeout=30)
        if response.ok and response.content[:3] == b'\xff\xd8\xff':
            break
        time.sleep(5)
    else:
        raise RuntimeError('Public JPEG is not ready')
    container = api('POST', user + '/media', token, data={'image_url': image_url, 'caption': entry['caption']})['id']
    for attempt in range(40):
        status = api('GET', container, token, params={'fields': 'status_code'}).get('status_code')
        if status == 'FINISHED':
            break
        if status in ('ERROR', 'EXPIRED'):
            raise RuntimeError('Instagram container failed: ' + status)
        time.sleep(3)
    else:
        raise RuntimeError('Instagram container did not become ready')
    # Rendering, image availability and container processing can cross the cutoff.
    if event_name == 'schedule' and not noon_window_open(dt.datetime.now(ZONE), today):
        not_published('Skipping publication: same-day publishing window closed during preparation')
        return
    entry.update(state='submitting', container_id=container)
    persist(ledger, 'Circus: reserve publication ' + today)
    if event_name == 'schedule' and not noon_window_open(dt.datetime.now(ZONE), today):
        # No publish request was made, so this reservation is safe to release.
        entry.update(state='prepared')
        entry.pop('container_id', None)
        persist(ledger, 'Circus: defer publication outside same-day window ' + today)
        not_published('Skipping publication: same-day publishing window closed before submission')
        return
    result = api('POST', user + '/media_publish', token, data={'creation_id': container})
    entry.update(state='published', media_id=result['id'])
    persist(ledger, 'Circus: record publication ' + today)
    verified = api('GET', result['id'], token, params={'fields': 'id,permalink,timestamp'})
    entry.update(permalink=verified['permalink'], verified_at=dt.datetime.now(ZONE).isoformat())
    persist(ledger, 'Circus: verify live post ' + today)
    print('LIVE_POST:', verified['permalink'])
    with open(os.environ.get('GITHUB_STEP_SUMMARY', os.devnull), 'a') as summary:
        summary.write('Circus Peanuts Daily is live: ' + verified['permalink'] + '\n')

if __name__ == '__main__':
    main()

