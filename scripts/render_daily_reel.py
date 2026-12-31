#!/usr/bin/env python3
"""Render approved v4 daily Reels/Shorts locally; never publish or queue posts."""
from pathlib import Path
import argparse
import base64
import binascii
import io
import json
import math
import os
import shutil
import subprocess
import tempfile
import qrcode
from datetime import date as Date
from bs4 import BeautifulSoup
from PIL import Image, ImageDraw, ImageFont, ImageOps
from video_illustration_library import topic_illustration
from video_featured_resource import HEADING, read_featured_resource
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
BRAND = ROOT / 'assets/video-brand'
W, H, FPS = 1080, 1920, 30
GREEN = '#103a25'
PAPER = '#eee8d5'
GOLD = '#ad8733'
DURATIONS = (2.5, 7, 7, 7, 7, 7, 4)
RESOURCE_SECONDS = 10
QR_BOX = (300, 1100, 780, 1580)


def resource_qr(url):
    """Encode the exact selection locally, with integer modules and quiet zone."""
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=4)
    qr.add_data(url)
    qr.make(fit=True)
    modules = qr.modules_count + 8
    qr.box_size = (QR_BOX[2] - QR_BOX[0]) // modules
    if qr.box_size < 3:
        raise ValueError('Resource URL is too dense for a readable video QR code')
    return qr.make_image(fill_color='black', back_color='white').convert('RGB')


def resource_display_url(url):
    """A readable destination label, not a replacement or shortened QR target."""
    parsed = urlsplit(url)
    label = parsed.netloc + parsed.path.rstrip('/')
    if parsed.query or parsed.fragment or len(label) > 48:
        label = parsed.netloc + '/…'
    label = label if len(label) <= 48 else label[:45] + '…'
    while font(30, True).getlength(label) > 900:
        label = label.rstrip('…')[:-1] + '…'
    return label


def font(size, bold=False, sans=False):
    name = ('DejaVuSans' if sans else 'DejaVuSerif') + ('-Bold' if bold else '') + '.ttf'
    linux = Path('/usr/share/fonts/truetype/dejavu') / name
    mac = Path('/System/Library/Fonts/Supplemental') / (('Arial' if sans else 'Georgia') + (' Bold' if bold else '') + '.ttf')
    return ImageFont.truetype(str(linux if linux.exists() else mac), size)


def lines(draw, text, ft, width):
    result, line = [], ''
    for word in text.split():
        trial = (line + ' ' + word).strip()
        if draw.textlength(trial, font=ft) > width and line:
            result.append(line)
            line = word
        else:
            line = trial
    return result + ([line] if line else [])


def block(draw, text, box, size, bold=False, sans=False, fit_width=False):
    x, y, right, bottom = box
    for n in range(size, 29, -1):
        ft = font(n, bold, sans)
        rows = lines(draw, text, ft, right-x)
        step = math.ceil(n * 1.22)
        if y + step * len(rows) <= bottom and (not fit_width or all(draw.textlength(row, font=ft) <= right-x for row in rows)):
            for row in rows:
                draw.text((x, y), row, font=ft, fill=GREEN)
                y += step
            return y
    raise ValueError('Story text does not fit; editorial summary required')


def center(draw, text, y, size, bold=False, fill=GREEN):
    ft = font(size, bold)
    draw.text(((W-draw.textlength(text, font=ft))/2, y), text, font=ft, fill=fill)


def tree(draw, x, y, scale, hardwood=False, fill=GREEN):
    draw.rectangle((x-5*scale,y-45*scale,x+5*scale,y), fill=fill)
    if hardwood:
        for dx,dy,r in [(0,-65,25),(-18,-48,20),(18,-48,21)]:
            draw.ellipse((x+(dx-r)*scale,y+(dy-r)*scale,x+(dx+r)*scale,y+(dy+r)*scale),fill=fill)
    else:
        draw.polygon([(x,y-100*scale),(x-35*scale,y-35*scale),(x+35*scale,y-35*scale)],fill=fill)
        draw.polygon([(x,y-75*scale),(x-43*scale,y-12*scale),(x+43*scale,y-12*scale)],fill=fill)


def footer(im, opening=False):
    d=ImageDraw.Draw(im)
    if opening:
        for i,x in enumerate(range(0,1120,75)):
            tree(d,x,1600,1.2+(i%3)*.2,i%3!=1)
    d.rectangle((0,1605,W,H),fill=GREEN)
    d.line((80,1652,1000,1652),fill=GOLD,width=3)
    if opening:
        center(d,'from The Forest Business School',1667,42,fill=PAPER)
        center(d,'woodsrun.forestenterprise.org',1755,38,True,PAPER)
        center(d,'Story 1 begins in 2.5 seconds',1830,32,fill=PAPER)
    else:
        center(d,'woodsrun.forestenterprise.org',1693,30,True,PAPER)
        center(d,"Read the full story in today’s edition",1755,27,fill=PAPER)
        center(d,'on screen about 7 seconds',1825,25,fill=PAPER)
        d.polygon([(355,1834),(355,1858),(378,1846)],fill=GOLD)


def read_stories(source, date):
    page=source/date.replace('-','/')/'index.html'
    soup=BeautifulSoup(page.read_text(encoding='utf-8'),'html.parser')
    stories=[]
    for sec in soup.select('section.issue-section:not(.special-opportunity)'):
        for art in sec.select('article.story'):
            h=art.find('h3')
            paras=[p.get_text(' ',strip=True) for p in art.find_all('p') if not set(p.get('class',[])) & {'region-label','story-source','watch-line'}]
            if not h or not paras: continue
            body=paras[0]
            if len(body)>245: body=body[:242].rsplit(' ',1)[0]+'…'
            img=art.find('img')
            region=art.select_one('.region-label')
            stories.append(dict(headline=h.get_text(' ',strip=True),body=body,region=region.get_text(' ',strip=True) if region else 'WOODS RUN', image=img.get('src') if img else None))
    if not stories: raise ValueError('Approved format requires at least one story')
    return stories[:5]


WEEKDAY_COVERS = {
    'Tuesday': 'tuesday.jpg.b64',
    'Wednesday': 'wednesday.jpg.b64',
    'Thursday': 'thursday.jpg.b64',
    'Friday': 'friday.jpg.b64',
    'Saturday': 'saturday.jpg.b64',
    'Sunday': 'sunday.jpg.b64',
}


# Anchor to a Monday rather than ISO week-number parity: week 53 and the
# first week of a new year must not repeat the same week's art.
ALTERNATE_WEEK_START = Date(2026, 12, 28)


def opener_art(issue_date):
    """Alternate two complete weekday sets; keep the established forester as fallback."""
    date = Date.fromisoformat(issue_date)
    weekday = date.strftime('%A')
    fallback = BRAND / 'forester.webp'
    original = WEEKDAY_COVERS.get(weekday)
    candidates = []
    if date >= ALTERNATE_WEEK_START and ((date - ALTERNATE_WEEK_START).days // 7) % 2 == 0:
        candidates.append(f'{weekday.lower()}-alternate.jpg.b64')
    if original:
        candidates.append(original)
    for filename in candidates:
        try:
            payload = (BRAND / 'weekday' / filename).read_text(encoding='ascii')
            data = base64.b64decode(''.join(payload.split()), validate=True)
            with Image.open(io.BytesIO(data)) as art:
                return art.convert('RGB')
        except (OSError, ValueError, binascii.Error):
            continue
    return Image.open(fallback).convert('RGB')


def illustration(story, source):
    """Prefer supplied story photography, then approved curated topic art."""
    if story['image']:
        path=(source/story['image'].lstrip('/')).resolve()
        if not path.is_relative_to(source.resolve()) or not path.is_file():
            raise ValueError('Missing local story image: '+story['image'])
        art=Image.open(path).convert('RGB')
        return ImageOps.pad(art,(W,480),color=PAPER)
    return topic_illustration(story, source, (W, 480))


def resource_frame(resource):
    """A separate resource card, never a replacement for a news story."""
    im = Image.new('RGB', (W, H), PAPER)
    im.paste(Image.open(BRAND / 'masthead.webp'), (0, 0))
    d = ImageDraw.Draw(im)
    block(d, HEADING, (90, 405, 990, 510), 48, True, fit_width=True)
    d.line((90, 515, 990, 515), fill=GOLD, width=3)
    try:
        y = block(d, resource['title'], (90, 550, 990, 690), 60, True, fit_width=True)
    except ValueError:
        # Long verified report titles can use more of the shared text area.
        # Keep the full title, description and QR destination intact.
        y = block(d, resource['title'], (90, 550, 990, 790), 60, True, fit_width=True)
    d.line((90, y+22, 990, y+22), fill=GOLD, width=3)
    block(d, resource['description'], (90, y+45, 990, 1075), 42, fit_width=True)
    qr = resource_qr(resource['url'])
    im.paste(qr, ((W-qr.width)//2, QR_BOX[1] + (480-qr.height)//2))
    d.rectangle((0, 1605, W, H), fill=GREEN)
    d.line((80, 1652, 1000, 1652), fill=GOLD, width=3)
    center(d, resource_display_url(resource['url']), 1693, 30, True, PAPER)
    center(d, 'Scan to explore today’s resource', 1755, 30, fill=PAPER)
    center(d, 'Full link also in the description', 1825, 30, fill=PAPER)
    return im


def render(source, date, display, output, frames_dir=None):
    stories=read_stories(source,date)
    resource=read_featured_resource(source,date)
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='woodsrun-v4-') as td:
        folder=Path(td) if frames_dir is None else frames_dir
        folder.mkdir(parents=True,exist_ok=True)
        frames=[]
        im=Image.new('RGB',(W,H),PAPER);d=ImageDraw.Draw(im)
        for i,x in enumerate([390,460,530,600,670]):tree(d,x,145,.75,i%2==1)
        center(d,'WOODS RUN',180,108,True);center(d,'DIGEST',320,82,True)
        center(d,display,455,55,True)
        center(d,'Daily forestry & forest products intelligence',540,38)
        art=opener_art(date)
        im.paste(ImageOps.fit(art,(680,1010)),(250,590))
        d=ImageDraw.Draw(im)
        for i,t in enumerate(['PEOPLE','MARKETS','FORESTS']):d.text((55,1260+i*60),t,font=font(32),fill=GREEN)
        footer(im,True); frames.append(im)
        for i,story in enumerate(stories,1):
            im=Image.new('RGB',(W,H),PAPER);im.paste(Image.open(BRAND/'masthead.webp'),(0,0));d=ImageDraw.Draw(im)
            block(d,story['region'].upper(),(90,405,895,510),30,True,True)
            d.text((922,407),f'{i}/{len(stories)}',font=font(38,True),fill=GREEN)
            d.line((90,515,990,515),fill=GOLD,width=3)
            y=block(d,story['headline'],(90,545,990,855),68,True)
            d.line((90,y+18,990,y+18),fill=GOLD,width=3)
            block(d,story['body'],(90,y+45,990,1110),49)
            im.paste(illustration(story,source),(0,1125));footer(im);frames.append(im)
        if resource:
            frames.append(resource_frame(resource))
        frames.append(Image.open(BRAND/'closing.webp').convert('RGB'))
        # Derive every segment from seconds, preserving timing at 30 fps.
        counts=segment_frame_counts(len(stories), bool(resource))
        ffmpeg=os.environ.get('FFMPEG') or shutil.which('ffmpeg')
        if not ffmpeg:raise RuntimeError('ffmpeg is required')
        command=[ffmpeg,'-y','-f','rawvideo','-vcodec','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-an','-c:v','libx264','-preset','medium','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart',str(output)]
        proc=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        for i,(im,count) in enumerate(zip(frames,counts)):
            im.save(folder/f'{i:02d}.png')
            data=im.tobytes()
            for _ in range(count):proc.stdin.write(data)
        proc.stdin.close();err=proc.stderr.read();rc=proc.wait()
        if rc:raise RuntimeError(err.decode())
        manifest=dict(date=date,format='approved-v4',dimensions=[W,H],fps=FPS,frames=sum(counts),duration_seconds=sum(counts)/FPS,segment_frames=counts,stories=stories,featuredResource=resource,publication_attempted=False)
        output.with_suffix('.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return output


def segment_frame_counts(story_count=5, has_resource=False):
    if FPS < 23:
        raise ValueError("Instagram Reels require at least 23 fps")
    if not 1 <= story_count <= 5:
        raise ValueError("Approved format requires one to five stories")
    durations = (DURATIONS[0],) + (7,) * story_count + ((RESOURCE_SECONDS,) if has_resource else ()) + (DURATIONS[-1],)
    return [round(seconds * FPS) for seconds in durations]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-root',type=Path,default=ROOT)
    p.add_argument('--date');p.add_argument('--output',type=Path);p.add_argument('--frames-dir',type=Path)
    a=p.parse_args();source=a.source_root.resolve()
    issues=json.loads((source/'data/issues.json').read_text())
    issue=next((i for i in issues if i['date']==a.date),None) if a.date else issues[0]
    if not issue:raise ValueError('Requested issue missing')
    print(render(source,issue['date'],issue['displayDate'],a.output or ROOT/'assets/videos'/f"{issue['date']}.mp4",a.frames_dir))

if __name__=='__main__':main()

